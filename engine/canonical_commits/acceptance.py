"""TX-A: the one transaction that accepts a canonical change (D201 §4.5 and §5 step 4).

``accept_change`` runs inside the caller's open transaction (the caller commits; run it at
SERIALIZABLE and retry the whole transaction on a serialization failure under the same immutable
proposal). In this order, refusing with ``CommitRefusal`` before any write:

1. dispatch the subtype validator of the effect's exact ``validator_version`` (none installed:
   ``subtype_unavailable``, never executed) and require the registered D201 schema revision;
2. lock every owning scope's control row for update and every read-only scope's for share, in
   ascending scope order, each available, unbarriered and answered ``available`` by its current
   control witness for the acting tenant;
3. the original root: its root job is the acting tenant's (else ``budget_root_absent``);
4. the effect identity ``(root, canonical_change, effect_key)``: a reserved effect with another
   fingerprint conflicts before any completed-result shortcut (``effect_conflict``); a group ID
   already used by another effect conflicts (``group_conflict``);
5. every participant, in scope order: the job is the acting tenant's job of exactly that scope,
   under the original root and the named cancellation scope, and the kernel's
   ``require_effect_authority`` (current control, job pointer and fence, active unexpired lease,
   uncancelled unchanged generation, running before deadline, unexpired root) holds now, with
   the participant's cancellation generation the current one; every current-use binding is at
   the scope's stored policy epoch, the bindings cover the subtype's required acts and the
   current-use gate permits each now; read bindings are judged too;
6. a same-fingerprint effect already accepted returns its original receipt here, unchanged and
   without any write (the old expected heads and input vector are not re-applied to a completed
   effect; only the current gates above are);
7. the input vector is coherent (``inconsistent_knowledge_vector`` with the missing or future
   requirements, or ``knowledge_vector_unavailable``); every referenced artifact resolves
   exactly; the content manifest is placed in an owning scope and not yet accepted;
8. every expected head, locked for update in key order, is exactly as expected (``stale_head``);
9. the subtype validator validates the body and returns the complete allocation and head
   changes, which are checked here: every key the codec's exact canonical ``[category, identity]``
   string, unique, in ascending byte order, each owned by an owning scope, every owning scope
   allocated, the stored inline allocation manifest equal to it; every head change expected and
   in an owning scope.

Then it writes, all in the caller's one transaction: one commit point per owning scope (the
scope's high-water mark advanced by a row update), the effect and attempt as logical artifacts,
the ``operation_effect`` reservation, one pending publish outbox per member, the schema-validated
``CommitGroupReceipt``, the ``commit_group`` and its members, the content manifest's acceptance at
its scope's new commit, one ``change_set`` per member, each member's complete cumulative frontier,
the moved heads (compare-and-set on the expected revision) and the ``accepted`` outcome.

Objects and partitions are staged before this transaction by their owners; nothing here writes an
object store or claims a distributed transaction with one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

import psycopg

from engine.codec import D201_CONTRACTS_SHA256, D201_SCHEMA_ID, VersionRef, encode, parse
from engine.control import CurrentControl, is_available, serves
from engine.execution import (
    CurrentContext,
    ExecutionRefusal,
    read_job,
    read_ledger,
    require_effect_authority,
)
from engine.schemas import InstanceError, schema_validator

from . import artifacts, frontier
from .proposal import ChangeProposal, Participant
from .refusals import CommitRefusal, Disposition
from .subtypes import (
    HeadState,
    PendingChange,
    SubtypeValidator,
    SubtypeValidators,
    ValidatedChange,
)

Connection = psycopg.Connection[Any]
Witness = Callable[[Connection, str], CurrentControl]
OPERATION_KIND: Final = "canonical_change"
RECEIPT_KIND: Final = "CommitGroupReceipt"
OUTBOX_KIND: Final = "publish"
OUTBOX_MAX_ATTEMPTS: Final = 5
ACCEPTED_OUTCOME: Final = "accepted"
_STALE: Final = frozenset(
    {"stale_fence", "lease_expired", "cancelled", "deadline", "policy_epoch_changed"}
)


class UseGate(Protocol):
    """The current-use judgement of one F1 policy binding now: ``True`` permits, ``False``
    denies, ``None`` is unknown (the use-policy owner judges; nothing here re-reads F1)."""

    def judge(
        self, binding: Mapping[str, Any], scope_id: str | None, tenant_id: str, now: datetime
    ) -> bool | None: ...


@dataclass(frozen=True, slots=True)
class CurrentGates:
    """The current-control witness of a scope inside a connection, and the current-use gate
    (``None``: not connected, so every change is refused)."""

    witness: Witness
    use: UseGate | None


@dataclass(frozen=True, slots=True)
class Acceptance:
    """The accepted group's receipt; ``replayed`` when the effect had been accepted before."""

    receipt: Mapping[str, Any] = field(repr=False)
    receipt_ref: VersionRef
    group_id: str
    members: tuple[tuple[str, int], ...]
    replayed: bool


def _one(conn: Connection, query: str, *params: object) -> tuple[Any, ...] | None:
    return conn.execute(query.encode(), params).fetchone()


def _now(conn: Connection) -> datetime:
    row = _one(conn, "SELECT clock_timestamp()")
    if row is None:
        raise CommitRefusal("clock_unavailable", "unavailable")
    value: datetime = row[0]
    return value


def _kernel(refusal: ExecutionRefusal, scope_id: str) -> CommitRefusal:
    if refusal.code == "job_missing":
        return CommitRefusal("participant_job_missing", "absent", scope_id)
    disposition: Disposition = "stale" if refusal.code in _STALE else "unavailable"
    return CommitRefusal(refusal.code, disposition, f"{scope_id}: {refusal.detail}")


def _lock_scopes(
    conn: Connection, proposal: ChangeProposal, tenant_id: str, gates: CurrentGates, now: datetime
) -> dict[str, int]:
    """Lock every scope in ascending order; the stored policy epoch of each."""
    owning = set(proposal.owning_scopes)
    epochs: dict[str, int] = {}
    for scope in sorted(owning | set(proposal.read_scopes)):
        mode = "FOR UPDATE" if scope in owning else "FOR SHARE"
        row = _one(
            conn,
            "SELECT policy_epoch, control_available, barrier_installed"
            f" FROM g2_contract.control_scope WHERE scope_id = %s {mode}",
            scope,
        )
        witness = gates.witness(conn, scope)
        if (
            row is None
            or row[1] is not True
            or row[2] is not False
            or not serves(witness, conn, scope)
            or not is_available(witness, tenant_id, now)
        ):
            raise CommitRefusal("control_unavailable", "unavailable", scope)
        epochs[scope] = int(row[0])
    return epochs


def _judge(
    gates: CurrentGates,
    binding: Mapping[str, Any],
    scope_id: str | None,
    tenant_id: str,
    now: datetime,
) -> None:
    if gates.use is None:
        raise CommitRefusal("current_use_unavailable", "unavailable", "no current-use gate")
    try:
        answer = gates.use.judge(binding, scope_id, tenant_id, now)
    except (TimeoutError, ConnectionError):
        answer = None
    if answer is None:
        raise CommitRefusal("current_use_unknown", "unavailable", str(scope_id))
    if answer is not True:
        raise CommitRefusal("use_denied", "forbidden", str(scope_id))


def _check_participant(
    conn: Connection,
    proposal: ChangeProposal,
    participant: Participant,
    tenant_id: str,
    epoch: int,
    gates: CurrentGates,
    required_acts: frozenset[str],
    now: datetime,
) -> None:
    scope = participant.scope_id
    job = read_job(conn, participant.job_id, [scope], tenant_id)
    if job is None:
        raise CommitRefusal("participant_job_missing", "absent", scope)
    if job.root_ledger_id != proposal.root_budget_id:
        raise CommitRefusal("participant_root", "invalid", f"{scope}: another root")
    if job.cancellation_scope_id != participant.cancellation_scope_id:
        raise CommitRefusal("participant_cancellation", "invalid", f"{scope}: another scope")
    context = CurrentContext(gates.witness(conn, scope), scope, epoch, tenant_id)
    try:
        authority = require_effect_authority(conn, participant.job_id, participant.fence, context)
    except ExecutionRefusal as refusal:
        raise _kernel(refusal, scope) from None
    if authority.cancellation_generation != participant.cancellation_generation:
        raise CommitRefusal("cancellation_changed", "stale", scope)
    if not required_acts <= participant.acts:
        raise CommitRefusal("use_binding_missing", "invalid", f"{scope}: {sorted(required_acts)}")
    for binding in participant.bindings:
        if binding["current_policy_epoch_at_gate"] != epoch:
            raise CommitRefusal("policy_epoch_changed", "stale", scope)
        _judge(gates, binding, scope, tenant_id, now)


def _current_gates(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    gates: CurrentGates,
    validator: SubtypeValidator,
    epochs: Mapping[str, int],
    now: datetime,
) -> None:
    for participant in proposal.participants:
        _check_participant(
            conn, proposal, participant, tenant_id, epochs[participant.scope_id], gates,
            validator.identity.required_acts, now,
        )  # fmt: skip
    if proposal.read_scopes and not proposal.read_bindings:
        raise CommitRefusal("read_binding_missing", "invalid", "read scopes need a read binding")
    for binding in proposal.read_bindings:
        _judge(gates, binding, None, tenant_id, now)


def _receipt_of(conn: Connection, root: str, effect_key: str) -> tuple[dict[str, Any], str]:
    row = _one(
        conn,
        "SELECT v.body, v.digest, g.group_id FROM engine_p2.commit_group g"
        " JOIN engine_p2.artifact_version v ON v.scope_id = g.receipt_scope"
        " AND v.kind = g.receipt_kind AND v.artifact_id = g.receipt_id"
        " AND v.version = g.receipt_version"
        " WHERE g.root_ledger_id = %s AND g.effect_key = %s",
        root,
        effect_key,
    )
    if row is None or not isinstance(row[0], dict):
        raise CommitRefusal("effect_unsettled", "unavailable", "reserved effect has no receipt")
    return row[0], str(row[2])


def _check_allocations(
    proposal: ChangeProposal, validated: ValidatedChange, allocation: Mapping[str, Any] | None
) -> None:
    keys = [a.effect_key for a in validated.allocations]
    owners = {a.owning_scope_id for a in validated.allocations}
    if not keys:
        raise CommitRefusal("allocation_incomplete", "invalid", "no allocated effect")
    for key in keys:
        try:
            decoded = parse(key.encode("utf-8"))
        except ValueError:
            raise CommitRefusal("allocation_key", "invalid", key) from None
        category = decoded[0] if isinstance(decoded, list) and len(decoded) == 2 else None
        if type(category) is not str or encode(decoded).decode("utf-8") != key:
            raise CommitRefusal("allocation_key", "invalid", key)
    encoded = [k.encode("utf-8") for k in keys]
    if encoded != sorted(set(encoded)):
        raise CommitRefusal("allocation_order", "invalid", "unique keys in byte order")
    if owners != set(proposal.owning_scopes):
        raise CommitRefusal("allocation_owner", "invalid", "owning scopes equal allocations")
    if allocation is not None and allocation.get("form") == "inline":
        listed = allocation.get("allocations")
        stored = [
            (a.get("effect_key"), a.get("owning_scope_id"))
            for a in (listed if isinstance(listed, list) else [])
            if isinstance(a, dict)
        ]
        if stored != [(a.effect_key, a.owning_scope_id) for a in validated.allocations]:
            raise CommitRefusal("allocation_manifest", "invalid", "not the stored allocation")
    elif allocation is not None and allocation.get("total_count") != len(keys):
        raise CommitRefusal("allocation_manifest", "invalid", "not the sealed partition count")


def _check_heads(proposal: ChangeProposal, validated: ValidatedChange) -> None:
    expected = {h.key for h in proposal.expected_heads}
    changed = [(h.scope_id, h.kind, h.object_id) for h in validated.head_changes]
    if len(set(changed)) != len(changed):
        raise CommitRefusal("head_change", "invalid", "a head moves once")
    for key in changed:
        if key not in expected or key[0] not in proposal.owning_scopes:
            raise CommitRefusal("head_not_expected", "invalid", "/".join(key))


def _lock_heads(conn: Connection, proposal: ChangeProposal) -> tuple[HeadState, ...]:
    heads = []
    for head in sorted(proposal.expected_heads, key=lambda h: h.key):
        row = _one(
            conn,
            "SELECT version, revision FROM engine_p2.canonical_head WHERE scope_id = %s"
            " AND kind = %s AND object_id = %s FOR UPDATE",
            *head.key,
        )
        state = HeadState(*head.key, None, 0) if row is None else HeadState(*head.key, *row)
        if (state.version, state.revision) != (head.version, head.revision):
            raise CommitRefusal("stale_head", "stale", "/".join(head.key))
        heads.append(state)
    return tuple(heads)


def _validate_receipt(receipt: Mapping[str, Any]) -> None:
    try:
        result = schema_validator().validate(
            dict(receipt), D201_SCHEMA_ID, "/$defs/CommitGroupReceipt", version="1",
            digest=D201_CONTRACTS_SHA256,
        )  # fmt: skip
    except InstanceError:
        raise CommitRefusal("receipt_invalid", "unavailable", "not plain JSON") from None
    if not result.valid:
        raise CommitRefusal("receipt_invalid", "unavailable", "not a D201 CommitGroupReceipt")


def _wire_time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def accept_change(
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
) -> Acceptance:
    """Accept ``proposal`` atomically, or return its original receipt (module docstring)."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise CommitRefusal("transaction_required", "unavailable", "run inside the transaction")
    if type(proposal) is not ChangeProposal:
        raise CommitRefusal("proposal_shape", "invalid", "decode the proposal first")
    validator = validators.dispatch(proposal)
    artifacts.require_schema_revision(conn)
    now = _now(conn)
    epochs = _lock_scopes(conn, proposal, tenant_id, gates, now)
    root = _one(
        conn,
        "SELECT j.scope_id, j.tenant_id FROM j1_contract.root_budget b"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id WHERE b.ledger_id = %s",
        proposal.root_budget_id,
    )
    if root is None or root[1] != tenant_id:
        raise CommitRefusal("budget_root_absent", "absent", "no such root of the tenant")
    reserved = _one(
        conn,
        "SELECT fingerprint FROM engine_p2.operation_effect WHERE root_ledger_id = %s"
        " AND operation_kind = %s AND effect_key = %s",
        proposal.root_budget_id,
        OPERATION_KIND,
        proposal.effect_key,
    )
    if reserved is not None and reserved[0] != proposal.fingerprint:
        raise CommitRefusal("effect_conflict", "conflict", "same effect key, changed effect")
    used = _one(
        conn,
        "SELECT root_ledger_id, effect_key FROM engine_p2.commit_group WHERE group_id = %s",
        proposal.group_id,
    )
    if used is not None and tuple(used) != (proposal.root_budget_id, proposal.effect_key):
        raise CommitRefusal("group_conflict", "conflict", "the group ID names another effect")
    _current_gates(conn, proposal, tenant_id, gates, validator, epochs, now)
    if reserved is not None:
        body, group = _receipt_of(conn, proposal.root_budget_id, proposal.effect_key)
        members = tuple((m["commit"]["scope_id"], m["commit"]["sequence"]) for m in body["members"])
        return Acceptance(body, artifacts.ref_of(body), group, members, replayed=True)
    return _accept(conn, proposal, tenant_id, validator, retention_ref, str(root[0]), now)


def _accept(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    validator: SubtypeValidator,
    retention_ref: str,
    root_scope: str,
    now: datetime,
) -> Acceptance:
    check = frontier.validate_vector(conn, proposal.input_vector)
    if check.result == "inconsistent":
        raise CommitRefusal(
            "inconsistent_knowledge_vector", "invalid", "missing or future", cuts=check.missing
        )
    if not check.coherent:
        raise CommitRefusal("knowledge_vector_unavailable", "unavailable", cuts=check.unavailable)
    references = {}
    for role, ref in proposal.references.items():
        found = artifacts.resolve(conn, ref)
        if found is None:
            raise CommitRefusal("reference_unresolved", "invalid", role)
        references[role] = found
    manifest = references["proposed_content_manifest"]
    if manifest.scope_id not in proposal.owning_scopes:
        raise CommitRefusal("manifest_scope", "invalid", "the manifest is in no owning scope")
    if _one(
        conn,
        "SELECT 1 FROM engine_p2.accepted_artifact WHERE scope_id = %s AND kind = %s"
        " AND artifact_id = %s AND version = %s",
        manifest.scope_id, manifest.ref.kind, manifest.ref.id, manifest.ref.version,
    ):  # fmt: skip
        raise CommitRefusal("manifest_accepted", "conflict", "the manifest is already accepted")
    heads = _lock_heads(conn, proposal)
    validated = validator.validate(conn, PendingChange(proposal, references, heads, tenant_id, now))
    if type(validated) is not ValidatedChange:
        raise CommitRefusal("validator_result", "unavailable", "not a ValidatedChange")
    _check_allocations(proposal, validated, references["allocation_manifest_ref"].body)
    _check_heads(proposal, validated)
    return _write(conn, proposal, tenant_id, validator, retention_ref, root_scope, now,
                  validated, check, manifest.scope_id)  # fmt: skip


def _write(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    validator: SubtypeValidator,
    retention_ref: str,
    root_scope: str,
    now: datetime,
    validated: ValidatedChange,
    check: frontier.VectorCheck,
    manifest_scope: str,
) -> Acceptance:
    accepted_at = _now(conn)
    ledger = read_ledger(conn, proposal.root_budget_id, [root_scope], tenant_id)
    if ledger is None:
        raise CommitRefusal("budget_root_absent", "absent", "the root ledger is not readable")
    deadline = ledger.ledger.limits.expires_at
    sequences: dict[str, int] = {}
    for scope in proposal.owning_scopes:
        row = _one(
            conn,
            "UPDATE g2_contract.control_scope SET knowledge_high_water = knowledge_high_water + 1"
            " WHERE scope_id = %s RETURNING knowledge_high_water",
            scope,
        )
        if row is None:
            raise CommitRefusal("control_unavailable", "unavailable", scope)
        sequences[scope] = int(row[0])
        conn.execute(
            b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            b" clock_basis, transaction_acknowledged_at, visibility_observed_at,"
            b" visibility_evidence, acknowledgement_state, effect_key) VALUES (%s, %s, %s, %s,"
            b" 'measured_acceptance_point_inside_successful_transaction', NULL, NULL,"
            b" 'unresolved', 'unknown', %s)",
            (scope, sequences[scope], _commit_id(proposal, scope), accepted_at,
             proposal.participant_effect_key(scope)),
        )  # fmt: skip
    members = tuple(sorted(sequences.items()))
    parents = [frontier.stored_frontier(conn, cut) for cut in check.vector if cut[1] > 0]
    frontiers = {
        cut: frontier.member_frontier(
            cut,
            frontier.stored_frontier(conn, (cut[0], cut[1] - 1)) if cut[1] > 1 else None,
            [p for p in parents if p is not None],
            members,
        )
        for cut in members
    }
    group_frontier = frontier.merge(*frontiers.values())
    producer = validator.identity.validator.to_json()

    def store(record: Mapping[str, Any]) -> VersionRef:
        return artifacts.store(
            conn, receipt_scope, record, producer_ref=producer, retention_ref=retention_ref,
            recorded_at=accepted_at,
        )  # fmt: skip

    receipt_scope = proposal.owning_scopes[0]
    effect = artifacts.sealed(
        proposal.effect(), "CanonicalChangeEffect", f"effect:{proposal.group_id}"
    )
    attempt = artifacts.sealed(proposal.attempt(), "ChangeAttempt", f"attempt:{proposal.group_id}")
    effect_ref = store(effect)
    attempt_ref = store(attempt)
    conn.execute(
        b"INSERT INTO engine_p2.operation_effect (root_ledger_id, operation_kind, effect_key,"
        b" fingerprint, subject_scope, subject_kind, subject_id, subject_version, recorded_at)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (proposal.root_budget_id, OPERATION_KIND, proposal.effect_key, proposal.fingerprint,
         receipt_scope, effect_ref.kind, effect_ref.id, effect_ref.version, accepted_at),
    )  # fmt: skip
    member_rows = []
    for scope, sequence in members:
        participant = next(p for p in proposal.participants if p.scope_id == scope)
        outbox = f"outbox-{proposal.group_id}-{scope}"
        conn.execute(
            b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            b" dependency_id, state, fence, lease_until, attempts, max_attempts, deadline,"
            b" next_attempt_at) VALUES (%s, %s, %s, %s, %s, %s, 'pending', 0, NULL, 0, %s, %s,"
            b" NULL)",
            (outbox, scope, tenant_id, OUTBOX_KIND, proposal.participant_effect_key(scope),
             _commit_id(proposal, scope), OUTBOX_MAX_ATTEMPTS, deadline),
        )  # fmt: skip
        member_rows.append((scope, sequence, participant, outbox))
    receipt = artifacts.sealed(
        {
            "group_id": proposal.group_id,
            "root_budget_id": proposal.root_budget_id,
            "effect_key": proposal.effect_key,
            "effect_fingerprint": proposal.fingerprint,
            "effect_ref": effect_ref.to_json(),
            "members": [
                {
                    "commit": {"scope_id": scope, "sequence": sequence},
                    "job_id": participant.job_id,
                    "fence": participant.fence,
                    "participant_effect_key": proposal.participant_effect_key(scope),
                    "outbox_id": outbox,
                }
                for scope, sequence, participant, outbox in member_rows
            ],
            "input_vector": [{"scope_id": s, "sequence": n} for s, n in proposal.input_vector],
            "dependency_frontier": [
                {"scope_id": s, "sequence": n} for s, n in frontier.ordered(group_frontier)
            ],
            "accepted_at": _wire_time(accepted_at),
            "attempt_ref": attempt_ref.to_json(),
        },
        RECEIPT_KIND,
        f"receipt:{proposal.group_id}",
    )
    _validate_receipt(receipt)
    receipt_ref = store(receipt)
    conn.execute(
        b"INSERT INTO engine_p2.commit_group (group_id, operation_kind, root_ledger_id,"
        b" effect_key, fingerprint, receipt_scope, receipt_kind, receipt_id, receipt_version,"
        b" accepted_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (proposal.group_id, OPERATION_KIND, proposal.root_budget_id, proposal.effect_key,
         proposal.fingerprint, receipt_scope, RECEIPT_KIND, receipt_ref.id, receipt_ref.version,
         accepted_at),
    )  # fmt: skip
    for scope, sequence, participant, outbox in member_rows:
        conn.execute(
            b"INSERT INTO engine_p2.commit_group_member (group_id, scope_id, knowledge_sequence,"
            b" job_id, root_ledger_id, fence, participant_effect_key, outbox_id)"
            b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (proposal.group_id, scope, sequence, participant.job_id, proposal.root_budget_id,
             participant.fence, proposal.participant_effect_key(scope), outbox),
        )  # fmt: skip
    manifest = proposal.references["proposed_content_manifest"]
    conn.execute(
        b"INSERT INTO engine_p2.accepted_artifact (scope_id, kind, artifact_id, version,"
        b" knowledge_sequence) VALUES (%s, %s, %s, %s, %s)",
        (manifest_scope, manifest.kind, manifest.id, manifest.version, sequences[manifest_scope]),
    )
    body = artifacts.jsonb(proposal.body())
    for scope, sequence, participant, _ in member_rows:
        conn.execute(
            b"INSERT INTO engine_p2.change_set (change_set_id, scope_id, group_id,"
            b" knowledge_sequence, manifest_kind, manifest_id, manifest_version, manifest_scope,"
            b" manifest_knowledge_sequence, job_id, root_ledger_id, effect_key, fingerprint,"
            b" proposal_body) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,"
            b" %s::jsonb)",
            (f"{proposal.group_id}-{scope}", scope, proposal.group_id, sequence,
             manifest.kind, manifest.id, manifest.version, manifest_scope,
             sequences[manifest_scope], participant.job_id, proposal.root_budget_id,
             proposal.participant_effect_key(scope), proposal.fingerprint, body),
        )  # fmt: skip
        frontier.record_frontier(conn, (scope, sequence), frontiers[scope, sequence])
    expected = {h.key: h for h in proposal.expected_heads}
    for change in validated.head_changes:
        key = (change.scope_id, change.kind, change.object_id)
        if expected[key].version is None:
            conn.execute(
                b"INSERT INTO engine_p2.canonical_head (scope_id, kind, object_id, version,"
                b" knowledge_sequence, revision) VALUES (%s, %s, %s, %s, %s, 1)",
                (*key, change.version, sequences[change.scope_id]),
            )
            continue
        moved = conn.execute(
            b"UPDATE engine_p2.canonical_head SET version = %s, knowledge_sequence = %s,"
            b" revision = revision + 1 WHERE scope_id = %s AND kind = %s AND object_id = %s"
            b" AND revision = %s",
            (change.version, sequences[change.scope_id], *key, expected[key].revision),
        )
        if moved.rowcount != 1:
            raise CommitRefusal("stale_head", "stale", "/".join(key))
    conn.execute(
        b"INSERT INTO engine_p2.operation_effect_outcome (root_ledger_id, operation_kind,"
        b" effect_key, outcome_id, outcome_ref, recorded_at) VALUES (%s, %s, %s, %s, %s::jsonb,"
        b" %s)",
        (proposal.root_budget_id, OPERATION_KIND, proposal.effect_key, ACCEPTED_OUTCOME,
         artifacts.jsonb(receipt_ref.to_json()), accepted_at),
    )  # fmt: skip
    return Acceptance(receipt, receipt_ref, proposal.group_id, members, replayed=False)


class CommitOutcomeUnknown(Exception):
    """The transaction's COMMIT did not answer: the change may or may not be accepted. Never
    retry under a new key; reconcile by submitting the same proposal again (its effect identity
    resolves the original receipt if it was accepted)."""


_RETRIED: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)


def commit_change(
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    attempts: int = 3,
) -> Acceptance:
    """``accept_change`` in its own SERIALIZABLE transaction on the idle ``conn``, committed.

    A serialization failure or deadlock retries the whole transaction under the same immutable
    proposal (at most ``attempts`` times, then ``serialization_exhausted``); a refusal rolls back
    and propagates; an error of the COMMIT itself is ``CommitOutcomeUnknown``."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        raise CommitRefusal("connection_busy", "unavailable", "the connection is not idle")
    for _ in range(attempts):
        try:
            conn.execute(b"BEGIN ISOLATION LEVEL SERIALIZABLE")
            accepted = accept_change(
                conn, proposal, tenant_id=tenant_id, validators=validators, gates=gates,
                retention_ref=retention_ref,
            )  # fmt: skip
        except _RETRIED:
            conn.rollback()
            continue
        except BaseException:
            conn.rollback()
            raise
        try:
            conn.commit()
        except _RETRIED:
            conn.rollback()
            continue
        except psycopg.Error as error:
            raise CommitOutcomeUnknown(str(error)) from error
        return accepted
    raise CommitRefusal("serialization_exhausted", "unavailable", "retry the same proposal")


def _commit_id(proposal: ChangeProposal, scope: str) -> str:
    return f"canonical-commit:{proposal.participant_effect_key(scope)}"
