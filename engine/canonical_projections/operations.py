"""Rebuilding and validating an index: one maintenance operation, run by one job of the kernel
(ADR-319).

``admit`` records the sealed plan, a job of the kernel and the ``maintenance_operation`` row that
joins them, in one transaction. The vector is fixed there, by the one statement that finds every
scope the tenant has. The job is a child of the job that owns the budget root which the command
names, and is charged to it. A tenant has one open operation at a time. Asked again under the same
command, ``admit`` answers what it recorded.

The one order of the locks is: the tenant's (``lock_tenant``), then the kernel's. ``admit`` does not
wait for the tenant's: whoever holds it is working on the indexes, so the command is refused as one
too many. The handler and ``recorded`` wait for it a bounded time, and hold nothing meanwhile.

``IndexOperationHandler`` runs the job. What it finds is recorded in the same transaction as what
it built, after the kernel said again that the job may still act. A build that is refused is undone
whole, and then its refusal is recorded: the operation has failed, and the accepted assertions, the
index rows and the generations are as they were. Whatever is raised before the commit had no effect.
An operation whose commit did not answer is settled by ``recorded``, which waits for that
transaction to end.

Why an operation failed can tell of the accepted assertions. The exact code is in the sealed
outcome and in the attempt's result, which the job's reader is told; the readers of the indexes get
a general one (``engine.workbench.indexes``).
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef, selected_bytes_digest
from engine.control import CurrentControl
from engine.execution import (
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobPlan,
    JobView,
    RecordAuthority,
    Usage,
    read_job,
    read_ledger,
    register_job,
    require_effect_authority,
    scoped_ref,
    stored_policy_epoch,
)
from engine.schemas import D201
from engine.semantic_acceptance import PROJECTION_VERSION as VERSION

from .generations import (
    Generation,
    build,
    compare,
    current_generation,
    generation_id_of,
    lock_tenant,
    read_generation,
    restore,
    served_generations,
    try_lock_tenant,
    work_of,
)
from .kinds import INDEXES, ROW_QUERY, UNBUILT, require_buildable
from .record_store import Builder, is_sealed, store_record
from .stored import Bounds, Connection, Doc, Vector, latest_vector, require_vector

PLAN_KIND: Final = "IndexOperationPlan"
OUTCOME_KIND: Final = "IndexOperationOutcome"
# The kernel has no kind for index work. Components are built for publication, so the job is of
# that kind; its payload says whose it is (``engine.scheduling.PayloadHandlers``).
JOB_KIND: Final = "publish"
PAYLOAD_PREFIX: Final = "index-operation:"
WINDOW: Final = timedelta(hours=6)
LOCK_WAIT: Final = "5s"  # how long an attempt and ``recorded`` wait for any lock
Action = Literal["rebuild", "validate"]
KINDS: Final[Mapping[Action, str]] = {"rebuild": "index_rebuild", "validate": "verify"}
OPEN: Final = ("planned", "approved", "running")
# The states a job of an open operation may have; after any other nobody will run it.
ALIVE: Final = ("waiting", "ready", "running", "retry_wait", "suspended", "cancel_requested",
                "reconciliation_hold", "blocked_dependency")  # fmt: skip


@dataclass(frozen=True, slots=True)
class Request:
    """``expected``: the generation the command was given for, or ``None`` for an index that has
    none. ``root_id``: the budget root that pays. ``yields``: the published release, by its exact
    reference, that may lose its rows by a rebuild (``generations.build``)."""

    action: Action
    index: str
    expected: VersionRef | None
    command_id: str
    actor_ref: str
    root_id: str
    yields: VersionRef | None = None


@dataclass(frozen=True, slots=True)
class Operation:
    """One maintenance operation as its rows and sealed records state it. ``position``: its place
    among the tenant's index operations, the oldest first. ``ended_at``: when its outcome was
    recorded, or, where its job ended without one, when the kernel last wrote of the job."""

    position: int
    operation_id: str
    job_id: str
    job_state: str
    state: str
    recorded_at: datetime
    plan: Doc = field(repr=False)
    plan_ref: VersionRef = field(repr=False)
    result: str | None
    outcome: Doc | None = field(repr=False)
    outcome_ref: VersionRef | None = field(repr=False)
    ended_at: datetime | None

    @property
    def open(self) -> bool:
        return self.state in OPEN and self.job_state in ALIVE

    @property
    def unanswered(self) -> bool:
        """Whether its job ended and no outcome was recorded."""
        return self.state in OPEN and self.job_state not in ALIVE

    @property
    def failure(self) -> str | None:
        """Why it failed. An operation whose job ended and recorded nothing failed too, unless
        somebody cancelled it."""
        if self.outcome is not None:
            return str(self.outcome["code"]) if self.state == "failed" else None
        dead = self.unanswered and self.job_state != "cancelled"
        return f"job_{self.job_state}" if dead else None


def operation_id_of(tenant_id: str, command_id: str) -> str:
    """It is the ID of the job too, so one segment of a route can carry it (``arch_c11_2``)."""
    return scoped_ref("index-operation", tenant_id, command_id).replace(":", "-")


def require_index(index: str) -> None:
    """Refuse an index nobody knows, and one that nobody can build."""
    if index not in INDEXES:
        raise CommitRefusal("index_absent", "absent", index)
    if INDEXES[index] in UNBUILT:
        why = UNBUILT[INDEXES[index]]
        raise CommitRefusal("index_disabled", "unavailable", f"{why.reason} ({why.owner})")


def admit(
    conn: Connection, request: Request, *, context: CurrentContext, authority: RecordAuthority,
    builder: Builder, bounds: Bounds | None = None,
    told: Callable[[VersionRef], bool] = lambda release: True,
) -> Operation:  # fmt: skip
    """Record one operation and its job in the caller's transaction (module docstring). ``told``:
    whether the caller may be told of the release that is to give way. One of which they may not is
    refused as one that is not served, and it is asked of a name that is no release too."""
    tenant, bounds = context.tenant_id, bounds or Bounds()
    require_index(request.index)
    free = try_lock_tenant(conn, tenant)
    name = operation_id_of(tenant, request.command_id)
    plan: dict[str, Any] = {
        "operation_id": name, "tenant_id": tenant, "action": request.action,
        "index": request.index,
        "expected_ref": None if request.expected is None else request.expected.to_json(),
        "command_id": request.command_id, "actor_ref": request.actor_ref,
        "budget_root_id": request.root_id, "capabilities": list(ROW_QUERY),
        "projection_version": VERSION,
        "yields": None if request.yields is None else request.yields.to_json(),
    }  # fmt: skip
    held = read_operation(conn, tenant, name)
    if held is not None:
        same = all(held.plan.get(member) == value for member, value in plan.items())
        if not same:
            raise CommitRefusal("index_operation_differs", "conflict", name)
        return held
    if not free or has_open_operation(conn, tenant):
        raise CommitRefusal("index_operation_open", "conflict")
    if request.yields is not None and not told(request.yields):
        raise CommitRefusal("release_changed", "stale")
    _require_yielding(conn, tenant, plan["yields"])
    vector = latest_vector(conn, tenant)
    current = current_generation(conn, tenant, vector)
    if (None if current is None else current.ref) != request.expected:
        raise CommitRefusal("generation_changed", "stale")
    if request.action == "validate" and current is None:
        raise CommitRefusal("generation_absent", "invalid", request.index)
    if current is not None and request.action == "validate":
        vector = current.vector
    require_vector(conn, vector, bounds)
    plan["vector"], now = [list(cut) for cut in vector], _now(conn)
    job_id = _register(conn, request, name, context, authority, now)
    ref = store_record(conn, builder, plan, PLAN_KIND, name, now)
    conn.execute(
        b"INSERT INTO engine_p2.maintenance_operation (operation_id, job_id, kind,"
        b" expected_generation, result_generation, plan_digest, outcome_ref, state)"
        b" VALUES (%s, %s, %s, %s, NULL, %s, NULL, 'planned')",
        (
            name,
            job_id,
            KINDS[request.action],
            None if request.expected is None else request.expected.id,
            ref.digest,
        ),
    )
    found = read_operation(conn, tenant, name)
    if found is None:
        raise CommitRefusal("index_operation_unrecorded", "unavailable", name)
    return found


def _register(
    conn: Connection, request: Request, name: str, context: CurrentContext,
    authority: RecordAuthority, now: datetime,
) -> str:  # fmt: skip
    """The operation's job: a child of the job that owns the named root."""
    scopes = (context.scope_id,)
    ledger = read_ledger(conn, request.root_id, scopes, context.tenant_id)
    root = None
    if ledger is not None:
        root = read_job(conn, ledger.ledger.root_job_id, scopes, context.tenant_id)
    if ledger is None or root is None:
        raise CommitRefusal("budget_root_differs", "conflict", request.root_id)
    limits, payload = ledger.ledger.limits, PAYLOAD_PREFIX + name
    digest = selected_bytes_digest([payload.encode()]).hex
    plan = JobPlan(
        job_id=name, kind=JOB_KIND, scope_id=context.scope_id, tenant_id=context.tenant_id,
        effect_key=name, payload_ref=payload, payload_digest=digest,
        contract_refs=(D201.uri,), dependencies=(), authority_ref=request.command_id,
        budget_ledger_id=ledger.ledger.ledger_id, limits=limits, created_at=now, not_before=now,
        deadline_at=min(limits.expires_at, now + WINDOW),
        lease_key=scoped_ref("index-operations", context.tenant_id),
        parent_job_id=root.job_id, cancellation_scope_id=root.cancellation_scope_id,
    )  # fmt: skip
    return register_job(conn, plan, authority, context).job_id


# --- reading --------------------------------------------------------------------------------
_OPERATIONS: Final = (
    b'SELECT row_number() OVER (ORDER BY p.recorded_at, m.operation_id COLLATE "C"),'
    b" m.operation_id, m.job_id, j.state, m.state, m.result_generation, m.plan_digest,"
    b" m.kind, m.expected_generation, p.recorded_at, p.digest, p.body, o.body, o.digest,"
    b" o.recorded_at, d.created_at FROM engine_p2.maintenance_operation m"
    b" JOIN j1_contract.job j ON j.job_id = m.job_id"
    b" JOIN j1_contract.cancellation_scope s ON s.cancellation_scope_id = j.cancellation_scope_id"
    b" LEFT JOIN j1_contract.document d ON d.document_id = s.authority_id"
    b" JOIN engine_p2.artifact_version p ON p.kind = 'IndexOperationPlan'"
    b" AND p.artifact_id = m.operation_id AND p.version = '1'"
    b" LEFT JOIN engine_p2.artifact_version o ON o.kind = 'IndexOperationOutcome'"
    b" AND o.artifact_id = m.outcome_ref AND o.version = '1'"
    b" WHERE j.tenant_id = %s AND m.kind IN ('index_rebuild', 'verify')"
)
# The place of an operation is found among all of them, and only then one is chosen.
_CHOSEN: Final = (
    b"SELECT * FROM (" + _OPERATIONS + b") AS one (place, name, job_id, job_state, state, result,"
    b" plan_digest, kind, expected, at, sealed, plan, outcome, outcome_digest, ended,"
    b" stopped)"
    b" WHERE %s::text IS NULL OR one.name = %s ORDER BY one.place DESC LIMIT %s"
)
_OPEN: Final = (
    b"SELECT EXISTS (SELECT 1 FROM engine_p2.maintenance_operation m JOIN j1_contract.job j"
    b" ON j.job_id = m.job_id WHERE j.tenant_id = %s AND m.kind IN ('index_rebuild', 'verify')"
    b" AND m.state = ANY(%s::text[]) AND j.state = ANY(%s::text[]))"
)
_ATTEMPTED: Final = (
    b"SELECT d.body->>'job_id', max(d.created_at) FROM j1_contract.document d"
    b" WHERE d.record_type = 'G4.Attempt' AND d.tenant_id = %s"
    b" AND d.body->>'job_id' = ANY(%s::text[]) GROUP BY 1"
)


def read_operations(
    conn: Connection, tenant_id: str, most: int, name: str | None = None
) -> tuple[Operation, ...]:
    """The tenant's latest index operations, the newest first."""
    rows = conn.execute(_CHOSEN, (tenant_id, name, name, most)).fetchall()
    found = [_operation(tenant_id, row[:-1]) for row in rows]
    dead = [one.job_id for one in found if one.unanswered]
    if not dead:
        return tuple(found)
    tried = last_attempts(conn, tenant_id, dead)
    for at, one in enumerate(found):
        if one.unanswered:
            said = [one.recorded_at, tried.get(one.job_id)]
            said += [rows[at][-1]] if one.job_state == "cancelled" else []
            found[at] = replace(one, ended_at=max(t for t in said if t is not None))
    return tuple(found)


def last_attempts(conn: Connection, tenant_id: str, job_ids: Sequence[str]) -> dict[str, datetime]:
    """When the kernel last wrote of an attempt of each job. One that had none is left out."""
    return dict(conn.execute(_ATTEMPTED, (tenant_id, list(job_ids))).fetchall())


def has_open_operation(conn: Connection, tenant_id: str) -> bool:
    """Asked of every operation: the newest by its time need not be the one that is open."""
    row = conn.execute(_OPEN, (tenant_id, list(OPEN), list(ALIVE))).fetchone()
    return row is not None and row[0] is True


def read_operation(conn: Connection, tenant_id: str, name: str) -> Operation | None:
    return next(iter(read_operations(conn, tenant_id, 1, name)), None)


def _operation(tenant_id: str, row: tuple[Any, ...]) -> Operation:
    place, name, job_id, job_state, state, result, digest, kind, expected, *rest = row
    at, sealed, plan, outcome, outcome_digest, ended_at = rest
    wanted = None if plan["expected_ref"] is None else plan["expected_ref"]["id"]
    ref = VersionRef(PLAN_KIND, name, "1", digest)
    told = None if outcome is None else VersionRef(OUTCOME_KIND, name, "1", outcome_digest)
    if (
        sealed != digest
        or not is_sealed(plan, digest)
        or (outcome is not None and not is_sealed(outcome, outcome_digest))
        or (plan["operation_id"], plan["tenant_id"]) != (name, tenant_id)
        or (KINDS.get(plan["action"]), wanted) != (kind, expected)
        or (outcome is None) != (state in OPEN)
        or (outcome is not None and (outcome["state"], outcome["generation_id"]) != (state, result))
    ):
        raise CommitRefusal("index_operation_records_differ", "unavailable", str(name))
    return Operation(int(place), name, job_id, job_state, state, at, plan, ref, result, outcome,
                     told, ended_at)  # fmt: skip


# --- running --------------------------------------------------------------------------------
Finding = Literal["absent", "completed", "unknown"]


class IndexOperationHandler:
    """The ``JobHandler`` of index operations (module docstring)."""

    def __init__(
        self, connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl], builder: Builder, scope_id: str,
        bounds: Bounds | None = None,
        on_fault: Callable[[Exception], None] = lambda fault: None,
    ) -> None:  # fmt: skip
        self._connect, self._witness = connect, witness
        # Told of what no refusal foresaw, as ``JobWorker`` is: a retry alone would hide a fault.
        self._on_fault = on_fault
        self.builder, self.scope_id, self.bounds = builder, scope_id, bounds or Bounds()

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        """The attempt's effect is the recorded outcome, and that is committed or it is not. What
        the outcome says of the index is the operation's state. The result of the attempt is the
        operation, with the exact code of its failure."""
        used, tenant = Usage.of(attempts=1), job.tenant_id
        name = str(job.spec["payload_ref"]).removeprefix(PAYLOAD_PREFIX)
        if tenant is None or name != job.job_id:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", used)
        conn: Connection | None = None
        try:
            conn = self._open(tenant)
            self._lock(conn, tenant)
            held = read_operation(conn, tenant, name)
            if held is None:
                return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", used)
            code = held.failure
            if held.outcome is None:
                outcome = self._worked(conn, tenant, held, heartbeat)
                self._record(conn, tenant, held, outcome, claim.fence)
                code = outcome["code"]
        except ExecutionRefusal as refusal:  # nothing was committed
            failure: _Failure = _FAILURES.get(refusal.code, "transient")
            return AttemptOutcome(claim.attempt_id, "known_no_effect", failure, used)
        except CommitRefusal:  # the operation's own records disagree: no later attempt can do more
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", used)
        except Exception as fault:  # nor was anything committed by what anybody else raised
            with contextlib.suppress(Exception):  # reporting changes no outcome
                self._on_fault(fault)
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "transient", used)
        else:
            conn.commit()  # what this raises is an unknown effect, which ``recorded`` settles
        finally:
            if conn is not None:
                conn.close()
        result = name if code is None else f"{name}:{code}"
        return AttemptOutcome(claim.attempt_id, "committed", None, used, result_ref=result)

    def recorded(self, job: JobView) -> Finding:
        """Whether the operation's outcome was recorded, for a job whose attempt did not say. The
        tenant's lock is free only when the transaction that may have recorded it has ended. What
        cannot be read, or not in time, is unknown, and the next lookup asks again."""
        if job.tenant_id is None:
            return "unknown"
        try:
            conn = self._open(job.tenant_id)
            try:
                self._lock(conn, job.tenant_id)
                held = read_operation(conn, job.tenant_id, job.job_id)
                conn.commit()  # a server frees the lock of a closed connection only some time later
            finally:
                conn.close()
        except Exception:
            return "unknown"
        if held is None:
            return "unknown"
        return "absent" if held.outcome is None else "completed"

    def _open(self, tenant_id: str) -> Connection:
        conn = self._connect()
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
        conn.commit()
        return conn

    def _lock(self, conn: Connection, tenant_id: str) -> None:
        """The tenant's lock, first of all and for a bounded time, until the transaction ends."""
        conn.execute(b"SELECT set_config('lock_timeout', %s, true)", (LOCK_WAIT,))
        lock_tenant(conn, tenant_id)

    def _worked(
        self, conn: Connection, tenant: str, held: Operation, beat: Callable[[], datetime]
    ) -> dict[str, Any]:
        """What the operation did, or why it was refused, and then everything it did is undone."""
        try:
            return self._work(conn, tenant, held, beat)
        except CommitRefusal as refusal:
            conn.rollback()
            self._lock(conn, tenant)  # it ended with the transaction
            return {"state": "failed", "code": refusal.code, "generation_id": None,
                    "generation_ref": None}  # fmt: skip

    def _work(
        self, conn: Connection, tenant: str, held: Operation, beat: Callable[[], datetime]
    ) -> dict[str, Any]:
        """What the operation did, in the open transaction."""
        plan, now = held.plan, _now(conn)
        vector: Vector = tuple((str(s), int(n)) for s, n in plan["vector"])
        if plan["projection_version"] != VERSION:
            raise CommitRefusal("projection_version_changed", "stale")
        if plan["action"] == "validate":
            current = read_generation(conn, tenant, plan["expected_ref"]["id"])
            if current is None or current.ref.to_json() != plan["expected_ref"]:
                raise CommitRefusal("generation_changed", "stale")
            found = compare(conn, tenant, current, self.bounds, beat)
            return {
                "state": "failed" if found.differing else "completed",
                "code": "components_differ" if found.differing else None,
                "generation_id": current.generation_id, "generation_ref": current.ref.to_json(),
                "differing": list(found.differing),
                "counts": found.coverage.counts, "resumed": True, "rewritten": 0,
            }  # fmt: skip
        current = current_generation(conn, tenant, vector)
        _require_unchanged(tenant, plan, vector, current)
        yields = _require_yielding(conn, tenant, plan.get("yields"))
        if current is not None and current.vector == vector and not yields and (
            current.generation_id in served_generations(conn, tenant).values()
        ):  # fmt: skip
            # a published head rests on these very rows: they are written as it had them
            built = restore(
                conn, tenant, current, self.builder, now=now, bounds=self.bounds, beat=beat
            )
        else:
            built = build(
                conn, tenant, vector, self.builder, capabilities=plan["capabilities"], now=now,
                bounds=self.bounds, beat=beat, yielding=yields,
            )  # fmt: skip
        return {
            "state": "completed", "code": None, "generation_id": built.generation.generation_id,
            "generation_ref": built.generation.ref.to_json(),
            "differing": [], "counts": built.coverage.counts, "resumed": built.resumed,
            "rewritten": built.rewritten,
        }  # fmt: skip

    def _record(
        self, conn: Connection, tenant: str, held: Operation, outcome: Mapping[str, Any],
        fence: int,
    ) -> None:  # fmt: skip
        """The outcome, in the transaction of the work itself, once the job may still act."""
        epoch = stored_policy_epoch(conn, self.scope_id)
        if epoch is None:
            raise ExecutionRefusal("control_unavailable", "no such control scope")
        witness = self._witness(conn, self.scope_id)
        context = CurrentContext(witness, self.scope_id, epoch, tenant)
        require_effect_authority(conn, held.job_id, fence, context)
        body = {"operation_id": held.operation_id, "plan_ref": held.plan_ref.to_json(), **outcome}
        name = held.operation_id
        store_record(conn, self.builder, body, OUTCOME_KIND, name, _now(conn))
        conn.execute(
            b"UPDATE engine_p2.maintenance_operation SET state = %s, result_generation = %s,"
            b" outcome_ref = %s WHERE operation_id = %s AND outcome_ref IS NULL",
            (outcome["state"], outcome["generation_id"], name, name),
        )


# What the kernel's refusals mean for the attempt. Any other one may pass.
_Failure = Literal["stale_fence", "deadline", "transient"]
_FAILURES: Final[Mapping[str, _Failure]] = {
    "stale_fence": "stale_fence", "lease_expired": "stale_fence", "cancelled": "stale_fence",
    "deadline": "deadline",
}  # fmt: skip


def _require_unchanged(tenant: str, plan: Doc, vector: Vector, current: Generation | None) -> None:
    """The indexes at the plan's vector have the generation that the command was given for, or one
    of the same work."""
    mine = generation_id_of(tenant, vector, require_buildable(plan["capabilities"]))
    found = None if current is None else current.ref.to_json()
    if found == plan["expected_ref"]:
        return
    if current is None or work_of(current.generation_id) != mine:
        raise CommitRefusal("generation_changed", "stale")


def _require_yielding(conn: Connection, tenant: str, named: Doc | None) -> tuple[VersionRef, ...]:
    """The release that gives way, once it is exactly a published head of the tenant."""
    if named is None:
        return ()
    release = VersionRef.from_json(dict(named))
    if release not in served_generations(conn, tenant):
        raise CommitRefusal("release_changed", "stale")
    return (release,)


def _now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    if row is None or not isinstance(row[0], datetime):
        raise CommitRefusal("clock_unavailable", "unavailable")
    return row[0]


__all__ = [
    "JOB_KIND",
    "KINDS",
    "OUTCOME_KIND",
    "PAYLOAD_PREFIX",
    "PLAN_KIND",
    "Action",
    "Finding",
    "IndexOperationHandler",
    "Operation",
    "Request",
    "admit",
    "has_open_operation",
    "last_attempts",
    "operation_id_of",
    "read_operation",
    "read_operations",
    "require_index",
]
