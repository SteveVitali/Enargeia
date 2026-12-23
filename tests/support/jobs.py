"""Job-owner test support: the execution kernel mounted over an isolated PostgreSQL database.

``JobsWorld`` holds one committed core-contract installation (``CoreContractRows`` seeds tenant
``t1``, the F1 policy and F6 retention records), a fresh available control scope per world, the
``JobsOwner`` over a ``JobStore`` with the fixture witness (``AvailableWitness``, or a real
``ReleaseGate`` a test passes), the fixture command provider and the one ``JobWorker`` with a
scripted handler and reconciler. Jobs are admitted through the kernel's ``register_job`` as a
producer owner would; ``adopt`` records a ``J1.BudgetDecision`` standing in for the appointed
budget owner's act (synthetic; no human decision is claimed).
Every value is synthetic; nothing here is runtime, staging or human evidence.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.control import CurrentControl
from engine.execution import (
    Appointment,
    AttemptOutcome,
    Claim,
    JobPlan,
    JobView,
    LedgerView,
    Limits,
    RecordAuthority,
    Usage,
    register_job,
)
from engine.scheduling import Heartbeat, JobWorker
from engine.security import SecurityContext
from engine.workbench import GrantScope, catalog
from engine.workbench.commands import (
    Absence,
    BudgetRootState,
    CommandRegistry,
    Namespace,
    PathParameter,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.jobs import JOBS_PURPOSE, JobsOwner, JobStore, Lookup, OriginRecord

from .database.contract_rows import CoreContractRows
from .execution import AvailableWitness, limits, plan
from .execution import context as kernel_context
from .postgres import Connection, CoreContractDb, PgCluster

REALM = "synthetic"
BUDGET_OWNER = "principal-budget-owner"
JOB_OPERATIONS = frozenset(
    {
        "e201_precondition_read",
        "e201_ops_1",
        "e201_ops_2",
        *(f"arch_c11_{n}" for n in range(1, 11)),
        *(f"arch_c12_{n}" for n in range(1, 6)),
        *(f"c201_ui10_{n}" for n in range(1, 5)),
        *(f"c201_ui16_{n}" for n in range(1, 8)),
    }
)
JOB_PERMISSIONS = frozenset(
    {
        "engine.commands.inspect",
        "engine.operations.lookup",
        "engine.operations.read",
        "engine.operations.plan",
        "engine.operations.control",
        "engine.operations.review",
        "engine.operations.assign",
        "engine.operations.pause",
        "engine.operations.resume",
        "engine.operations.cancel",
        "engine.operations.retry",
        "engine.operations.reconcile",
    }
)


def jobs_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, **changes: Any
) -> GrantScope:
    scope = GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=JOBS_PURPOSE,
        operations=JOB_OPERATIONS,
        permissions=JOB_PERMISSIONS,
        policy_epoch="7",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


class JobsProvider:
    """The injected ``CommandProvider``: fixture grants and control generation; the target heads
    and budget roots are the real job owner's (the kernel's ``root_budget_state``)."""

    realm = REALM

    @property
    def complete_readiness(self) -> object | None:
        return None

    def __init__(self, grant: GrantScope, owner: JobsOwner) -> None:
        self.grant = grant
        self.owner = owner
        self.generation = 0

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if (context.principal_id, purpose) != (self.grant.principal_id, self.grant.purpose):
            return None
        return self.grant

    def control_generation(self, tenant_id: str, now: datetime) -> int:
        return self.generation

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return self.owner.target_head(operation_id, path_parameters, scope)

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.owner.budget_root(scope, budget_root_id)

    def reconcile_absence(
        self, namespace: Namespace, fingerprint: str, now: datetime
    ) -> Absence | None:
        return None

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        return "available"

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        return None


@dataclass
class ScriptedHandler:
    """A fixture job kind: each job's attempts follow ``script[job_id]`` (default ``complete``).

    ``complete``: a committed effect; ``transient``: known no effect, retried (``throttled``:
    with a ten-minute Retry-After); ``unknown``: a
    lost hand-off; ``raise``: the handler fails (the worker records an unknown effect);
    ``block``: wait on ``release`` (heartbeating every ``beat`` seconds) then complete.
    """

    script: dict[str, list[str]] = field(default_factory=dict)
    release: threading.Event = field(default_factory=threading.Event)
    started: threading.Event = field(default_factory=threading.Event)
    beat: float = 0.2
    runs: list[tuple[str, str, int]] = field(default_factory=list)

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1, requests=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Heartbeat) -> AttemptOutcome:
        steps = self.script.get(job.job_id) or ["complete"]
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        self.runs.append((job.job_id, claim.attempt_id, claim.fence))
        used = Usage.of(attempts=1, requests=1)
        if step == "block":
            self.started.set()
            while not self.release.wait(self.beat):
                heartbeat()
            step = "complete"
        if step == "raise":
            raise RuntimeError("fixture handler failure")
        if step == "transient":
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "transient", used)
        if step == "throttled":  # a transient failure whose source asked to wait ten minutes
            return AttemptOutcome(
                claim.attempt_id, "known_no_effect", "transient", used, retry_after_seconds=600
            )
        if step == "unknown":
            return AttemptOutcome(claim.attempt_id, "handoff_unknown", "unknown_effect", None)
        return AttemptOutcome(
            claim.attempt_id, "committed", None, used, result_ref=f"result-{job.job_id}"
        )


@dataclass
class ScriptedReconciler:
    """The fixture effect owner's lookup: ``findings[job_id]`` (default ``absent``)."""

    findings: dict[str, str] = field(default_factory=dict)
    lookups: list[str] = field(default_factory=list)

    def lookup(self, job: JobView) -> Lookup:
        self.lookups.append(job.job_id)
        finding = self.findings.get(job.job_id, "absent")
        actual = Usage.of(attempts=1, requests=1) if finding != "unknown" else None
        return Lookup(finding, actual)  # type: ignore[arg-type]


@dataclass
class FixtureEvidence:
    """A fixture source-gate owner: ``gate`` is the root's current source gate (``None``: none)
    and ``required`` the current independent reviews a decision needs. ``asked`` runs while the
    act holds the root, before the gate is answered."""

    gate: str | None = "source-gate:fixture"
    required: tuple[Ref, ...] = ()
    asked: Callable[[], None] | None = None

    def source_gate(self, grant: GrantScope, root: LedgerView) -> str | None:
        if self.asked is not None:
            self.asked()
        return self.gate

    def reviews(self, grant: GrantScope, root: LedgerView, refs: tuple[Ref, ...]) -> bool | None:
        return refs == self.required


@dataclass
class FixtureOrigins:
    """A fixture acquisition owner's origins (``None``: unanswered)."""

    records: tuple[OriginRecord, ...] | None = ()

    def origins(self, grant: GrantScope) -> tuple[OriginRecord, ...] | None:
        return self.records


@dataclass
class FixtureReferences:
    """A fixture resolver: exactly the ``(role, ref)`` pairs of ``known`` exist (``None``:
    unanswered)."""

    known: set[tuple[str, Ref]] | None = field(default_factory=set)

    def resolve(self, grant: GrantScope, role: str, ref: Ref) -> bool | None:
        return None if self.known is None else (role, ref) in self.known


def origin_record(world_scope: str, tenant_id: str, name: str, **changes: Any) -> OriginRecord:
    """A complete synthetic origin of ``world_scope`` named ``name``."""
    record = OriginRecord(
        origin_ref=Ref("urn:test:origins", "Origin", name, "1", "a" * 64),
        policy_ref=Ref("urn:test:origins", "RatePolicy", f"policy-{name}", "3", "b" * 64),
        tenant_id=tenant_id,
        scope_id=world_scope,
        lease_keys=(f"lease-{name}",),
        lifecycle="active",
        observed_at=datetime(2026, 11, 12, 12, 0, tzinfo=UTC),
        requests_in_window=4,
        window_seconds=60,
        remaining_requests=None,
        retry_after=None,
        capacity=None,
        unknown_codes=("remaining_requests_unknown",),
    )
    return replace(record, **changes)


Witness = Callable[[Connection, str], CurrentControl]


def decision_id(ledger_id: str, revision: int) -> str:
    """The fixture budget decision's document identity (a synthetic stand-in)."""
    return f"fixture-budget-decision:{ledger_id}:{revision}"


def decision_body(
    ledger_id: str, approved: Limits, scope_id: str, revision: int = 0, **changes: Any
) -> dict[str, Any]:
    """A complete fixture ``J1.BudgetDecision`` body restating the root's approved limits (a root
    with no approved cash is restated as a zero USD cap: no paid use)."""
    currency = approved.cash_currency or "USD"
    cash = {"limit": approved.cash_minor_units or 0, "spent": 0, "reserved": 0, "next": 0}
    counts = (("request", "requests", 1), ("review_seconds", "review_seconds", 0))
    return {
        "root_budget_id": ledger_id,
        "current_root_budget_id": ledger_id,
        "revision": revision,
        "authority_ref": BUDGET_OWNER,
        "scope_ref": scope_id,
        "expires_at": "2999-01-01T00:00:00+00:00",
        "source_gate_ref": "source-gate:fixture",
        "limits_ref": f"limits:{ledger_id}",
        "cash_currency": currency,
        **{
            f"cash_{part}": {"value": value, "currency": currency, "unit": "minor_currency"}
            for part, value in cash.items()
        },
        **{
            f"{name}_{part}": value
            for name, dimension, following in counts
            for part, value in (
                ("limit", approved.counts[dimension]),
                ("spent", 0),
                ("reserved", 0),
                ("next", following),
            )
        },
        **changes,
    }


def budget_member(
    conn: Connection,
    principal_id: str,
    tenant_id: str,
    authority: RecordAuthority,
    *,
    state: str = "active",
) -> None:
    """``principal_id`` as an active principal with a ``state`` membership in ``tenant_id``
    (synthetic G3 rows written on ``conn``, which must see the tenant's rows; idempotent:
    principals are shared by the worlds of one database). No commit."""
    found = conn.execute(
        "SELECT 1 FROM j1_contract.membership WHERE principal_id=%s AND tenant_id=%s",
        (principal_id, tenant_id),
    ).fetchone()
    if found is not None:
        conn.execute(
            "UPDATE j1_contract.membership SET state=%s WHERE principal_id=%s AND tenant_id=%s",
            (state, principal_id, tenant_id),
        )
        return
    rows = CoreContractRows(conn, integrated=True, seed=False)

    def document(document_id: str, record_type: str, body: dict[str, Any]) -> str:
        return rows.document(
            document_id,
            record_type,
            body,
            tenant_id=tenant_id,
            policy=authority.policy_binding_id,
            retention=authority.retention_disposition_id,
        )

    known = conn.execute(
        "SELECT 1 FROM j1_contract.principal WHERE principal_id=%s", (principal_id,)
    ).fetchone()
    if known is None:
        mailbox = f"budget-mailbox-{principal_id}"
        body = {"principal_id": principal_id, "security_generation": 0, "state": "active",
                "verified_email_ref": mailbox}  # fmt: skip
        principal = document(f"budget-principal-{principal_id}", "G3.Principal", body)
        proof = document(
            f"budget-mailbox-{principal_id}",
            "J1.MailboxVerification",
            {"principal_id": principal_id, "mailbox_ref": mailbox,
             "method": "single_use_mailbox_challenge"},
        )  # fmt: skip
        conn.execute(
            "INSERT INTO j1_contract.principal VALUES (%s, %s, 0, 'active', %s)",
            (principal_id, principal, proof),
        )
    membership = f"budget-membership-{principal_id}-{tenant_id}"
    conn.execute(
        "INSERT INTO j1_contract.membership VALUES (%s, %s, %s, 'tenant_owner', %s, 0, %s)",
        (membership, principal_id, tenant_id, state,
         document(f"{membership}-doc", "G3.Membership", {"id": membership})),
    )  # fmt: skip


@dataclass
class JobsWorld:
    """One job owner and worker over a fresh control scope of a committed database."""

    cluster: PgCluster
    db: CoreContractDb
    scope_id: str
    tenant_id: str
    authority: RecordAuthority
    handler: ScriptedHandler
    reconciler: ScriptedReconciler
    owner: JobsOwner
    worker: JobWorker
    uid: str = field(default_factory=lambda: secrets.token_hex(4))

    def connect(self) -> Connection:
        return self.cluster.connect(self.db.name, role=self.db.migrator)

    @contextmanager
    def admin(self) -> Iterator[Connection]:
        """A committed-write connection as the installation owner, in tenant ``t1``."""
        conn = self.connect()
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (self.tenant_id,))
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def admit(
        self,
        job_id: str,
        *,
        parent: str | None = None,
        changes: Mapping[str, Any] | None = None,
        **counts: Any,
    ) -> JobPlan:
        """Register a job through the kernel, as its producer owner would (committed). A root's
        limits name its revision-0 budget decision as their adoption evidence (``adopt``);
        ``changes`` replace fields of the plan."""
        ledger = f"ledger-{parent or job_id}"
        approved = replace(limits(**counts), adoption_ref=decision_id(ledger, 0))
        job = plan(
            job_id,
            scope_id=self.scope_id,
            tenant_id=self.tenant_id,
            lease_key=f"lease-{job_id}",
            parent=parent,
            ledger_id=ledger,
            approved=approved,
            cancellation=f"cancel-{parent or job_id}",
        )
        job = replace(job, **(changes or {}))
        with self.admin() as conn:
            register_job(conn, job, self.authority, self.context(conn))
        return job

    def context(self, conn: Connection) -> Any:
        return kernel_context(self.scope_id, tenant_id=self.tenant_id)

    def appointed(self, *principals: str) -> frozenset[Appointment]:
        """Synthetic appointments of ``principals`` as budget owners of this world's tenant."""
        return frozenset(Appointment(self.tenant_id, p) for p in principals)

    def member(self, principal_id: str, *, state: str = "active") -> str:
        """``principal_id`` as an active principal with a ``state`` membership in this world's
        tenant (``budget_member``). A budget owner's decisions adopt only as such a member."""
        with self.admin() as conn:
            budget_member(conn, principal_id, self.tenant_id, self.authority, state=state)
        return principal_id

    def adopt(
        self,
        ledger_id: str,
        *,
        authority: str = BUDGET_OWNER,
        expires: str = "1 day",
        expires_at: str | None = None,
        limits_ref: str | None = None,
        revision: int = 0,
        **changes: Any,
    ) -> str:
        """Record a ``J1.BudgetDecision`` for ``ledger_id`` restating its approved limits (a
        synthetic stand-in for the appointed budget owner's decision; its authority is made an
        active member of the tenant first); ``changes`` replace members of its body."""
        document_id = decision_id(ledger_id, revision)
        self.member(authority)
        with self.admin() as conn:
            rows = CoreContractRows(conn, integrated=True, seed=False)
            found = conn.execute(
                f"SELECT (clock_timestamp() + interval '{expires}')::text"
            ).fetchone()
            stored = conn.execute(
                "SELECT body FROM j1_contract.document WHERE document_id = %s",
                (f"limits:{ledger_id}",),
            ).fetchone()
            assert found is not None and stored is not None
            body = decision_body(
                ledger_id,
                Limits.from_json(stored[0]),
                self.scope_id,
                revision,
                authority_ref=authority,
                expires_at=expires_at or found[0],
                limits_ref=limits_ref or f"limits:{ledger_id}",
                **changes,
            )
            rows.document(
                document_id,
                "J1.BudgetDecision",
                body,
                tenant_id=self.tenant_id,
                policy=self.authority.policy_binding_id,
                retention=self.authority.retention_disposition_id,
            )
            conn.execute(
                "INSERT INTO j1_contract.budget_decision VALUES (%s, %s, %s)",
                (ledger_id, revision, document_id),
            )
        return document_id

    def value(self, query: str, *params: object) -> Any:
        conn = self.connect()
        try:
            conn.execute("SELECT set_config('app.tenant_id', %s, false)", (self.tenant_id,))
            row = conn.execute(query.encode(), params or None).fetchone()
            return None if row is None else (row[0] if len(row) == 1 else tuple(row))
        finally:
            conn.close()


def build_world(
    cluster: PgCluster,
    db: CoreContractDb,
    *,
    tenant_id: str = "t1",
    witness: Witness | None = None,
    wake: bool = True,
    lease_seconds: int = 60,
) -> JobsWorld:
    """A fresh available control scope of ``tenant_id`` (with its own F1 policy and F6
    retention records) and the job owner and worker connected to it."""
    scope_id = f"s-{secrets.token_hex(4)}"
    authority = RecordAuthority(f"policy-{scope_id}", f"retention-{scope_id}")
    with cluster.role_conn(db.name, db.migrator) as conn:
        rows = CoreContractRows(conn, integrated=True, seed=False)
        rows.tenant_context(tenant_id)
        conn.execute(
            "INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active') ON CONFLICT DO NOTHING",
            (tenant_id,),
        )
        rows.scope(scope_id)
        rows.commit_point(scope_id, 1)
        conn.execute(
            "UPDATE g2_contract.control_scope SET control_available=true,"
            " barrier_installed=false, policy_epoch=0 WHERE scope_id=%s",
            (scope_id,),
        )
        for storage_id, record_type in (
            (authority.policy_binding_id, "F1.UseEvaluation"),
            (authority.retention_disposition_id, "F6.RetentionDisposition"),
        ):
            rows.validated_record(
                storage_id, record_type, body={"id": storage_id}, tenant_id=tenant_id,
                scope_id=scope_id,
            )  # fmt: skip
        conn.commit()
    bound: Witness = witness or (lambda conn, scope: AvailableWitness())

    def connect() -> Connection:
        return cluster.connect(db.name, role=db.migrator)

    handler = ScriptedHandler()
    reconciler = ScriptedReconciler()
    worker = JobWorker(
        connect,
        bound,
        scope_id,
        tenant_id,
        {"acquire": handler},
        budget_owners=(Appointment(tenant_id, BUDGET_OWNER),),
        lease_seconds=lease_seconds,
    )
    store = JobStore(connect, bound, lambda grant: frozenset({scope_id}))
    owner = JobsOwner(
        store,
        catalog(),
        reconcilers={"acquire": reconciler},
        budget_owners=(Appointment(tenant_id, BUDGET_OWNER),),
        wake=worker.wake if wake else None,
    )
    return JobsWorld(
        cluster, db, scope_id, tenant_id, authority, handler, reconciler, owner, worker
    )


def install(owner: JobsOwner) -> CommandRegistry:
    return owner.install(CommandRegistry(catalog()))


def context_body(tenant_id: str, budget_root: str, *, generation: int = 0) -> dict[str, Any]:
    return {
        "reason": "Isolated job fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "7",
            "expected_control_generation": generation,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": JOBS_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": budget_root,
            "authority_refs": [],
        },
        "evidence_refs": [],
    }


def command_target(
    tenant_id: str, operation_id: str, identifier: str | None = None
) -> dict[str, Any]:
    parameters = [] if identifier is None else [{"name": "id", "value": identifier}]
    return {
        "operation_id": operation_id,
        "path_parameters": parameters,
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": JOBS_PURPOSE,
    }


__all__ = [
    "BUDGET_OWNER",
    "JOB_OPERATIONS",
    "JOB_PERMISSIONS",
    "REALM",
    "FixtureEvidence",
    "FixtureOrigins",
    "FixtureReferences",
    "JobsProvider",
    "JobsWorld",
    "ScriptedHandler",
    "ScriptedReconciler",
    "budget_member",
    "build_world",
    "command_target",
    "context_body",
    "decision_body",
    "decision_id",
    "install",
    "jobs_grant",
    "limits",
    "origin_record",
]
