"""TX-A: the one transaction that accepts a canonical change (D201 §4.5 and §5 step 4).

``accept_change`` runs inside the caller's open transaction (the caller commits; run it at
SERIALIZABLE and retry the whole transaction on a serialization failure under the same immutable
proposal). It first re-decodes the proposal it is handed (a value not exactly the decoding of its
own body is refused) and dispatches the subtype validator of the effect's exact
``validator_version`` (none installed: ``subtype_unavailable``, before any statement, never
executed). Everything else runs under one savepoint of the caller's transaction, so a refusal at
any step, before or after the first write, leaves nothing in that transaction (ADR-164 §3). In
this order, refusing with ``CommitRefusal``:

1. require the registered D201 schema revision;
2. lock every owning scope's control row for update and every read-only scope's for share, in
   ascending scope order, each available, unbarriered and answered ``available`` by its current
   control witness for the acting tenant (the owning and read scopes are exactly the input
   vector's scopes, decoding checked);
3. the original root: its root job is the acting tenant's (else ``budget_root_absent``);
4. the effect identity ``(root, canonical_change, effect_key)``: a reserved effect with another
   fingerprint conflicts before any completed-result shortcut (``effect_conflict``);
5. every participant, in scope order: the job is the acting tenant's job of exactly that scope,
   under the original root and the named cancellation scope, and the kernel's
   ``require_effect_authority`` (current control, job pointer and fence, active unexpired lease,
   uncancelled unchanged generation, running before deadline, unexpired root) holds now, with
   the participant's cancellation generation the current one; every current-use binding is at
   the scope's stored policy epoch, the bindings cover the subtype's required acts and the
   current-use gate permits each now for that scope; then every read scope, in scope order: the
   read bindings at that scope's stored policy epoch (at least one; a read binding at no read
   scope's epoch is stale) are each judged for that scope (a stale answer comes only after the
   bindings are judged, so a denied caller never learns an epoch). The gate judges deep copies.
   A gate that cannot answer is ``current_use_unknown``; one that fails otherwise is
   ``current_use_failed`` (nothing written);
6. a group ID already used by another effect of the acting tenant conflicts (``group_conflict``,
   asked only now, after every current gate);
7. a same-fingerprint effect already accepted returns its original receipt here, unchanged and
   without any write (the old expected heads and input vector are not re-applied to a completed
   effect; only the current gates above are);
8. the input vector is coherent (``inconsistent_knowledge_vector`` naming only the missing or
   future requirements in the change's own owning and read scopes, a requirement in any other
   scope only as the pointer ``/effect/read_scope_ids``; or ``knowledge_vector_unavailable``),
   and every owning scope's previous prefix requires only owning and read scopes (else
   ``inconsistent_knowledge_vector`` with only that pointer, ADR-165 §3; the prefixes' and the
   consumed parents' frontiers are read now, before the validator); every referenced artifact
   resolves exactly and only in an owning or read scope; the content manifest is placed in an
   owning scope and not yet accepted;
9. every expected head, locked for update in key order, is exactly as expected (``stale_head``);
   the stored allocation manifest is read (an inline one's list, or a partitioned one's resolved
   partitions in order, their counts and bounds; a manifest not retained inline is
   ``allocation_unavailable``), before the validator runs;
10. the subtype validator validates the body on its own copies (a fresh decoding of the proposal
    and deep copies of the resolved bodies) and returns the complete allocation and head
    changes, which are checked here: every key the codec's exact canonical ``[category,
    identity]`` string, unique, in ascending byte order, each owned by an owning scope, every
    owning scope allocated, equal to the stored allocation read above; every head change
    expected and in an owning scope; and the proposal's fingerprint is recomputed.

Then it writes, all in the caller's one transaction: one commit point per owning scope (the
scope's high-water mark advanced by a row update), the effect and attempt as logical artifacts,
the ``operation_effect`` reservation, one pending publish outbox per member, the schema-validated
``CommitGroupReceipt``, the ``commit_group`` and its members, the content manifest's acceptance at
its scope's new commit, one ``change_set`` per member, each member's complete cumulative frontier,
the moved heads (compare-and-set on the expected revision) and the ``accepted`` outcome. A
derived identity some other row already holds (a
unique violation of these kernel writes) is ``identifier_conflict``, never a raw database error;
a validator's or ``then``'s own database error propagates unchanged.

Then the validator's own post-assignment phase runs, if it has one (``apply(conn, change,
acceptance)``, ADR-191 §3: the generic route writes a subtype's rows too), and then, if the caller
passed ``then`` (ADR-165 §1), the subtype owner's own writes, both in the same savepoint at the
assigned commits. Neither may issue transaction-control SQL: after them the kernel checks that the
caller's transaction is still the one it started in, whether the phase returned or raised
(D-DATA02A-12, ADR-193 §3). The connection idle, in another transaction (another transaction
id), aborted in a transaction where the kernel's own savepoint no longer exists, or closed or
broken once a phase started, is ``CommitOutcomeUnknown``: a phase that committed may have
committed the group. An aborted transaction whose savepoint still exists is the caller's own, so
a phase that merely raised there propagates its error unchanged. Then the group row must still be
there (else ``subtype_phase_escaped``: a phase rolled back to the kernel's savepoint).

The subtype's own code is checked for kernel writes (ADR-193 §4, ADR-194 §1, ADR-197,
``phase_guard``, a detector among cooperating owners, not a sandbox): one baseline of every kernel
table's write counters and non-row locks, and one fingerprint of their definitions, is read
before any validator code runs; the counters are replaced only after the kernel's own writes,
the fingerprint never. Every phase that returns must leave the transaction open (else
``subtype_phase_escaped``, judged by the escape check above first) and the tables as the baseline
allows: a phase writes only a sealed record in an owning scope (``store_artifact``) and an
acceptance of its validator's record at that scope's assigned commit (``accept_artifact``),
through the kernel's path. Before the call returns every pending deferred trigger is fired and
checked once more (``settle_deferred``); a deferred check that fails there refuses the acceptance
(``commit_refused``, ADR-200 §1). A kernel table with a trigger or rule the installation does not
declare is ``phase_integrity_unavailable`` before anything runs (ADR-200 §4). Any other insert,
update, delete, TRUNCATE, DDL that locks a kernel table or changed kernel definition, of any scope
or tenant, is ``subtype_kernel_write`` (unavailable), and nothing is accepted. The counters need
PostgreSQL's ``track_counts`` (else ``phase_integrity_unavailable``). The validator is dispatched
from the identity its registry copied at installation, so dispatching runs no validator code
(ADR-197 §5).

Objects and partitions are staged before this transaction by their owners; nothing here writes an
object store or claims a distributed transaction with one.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Protocol, overload

import psycopg
from psycopg import sql

from engine.codec import (
    D201_CONTRACTS_SHA256,
    D201_SCHEMA_ID,
    VersionRef,
    encode,
    owner_digest,
    parse,
)
from engine.control import CurrentControl, is_available, serves
from engine.execution import (
    CurrentContext,
    ExecutionRefusal,
    read_job,
    read_ledger,
    require_effect_authority,
)
from engine.schemas import InstanceError, schema_validator

from . import allocations, artifacts, frontier, phase_guard
from .proposal import FINGERPRINT_PROFILE, ChangeProposal, Participant, decode_proposal, redecode
from .refusals import CommitRefusal, Disposition, finding_no_effect
from .subtypes import (
    Allocation,
    Dispatched,
    HeadChange,
    HeadState,
    PendingChange,
    StoredArtifact,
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
    """The current-use judgement of one F1 policy binding now, for the one scope it is judged in
    (a participant's own scope, or each read scope a read binding stands for): ``True`` permits,
    ``False`` denies, ``None`` is unknown, a ``TimeoutError``/``ConnectionError`` is unknown and
    any other exception a failed gate (the use-policy owner judges; nothing here re-reads F1)."""

    def judge(
        self, binding: Mapping[str, Any], scope_id: str, tenant_id: str, now: datetime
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
    scope_id: str,
    tenant_id: str,
    now: datetime,
) -> None:
    if gates.use is None:
        raise CommitRefusal("current_use_unavailable", "unavailable", "no current-use gate")
    try:  # a deep copy: nothing the gate does changes the stored attempt (ADR-165 §4)
        answer = gates.use.judge(copy.deepcopy(dict(binding)), scope_id, tenant_id, now)
    except (TimeoutError, ConnectionError):
        answer = None
    except Exception:  # the gate failed: nothing is written, so this is no unknown outcome
        raise CommitRefusal("current_use_failed", "unavailable", str(scope_id)) from None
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
    validator: Dispatched,
    epochs: Mapping[str, int],
    now: datetime,
) -> None:
    for participant in proposal.participants:
        _check_participant(
            conn, proposal, participant, tenant_id, epochs[participant.scope_id], gates,
            validator.identity.required_acts, now,
        )  # fmt: skip
    _check_read_bindings(proposal, gates, epochs, tenant_id, now)


def _check_read_bindings(
    proposal: ChangeProposal,
    gates: CurrentGates,
    epochs: Mapping[str, int],
    tenant_id: str,
    now: datetime,
) -> None:
    """Each read scope's own current read policy: the read bindings at that scope's stored policy
    epoch (at least one), each judged for that scope (ADR-164 §2)."""
    reading, bindings = proposal.read_scopes, proposal.read_bindings
    if not reading:
        if bindings:
            raise CommitRefusal(
                "read_binding_scope", "invalid", "a read binding needs a read scope"
            )
        return
    if not bindings:
        raise CommitRefusal("read_binding_missing", "invalid", "read scopes need a read binding")
    for binding in bindings:
        if all(binding["current_policy_epoch_at_gate"] != epochs[s] for s in reading):
            for scope in reading:  # judged first: a denial never reveals an epoch (ADR-165 §6)
                _judge(gates, binding, scope, tenant_id, now)
            raise CommitRefusal("policy_epoch_changed", "stale", "a read binding of no read scope")
    for scope in reading:
        current = [b for b in bindings if b["current_policy_epoch_at_gate"] == epochs[scope]]
        if not current:
            for binding in bindings:  # judged first, as above
                _judge(gates, binding, scope, tenant_id, now)
            raise CommitRefusal("policy_epoch_changed", "stale", scope)
        for binding in current:
            _judge(gates, binding, scope, tenant_id, now)


def _require_group_free(conn: Connection, proposal: ChangeProposal, tenant_id: str) -> None:
    """A group ID the acting tenant already used for another effect conflicts. Another tenant's
    group is never looked up here: its identity is refused only by the write itself
    (``identifier_conflict``), and only after every current gate."""
    used = _one(
        conn,
        "SELECT g.root_ledger_id, g.effect_key FROM engine_p2.commit_group g"
        " JOIN j1_contract.root_budget b ON b.ledger_id = g.root_ledger_id"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id"
        " WHERE g.group_id = %s AND j.tenant_id = %s",
        proposal.group_id,
        tenant_id,
    )
    if used is not None and tuple(used) != (proposal.root_budget_id, proposal.effect_key):
        raise CommitRefusal("group_conflict", "conflict", "the group ID names another effect")


def _prior_frontiers(
    conn: Connection, proposal: ChangeProposal
) -> dict[str, tuple[int, Mapping[str, int] | None]]:
    """Each owning scope's high-water mark (locked) and its previous prefix's stored frontier,
    read before the validator runs. A prefix that requires a scope the change neither owns nor
    reads is refused: the new member's frontier, and so the receipt, would carry that scope's cut
    although the change holds none of its locks, control or read policy (ADR-165 §3); like any
    requirement outside the readable scopes it is named only by the pointer
    ``/effect/read_scope_ids``. A prefix with no retained frontier is unavailable."""
    readable = set(proposal.readable_scopes)
    prior: dict[str, tuple[int, Mapping[str, int] | None]] = {}
    for scope in proposal.owning_scopes:
        row = _one(
            conn, "SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = %s",
            scope,
        )  # fmt: skip
        if row is None:
            raise CommitRefusal("control_unavailable", "unavailable", scope)
        high = int(row[0])
        prefix = frontier.stored_frontier(conn, (scope, high)) if high > 0 else None
        if high > 0 and prefix is None:
            raise CommitRefusal("frontier_unavailable", "unavailable", f"no frontier for {scope}")
        if prefix is not None and not set(prefix) <= readable:
            raise CommitRefusal(
                "inconsistent_knowledge_vector", "invalid", "a prefix requires an unread scope",
                pointers=("/effect/read_scope_ids",),
            )  # fmt: skip
        prior[scope] = (high, prefix)
    return prior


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
    proposal: ChangeProposal, validated: ValidatedChange, stored: Sequence[tuple[str, str]]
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
    if list(stored) != [(a.effect_key, a.owning_scope_id) for a in validated.allocations]:
        raise CommitRefusal("allocation_manifest", "invalid", "not the stored allocation")


def _require_result(validated: object) -> ValidatedChange:
    """The validator's result, exactly a ``ValidatedChange`` of exact immutable values."""
    if type(validated) is not ValidatedChange:
        raise CommitRefusal("validator_result", "unavailable", "not a ValidatedChange")
    allocations, heads = validated.allocations, validated.head_changes
    if (
        type(allocations) is not tuple
        or type(heads) is not tuple
        or any(type(a) is not Allocation for a in allocations)
        or any(type(h) is not HeadChange for h in heads)
        or any(type(v) is not str for a in allocations for v in (a.effect_key, a.owning_scope_id))
        or any(
            type(v) is not str for h in heads for v in (h.scope_id, h.kind, h.object_id, h.version)
        )
    ):
        raise CommitRefusal("validator_result", "unavailable", "not exact immutable values")
    return validated


def _pending(
    proposal: ChangeProposal,
    references: Mapping[str, StoredArtifact],
    heads: tuple[HeadState, ...],
    tenant_id: str,
    now: datetime,
    allocation: tuple[tuple[str, str], ...],
) -> PendingChange:
    """What the validator sees: its own fresh decoding of the proposal, deep copies of the
    resolved bodies and the stored allocation as read, so nothing it does changes what the
    transaction checks, stores or fingerprints (ADR-164 §5)."""
    copies = {
        role: replace(found, body=copy.deepcopy(found.body)) for role, found in references.items()
    }
    return PendingChange(
        decode_proposal(proposal.body()), MappingProxyType(copies), heads, tenant_id, now,
        allocation,
    )  # fmt: skip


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


type SubtypeWrites[T] = Callable[[Connection, Acceptance], T]
"""A subtype owner's post-assignment phase (ADR-165 §1): called with the transaction's
connection and the ``Acceptance`` (its member cuts assigned, ``replayed`` visible) inside the
kernel's savepoint, after every kernel write and before the caller's COMMIT; its result is the
call's result."""


@overload
def accept_change(
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    then: None = None,
) -> Acceptance: ...


@overload
def accept_change[T](
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    then: SubtypeWrites[T],
) -> T: ...


def accept_change[T](
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    then: SubtypeWrites[T] | None = None,
) -> Acceptance | T:
    """Accept ``proposal`` atomically, or return its original receipt (module docstring). Every
    refusal leaves the caller's transaction as it was before the call (one savepoint).

    ``then`` (ADR-165 §1), when given, runs inside the same savepoint after the kernel's writes
    (or after a replay's receipt is resolved, with ``replayed`` true), so a subtype owner writes its
    own rows at the assigned commits in this transaction; anything it raises (a ``CommitRefusal``,
    a database error) rolls the whole acceptance back with it and propagates unchanged, and its
    result is returned instead of the ``Acceptance``."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise CommitRefusal("transaction_required", "unavailable", "run inside the transaction")
    proposal = redecode(proposal)
    dispatched = validators.dispatch(proposal)  # runs no validator code (ADR-197 §5)
    escaped = False
    with phase_guard.guarding(
        conn, proposal.owning_scopes, validator=dispatched.identity.validator,
        validator_type=type(dispatched.validator),
    ) as guard:  # fmt: skip
        try:
            with conn.transaction() as savepoint:
                xid = _xid(conn)
                guard.start(conn)  # before any validator code runs (ADR-194 §1)
                try:
                    accepted = _accept_change(conn, proposal, tenant_id, dispatched, gates,
                                              retention_ref, guard)  # fmt: skip
                    result: Acceptance | T = accepted
                    if then is not None:
                        if accepted.replayed:  # the original commits exist; none assigned here
                            guard.replaying()
                        found = nullcontext() if accepted.replayed else finding_no_effect()
                        with found, guard.phase(conn):  # an escape is judged below, first
                            result = then(conn, accepted)
                except BaseException:
                    escaped = _ended(conn, xid, savepoint, guard.assigned())
                    raise
                escaped = _ended(conn, xid, savepoint, guard.assigned())
                if escaped:
                    raise CommitOutcomeUnknown("a subtype phase ended the transaction")
                _require_group(conn, proposal)
                guard.settle_deferred(conn)  # deferred triggers fire now, checked (ADR-197 §3)
                return result
        except BaseException as error:
            if escaped and not isinstance(error, CommitOutcomeUnknown):
                raise CommitOutcomeUnknown("a subtype phase ended the transaction") from error
            raise


def _xid(conn: Connection) -> int:
    row = _one(conn, "SELECT pg_current_xact_id()::text::bigint")
    if row is None:  # pragma: no cover - the server always answers
        raise CommitRefusal("transaction_required", "unavailable", "no transaction id")
    return int(row[0])


def _ended(conn: Connection, xid: int, savepoint: psycopg.Transaction, phase_started: bool) -> bool:
    """Whether the caller's transaction ended inside the call (module docstring, ADR-193 §3).

    Idle: ended. Aborted: the kernel's savepoint decides, since it exists only in the caller's
    transaction (a phase that committed and then failed a statement aborted a new one): rolling
    back to it fails there, so ended; it succeeds in the caller's own, whose transaction id is
    then compared like an open one's. In a transaction: ended exactly when the transaction id is
    another. Closed, broken or unanswerable: ended once a phase started (it may have committed
    first); before that the kernel's own statements committed nothing."""
    try:
        status = conn.info.transaction_status
        if status == psycopg.pq.TransactionStatus.IDLE:
            return True
        if status == psycopg.pq.TransactionStatus.INERROR:
            name = savepoint.savepoint_name or ""
            try:
                conn.execute(sql.SQL("ROLLBACK TO SAVEPOINT {}").format(sql.Identifier(name)))
            except psycopg.errors.InvalidSavepointSpecification:
                return True
            status = conn.info.transaction_status
        if status == psycopg.pq.TransactionStatus.INTRANS:
            return _xid(conn) != xid
    except psycopg.Error:
        pass
    return phase_started


def _require_group(conn: Connection, proposal: ChangeProposal) -> None:
    """The accepted group is still in the transaction after the subtype phases: a phase that
    rolled back to the kernel's savepoint and returned removed it (ADR-191 §3)."""
    if not _one(
        conn,
        "SELECT 1 FROM engine_p2.commit_group WHERE group_id = %s AND root_ledger_id = %s"
        " AND effect_key = %s",
        proposal.group_id, proposal.root_budget_id, proposal.effect_key,
    ):  # fmt: skip
        raise CommitRefusal(
            "subtype_phase_escaped", "unavailable", "a subtype phase removed the kernel's rows"
        )


def _accept_change(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    validator: Dispatched,
    gates: CurrentGates,
    retention_ref: str,
    guard: phase_guard.Guard,
) -> Acceptance:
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
    with finding_no_effect() if reserved is None else nullcontext():
        _current_gates(conn, proposal, tenant_id, gates, validator, epochs, now)
        _require_group_free(conn, proposal, tenant_id)
        if reserved is None:
            return _accept(conn, proposal, tenant_id, validator, retention_ref, str(root[0]), now,
                           guard)  # fmt: skip
    body, group = _receipt_of(conn, proposal.root_budget_id, proposal.effect_key)
    members = tuple((m["commit"]["scope_id"], m["commit"]["sequence"]) for m in body["members"])
    return Acceptance(body, artifacts.ref_of(body), group, members, replayed=True)


def _accept(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    validator: Dispatched,
    retention_ref: str,
    root_scope: str,
    now: datetime,
    guard: phase_guard.Guard,
) -> Acceptance:
    readable = proposal.readable_scopes
    check = frontier.validate_vector(conn, proposal.input_vector)
    if check.result == "inconsistent":
        # Permitted diagnostics: requirements in the change's own owning and read scopes only (it
        # holds their locks, current control and read policy); a requirement in another scope is
        # named only as "read another scope", never by its ID or sequence.
        shown = tuple(cut for cut in check.missing if cut[0] in readable)
        hidden = ("/effect/read_scope_ids",) if len(shown) != len(check.missing) else ()
        raise CommitRefusal(
            "inconsistent_knowledge_vector", "invalid", "missing or future requirements",
            cuts=shown, pointers=hidden,
        )  # fmt: skip
    if not check.coherent:
        raise CommitRefusal("knowledge_vector_unavailable", "unavailable", cuts=check.unavailable)
    prior = _prior_frontiers(conn, proposal)
    parents = [frontier.stored_frontier(conn, cut) for cut in check.vector if cut[1] > 0]
    references = {}
    for role, ref in proposal.references.items():
        found = artifacts.resolve(conn, ref, scopes=readable)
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
    # Read before the validator runs, so nothing it writes changes the allocation (ADR-165 §6),
    # and read once: the validator is handed this reading (ADR-193 §8).
    bounds = getattr(validator.validator, "allocation_bounds", None)
    max_partitions, max_rows = bounds if bounds is not None else (None, None)
    stored = allocations.read_allocation(
        conn, references["allocation_manifest_ref"], readable,
        max_partitions=max_partitions or allocations.DEFAULT_MAX_PARTITIONS,
        max_rows=max_rows or allocations.DEFAULT_MAX_ROWS,
    )  # fmt: skip
    pending = _pending(proposal, references, heads, tenant_id, now, stored)
    with guard.phase(conn):  # a validator or its handlers write no kernel row (ADR-194 §1)
        validated = _require_result(validator.validator.validate(conn, pending))
    _check_allocations(proposal, validated, stored)
    _check_heads(proposal, validated)
    if owner_digest(FINGERPRINT_PROFILE, proposal.body()).hex != proposal.fingerprint:
        raise CommitRefusal("fingerprint_mismatch", "unavailable", "the proposal changed")
    producer = validator.identity.validator.to_json()
    phase = getattr(validator.validator, "apply", None)
    guard.require_unwritten(conn)  # nothing a validator served since its phase wrote
    try:  # only the kernel's own writes: a validator's or a hook's violation is its own
        accepted = _write(conn, proposal, tenant_id, producer, retention_ref, root_scope, now,
                          validated, prior, [p for p in parents if p is not None],
                          manifest.scope_id)  # fmt: skip
    except psycopg.errors.UniqueViolation:
        raise CommitRefusal(
            "identifier_conflict", "conflict", "a derived identity is already in use"
        ) from None
    guard.kernel_wrote(conn, dict(accepted.members))
    if phase is not None:  # the validator's own post-assignment phase (ADR-191 §3)
        with guard.phase(conn):
            phase(conn, pending, accepted)
    return accepted


def _write(
    conn: Connection,
    proposal: ChangeProposal,
    tenant_id: str,
    producer: Mapping[str, Any],
    retention_ref: str,
    root_scope: str,
    now: datetime,
    validated: ValidatedChange,
    prior: Mapping[str, tuple[int, Mapping[str, int] | None]],
    parents: Sequence[Mapping[str, int]],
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
        if sequences[scope] != prior[scope][0] + 1:  # moved since its prefix was read
            raise CommitRefusal("frontier_unavailable", "unavailable", scope)
        conn.execute(
            b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            b" clock_basis, transaction_acknowledged_at, visibility_observed_at,"
            b" visibility_evidence, acknowledgement_state, effect_key) VALUES (%s, %s, %s, %s,"
            b" 'measured_acceptance_point_inside_successful_transaction', NULL, NULL,"
            b" 'unresolved', 'unknown', %s)",
            (scope, sequences[scope], proposal.commit_id(scope), accepted_at,
             proposal.participant_effect_key(scope)),
        )  # fmt: skip
    members = tuple(sorted(sequences.items()))
    frontiers = {
        cut: frontier.member_frontier(cut, prior[cut[0]][1], parents, members) for cut in members
    }
    group_frontier = frontier.merge(*frontiers.values())

    def store(record: Mapping[str, Any]) -> VersionRef:
        return artifacts._store_kernel_record(
            conn, receipt_scope, record, producer_ref=producer, retention_ref=retention_ref,
            recorded_at=accepted_at,
        )  # fmt: skip

    receipt_scope = proposal.owning_scopes[0]
    effect = artifacts.seal_artifact(
        proposal.effect(), "CanonicalChangeEffect", f"effect:{proposal.group_id}"
    )
    attempt = artifacts.seal_artifact(
        proposal.attempt(), "ChangeAttempt", f"attempt:{proposal.group_id}"
    )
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
        outbox = proposal.outbox_id(scope)
        conn.execute(
            b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            b" dependency_id, state, fence, lease_until, attempts, max_attempts, deadline,"
            b" next_attempt_at) VALUES (%s, %s, %s, %s, %s, %s, 'pending', 0, NULL, 0, %s, %s,"
            b" NULL)",
            (outbox, scope, tenant_id, OUTBOX_KIND, proposal.participant_effect_key(scope),
             proposal.commit_id(scope), OUTBOX_MAX_ATTEMPTS, deadline),
        )  # fmt: skip
        member_rows.append((scope, sequence, participant, outbox))
    receipt = artifacts.seal_artifact(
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
            (proposal.change_set_id(scope), scope, proposal.group_id, sequence,
             manifest.kind, manifest.id, manifest.version, manifest_scope,
             sequences[manifest_scope], participant.job_id, proposal.root_budget_id,
             proposal.participant_effect_key(scope), proposal.fingerprint, body),
        )  # fmt: skip
        frontier.record_frontier(conn, (scope, sequence), frontiers[scope, sequence])
    expected = {h.key: h for h in proposal.expected_heads}
    for change in validated.head_changes:
        key = (change.scope_id, change.kind, change.object_id)
        if expected[key].version is None:
            created = conn.execute(
                b"INSERT INTO engine_p2.canonical_head (scope_id, kind, object_id, version,"
                b" knowledge_sequence, revision) VALUES (%s, %s, %s, %s, %s, 1)"
                b" ON CONFLICT DO NOTHING",
                (*key, change.version, sequences[change.scope_id]),
            )
            if created.rowcount != 1:
                raise CommitRefusal("stale_head", "stale", "/".join(key))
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


_RETRIED: Final = phase_guard.RETRIED


@overload
def commit_change(
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    attempts: int = 3,
    then: None = None,
    first: Callable[[Connection], None] | None = None,
) -> Acceptance: ...


@overload
def commit_change[T](
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    attempts: int = 3,
    then: SubtypeWrites[T],
    first: Callable[[Connection], None] | None = None,
) -> T: ...


def commit_change[T](
    conn: Connection,
    proposal: ChangeProposal,
    *,
    tenant_id: str,
    validators: SubtypeValidators,
    gates: CurrentGates,
    retention_ref: str,
    attempts: int = 3,
    then: SubtypeWrites[T] | None = None,
    first: Callable[[Connection], None] | None = None,
) -> Acceptance | T:
    """``accept_change`` (with ``then``, if given) in its own SERIALIZABLE transaction on the idle
    ``conn``, committed; the result of ``then``, else the ``Acceptance``.

    ``first``, when given, runs in every attempt before anything else in its transaction, also
    when the effect was accepted before: a caller's own judgement that must hold on every path,
    whose locks come before the kernel's (ADR-285 §1). What it raises rolls back and propagates.
    One that ended this transaction, or left it aborted by an error it swallowed, is refused
    (``transaction_left``; ADR-286 §7, ADR-287 §2): the kernel accepted nothing, but what ``first``
    itself committed stands. The comparison reads the transaction before and after ``first``, so
    the transaction's snapshot is taken before ``first`` begins. It must not change the tenant
    setting or write the kernel's rows either, which is not checked: the phase guard starts later.

    A serialization failure or deadlock, in ``first``, the kernel or ``then``, retries the whole
    transaction under the same immutable proposal, running ``then`` again (at most ``attempts``
    times, then ``serialization_exhausted``); a refusal or any other exception rolls back and
    propagates. A deferred check that fails before the COMMIT, when ``accept_change`` fires the
    deferred triggers, is ``commit_refused`` whatever its SQLSTATE, but a serialization failure or
    deadlock, which retries (ADR-200 §1). A COMMIT the server answered with an error on a live
    connection that is not an operational error (a deferred constraint, the kernel's or
    ``then``'s) rolled the transaction back: ``commit_refused``, nothing accepted. Any other error
    of the COMMIT (a lost connection, an operational error such as a cancellation or an
    administrator shutdown) is ``CommitOutcomeUnknown``."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        raise CommitRefusal("connection_busy", "unavailable", "the connection is not idle")
    for _ in range(attempts):
        try:
            conn.execute(b"BEGIN ISOLATION LEVEL SERIALIZABLE")
            if first is not None:
                began = _transaction(conn)
                first(conn)
                if _transaction(conn) != began:
                    raise CommitRefusal("transaction_left", "invalid", "first ended or aborted it")
            accepted = accept_change(
                conn, proposal, tenant_id=tenant_id, validators=validators, gates=gates,
                retention_ref=retention_ref, then=then,
            )  # fmt: skip
        except _RETRIED:
            conn.rollback()
            continue
        except BaseException as error:
            if not (isinstance(error, CommitOutcomeUnknown) and (conn.closed or conn.broken)):
                conn.rollback()  # a phase that closed the connection leaves nothing to roll back
            raise
        try:
            conn.commit()
        except _RETRIED:
            conn.rollback()
            continue
        except psycopg.Error as error:
            if _definite(conn, error):
                conn.rollback()
                raise CommitRefusal(
                    "commit_refused", "unavailable", "the database refused the commit"
                ) from error
            raise CommitOutcomeUnknown(str(error)) from error
        return accepted
    raise CommitRefusal("serialization_exhausted", "unavailable", "retry the same proposal")


def _transaction(conn: Connection) -> tuple[Any, ...]:
    """What tells the open transaction from any other on ``conn``."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        return ()  # ended (a statement now would open another one) or aborted
    row = _one(conn, "SELECT transaction_timestamp(), current_setting('transaction_isolation')")
    return tuple(row or ())


def _definite(conn: Connection, error: psycopg.Error) -> bool:
    """Whether a COMMIT error is the server's definite refusal: a SQLSTATE answer that is not an
    operational (connection, resource or operator) error, on a connection still alive."""
    return (
        error.sqlstate is not None
        and not isinstance(error, psycopg.OperationalError)
        and not conn.broken
        and not conn.closed
    )
