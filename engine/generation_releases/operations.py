"""Validating and publishing as operations, each run by one job (ADR-323 §2, ADR-326, ADR-330).

``admit`` records a sealed plan and a job in one transaction. The plan names the exact generation,
and for a publication the exact validation whose candidate was sent, so nothing that changes later
can change what was asked for. The job is a child of the job that owns the budget root which the
command names. A tenant has one open operation at a time. Asked again under the same command,
``admit`` answers what it recorded.

``ReleaseOperationHandler`` runs the job. What it did is recorded in the transaction that did it,
after the kernel said that the job may still act; for a publication that is TX-P
(``publication``). A refusal undoes everything, and then only the refusal is recorded. Whatever is
raised before the COMMIT had no effect. A COMMIT that did not answer is an unknown effect:
``recorded`` takes the tenant's lock, which is free only when that transaction has ended, and then
reads whether the outcome is there. A new key is never the way out of it.

The one order of the locks is the tenant's, the control rows by ID, the release head, and then the
kernel's. ``admit`` does not wait for the tenant's: whoever holds it is at work on the rows, and
the command is refused as one too many. An attempt waits for it a bounded time.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    Bounds,
    Builder,
    Generation,
    is_sealed,
    last_attempts,
    lock_tenant,
    read_generation,
    try_lock_tenant,
)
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
)
from engine.schemas import D201

from .gates import ReleaseGates
from .heads import read_head
from .manifests import Doc, same
from .publication import observe, publish
from .record_store import Connection, database_now, store_record
from .references import PublicationSources
from .validation import last_validation, read_validation, validate

PLAN: Final = "ReleaseOperationPlan"
OUTCOME: Final = "ReleaseOperationOutcome"
JOB_KIND: Final = "publish"
PAYLOAD_PREFIX: Final = "release-operation:"
WINDOW: Final = timedelta(hours=6)
LOCK_WAIT: Final = "5s"  # how long an attempt and ``recorded`` wait for any lock
OPERATIONS_MAX: Final = 200  # of one tenant, the newest first, that a history reads
Action = Literal["validate", "publish"]
# The states of a job that somebody may still run; after any other nobody will.
ALIVE: Final = ("waiting", "ready", "running", "retry_wait", "suspended", "cancel_requested",
                "reconciliation_hold", "blocked_dependency")  # fmt: skip


@dataclass(frozen=True, slots=True)
class Request:
    """``validation``: for a publication, the validation whose candidate the caller sent, and
    ``review`` what they sent of its review. It is kept word for word, and no gate relies on it."""

    action: Action
    generation: VersionRef
    validation: VersionRef | None
    command_id: str
    actor_ref: str
    root_id: str
    review: Doc | None = None


@dataclass(frozen=True, slots=True)
class Operation:
    """One operation as its sealed records and its job state it. ``position``: its place among the
    tenant's, the oldest first. ``ended_at``: when its outcome was recorded, or, where its job ended
    without one, when the kernel last wrote of the job."""

    position: int
    operation_id: str
    job_state: str
    recorded_at: datetime
    plan: Doc = field(repr=False)
    plan_ref: VersionRef = field(repr=False)
    outcome: Doc | None = field(repr=False)
    outcome_ref: VersionRef | None = field(repr=False)
    ended_at: datetime | None

    @property
    def action(self) -> Action:
        return "publish" if self.plan["action"] == "publish" else "validate"

    @property
    def generation_id(self) -> str:
        return str(self.plan["generation_ref"]["id"])

    @property
    def open(self) -> bool:
        return self.outcome is None and self.job_state in ALIVE

    @property
    def state(self) -> str:
        """``open``, ``completed``, ``failed``, or ``unanswered``: its job ended and recorded
        nothing."""
        if self.outcome is not None:
            return str(self.outcome["state"])
        return "open" if self.open else "unanswered"

    @property
    def failure(self) -> str | None:
        return None if self.outcome is None else self.outcome["code"]

    @property
    def release_id(self) -> str | None:
        """The release that a completed publication published."""
        return None if self.outcome is None else self.outcome["release_id"]


def operation_id_of(tenant_id: str, command_id: str) -> str:
    """It is the ID of the job too, and one segment of a route."""
    return scoped_ref("release-operation", tenant_id, command_id).replace(":", "-")


def admit(
    conn: Connection, request: Request, *, context: CurrentContext, authority: RecordAuthority,
    publisher: Builder,
) -> Operation:  # fmt: skip
    """Record one operation and its job in the caller's transaction (module docstring)."""
    tenant, name = context.tenant_id, operation_id_of(context.tenant_id, request.command_id)
    free = try_lock_tenant(conn, tenant)
    plan: dict[str, Any] = {
        "operation_id": name, "tenant_id": tenant, "action": request.action,
        "generation_ref": request.generation.to_json(),
        "validation_ref": None if request.validation is None else request.validation.to_json(),
        "review": None if request.review is None else dict(request.review),
        "command_id": request.command_id, "actor_ref": request.actor_ref,
        "budget_root_id": request.root_id, "publication_scope": publisher.scope_id,
    }  # fmt: skip
    held = read_operation(conn, tenant, name)
    if held is not None:
        if not all(same(held.plan[member], value) for member, value in plan.items()):
            raise CommitRefusal("release_operation_differs", "conflict", name)
        return held
    if not free or has_open_operation(conn, tenant):
        raise CommitRefusal("release_operation_open", "conflict")
    _require_named(conn, tenant, plan)
    now = database_now(conn)
    _register(conn, request, name, context, authority, now)
    store_record(conn, publisher, plan, PLAN, name, now)
    found = read_operation(conn, tenant, name)
    if found is None:
        raise CommitRefusal("release_operation_unrecorded", "unavailable", name)
    return found


def _require_named(conn: Connection, tenant: str, plan: Doc) -> Generation:
    """The generation that the plan names, and for a publication its last validation, which was made
    under the root that is to pay (the candidate names it)."""
    wanted = plan["generation_ref"]
    held = read_generation(conn, tenant, wanted["id"])
    if held is None:
        raise CommitRefusal("generation_absent", "absent", wanted["id"])
    if held.ref.to_json() != wanted:
        raise CommitRefusal("generation_changed", "stale")
    if plan["action"] == "publish":
        last = last_validation(conn, tenant, held)
        if last is None:
            raise CommitRefusal("generation_not_validated", "conflict")
        if last.ref.to_json() != plan["validation_ref"]:
            raise CommitRefusal("candidate_superseded", "stale")
        if last.candidate["root_budget_id"] != plan["budget_root_id"]:
            raise CommitRefusal("budget_root_differs", "conflict")
    return held


def _register(
    conn: Connection, request: Request, name: str, context: CurrentContext,
    authority: RecordAuthority, now: datetime,
) -> None:  # fmt: skip
    """The operation's job: a child of the job that owns the named root."""
    scopes = (context.scope_id,)
    ledger = read_ledger(conn, request.root_id, scopes, context.tenant_id)
    root = None
    if ledger is not None:
        root = read_job(conn, ledger.ledger.root_job_id, scopes, context.tenant_id)
    if ledger is None or root is None:
        raise CommitRefusal("budget_root_differs", "conflict", request.root_id)
    limits, payload = ledger.ledger.limits, PAYLOAD_PREFIX + name
    register_job(conn, JobPlan(
        job_id=name, kind=JOB_KIND, scope_id=context.scope_id, tenant_id=context.tenant_id,
        effect_key=name, payload_ref=payload,
        payload_digest=selected_bytes_digest([payload.encode()]).hex,
        contract_refs=(D201.uri,), dependencies=(), authority_ref=request.command_id,
        budget_ledger_id=ledger.ledger.ledger_id, limits=limits, created_at=now, not_before=now,
        deadline_at=min(limits.expires_at, now + WINDOW),
        lease_key=scoped_ref("release-operations", context.tenant_id),
        parent_job_id=root.job_id, cancellation_scope_id=root.cancellation_scope_id,
    ), authority, context)  # fmt: skip


# --- reading --------------------------------------------------------------------------------
_OPERATIONS: Final = (
    b'SELECT row_number() OVER (ORDER BY p.recorded_at, p.artifact_id COLLATE "C"),'
    b" p.artifact_id, j.state, p.recorded_at, p.digest, p.body, o.recorded_at, o.digest, o.body,"
    b" d.created_at"
    b" FROM engine_p2.artifact_version p JOIN j1_contract.job j ON j.job_id = p.artifact_id"
    b" JOIN j1_contract.cancellation_scope s ON s.cancellation_scope_id = j.cancellation_scope_id"
    b" LEFT JOIN j1_contract.document d ON d.document_id = s.authority_id"
    b" LEFT JOIN engine_p2.artifact_version o ON o.kind = 'ReleaseOperationOutcome'"
    b" AND o.artifact_id = p.artifact_id AND o.version = '1'"
    b" WHERE p.kind = 'ReleaseOperationPlan' AND p.version = '1' AND j.tenant_id = %s"
)
# The place of an operation is found among all of them, and only then one is chosen.
_CHOSEN: Final = (
    b"SELECT * FROM (" + _OPERATIONS + b") AS one (place, name, job, at, sealed, plan, ended,"
    b" told, outcome, stopped) WHERE %s::text IS NULL OR one.name = %s"
    b" ORDER BY one.place DESC LIMIT %s"
)
_OPEN: Final = (
    b"SELECT EXISTS (SELECT 1 FROM engine_p2.artifact_version p JOIN j1_contract.job j"
    b" ON j.job_id = p.artifact_id WHERE p.kind = 'ReleaseOperationPlan' AND j.tenant_id = %s"
    b" AND j.state = ANY(%s::text[]) AND NOT EXISTS (SELECT 1 FROM engine_p2.artifact_version o"
    b" WHERE o.kind = 'ReleaseOperationOutcome' AND o.artifact_id = p.artifact_id))"
)


def read_operations(
    conn: Connection, tenant_id: str, most: int = OPERATIONS_MAX, name: str | None = None
) -> tuple[Operation, ...]:
    """The tenant's latest operations, the newest first."""
    rows = conn.execute(_CHOSEN, (tenant_id, name, name, most)).fetchall()
    found = [_operation(tenant_id, row[:-1]) for row in rows]
    dead = [one.operation_id for one in found if one.state == "unanswered"]
    tried = last_attempts(conn, tenant_id, dead) if dead else {}
    for at, one in enumerate(found):
        if one.state == "unanswered":
            said = [one.recorded_at, tried.get(one.operation_id)]
            said += [rows[at][-1]] if one.job_state == "cancelled" else []
            found[at] = replace(one, ended_at=max(t for t in said if t is not None))
    return tuple(found)


def read_operation(conn: Connection, tenant_id: str, name: str) -> Operation | None:
    return next(iter(read_operations(conn, tenant_id, 1, name)), None)


def has_open_operation(conn: Connection, tenant_id: str) -> bool:
    row = conn.execute(_OPEN, (tenant_id, list(ALIVE))).fetchone()
    return row is not None and row[0] is True


def _operation(tenant_id: str, row: tuple[Any, ...]) -> Operation:
    place, name, job, at, digest, plan, ended, told, outcome = row
    ref = VersionRef(PLAN, str(name), "1", str(digest))
    if (
        not is_sealed(plan, digest)
        or (plan["operation_id"], plan["tenant_id"]) != (name, tenant_id)
        or (outcome is not None
            and (not is_sealed(outcome, told) or outcome["plan_ref"] != ref.to_json()))
    ):  # fmt: skip
        raise CommitRefusal("release_records_differ", "unavailable", str(name))
    said = None if outcome is None else VersionRef(OUTCOME, str(name), "1", str(told))
    return Operation(int(place), str(name), str(job), at, plan, ref, outcome, said, ended)


# --- running --------------------------------------------------------------------------------
Finding = Literal["absent", "completed", "unknown"]
_Failure = Literal["stale_fence", "deadline", "transient"]
# What the kernel's refusals mean for the attempt. Any other one may pass.
_FAILURES: Final[Mapping[str, _Failure]] = {
    "stale_fence": "stale_fence", "lease_expired": "stale_fence", "cancelled": "stale_fence",
    "deadline": "deadline",
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class _Attempt:
    """One claimed attempt on its own connection."""

    conn: Connection
    tenant: str
    job: JobView
    claim: Claim
    held: Operation
    beat: Callable[[], datetime]


class ReleaseOperationHandler:
    """The ``JobHandler`` of release operations (module docstring). ``publisher``: the publication
    scope of its tenant, and whose records it writes."""

    def __init__(
        self, connect: Callable[[], Connection], gates: ReleaseGates, publisher: Builder,
        sources: PublicationSources, bounds: Bounds | None = None,
        on_fault: Callable[[Exception], None] = lambda fault: None,
    ) -> None:  # fmt: skip
        self._connect, self.gates, self.publisher = connect, gates, publisher
        self.sources, self.bounds, self._on_fault = sources, bounds or Bounds(), on_fault

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        """The attempt's effect is the recorded outcome, and that is committed or it is not."""
        used, tenant = Usage.of(attempts=1), job.tenant_id
        name = str(job.spec["payload_ref"]).removeprefix(PAYLOAD_PREFIX)

        def nothing(failure: Any) -> AttemptOutcome:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", failure, used)

        if tenant is None or name != job.job_id or job.scope_id != self.publisher.scope_id:
            return nothing("payload")
        conn: Connection | None = None
        try:
            conn = self._open(tenant)
            self._lock(conn, tenant)
            held = read_operation(conn, tenant, name)
            if held is None or held.plan["publication_scope"] != self.publisher.scope_id:
                return nothing("payload")
            outcome = held.outcome
            if outcome is None:
                outcome = self._worked(_Attempt(conn, tenant, job, claim, held, heartbeat))
        except ExecutionRefusal as refusal:  # nothing was committed
            return nothing(_FAILURES.get(refusal.code, "transient"))
        except CommitRefusal as refusal:
            # its own records disagree, or current control ended before even a refusal was kept
            return nothing("transient" if refusal.code == "control_unavailable" else "payload")
        except Exception as fault:  # nor was anything committed by what anybody else raised
            with contextlib.suppress(Exception):  # reporting changes no outcome
                self._on_fault(fault)
            return nothing("transient")
        else:
            conn.commit()  # what this raises is an unknown effect, which ``recorded`` settles
            if outcome["release_id"] is not None:
                self._observe(conn, outcome["release_id"])
        finally:
            if conn is not None:
                conn.close()
        code = outcome["code"]
        result = name if code is None else f"{name}:{code}"
        return AttemptOutcome(claim.attempt_id, "committed", None, used, result_ref=result)

    def recorded(self, job: JobView) -> Finding:
        """Whether the operation's outcome was recorded, for a job whose attempt did not say."""
        if job.tenant_id is None:
            return "unknown"
        try:
            conn = self._open(job.tenant_id)
            try:
                self._lock(conn, job.tenant_id)
                held = read_operation(conn, job.tenant_id, job.job_id)
                conn.commit()
                if held is not None and held.release_id is not None:
                    self._observe(conn, held.release_id)
            finally:
                conn.close()
        except Exception:
            return "unknown"
        if held is None:
            return "unknown"
        return "absent" if held.outcome is None else "completed"

    def _observe(self, conn: Connection, release_id: str) -> None:
        """In a transaction of its own after the COMMIT. That it could not be recorded changes
        nothing of what was published: the release stays one that nobody was recorded to see."""
        with contextlib.suppress(Exception):
            observe(conn, release_id)
            conn.commit()

    def _open(self, tenant_id: str) -> Connection:
        conn = self._connect()
        conn.execute(b"SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ COMMITTED")
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
        conn.commit()
        return conn

    def _lock(self, conn: Connection, tenant_id: str) -> None:
        """The tenant's lock, first of all and for a bounded time, until the transaction ends."""
        conn.execute(b"SELECT set_config('lock_timeout', %s, true)", (LOCK_WAIT,))
        lock_tenant(conn, tenant_id)

    def _worked(self, at: _Attempt) -> dict[str, Any]:
        """What the operation did, or why it was refused, and then everything it did is undone."""
        try:
            with_release = self._publish(at) if at.held.action == "publish" else self._validate(at)
            outcome = {"state": "completed", "code": None, **with_release}
            self._record(at, outcome)
        except CommitRefusal as refusal:
            if refusal.code == "control_unavailable":
                raise  # nobody may act now; the kernel tries again
            at.conn.rollback()
            self._lock(at.conn, at.tenant)  # it ended with the transaction
            outcome = {"state": "failed", "code": refusal.code, "validation_ref": None,
                       "release_id": None, "ordinal": None, "replayed": False}  # fmt: skip
            self._record(at, outcome)
        return outcome

    def _validate(self, at: _Attempt) -> dict[str, Any]:
        conn, held = at.conn, _require_named(at.conn, at.tenant, at.held.plan)
        found = validate(
            conn, at.tenant, held, self.publisher, self.sources, self.gates,
            validation_id=at.held.operation_id, root_id=at.held.plan["budget_root_id"],
            attempt=self._participant(at, None), head=read_head(conn, self.publisher.scope_id),
            bounds=self.bounds, beat=at.beat,
        )  # fmt: skip
        return {"validation_ref": found.ref.to_json(), "release_id": None, "ordinal": None,
                "replayed": False}  # fmt: skip

    def _publish(self, at: _Attempt) -> dict[str, Any]:
        conn, plan = at.conn, at.held.plan
        held = _require_named(conn, at.tenant, plan)
        wanted = read_validation(conn, at.tenant, plan["validation_ref"]["id"])
        if wanted is None or wanted.ref.to_json() != plan["validation_ref"]:
            raise CommitRefusal("candidate_superseded", "stale")
        done = publish(
            conn, at.tenant, held, wanted, self.publisher, self.gates,
            authorize=lambda epoch: self._participant(at, epoch), deadline=at.job.deadline,
            bounds=self.bounds, beat=at.beat,
        )  # fmt: skip
        return {"validation_ref": wanted.ref.to_json(), "release_id": done.release_id,
                "ordinal": done.ordinal, "replayed": done.replayed}  # fmt: skip

    def _participant(self, at: _Attempt, epoch: int | None) -> dict[str, Any]:
        """The publication scope's participant, which is this attempt. With an ``epoch`` the kernel
        said in this transaction that it may still act."""
        generation = at.job.cancellation.generation
        if epoch is not None:
            generation = self._authorized(at, epoch)
        return {"attempt_id": at.claim.attempt_id, "scope_id": self.publisher.scope_id,
                "job_id": at.job.job_id, "fence": at.claim.fence,
                "cancellation_scope_id": at.job.cancellation_scope_id,
                "cancellation_generation": generation}  # fmt: skip

    def _authorized(self, at: _Attempt, epoch: int) -> int:
        scope = self.publisher.scope_id
        witness: CurrentControl = self.gates.witness(at.conn, scope)
        context = CurrentContext(witness, scope, epoch, at.tenant)
        return require_effect_authority(
            at.conn, at.job.job_id, at.claim.fence, context
        ).cancellation_generation

    def _record(self, at: _Attempt, outcome: Mapping[str, Any]) -> None:
        """The outcome, in the transaction of the work itself, once the job may still act."""
        conn, name = at.conn, at.held.operation_id
        self._authorized(at, _stored_epoch(conn, self.publisher.scope_id))
        body = {"operation_id": name, "plan_ref": at.held.plan_ref.to_json(), **outcome}
        store_record(conn, self.publisher, body, OUTCOME, name, database_now(conn))
        if outcome["code"] == "components_differ" and at.held.action == "validate":
            # its rows are not what it recorded, and it never was a valid one
            conn.execute(
                b"UPDATE engine_p2.generation SET state = 'failed' WHERE generation_id = %s"
                b" AND state = 'building'",
                (at.held.generation_id,),
            )


def _stored_epoch(conn: Connection, scope_id: str) -> int:
    row = conn.execute(
        b"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id = %s", (scope_id,)
    ).fetchone()
    if row is None:
        raise CommitRefusal("control_unavailable", "unavailable", scope_id)
    return int(row[0])


__all__ = [
    "JOB_KIND",
    "OPERATIONS_MAX",
    "PAYLOAD_PREFIX",
    "Action",
    "Finding",
    "Operation",
    "ReleaseOperationHandler",
    "Request",
    "admit",
    "has_open_operation",
    "operation_id_of",
    "read_operation",
    "read_operations",
]
