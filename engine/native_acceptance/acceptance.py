"""The native acceptance transaction: one fenced decision of one acceptance proposal (C201 §3
atomicity E, R2; F2 ``accept``; D201 native rows).

``accept_batch`` runs inside the caller's open transaction (the deciding job's connection, with
``app.tenant_id`` set) at READ COMMITTED or SERIALIZABLE (``isolation_level_unsupported`` otherwise:
at REPEATABLE READ the snapshot would predate the head lock) and never commits: the caller commits,
then records the decision in process (``record``). In order:

1. the proposal must be pending (one whose commit outcome was unknown is reconciled first: when
   the stored batch carries exactly the pending decision's fingerprint, it was committed and is
   recorded, never written again);
2. the execution kernel's effect guard for the claim (``require_effect_authority``): current
   control, the job's current fence and active lease, an uncancelled generation, a running job
   before its deadline and an unexpired root; the job must be the proposal's;
3. the ``NativeAcceptancePolicyBinding`` sidecar against the recorded ``store`` evaluation (its
   scope covering the intake's resource and field policies), judged now at the current policy
   epoch, on a stream not retired; the observations' separate ``extract`` evaluation, judged now
   too; and every captured body still retained (``NativeIntake.check_store_binding``,
   ``check_extract``, ``check_retained``);
4. the run is exactly the one staged (same plan digest): no plan narrowed after the fact; a run
   with a stored batch is accepted again only by a re-extraction (``run_already_accepted``);
5. the stream's comparable native head (the latest ``accept_comparable`` batch of the scope,
   stream and resource epoch, under a transaction advisory lock) must be the proposal's expected
   head, and a comparable frame must have been captured after it (``capture_not_after_head``; a
   re-extraction of the head keeps its capture clock);
6. for an accepting decision, the batch, its exact members, the observations, their adapter
   records, the evidence objects they were parsed from and the ``NativeBatchReady`` outbox row
   are written together: an ``accept_comparable`` batch advances the comparable head
   (``prior_batch_id``), an ``accept_observation`` batch never does. A reject, quarantine or
   suspend decision writes nothing.

Every refusal is an ``AcceptanceRefusal`` before any write the caller would keep: the write runs in
a savepoint, so a refusal inside it takes its rows back. See ADR-170, ADR-172.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.codec import encode
from engine.execution import CurrentContext, ExecutionRefusal, require_effect_authority
from engine.schemas import C201

from . import documents as docs
from .intake import NativeIntake
from .records import AcceptanceRefusal, Decision, Proposal, StagedBatch
from .vocabulary import ACCEPTING, COMPARABLE_EFFECT, OBSERVATION_EFFECT

Connection = psycopg.Connection[Any]
# The advisory lock class of a stream's comparable native head (a key per scope, stream and
# epoch): two acceptances of one head are serialized, the first batch of a stream included.
HEAD_LOCK: Final = b"SELECT pg_advisory_xact_lock(%s)"
_HEAD = (
    b"SELECT b.batch_id FROM engine_p2.native_batch b WHERE b.scope_id = %s"
    b" AND b.body #>> '{contract_ref,id}' = %s AND b.body ->> 'resource_epoch' = %s"
    b" AND starts_with(b.effect_key, %s) AND NOT EXISTS (SELECT 1 FROM engine_p2.native_batch n"
    b" WHERE n.prior_batch_id = b.batch_id) ORDER BY b.accepted_at DESC, b.batch_id LIMIT 2"
)


@dataclass(frozen=True, slots=True)
class Prepared:
    """What the transaction decided: the F2 ``AcceptanceDecision`` document and the accepted
    batch it wrote (``None`` for a decision that writes nothing); ``reconciled`` when the batch
    was already committed by an attempt whose outcome was lost."""

    proposal_id: str
    document: Mapping[str, Any]
    batch_id: str | None
    reconciled: bool = False


def fingerprint(document: Mapping[str, Any]) -> str:
    """The stored batch's fingerprint: SHA-256 of its decision's canonical codec bytes."""
    return hashlib.sha256(encode(dict(document))).hexdigest()


def _head_key(scope_id: str, contract_id: str, epoch: str) -> int:
    digest = hashlib.sha256(encode(["native-head", scope_id, contract_id, epoch])).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def comparable_head(conn: Connection, scope_id: str, contract_id: str, epoch: str) -> str | None:
    """The comparable native head of a stream at a resource epoch in ``scope_id`` (``None``: no
    comparable batch yet), locked for the rest of the transaction."""
    conn.execute(HEAD_LOCK, (_head_key(scope_id, contract_id, epoch),))
    rows = conn.execute(_HEAD, (scope_id, contract_id, epoch, COMPARABLE_EFFECT)).fetchall()
    if len(rows) > 1:  # the chain forked: only an owner bypassing this transaction can do that
        raise AcceptanceRefusal("unavailable", "native_head_forked")
    return None if not rows else str(rows[0][0])


_RUN_ACCEPTED = b"SELECT 1 FROM engine_p2.native_batch WHERE body ->> 'run_id' = %s LIMIT 1"
_LATEST_CAPTURE = (
    b"SELECT max((o.body #>> '{observation_clock,upper}')::timestamptz)"
    b" FROM engine_p2.native_batch_member m"
    b" JOIN engine_p2.native_observation o ON o.observation_id = m.observation_id"
    b" WHERE m.batch_id = %s"
)
# The isolation levels at which the head compare-and-set holds: READ COMMITTED reads the head
# after its advisory lock is granted; SERIALIZABLE fails the later of two racing deciders. At
# REPEATABLE READ the snapshot predates the lock, so two deciders would both read the old head.
ISOLATION_LEVELS: Final = frozenset({"read committed", "serializable"})


def _require_isolation(conn: Connection) -> None:
    row = conn.execute(b"SHOW transaction_isolation").fetchone()
    if row is None or str(row[0]) not in ISOLATION_LEVELS:
        raise AcceptanceRefusal("invalid", "isolation_level_unsupported")


def _require_later_capture(conn: Connection, staged: StagedBatch, head: str) -> None:
    """A comparable frame advances the head only when it was captured after the head's latest
    capture (an older capture accepted late never becomes the current view); a re-extraction of
    the head itself keeps its capture clock and is exempt."""
    row = conn.execute(_LATEST_CAPTURE, (head,)).fetchone()
    latest: datetime | None = None if row is None else row[0]
    ends = [docs.parse_time(str(o["observation_clock"]["upper"])) for o in staged.observations]
    captured = max((e for e in ends if e is not None), default=None)
    if latest is None or captured is None or captured <= latest:
        raise AcceptanceRefusal("conflict", "capture_not_after_head")


def _now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    if row is None:  # a SELECT of one value always answers one row
        raise AcceptanceRefusal("unavailable", "native_store")
    moment: datetime = row[0]
    return moment


def accept_batch(
    conn: Connection,
    intake: NativeIntake,
    realm: str,
    proposal_id: str,
    *,
    job_id: str,
    fence: int,
    context: CurrentContext,
) -> Prepared:
    """Decide one acceptance proposal inside the caller's transaction (module docstring)."""
    _require_isolation(conn)
    proposal, staged = intake.work(realm, proposal_id)
    if proposal.state == "outcome_unknown":
        found = _reconciled(conn, intake, realm, proposal)
        if found is not None:
            return found
    elif proposal.state != "pending":
        raise AcceptanceRefusal("conflict", f"proposal_{proposal.state.split(':')[0]}")
    if proposal.job_id != job_id:
        raise AcceptanceRefusal("conflict", "job_not_the_proposals")
    try:
        require_effect_authority(conn, job_id, fence, context)
    except ExecutionRefusal as refusal:
        raise AcceptanceRefusal("conflict", refusal.code) from None
    now = _now(conn)
    intake.check_store_binding(realm, staged, proposal.binding, now)
    intake.check_extract(realm, staged, now)
    intake.check_retained(realm, staged)
    run = intake.runs.run(realm, staged.run_id, tenant_id=staged.tenant_id)
    if run is None or run.ref() != staged.run_ref:  # unreachable: the plan digest is frozen
        raise AcceptanceRefusal("conflict", "run_changed")
    accepted_before = conn.execute(_RUN_ACCEPTED, (staged.run_id,)).fetchone()
    if staged.supersedes_batch_id is None and accepted_before is not None:
        raise AcceptanceRefusal("conflict", "run_already_accepted")
    stream = staged.stream_ref
    epoch = (
        str(staged.observations[0]["resource_epoch"])
        if staged.observations
        else str(run.plan["frame"]["resource_epoch"])
    )
    head = comparable_head(conn, context.scope_id, str(stream["id"]), epoch)
    if head != proposal.expected_head:
        raise AcceptanceRefusal("stale", "native_head_changed")
    if (
        staged.decision_class == "accept_comparable"
        and head is not None
        and staged.supersedes_batch_id != head
    ):
        _require_later_capture(conn, staged, head)
    accepting = staged.decision_class in ACCEPTING
    allowed, blocked = docs.claims(staged.decision_class, staged.coverage["absence"]["status"])
    document = docs.decision_document(
        decision_id=staged.decision_id,
        run_id=staged.run_id,
        batch_id=staged.batch_id,
        assessment_id=str(staged.coverage["envelope"]["id"]),
        decision=staged.decision_class,
        allowed=allowed,
        blocked=blocked,
        reasons=staged.reasons,
        decided_at=now,
        expected_head=proposal.expected_head,
        fence=fence,
        binding=proposal.binding["policy_binding"],
        accepted_batch_id=staged.batch_id if accepting else None,
    )
    if accepting:
        with conn.transaction():  # a savepoint: a refusal inside the write leaves nothing
            _write(conn, staged, proposal, document, head, context, now)
    return Prepared(proposal_id, document, staged.batch_id if accepting else None)


def _reconciled(
    conn: Connection, intake: NativeIntake, realm: str, proposal: Proposal
) -> Prepared | None:
    pending = intake.pending_decision(realm, proposal.proposal_id)
    if pending is None:
        return None
    row = conn.execute(
        b"SELECT fingerprint FROM engine_p2.native_batch WHERE batch_id = %s",
        (proposal.batch_id,),
    ).fetchone()
    if row is None:
        return None  # never committed: decide again under the current claim
    if row[0] != fingerprint(pending):
        raise AcceptanceRefusal("conflict", "effect_conflict")
    return Prepared(proposal.proposal_id, pending, proposal.batch_id, reconciled=True)


def _write(
    conn: Connection,
    staged: StagedBatch,
    proposal: Proposal,
    document: Mapping[str, Any],
    head: str | None,
    context: CurrentContext,
    now: datetime,
) -> None:
    scope = context.scope_id
    comparable = staged.decision_class == "accept_comparable"
    outbox = f"native-ready-{staged.batch_id}"
    sidecar = dict(proposal.binding) | {"captured_at": docs.wire_time(now)}
    body = docs.batch_body(
        batch_id=staged.batch_id,
        stream_ref=staged.stream_ref,
        epoch=str(staged.observations[0]["resource_epoch"]) if staged.observations else "",
        frame_id=str(staged.coverage["frame"]["id"]),
        run_id=staged.run_id,
        observations=staged.observations,
        decision_id=staged.decision_id,
        coverage_id=str(staged.coverage["envelope"]["id"]),
        accepted_at=now,
        policy_epoch=int(proposal.binding["policy_binding"]["current_policy_epoch_at_gate"]),
        prior_head=head,
        outbox_id=outbox,
    )
    if not staged.observations:
        raise AcceptanceRefusal("invalid", "batch_empty")
    if docs.schema_problems(body, "NativeAcceptedBatchV2"):
        raise AcceptanceRefusal("invalid", "batch_invalid")
    retention = str(staged.coverage["envelope"]["retention_ref"]["id"])
    conn.execute(
        b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
        b" dependency_id, state, fence, max_attempts, deadline) VALUES (%s, %s, %s, 'publish',"
        b" %s, %s, 'pending', 0, 5, %s + interval '7 days')",
        (
            outbox,
            scope,
            staged.tenant_id,
            f"native-batch-ready:{staged.batch_id}",
            staged.batch_id,
            now,
        ),
    )
    objects = {}
    for evidence_id, sha, media, length in staged.evidence:
        object_id = f"native-evidence-{evidence_id}"
        objects[evidence_id] = object_id
        conn.execute(
            b"INSERT INTO engine_p2.object_representation VALUES (%s, %s, %s, 'original_bytes',"
            b" %s, %s, %s, %s, 'verified') ON CONFLICT (object_id) DO NOTHING",
            (object_id, scope, sha, length, media, retention, now),
        )
        row = conn.execute(
            b"SELECT scope_id, digest FROM engine_p2.object_representation WHERE object_id = %s",
            (object_id,),
        ).fetchone()
        if row is None or (row[0], row[1]) != (scope, sha):
            raise AcceptanceRefusal("conflict", "evidence_object_conflict")
    for observation in staged.observations:
        conn.execute(
            b"INSERT INTO engine_p2.native_observation VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s,"
            b" %s, %s::jsonb, %s::jsonb, %s::jsonb, %s)",
            (
                observation["id"],
                scope,
                _jsonb(observation),
                C201.sha256,
                C201.sha256,
                objects[str(observation["evidence_object_ref"])],
                observation["origin_observation_id"],
                observation["supersedes_native_observation_id"],
                _jsonb(observation["native_preservation_profile_ref"]),
                _jsonb(observation["extraction_ref"]),
                _jsonb(observation["observation_clock"]),
                observation["interpretation_created_at"],
            ),
        )
    effect = (COMPARABLE_EFFECT if comparable else OBSERVATION_EFFECT) + staged.batch_id
    conn.execute(
        b"INSERT INTO engine_p2.native_batch VALUES (%s, %s, %s::jsonb, %s::jsonb, %s, %s, %s,"
        b" %s, %s, %s, %s, %s)",
        (
            staged.batch_id,
            scope,
            _jsonb(body),
            _jsonb(sidecar),
            C201.sha256,
            C201.sha256,
            body["manifest_hash"],
            now,
            outbox,
            head if comparable else None,
            effect,
            fingerprint(document),
        ),
    )
    for observation in staged.observations:
        conn.execute(
            b"INSERT INTO engine_p2.native_batch_member VALUES (%s, %s)",
            (staged.batch_id, observation["id"]),
        )
    for adapter in staged.adapters:
        conn.execute(
            b"INSERT INTO engine_p2.native_intake_adapter VALUES (%s, %s, NULL, %s::jsonb, %s, %s)",
            (
                adapter["id"],
                adapter["target_native_observation_id"],
                _jsonb(adapter),
                C201.sha256,
                C201.sha256,
            ),
        )


def _jsonb(value: Any) -> str:
    return encode(value).decode("utf-8")


def record(intake: NativeIntake, realm: str, prepared: Prepared, *, actor: str) -> Decision:
    """Record the committed decision in process (after the caller's commit)."""
    decided = docs.parse_time(str(prepared.document["decided_at"]))
    if decided is None:  # the transaction's own instant; never reached
        raise AcceptanceRefusal("invalid", "decided_at")
    return intake.decide(realm, prepared.proposal_id, prepared.document, actor=actor, now=decided)
