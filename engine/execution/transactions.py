"""The atomic durable-execution transactions over the installed J1/G2 rows.

Each public function is one transaction (a savepoint when the caller already has one open) that
locks in the one stable order: control scope, cancellation scope, lease scope, then job, worker
lease, root budget and outbox rows by identifier. Inside it the function reads the current rows,
decides with the pure kernel (``leases``, ``budget``, ``retry``, ``dependencies``, ``effects``)
and writes the sidecars (``j1_contract.job``, ``lease_scope``, ``cancellation_scope``,
``root_budget``) and their G2 projections (``g2_contract.worker_lease``, ``outbox``) together, or
refuses with ``ExecutionRefusal`` and changes nothing. Database time (``clock_timestamp()``) is
the only clock for leases and deadlines.

Immutable G4 documents journal what happened: the ``JobSpec`` and ``Limits`` at admission, a
``CancellationScope`` snapshot per cancellation, and two ``Attempt`` documents per attempt (claim
and outcome). Documents cite the caller's actual F1 use-evaluation and F6 retention records.

Disabled kernel: this module grants nothing and mounts nothing; there is no dispatcher loop.
Every operation takes a ``CurrentContext`` and acts only on rows of its scope and tenant (others
are answered as missing). Positive operations also need its witness to answer ``available`` and
a stored control scope that is available, unbarriered and at the same policy epoch; the shipped
witness denies everything. ``require_effect_authority`` is the TX-A/TX-P fence check a writer
runs inside its own transaction. Identifiers a caller supplies are 1-256 characters; derived
references are injective (``plans.scoped_ref``). See ADR-106 and ADR-107.

G4 documents are not validated against the G4 design schema before insert: the G4 schema is not
in the one schema registry (``engine.schemas``), whose inventory this kernel does not own
(D-FUND06-8). The kernel builds every document from validated typed values instead.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import psycopg

from engine.codec import encode
from engine.control import serves

from .budget import Limits, RootLedger, RootState, Usage
from .context import CurrentContext
from .dependencies import Dependency, DependencyResult, readiness, validate_plan
from .leases import CancellationScope, LeaseScope
from .plans import JobPlan, canonical_digest, scoped_ref
from .refusals import ExecutionRefusal
from .retry import decide, require_consistent, require_retry_after
from .vocabulary import (
    CLAIMABLE_STATES,
    CLOCK_BASES,
    EFFECT_STATES,
    FAILURE_CLASSES,
    G2_MAX_ATTEMPTS,
    OUTBOX_PROJECTION,
    PROPOSED_LEASE_SECONDS,
    TERMINAL_STATES,
    WORKER_LEASE_PROJECTION,
    EffectState,
    FailureClass,
    JobState,
    require_transition,
)

# The caller-owned database connection: the same psycopg type as
# ``engine.database.migration.Connection``. It is named here, not imported: the execution layer
# may not import the database layer (dependency rules), and the database package root exports
# no alias (conventions: import a package's public names only; ADR-106 §1, ADR-107).
Connection = psycopg.Connection[Any]
LEASE_SECONDS = PROPOSED_LEASE_SECONDS
Uniform = Callable[[float, float], float]


@dataclass(frozen=True, slots=True)
class RecordAuthority:
    """The actual F1 use evaluation and F6 retention disposition the documents cite."""

    policy_binding_id: str
    retention_disposition_id: str


@dataclass(frozen=True, slots=True)
class Registration:
    job_id: str
    state: JobState
    created: bool


@dataclass(frozen=True, slots=True)
class Claim:
    job_id: str
    attempt_id: str
    fence: int
    lease_until: datetime
    ordinal: int


@dataclass(frozen=True, slots=True)
class AttemptOutcome:
    """What the holder observed: the effect state, failure class and actual usage."""

    attempt_id: str
    effect_state: EffectState
    failure_class: FailureClass | None
    actual: Usage | None
    result_ref: str | None = None
    retry_after_seconds: float | None = None
    observed_clock_basis: str = "worker_interval"

    def __post_init__(self) -> None:
        _text("attempt_id", self.attempt_id)
        if self.effect_state not in EFFECT_STATES:
            raise ExecutionRefusal("invalid_outcome", f"unknown effect {self.effect_state!r}")
        if self.failure_class is not None and self.failure_class not in FAILURE_CLASSES:
            raise ExecutionRefusal("invalid_outcome", f"unknown class {self.failure_class!r}")
        if self.actual is not None and not isinstance(self.actual, Usage):
            raise ExecutionRefusal("invalid_outcome", "actual usage must be a Usage")
        if self.result_ref is not None:
            _text("result_ref", self.result_ref)
        require_retry_after(self.retry_after_seconds)
        if self.observed_clock_basis not in CLOCK_BASES:
            raise ExecutionRefusal("invalid_outcome", "unknown observed clock basis")


@dataclass(frozen=True, slots=True)
class EffectAuthority:
    """The current executor authority a writer checked inside its own transaction."""

    job_id: str
    fence: int
    effect_key: str
    logical_fingerprint: str
    cancellation_generation: int


@dataclass(frozen=True, slots=True)
class Cancellation:
    generation: int
    cancelled: tuple[str, ...]
    cancel_requested: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ChargedLookup:
    """One reconciliation lookup that ran and was charged to its root: what ``reconcile`` takes
    instead of charging it again. Only ``charge_lookup`` makes one; like the ``Usage`` a caller
    passes, it is the kernel caller's word, checked only so far as ``reconcile`` refuses one whose
    lookup is still reserved (no settled charge is named by any row)."""

    job_id: str
    lookup_id: str


# --- statements --------------------------------------------------------------------------------


def _text(name: str, value: object) -> str:
    """A caller-supplied identifier: a string of 1-256 characters (the G4 reference bound)."""
    if type(value) is not str or not 1 <= len(value) <= 256:
        raise ExecutionRefusal("invalid_identifier", f"{name} must be 1-256 characters")
    return value


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params or None).fetchall()


def _one(conn: Connection, query: str, *params: object) -> tuple[Any, ...] | None:
    rows = _rows(conn, query, *params)
    return rows[0] if rows else None


def _x(conn: Connection, query: str, *params: object) -> None:
    conn.execute(query.encode(), params or None)


def _now(conn: Connection) -> datetime:
    row = _one(conn, "SELECT clock_timestamp()")
    if row is None:
        raise ExecutionRefusal("clock_unavailable", "the database clock did not answer")
    value: datetime = row[0]
    return value


def _json(value: object) -> str:
    return encode(value).decode("utf-8")  # type: ignore[arg-type]


def document_identity(kind: str, *parts: str) -> str:
    """``<kind>:<part>:…``, or an injective digest reference when that would pass the 256
    characters of a G4 reference field. The two forms never meet: a readable one starts
    ``<kind>:``, a digest one ``<kind>-sha256:``."""
    readable = ":".join((kind, *parts))
    return readable if len(readable) <= 256 else scoped_ref(f"{kind}-sha256", *parts)


def _document(
    conn: Connection,
    document_id: str,
    record_type: str,
    body: Mapping[str, object],
    tenant_id: str | None,
    authority: RecordAuthority,
    now: datetime,
) -> str:
    uri = _one(
        conn, "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type=%s", record_type
    )
    if uri is None:
        raise ExecutionRefusal("uncatalogued", f"{record_type} is not catalogued")
    _x(
        conn,
        "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        " VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s)",
        document_id,
        record_type,
        uri[0],
        _json(dict(body)),
        canonical_digest(dict(body)),
        tenant_id,
        authority.policy_binding_id,
        authority.retention_disposition_id,
        now,
    )
    return document_id


# --- current control and locks -----------------------------------------------------------------


def _require_control(
    conn: Connection,
    context: CurrentContext,
    scope_id: str,
    tenant_id: str | None,
    now: datetime,
    *,
    exclusive: bool = False,
) -> None:
    """The positive-operation gate: the caller acts for this scope and tenant, and the witness
    and the stored control scope are current."""
    if not context.acts_for(scope_id, tenant_id):
        raise ExecutionRefusal("control_unavailable", "the context names another scope or tenant")
    if not serves(context.control, conn, scope_id):
        raise ExecutionRefusal("control_unavailable", "the witness answers for another connection")
    row = _one(  # the row lock first: a witness locking it for share must not need an upgrade
        conn,
        "SELECT policy_epoch, control_available, barrier_installed FROM g2_contract.control_scope"
        " WHERE scope_id=%s " + ("FOR UPDATE" if exclusive else "FOR SHARE"),
        scope_id,
    )
    context.require(now)
    if row is None or row[1] is not True or row[2] is not False:
        raise ExecutionRefusal("control_unavailable", "the control scope is not available")
    if row[0] != context.policy_epoch:
        raise ExecutionRefusal("policy_epoch_changed", "the policy epoch changed")


def _until(lease: LeaseScope) -> datetime:
    if lease.lease_until is None:
        raise ExecutionRefusal("invalid_lease", "an active claim has an expiry")
    return lease.lease_until


def _lock_scope(conn: Connection, scope_id: str) -> None:
    _x(conn, "SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s FOR SHARE", scope_id)


@dataclass(frozen=True, slots=True)
class _Job:
    job_id: str
    scope_id: str
    tenant_id: str | None
    root_ledger_id: str
    cancellation_scope_id: str
    lease_key: str
    parent_job_id: str | None
    state: JobState
    logical_fingerprint: str
    spec: Mapping[str, Any]
    authority: RecordAuthority


_JOB = (
    "SELECT j.job_id, j.scope_id, j.tenant_id, j.root_ledger_id, j.cancellation_scope_id,"
    " j.lease_key, j.parent_job_id, j.state, j.logical_fingerprint, d.body, d.policy_binding_id,"
    " d.retention_disposition_id FROM j1_contract.job j JOIN j1_contract.document d"
    " ON d.document_id = j.job_document_id"
)


def _job_of(row: tuple[Any, ...]) -> _Job:
    return _Job(
        job_id=row[0],
        scope_id=row[1],
        tenant_id=row[2],
        root_ledger_id=row[3],
        cancellation_scope_id=row[4],
        lease_key=row[5],
        parent_job_id=row[6],
        state=row[7],
        logical_fingerprint=row[8],
        spec=row[9],
        authority=RecordAuthority(row[10], row[11]),
    )


def _peek_job(conn: Connection, job_id: str, context: CurrentContext) -> _Job:
    """The caller's job: another scope's or tenant's job is answered as missing."""
    row = _one(
        conn,
        _JOB + " WHERE j.job_id=%s AND j.scope_id=%s AND j.tenant_id=%s",
        _text("job_id", job_id),
        context.scope_id,
        context.tenant_id,
    )
    if row is None:
        raise ExecutionRefusal("job_missing", "no such job")
    return _job_of(row)


def _lock_cancellation(conn: Connection, cancellation_scope_id: str) -> CancellationScope:
    row = _one(
        conn,
        "SELECT generation, cancelled FROM j1_contract.cancellation_scope"
        " WHERE cancellation_scope_id=%s FOR UPDATE",
        cancellation_scope_id,
    )
    if row is None:
        raise ExecutionRefusal("cancellation_missing", "no such cancellation scope")
    return CancellationScope(cancellation_scope_id, row[0], row[1])


def _lock_lease(conn: Connection, scope_id: str, lease_key: str) -> LeaseScope:
    row = _one(
        conn,
        "SELECT current_job_id, fence, lease_until, claim_state, cancellation_scope_id,"
        " claimed_cancel_generation FROM j1_contract.lease_scope"
        " WHERE scope_id=%s AND lease_key=%s FOR UPDATE",
        scope_id,
        lease_key,
    )
    if row is None:
        raise ExecutionRefusal("lease_missing", "no such lease scope")
    return LeaseScope(scope_id, lease_key, *row)


def _lock_job(conn: Connection, job_id: str) -> tuple[_Job, tuple[Any, ...]]:
    """The job and its worker-lease projection, both locked."""
    row = _one(conn, _JOB + " WHERE j.job_id=%s FOR UPDATE OF j", job_id)
    if row is None:
        raise ExecutionRefusal("job_missing", f"no job {job_id}")
    lease = _one(
        conn,
        "SELECT attempts, max_attempts, deadline, next_attempt_at FROM g2_contract.worker_lease"
        " WHERE job_id=%s FOR UPDATE",
        job_id,
    )
    if lease is None:  # the job row references it; only a broken installation lacks it
        raise ExecutionRefusal("projection_missing", f"job {job_id} has no worker lease")
    return _job_of(row), lease


def _lock_ledger(conn: Connection, ledger_id: str, *, lock: bool = True) -> RootLedger:
    """The root ledger, locked for update unless ``lock`` is false (a read-only answer)."""
    row = _one(
        conn,
        "SELECT b.root_job_id, d.body, b.cumulative_spent, b.outstanding_reserved,"
        " b.unknown_reservations, b.updated_at, d.created_at FROM j1_contract.root_budget b"
        " JOIN j1_contract.document d ON d.document_id = b.approved_limits_id"
        " WHERE b.ledger_id=%s" + (" FOR UPDATE OF b" if lock else ""),
        ledger_id,
    )
    if row is None:
        raise ExecutionRefusal("budget_root_absent", "no such root ledger")
    root_job_id, limits, spent, reserved, unknown, updated, opened = row
    return RootLedger(
        ledger_id,
        root_job_id,
        Limits.from_json(limits),
        Usage.from_json(spent),
        {k: Usage.from_json(v) for k, v in reserved.items()},
        frozenset(unknown),
        updated,
        opened_at=opened,
    )


def _store_ledger(conn: Connection, ledger: RootLedger, now: datetime) -> None:
    stored = ledger.to_json()
    _x(
        conn,
        "UPDATE j1_contract.root_budget SET cumulative_spent=%s::jsonb,"
        " outstanding_reserved=%s::jsonb, unknown_reservations=%s::jsonb, certainty=%s,"
        " updated_at=%s WHERE ledger_id=%s",
        _json(stored["cumulative_spent"]),
        _json(stored["outstanding_reserved"]),
        _json(stored["unknown_reservations"]),
        stored["certainty"],
        now,
        ledger.ledger_id,
    )


def _store_lease(conn: Connection, lease: LeaseScope) -> None:
    _x(
        conn,
        "UPDATE j1_contract.lease_scope SET current_job_id=%s, fence=%s, lease_until=%s,"
        " claim_state=%s, cancellation_scope_id=%s, claimed_cancel_generation=%s"
        " WHERE scope_id=%s AND lease_key=%s",
        lease.current_job_id,
        lease.fence,
        lease.lease_until,
        lease.claim_state,
        lease.cancellation_scope_id,
        lease.claimed_cancel_generation,
        lease.scope_id,
        lease.lease_key,
    )


def _set_state(
    conn: Connection,
    job: _Job,
    state: JobState,
    *,
    fence: int | None = None,
    lease_until: datetime | None = None,
    next_attempt_at: datetime | None = None,
    attempts_delta: int = 0,
) -> None:
    """Move the job and its G2 projections together; a done outbox effect stays done.

    ``next_attempt_at`` replaces the stored due time only when given: otherwise the earliest
    next attempt (the admitted ``not_before`` or a retry's jittered due time) is kept, so no
    transition makes a job due early (G4 section 3; ADR-107).
    """
    require_transition(job.state, state)
    _x(conn, "UPDATE j1_contract.job SET state=%s WHERE job_id=%s", state, job.job_id)
    _x(
        conn,
        "UPDATE g2_contract.worker_lease SET state=%s, fence=COALESCE(%s, fence),"
        " lease_until=COALESCE(%s, lease_until), attempts=attempts+%s,"
        " next_attempt_at=COALESCE(%s, next_attempt_at) WHERE job_id=%s",
        WORKER_LEASE_PROJECTION[state],
        fence,
        lease_until,
        attempts_delta,
        next_attempt_at,
        job.job_id,
    )
    for (outbox_id,) in _rows(
        conn,
        "SELECT o.outbox_id FROM j1_contract.outbox_binding b JOIN g2_contract.outbox o"
        " ON o.outbox_id = b.outbox_id WHERE b.executor_job_id=%s ORDER BY o.outbox_id"
        " FOR UPDATE OF o",
        job.job_id,
    ):
        # The outbox fence copies the claim fence; its expiry is set only while leased.
        leased = state == "running"
        _x(
            conn,
            "UPDATE g2_contract.outbox SET state=%s, fence=COALESCE(%s, fence), lease_until=%s,"
            " attempts=attempts+%s, next_attempt_at=COALESCE(%s, next_attempt_at)"
            " WHERE outbox_id=%s AND state <> 'done'",
            OUTBOX_PROJECTION[state],
            fence if leased else None,
            lease_until if leased else None,
            attempts_delta,
            next_attempt_at,
            outbox_id,
        )


def _reservation(job: _Job, attempt_id: str) -> str:
    """The root-ledger reservation of one attempt: injective over (job, attempt)."""
    return _attempt_reservation(job.job_id, attempt_id)


def _attempt_reservation(job_id: str, attempt_id: str) -> str:
    return scoped_ref("attempt", job_id, attempt_id)


def _attempt_document_id(job: _Job, attempt_id: str, revision: str) -> str:
    """``<attempt reference>#<revision>``: the reference has no ``#`` and the revision is one of
    ``claim``, ``outcome``, ``reclaimed``, so distinct attempts never share a document."""
    return f"{scoped_ref('attempt', job.job_id, attempt_id)}#{revision}"


def _attempt_document(
    conn: Connection,
    job: _Job,
    attempt_id: str,
    revision: str,
    body: Mapping[str, object],
    now: datetime,
) -> None:
    document_id = _attempt_document_id(job, attempt_id, revision)
    _document(conn, document_id, "G4.Attempt", body, job.tenant_id, job.authority, now)


def _attempt_body(
    job: _Job,
    attempt_id: str,
    ordinal: int,
    fence: int,
    started_at: datetime,
    outcome: AttemptOutcome | None,
    now: datetime,
) -> dict[str, object]:
    return {
        "attempt_id": attempt_id,
        "job_id": job.job_id,
        "ordinal": ordinal,
        "fence": fence,
        "effect_key": job.spec["effect_key"],
        "request_digest": job.logical_fingerprint,
        "budget_reservation_ref": _reservation(job, attempt_id),
        "started_at": started_at.isoformat(),
        "finished_at": None if outcome is None else now.isoformat(),
        "effect_state": "not_started" if outcome is None else outcome.effect_state,
        "failure_class": None if outcome is None else outcome.failure_class,
        "result_ref": None if outcome is None else outcome.result_ref,
        "observed_clock_basis": "db_ack" if outcome is None else outcome.observed_clock_basis,
    }


def _claimed_attempt(conn: Connection, job: _Job) -> tuple[str, int, int, datetime]:
    """The job's latest claimed attempt: id, ordinal, fence and start."""
    row = _one(
        conn,
        "SELECT body FROM j1_contract.document WHERE record_type='G4.Attempt'"
        " AND body->>'job_id'=%s AND document_id LIKE '%%#claim'"
        " ORDER BY (body->>'ordinal')::int DESC LIMIT 1",
        job.job_id,
    )
    if row is None:
        raise ExecutionRefusal("attempt_missing", "the job has no claimed attempt")
    body = row[0]
    return (
        body["attempt_id"],
        body["ordinal"],
        body["fence"],
        datetime.fromisoformat(body["started_at"]),
    )


def lock_jobs(conn: Connection, job_ids: Collection[str], context: CurrentContext) -> None:
    """Hold jobs of the caller's scope and tenant exactly as every operation on them does, so
    a head the caller reads afterwards stays current until its transaction ends.

    Locks in the one order: the control scope (share), then every named job's cancellation
    scope, lease scope, job and worker lease. Changes nothing and needs no current control.
    Refused outside an open transaction (``transaction_required``); a missing, hidden or other
    tenant's job is ``job_missing``.
    """
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ExecutionRefusal("transaction_required", "the caller's transaction holds the locks")
    jobs = [_peek_job(conn, job_id, context) for job_id in sorted(set(job_ids))]
    _lock_scope(conn, context.scope_id)
    for scope in sorted({job.cancellation_scope_id for job in jobs}):
        _lock_cancellation(conn, scope)
    for (lease_key,) in _rows(
        conn,
        "SELECT lease_key FROM j1_contract.lease_scope WHERE scope_id=%s AND lease_key=ANY(%s)"
        " ORDER BY scope_id, lease_key",
        context.scope_id,
        [job.lease_key for job in jobs],
    ):
        _lock_lease(conn, context.scope_id, lease_key)
    for (job_id,) in _rows(
        conn,
        "SELECT job_id FROM j1_contract.job WHERE job_id=ANY(%s) ORDER BY job_id",
        [job.job_id for job in jobs],
    ):
        _lock_job(conn, job_id)


# --- admission ---------------------------------------------------------------------------------


def register_job(
    conn: Connection,
    plan: JobPlan,
    authority: RecordAuthority,
    context: CurrentContext,
    results: Mapping[str, DependencyResult] | None = None,
) -> Registration:
    """Admit a logical job into ``waiting`` or ``ready``.

    A root job opens its root ledger and its own new cancellation scope with the approved
    limits; a child shares its parent's root ledger and cancellation scope and is charged one
    ``child_jobs`` unit there. An existing job of the caller's scope and tenant with the same
    effect key and logical fingerprint is returned unchanged; a different fingerprint under the
    key is a conflict. Another tenant's jobs are never consulted (no existence oracle).
    """
    if plan.tenant_id is None:
        # A tenantless document needs the writer-only shared path (AM-02) and its grants,
        # which the operational job owner adds (D-FUND06-3); until then refuse explicitly.
        raise ExecutionRefusal("tenant_required", "tenantless jobs need the shared writer")
    with conn.transaction():
        now = _now(conn)
        _require_control(conn, context, plan.scope_id, plan.tenant_id, now, exclusive=True)
        if plan.deadline_at <= now:
            raise ExecutionRefusal("deadline", "the deadline has passed")
        fingerprint = plan.logical_fingerprint()
        same_key = _one(
            conn,
            "SELECT j.job_id, j.logical_fingerprint, j.state FROM j1_contract.job j"
            " JOIN j1_contract.document d ON d.document_id = j.job_document_id"
            " WHERE j.scope_id=%s AND j.tenant_id=%s AND d.body->>'effect_key'=%s",
            plan.scope_id,
            plan.tenant_id,
            plan.effect_key,
        )
        if same_key is not None:
            if same_key[1] != fingerprint:
                raise ExecutionRefusal("effect_conflict", "same effect key, different request")
            return Registration(same_key[0], same_key[2], created=False)
        known = frozenset(
            row[0]
            for row in _rows(
                conn,
                "SELECT job_id FROM j1_contract.job WHERE job_id = ANY(%s::text[])"
                " AND scope_id=%s AND tenant_id=%s",
                [d.job_id for d in plan.dependencies],
                plan.scope_id,
                plan.tenant_id,
            )
        )
        validate_plan({plan.job_id: plan.dependencies}, known)
        ready = readiness(plan.dependencies, results or {})
        if ready == "blocked_dependency":
            raise ExecutionRefusal("plan_rejected", "a required dependency has failed")
        if not plan.is_root:
            _require_parent(conn, plan)
        cancellation = _admit_cancellation(conn, plan, authority, now)
        _ensure_lease_scope(conn, plan)
        if not plan.is_root:
            _admit_child(conn, plan, cancellation)
        state: JobState = ready
        _x(
            conn,
            "INSERT INTO g2_contract.worker_lease (job_id, scope_id, fence, lease_until, state,"
            " attempts, max_attempts, deadline, next_attempt_at)"
            " VALUES (%s, %s, 1, %s, %s, 0, %s, %s, %s)",
            plan.job_id,
            plan.scope_id,
            plan.created_at,
            WORKER_LEASE_PROJECTION[state],
            max(1, min(G2_MAX_ATTEMPTS, plan.limits.counts["attempts"])),
            plan.deadline_at,
            plan.not_before,
        )
        spec = _document(
            conn, document_identity("jobspec", plan.job_id), "G4.JobSpec", plan.spec(state),
            plan.tenant_id, authority, now,
        )  # fmt: skip
        _x(
            conn,
            "INSERT INTO j1_contract.job (job_id, scope_id, tenant_id, job_document_id,"
            " root_ledger_id, cancellation_scope_id, lease_key, parent_job_id, state,"
            " logical_fingerprint) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            plan.job_id,
            plan.scope_id,
            plan.tenant_id,
            spec,
            plan.budget_ledger_id,
            plan.cancellation_scope_id,
            plan.lease_key,
            plan.parent_job_id,
            state,
            fingerprint,
        )
        if plan.is_root:
            _open_root_ledger(conn, plan, authority, now)
        else:
            ledger = _lock_ledger(conn, plan.budget_ledger_id)
            charge = scoped_ref("child", plan.job_id)
            _store_ledger(conn, ledger.charge(charge, Usage.of(child_jobs=1), now), now)
        return Registration(plan.job_id, state, created=True)


def _admit_cancellation(
    conn: Connection, plan: JobPlan, authority: RecordAuthority, now: datetime
) -> CancellationScope:
    row = _one(
        conn,
        "SELECT 1 FROM j1_contract.cancellation_scope WHERE cancellation_scope_id=%s",
        plan.cancellation_scope_id,
    )
    if row is not None and plan.is_root:
        # A root opens its own cancellation scope: joining an existing one would let a root of
        # another tenant or scope be cancelled with it (ADR-107).
        raise ExecutionRefusal("cancellation_exists", "a root opens a new cancellation scope")
    if row is None:
        if not plan.is_root:
            raise ExecutionRefusal("cancellation_missing", "a child inherits its parent's scope")
        body = {
            "cancellation_scope_id": plan.cancellation_scope_id,
            "generation": 0,
            "cancelled": False,
            "changed_at": now.isoformat(),
            "authority_ref": plan.authority_ref,
        }
        document = _document(
            conn, document_identity("cancellation", plan.cancellation_scope_id, "0"),
            "G4.CancellationScope", body, plan.tenant_id, authority, now,
        )  # fmt: skip
        _x(
            conn,
            "INSERT INTO j1_contract.cancellation_scope VALUES (%s, 0, false, %s)",
            plan.cancellation_scope_id,
            document,
        )
    cancellation = _lock_cancellation(conn, plan.cancellation_scope_id)
    if cancellation.cancelled:
        raise ExecutionRefusal("cancelled", "the cancellation scope is cancelled")
    return cancellation


def _ensure_lease_scope(conn: Connection, plan: JobPlan) -> None:
    _x(
        conn,
        "INSERT INTO j1_contract.lease_scope (scope_id, lease_key, current_job_id, fence,"
        " lease_until, claim_state, cancellation_scope_id, claimed_cancel_generation)"
        " VALUES (%s, %s, NULL, 0, NULL, 'idle', %s, 0) ON CONFLICT DO NOTHING",
        plan.scope_id,
        plan.lease_key,
        plan.cancellation_scope_id,
    )
    _lock_lease(conn, plan.scope_id, plan.lease_key)


def _require_parent(conn: Connection, plan: JobPlan) -> None:
    """Before any lock or insert: the parent is a job of the child's scope and tenant with the
    child's root ledger and cancellation scope. A parent of another tenant or scope gets the same
    answer as a missing one (no existence oracle)."""
    row = _one(
        conn,
        "SELECT root_ledger_id, cancellation_scope_id FROM j1_contract.job"
        " WHERE job_id=%s AND scope_id=%s AND tenant_id=%s",
        plan.parent_job_id,
        plan.scope_id,
        plan.tenant_id,
    )
    if row is None or tuple(row) != (plan.budget_ledger_id, plan.cancellation_scope_id):
        raise ExecutionRefusal(
            "child_mismatch",
            "a child shares its parent's scope, tenant, root ledger and cancellation scope",
        )


def _admit_child(conn: Connection, plan: JobPlan, cancellation: CancellationScope) -> None:
    parent, _ = _lock_job(conn, plan.parent_job_id or "")
    if (
        parent.scope_id,
        parent.tenant_id,
        parent.root_ledger_id,
        parent.cancellation_scope_id,
    ) != (plan.scope_id, plan.tenant_id, plan.budget_ledger_id, cancellation.cancellation_scope_id):
        raise ExecutionRefusal(
            "child_mismatch",
            "a child shares its parent's scope, tenant, root ledger and cancellation scope",
        )
    if parent.state in TERMINAL_STATES:
        raise ExecutionRefusal("child_mismatch", f"a {parent.state} parent admits no child")
    ledger = _lock_ledger(conn, plan.budget_ledger_id)
    if ledger.limits != plan.limits:
        raise ExecutionRefusal("child_mismatch", "a child is bound by its root's approved limits")


def _open_root_ledger(
    conn: Connection, plan: JobPlan, authority: RecordAuthority, now: datetime
) -> None:
    if _one(
        conn, "SELECT 1 FROM j1_contract.root_budget WHERE ledger_id=%s", plan.budget_ledger_id
    ):
        raise ExecutionRefusal("ledger_exists", "a root ledger belongs to one root job")
    limits = _document(
        conn, document_identity("limits", plan.budget_ledger_id), "G4.Limits",
        plan.limits.to_json(), plan.tenant_id, authority, now,
    )  # fmt: skip
    ledger = RootLedger(plan.budget_ledger_id, plan.job_id, plan.limits, opened_at=now)
    stored = ledger.to_json()
    _x(
        conn,
        "INSERT INTO j1_contract.root_budget (ledger_id, root_job_id, approved_limits_id,"
        " cumulative_spent, outstanding_reserved, unknown_reservations, certainty, updated_at)"
        " VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s)",
        plan.budget_ledger_id,
        plan.job_id,
        limits,
        _json(stored["cumulative_spent"]),
        _json(stored["outstanding_reserved"]),
        _json(stored["unknown_reservations"]),
        stored["certainty"],
        now,
    )


def promote(
    conn: Connection,
    job_id: str,
    results: Mapping[str, DependencyResult],
    context: CurrentContext,
) -> JobState:
    """Re-evaluate a waiting job from its dependencies' durable result predicates; its
    admitted ``not_before`` stays its earliest claim time."""
    with conn.transaction():
        now = _now(conn)
        job = _peek_job(conn, job_id, context)
        _lock_scope(conn, job.scope_id)
        job, _ = _lock_job(conn, job_id)
        if job.state != "waiting":
            raise ExecutionRefusal("invalid_transition", "only a waiting job is re-evaluated")
        deps = tuple(Dependency(**d) for d in job.spec["dependencies"])
        state = readiness(deps, results)
        if state == "waiting":
            return state
        if state == "ready":
            _require_control(conn, context, job.scope_id, job.tenant_id, now)
        _set_state(conn, job, state)
        return state


# --- claims, renewal and outcomes ---------------------------------------------------------------


def claim(
    conn: Connection,
    job_id: str,
    attempt_id: str,
    reservation: Usage,
    context: CurrentContext,
    *,
    lease_seconds: int = LEASE_SECONDS,
) -> Claim:
    """Claim a due job: increment the fence and reserve the attempt's worst-case usage in the
    root ledger, durably, before any external work."""
    _text("attempt_id", attempt_id)
    if not isinstance(reservation, Usage) or reservation.counts["attempts"] != 1:
        raise ExecutionRefusal("invalid_budget", "an attempt reserves exactly one attempt")
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
        cancellation = _lock_cancellation(conn, peek.cancellation_scope_id)
        lease = _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, (attempts, max_attempts, deadline, next_attempt_at) = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        if job.state not in CLAIMABLE_STATES:
            raise ExecutionRefusal("not_claimable", f"a {job.state} job cannot be claimed")
        if next_attempt_at is not None and now < next_attempt_at:
            raise ExecutionRefusal("not_due", "the job is not due yet")
        if attempts >= max_attempts:
            raise ExecutionRefusal("budget_exhausted", "the job has no attempt left")
        if _one(
            conn,
            "SELECT 1 FROM j1_contract.document WHERE document_id=%s",
            _attempt_document_id(job, attempt_id, "claim"),
        ):
            raise ExecutionRefusal("attempt_exists", "an attempt identifier is never reused")
        claimed = lease.claim(job_id, now, lease_seconds, deadline, cancellation)
        ledger = ledger.reserve(_reservation(job, attempt_id), reservation, now)
        until = _until(claimed)
        _store_lease(conn, claimed)
        _store_ledger(conn, ledger, now)
        _set_state(
            conn, job, "running", fence=claimed.fence, lease_until=until,
            attempts_delta=1,
        )  # fmt: skip
        ordinal = attempts + 1
        body = _attempt_body(job, attempt_id, ordinal, claimed.fence, now, None, now)
        _attempt_document(conn, job, attempt_id, "claim", body, now)
        return Claim(job_id, attempt_id, claimed.fence, until, ordinal)


def renew(
    conn: Connection,
    job_id: str,
    fence: int,
    context: CurrentContext,
    *,
    lease_seconds: int = LEASE_SECONDS,
) -> datetime:
    """Compare-and-set heartbeat; never past the absolute deadline, never after expiry."""
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
        cancellation = _lock_cancellation(conn, peek.cancellation_scope_id)
        lease = _lock_lease(conn, peek.scope_id, peek.lease_key)
        _, (_, _, deadline, _) = _lock_job(conn, job_id)
        renewed = lease.renew(job_id, fence, now, lease_seconds, deadline, cancellation)
        until = _until(renewed)
        _store_lease(conn, renewed)
        _x(
            conn,
            "UPDATE g2_contract.worker_lease SET lease_until=%s WHERE job_id=%s",
            until,
            job_id,
        )
        _x(
            conn,
            "UPDATE g2_contract.outbox o SET lease_until=%s FROM j1_contract.outbox_binding b"
            " WHERE b.outbox_id=o.outbox_id AND b.executor_job_id=%s AND o.state='leased'",
            until,
            job_id,
        )
        return until


def require_effect_authority(
    conn: Connection, job_id: str, fence: int, context: CurrentContext
) -> EffectAuthority:
    """The effect-boundary guard a writer runs inside its own TX-A/TX-P transaction: current
    control, the current job pointer and fence, an active unexpired lease, an unchanged
    uncancelled generation, a running job before its deadline and an unexpired root ledger.

    Refused outside an open transaction: the locks it takes must hold until the writer commits.
    """
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ExecutionRefusal(
            "transaction_required", "run the guard inside the writer's transaction"
        )
    now = _now(conn)
    peek = _peek_job(conn, job_id, context)
    _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
    cancellation = _lock_cancellation(conn, peek.cancellation_scope_id)
    lease = _lock_lease(conn, peek.scope_id, peek.lease_key)
    job, (_, _, deadline, _) = _lock_job(conn, job_id)
    ledger = _lock_ledger(conn, job.root_ledger_id)
    lease.require_current(job_id, fence, now, cancellation)
    if job.state != "running":
        raise ExecutionRefusal("stale_fence", f"a {job.state} job has no effect authority")
    if now >= deadline or now >= ledger.limits.expires_at:
        raise ExecutionRefusal("deadline", "the deadline or the approved limits expired")
    return EffectAuthority(
        job_id, fence, job.spec["effect_key"], job.logical_fingerprint, cancellation.generation
    )


def finish(
    conn: Connection,
    job_id: str,
    fence: int,
    outcome: AttemptOutcome,
    context: CurrentContext,
    *,
    uniform: Uniform = random.uniform,
) -> JobState:
    """Record the current holder's attempt outcome and decide the next state.

    Success needs current control at the effect boundary; a failure or unknown outcome is always
    recorded (an outage must not lose it). A contradictory outcome is refused. The attempt's
    reservation is settled with its actual usage (its attempt always spent), or kept whole as
    unknown whenever the decision is a reconciliation hold.
    """
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        if outcome.failure_class is None and outcome.effect_state != "handoff_unknown":
            _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
        else:
            _lock_scope(conn, peek.scope_id)
        cancellation = _lock_cancellation(conn, peek.cancellation_scope_id)
        lease = _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, (attempts, max_attempts, deadline, _) = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        lease.require_current(job_id, fence, now, cancellation)
        attempt_id, ordinal, claimed_fence, started = _claimed_attempt(conn, job)
        if (attempt_id, claimed_fence) != (outcome.attempt_id, fence):
            raise ExecutionRefusal("stale_fence", "the outcome is for another attempt")
        nxt = decide(
            outcome.effect_state,
            outcome.failure_class,
            attempts_used=attempts,
            max_attempts=max_attempts,
            now=now,
            deadline_at=deadline,
            retry_after_seconds=outcome.retry_after_seconds,
            uniform=uniform,
        )
        state = nxt.state
        # A hold keeps the whole reservation unknown until a lookup settles it.
        effect = "handoff_unknown" if state == "reconciliation_hold" else outcome.effect_state
        ledger = ledger.settle(_reservation(job, attempt_id), effect, outcome.actual, now)
        if state == "retry_wait" and ledger.state(now) == "exhausted":
            state = "dead_letter"
        _store_ledger(conn, ledger, now)
        _store_lease(conn, lease.release(job_id, fence))
        _set_state(
            conn, job, state, next_attempt_at=nxt.next_attempt_at if state == "retry_wait" else None
        )
        body = _attempt_body(job, attempt_id, ordinal, fence, started, outcome, now)
        _attempt_document(conn, job, attempt_id, "outcome", body, now)
        return state


# --- cancellation, expiry and reconciliation ----------------------------------------------------


def cancel(
    conn: Connection,
    cancellation_scope_id: str,
    authority_ref: str,
    context: CurrentContext,
) -> Cancellation:
    """Cancel a scope: increment its generation, revoke its active leases (fence + 1), cancel its
    unstarted jobs and ask its running jobs to stop. Completed effects stay completed; jobs in a
    hold keep their hold. Cancellation never needs current control, but acts only on a
    cancellation scope whose jobs are all of the caller's scope and tenant (another one is
    answered as missing)."""
    _text("cancellation_scope_id", cancellation_scope_id)
    _text("authority_ref", authority_ref)
    with conn.transaction():
        owners = _rows(
            conn,
            "SELECT DISTINCT scope_id, tenant_id FROM j1_contract.job"
            " WHERE cancellation_scope_id=%s ORDER BY scope_id, tenant_id",
            cancellation_scope_id,
        )
        if [tuple(row) for row in owners] != [(context.scope_id, context.tenant_id)]:
            raise ExecutionRefusal("cancellation_missing", "no such cancellation scope")
        _lock_scope(conn, context.scope_id)
        now = _now(conn)
        current = _lock_cancellation(conn, cancellation_scope_id)
        cancelled = current.cancel()
        auth = _one(
            conn,
            "SELECT d.tenant_id, d.policy_binding_id, d.retention_disposition_id"
            " FROM j1_contract.cancellation_scope c JOIN j1_contract.document d"
            " ON d.document_id = c.authority_id WHERE c.cancellation_scope_id=%s",
            cancellation_scope_id,
        )
        if auth is None or auth[0] != context.tenant_id:
            raise ExecutionRefusal("cancellation_missing", "no such cancellation scope")
        body = {
            "cancellation_scope_id": cancellation_scope_id,
            "generation": cancelled.generation,
            "cancelled": True,
            "changed_at": now.isoformat(),
            "authority_ref": authority_ref,
        }
        # Every row the act changes (leases, jobs, their outbox effects) is locked before the
        # document, whose foreign keys share-lock the records it cites: an act holding those rows
        # and waiting for the records cannot deadlock with it.
        active = _rows(
            conn,
            "SELECT scope_id, lease_key FROM j1_contract.lease_scope"
            " WHERE cancellation_scope_id=%s AND claim_state='active'"
            " ORDER BY scope_id, lease_key FOR UPDATE",
            cancellation_scope_id,
        )
        leases = [_lock_lease(conn, scope_id, lease_key) for scope_id, lease_key in active]
        members = _rows(
            conn,
            "SELECT job_id FROM j1_contract.job WHERE cancellation_scope_id=%s ORDER BY job_id",
            cancellation_scope_id,
        )
        for (job_id,) in members:
            _lock_job(conn, job_id)
        _rows(  # every member's outbox effects: those _set_state locks below, and a few more
            conn,
            "SELECT o.outbox_id FROM j1_contract.outbox_binding b JOIN g2_contract.outbox o"
            " ON o.outbox_id = b.outbox_id WHERE b.executor_job_id = ANY(%s) ORDER BY o.outbox_id"
            " FOR UPDATE OF o",
            [job_id for (job_id,) in members],
        )
        document = _document(
            conn,
            document_identity("cancellation", cancellation_scope_id, str(cancelled.generation)),
            "G4.CancellationScope", body, auth[0], RecordAuthority(auth[1], auth[2]), now,
        )  # fmt: skip
        _x(
            conn,
            "UPDATE j1_contract.cancellation_scope SET generation=%s, cancelled=true,"
            " authority_id=%s WHERE cancellation_scope_id=%s",
            cancelled.generation,
            document,
            cancellation_scope_id,
        )
        for lease in leases:
            _store_lease(conn, lease.revoke())
        done: list[str] = []
        stopping: list[str] = []
        for (job_id,) in members:
            job, _ = _lock_job(conn, job_id)
            if job.state in ("waiting", "ready", "retry_wait"):
                _set_state(conn, job, "cancelled")
                done.append(job_id)
            elif job.state == "running":
                _set_state(conn, job, "cancel_requested")
                stopping.append(job_id)
        return Cancellation(cancelled.generation, tuple(done), tuple(stopping))


def complete_cancellation(
    conn: Connection, job_id: str, fence: int, outcome: AttemptOutcome, context: CurrentContext
) -> JobState:
    """Record the stopped attempt (claimed at ``fence``) of a ``cancel_requested`` job.

    A known absent effect is ``cancelled``. Anything else, including a reported completed effect,
    holds for reconciliation with the attempt's whole reservation kept unknown: the stopped
    holder's word is not success, which follows only from a currently authorized lookup
    (``reconcile``; operator decision B57, ADR-107). Never needs current control.
    """
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _lock_scope(conn, peek.scope_id)
        _lock_cancellation(conn, peek.cancellation_scope_id)
        _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, _ = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        if job.state != "cancel_requested":
            raise ExecutionRefusal("invalid_transition", "the job is not stopping")
        attempt_id, ordinal, claimed_fence, started = _claimed_attempt(conn, job)
        if (attempt_id, claimed_fence) != (outcome.attempt_id, fence):
            raise ExecutionRefusal("stale_fence", "the outcome is for another attempt")
        require_consistent(outcome.effect_state, outcome.failure_class)
        state: JobState
        if outcome.effect_state in ("not_started", "known_no_effect"):
            effect: EffectState = "known_no_effect"
            state = "cancelled"
        else:
            effect, state = "handoff_unknown", "reconciliation_hold"
        ledger = ledger.settle(_reservation(job, attempt_id), effect, outcome.actual, now)
        _store_ledger(conn, ledger, now)
        _set_state(conn, job, state)
        body = _attempt_body(job, attempt_id, ordinal, fence, started, outcome, now)
        _attempt_document(conn, job, attempt_id, "outcome", body, now)
        return state


def reclaim(conn: Connection, job_id: str, context: CurrentContext) -> JobState:
    """Take back an expired running claim: the fence increments first, the attempt's reservation
    is kept whole as unknown and the job holds for reconciliation. Never needs current control;
    acts only on the caller's scope and tenant."""
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _lock_scope(conn, peek.scope_id)
        _lock_cancellation(conn, peek.cancellation_scope_id)
        lease = _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, _ = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        if job.state != "running" or lease.current_job_id != job_id:
            raise ExecutionRefusal("not_claimed", "the job holds no claim")
        reclaimed = lease.reclaim(now)
        attempt_id, ordinal, fence, started = _claimed_attempt(conn, job)
        ledger = ledger.settle(_reservation(job, attempt_id), "handoff_unknown", None, now)
        _store_lease(conn, reclaimed)
        _store_ledger(conn, ledger, now)
        _set_state(conn, job, "reconciliation_hold", fence=reclaimed.fence)
        unknown = AttemptOutcome(attempt_id, "handoff_unknown", "unknown_effect", None, None)
        body = _attempt_body(job, attempt_id, ordinal, fence, started, unknown, now)
        body["observed_clock_basis"] = "unknown"
        _attempt_document(conn, job, attempt_id, "reclaimed", body, now)
        return "reconciliation_hold"


Finding = Literal["absent", "completed", "unknown"]
FINDINGS: tuple[Finding, ...] = ("absent", "completed", "unknown")


def reconcile(
    conn: Connection,
    job_id: str,
    finding: Finding,
    *,
    lookup_id: str,
    lookup: Usage | ChargedLookup,
    actual: Usage | None,
    context: CurrentContext,
    uniform: Uniform = random.uniform,
    expected_attempt_id: str | None = None,
) -> JobState:
    """Settle a held job from an authorized lookup of the same effect key.

    Each lookup charges at least one ``requests`` unit to the root ledger first, so lookups are
    finite: with no reconciliation budget left the job stays an owned hold
    (``reconciliation_exhausted``). Lookup identifiers are not deduplicated: a repeated
    ``lookup_id`` is a new lookup and is charged again (never free). ``unknown`` keeps the hold,
    ``completed`` returns the prior effect as success (also in a cancelled scope: accepted truth
    is never rewritten), ``absent`` is ``cancelled`` in a cancelled scope and otherwise retries
    only when attempts, time and budget remain, else stops as a dead letter. A lookup reserved
    by ``reserve_lookup`` is settled, not charged twice, and one ``charge_lookup`` already charged
    (``ChargedLookup``) is not charged again; ``expected_attempt_id`` refuses
    (``attempt_changed``) a finding about an attempt that is no longer the held one.
    """
    _text("lookup_id", lookup_id)
    if finding not in FINDINGS:
        raise ExecutionRefusal("invalid_outcome", f"unknown finding {finding!r}")
    if isinstance(lookup, ChargedLookup):
        if lookup != ChargedLookup(job_id, lookup_id):
            raise ExecutionRefusal("invalid_budget", "another lookup was charged")
    elif not isinstance(lookup, Usage) or lookup.counts["requests"] < 1:
        raise ExecutionRefusal("invalid_budget", "a lookup charges at least one request")
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
        cancellation = _lock_cancellation(conn, peek.cancellation_scope_id)
        _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, (attempts, max_attempts, deadline, _) = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        if job.state != "reconciliation_hold":
            raise ExecutionRefusal("invalid_transition", "the job is not held for reconciliation")
        held = _claimed_attempt(conn, job)[0]
        if expected_attempt_id is not None and held != expected_attempt_id:
            raise ExecutionRefusal("attempt_changed", "the finding is about another attempt")
        reserved = _reservation(job, held)
        if reserved not in ledger.unknown:
            raise ExecutionRefusal("reservation_missing", "the held attempt is not unresolved")
        if (
            isinstance(lookup, ChargedLookup)
            and scoped_ref("lookup", job.job_id, lookup_id) in ledger.reservations
        ):  # reserved and still open: charge_lookup never charged it
            raise ExecutionRefusal("invalid_budget", "the lookup is not charged")
        if isinstance(lookup, Usage):
            try:
                charge = scoped_ref("lookup", job.job_id, lookup_id)
                if charge not in ledger.reservations:
                    ledger = ledger.reserve(charge, lookup, now)
                ledger = ledger.settle(charge, "committed", ledger.reservations[charge], now)
            except ExecutionRefusal as refusal:
                raise ExecutionRefusal("reconciliation_exhausted", refusal.detail) from None
        state: JobState
        due = None
        if finding == "unknown":
            _store_ledger(conn, ledger, now)
            return "reconciliation_hold"
        if finding == "completed":
            ledger = ledger.settle(reserved, "observed_complete", actual, now)
            state = "succeeded"
        elif cancellation.cancelled:
            ledger = ledger.settle(reserved, "known_no_effect", actual, now)
            state = "cancelled"
        else:
            ledger = ledger.settle(reserved, "known_no_effect", actual, now)
            nxt = decide(
                "known_no_effect", "transient", attempts_used=attempts,
                max_attempts=max_attempts, now=now, deadline_at=deadline,
                retry_after_seconds=None, uniform=uniform,
            )  # fmt: skip
            state, due = nxt.state, nxt.next_attempt_at
            if state == "retry_wait" and ledger.state(now) == "exhausted":
                state, due = "dead_letter", None
        _store_ledger(conn, ledger, now)
        _set_state(conn, job, state, next_attempt_at=due)
        return state


def settles_held(
    ledger: RootLedger, job_id: str, attempt_id: str, finding: str, actual: object
) -> bool:
    """Whether ``reconcile`` can settle the held attempt ``attempt_id`` of ``job_id`` from this
    finding in ``ledger``: ``completed`` and ``absent`` need the effect owner's actual use as an
    exact ``Usage`` of known cash within the attempt's outstanding reservation; ``unknown``, or
    anything else, settles nothing (the hold stays). A pure check: changes nothing and proves
    nothing about the finding itself, which is the effect owner's word."""
    if finding not in ("absent", "completed"):
        return False
    return ledger.can_settle(_attempt_reservation(job_id, attempt_id), actual)


def reserve_lookup(
    conn: Connection,
    job_id: str,
    *,
    lookup_id: str,
    lookup: Usage,
    context: CurrentContext,
    past_limit: bool = False,
) -> str:
    """Reserve one reconciliation lookup of a held job in its root ledger, durably and before the
    external lookup; returns the held attempt. The reservation is listed as unknown from the start
    (nothing shows whether the lookup ran until it is charged), so one its caller never charges is
    never a silent reservation and lookups are finite (G4-JOB-27); ``charge_lookup`` with the same
    ``lookup_id`` charges it, whatever the lookup answered.

    ``past_limit`` (an operator's reconcile command, decision B70, ADR-128 §2): the lookup is
    reserved even past the root's counted limits (``RootLedger.reserve_past_limit``), the excess
    recorded as the ledger's ``past_limit``; approval expiry, wall time, the outstanding bound and
    cash still refuse (``reconciliation_exhausted``). No other act spends past a limit."""
    _text("lookup_id", lookup_id)
    if not isinstance(lookup, Usage) or lookup.counts["requests"] < 1:
        raise ExecutionRefusal("invalid_budget", "a lookup charges at least one request")
    with conn.transaction():
        now = _now(conn)
        peek = _peek_job(conn, job_id, context)
        _require_control(conn, context, peek.scope_id, peek.tenant_id, now)
        _lock_cancellation(conn, peek.cancellation_scope_id)
        _lock_lease(conn, peek.scope_id, peek.lease_key)
        job, _ = _lock_job(conn, job_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        if job.state != "reconciliation_hold":
            raise ExecutionRefusal("invalid_transition", "the job is not held for reconciliation")
        charge = scoped_ref("lookup", job.job_id, lookup_id)
        try:
            if past_limit is True:
                ledger = ledger.reserve_past_limit(charge, lookup, now)
            else:
                ledger = ledger.reserve(charge, lookup, now)
        except ExecutionRefusal as refusal:
            raise ExecutionRefusal("reconciliation_exhausted", refusal.detail) from None
        _store_ledger(conn, ledger.settle(charge, "handoff_unknown", None, now), now)
        return _claimed_attempt(conn, job)[0]


def charge_lookup(
    conn: Connection, job_id: str, lookup_id: str, context: CurrentContext
) -> ChargedLookup:
    """Charge the lookup ``reserve_lookup`` reserved, once it ran: the whole reservation is spent
    whatever it found, in whatever state the job is now, so a finding that can no longer settle
    anything leaves no reservation behind. Recording what happened never needs current control
    (as a failed attempt's outcome); it acts only on the caller's scope and tenant and refuses
    (``reservation_missing``) a lookup that is not reserved."""
    _text("lookup_id", lookup_id)
    with conn.transaction():
        now = _now(conn)
        job = _peek_job(conn, job_id, context)
        _lock_scope(conn, job.scope_id)
        ledger = _lock_ledger(conn, job.root_ledger_id)
        charge = scoped_ref("lookup", job.job_id, lookup_id)
        if charge not in ledger.reservations:
            raise ExecutionRefusal("reservation_missing", "the lookup is not reserved")
        ledger = ledger.settle(charge, "committed", ledger.reservations[charge], now)
        _store_ledger(conn, ledger, now)
        return ChargedLookup(job.job_id, lookup_id)


def require_root_capacity(conn: Connection, ledger_id: str, scope_id: str) -> None:
    """The restrictive budget read of the current-control protocol (ADR-110 §4): inside the
    caller's open transaction, after its control-scope row lock, lock the root ledger for share
    and refuse unless it exists, its root job belongs to ``scope_id`` and the minimum next
    reservation would be admitted now (``budget_root_absent``, ``budget_root_scope``,
    ``budget_exhausted``).

    It needs no current control (the controller calls it while the scope is denied) and changes
    nothing: it is the same ledger every reservation uses, never a second budget authority.
    """
    _text("ledger_id", ledger_id)
    _text("scope_id", scope_id)
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ExecutionRefusal("transaction_required", "the caller's transaction holds the locks")
    row = _one(
        conn,
        "SELECT j.scope_id FROM j1_contract.root_budget b"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id WHERE b.ledger_id=%s"
        " FOR SHARE OF b",
        ledger_id,
    )
    if row is None:
        raise ExecutionRefusal("budget_root_absent", "no such root ledger")
    if row[0] != scope_id:
        raise ExecutionRefusal("budget_root_scope", "the root ledger belongs to another scope")
    if _lock_ledger(conn, ledger_id, lock=False).state(_now(conn)) != "admitted":
        raise ExecutionRefusal("budget_exhausted", "the root ledger has no remaining capacity")


def require_root_claim(conn: Connection, ledger_id: str, scope_id: str, claim: Claim) -> None:
    """The current-control protocol's job guard (ADR-113 §2): inside the caller's open
    transaction, after its control-scope row lock, prove that ``claim`` is still the actual
    current claim of the root ledger's own root job and that the root still has capacity.

    It locks, for share and in the kernel's order (cancellation scope → lease scope → job →
    root ledger), and refuses unless the ledger's root job is ``claim.job_id`` in ``scope_id``
    (``budget_root_job``), the lease names that job with ``claim.fence``, is active, unexpired
    and on an unchanged uncancelled generation (``stale_fence``, ``lease_expired``,
    ``cancelled``), the job is ``running`` before its deadline (``stale_fence``, ``deadline``),
    the claim's attempt reservation is still outstanding in the ledger (``reservation_absent``)
    and the minimum next reservation would be admitted (``require_root_capacity``). It needs no
    current control (the controller runs it while the scope is denied) and changes nothing.
    """
    if type(claim) is not Claim:
        raise ExecutionRefusal("invalid_claim", "the guard takes the kernel's own claim")
    _text("ledger_id", ledger_id)
    _text("scope_id", scope_id)
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ExecutionRefusal("transaction_required", "the caller's transaction holds the locks")
    peek = _one(
        conn,
        _JOB + " JOIN j1_contract.root_budget b ON b.root_job_id = j.job_id WHERE b.ledger_id=%s",
        ledger_id,
    )
    if peek is None:
        raise ExecutionRefusal("budget_root_absent", "no such root ledger")
    job = _job_of(peek)
    if job.scope_id != scope_id:
        raise ExecutionRefusal("budget_root_scope", "the root ledger belongs to another scope")
    if job.job_id != claim.job_id:
        raise ExecutionRefusal("budget_root_job", "the claim is not the root ledger's root job")
    now = _now(conn)
    row = _one(
        conn,
        "SELECT generation, cancelled FROM j1_contract.cancellation_scope"
        " WHERE cancellation_scope_id=%s FOR SHARE",
        job.cancellation_scope_id,
    )
    if row is None:
        raise ExecutionRefusal("cancellation_missing", "no such cancellation scope")
    cancellation = CancellationScope(job.cancellation_scope_id, row[0], row[1])
    row = _one(
        conn,
        "SELECT current_job_id, fence, lease_until, claim_state, cancellation_scope_id,"
        " claimed_cancel_generation FROM j1_contract.lease_scope"
        " WHERE scope_id=%s AND lease_key=%s FOR SHARE",
        job.scope_id,
        job.lease_key,
    )
    if row is None:
        raise ExecutionRefusal("lease_missing", "no such lease scope")
    LeaseScope(job.scope_id, job.lease_key, *row).require_current(
        claim.job_id, claim.fence, now, cancellation
    )
    state = _one(
        conn,
        "SELECT j.state, w.deadline FROM j1_contract.job j JOIN g2_contract.worker_lease w"
        " ON w.job_id = j.job_id WHERE j.job_id=%s FOR SHARE OF j, w",
        claim.job_id,
    )
    if state is None or state[0] != "running":
        raise ExecutionRefusal("stale_fence", "the root job is not running")
    ledger = _lock_ledger(conn, ledger_id, lock=False)
    if now >= state[1] or now >= ledger.limits.expires_at:
        raise ExecutionRefusal("deadline", "the deadline or the approved limits expired")
    if _reservation(job, claim.attempt_id) not in ledger.reservations:
        raise ExecutionRefusal("reservation_absent", "the claim's reservation was released")
    require_root_capacity(conn, ledger_id, scope_id)


def root_budget_state(
    conn: Connection, ledger_id: str, context: CurrentContext
) -> RootState | Literal["absent"] | None:
    """The budget-root answer a command of the context's tenant and scope needs, in the shape of
    ADMIN01B's ``CommandProvider.budget_root``: ``admitted``, ``exhausted``, ``absent`` or
    ``None`` (current control unavailable: the command layer answers 503).

    A root of another tenant or scope is ``absent``: its existence is not disclosed. The answer
    is read-only and takes no row lock on the ledger.
    """
    _text("ledger_id", ledger_id)
    with conn.transaction():
        now = _now(conn)
        try:
            _require_control(conn, context, context.scope_id, context.tenant_id, now)
        except ExecutionRefusal:
            return None
        row = _one(
            conn,
            "SELECT j.scope_id, j.tenant_id FROM j1_contract.root_budget b"
            " JOIN j1_contract.job j ON j.job_id = b.root_job_id WHERE b.ledger_id=%s",
            ledger_id,
        )
        if row is None or not context.acts_for(row[0], row[1]):
            return "absent"
        return _lock_ledger(conn, ledger_id, lock=False).state(now)
