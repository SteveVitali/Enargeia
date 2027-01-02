"""The mounted repair owner over repairs kept in memory, for the route tests and the browser test
server (``tests/support/repair_rows.py`` says what those rows do not judge). The writer's rules,
the plans and what is compared are the real ones. The planner, the barrier, the layers' word and
the members are what a test says. Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.codec import VersionRef
from engine.control import CONTROL_UNAVAILABLE
from engine.execution import CurrentContext
from engine.repair_runs import (
    CommandStanding,
    NewPlan,
    RepairOutcomeUnknown,
    RunView,
    read_repair,
    require_current,
)
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    BudgetRootState,
    OwnerResult,
    PathParameter,
    TargetHead,
    require_owner_result,
)
from engine.workbench.jobs import JobStore
from engine.workbench.registration import GrantScope
from engine.workbench.repairs import COMMANDS, READS, REPAIRS_PURPOSE, RepairsOwner, RepairStore
from engine.workbench.repairs.projection import obligation_id, obligation_ref, run_ref
from engine.workbench.routes import REPAIR_ROUTES

from .canonical_commits import RETENTION, ROOT, CommitWorld, available_witness, context
from .execution import AUTHORITY, limits
from .jobs import budget_member
from .normalization_routes import NormalizationProvider
from .normalization_routes import context_body as normalization_context
from .repair_rows import RowsWorld, rows_world
from .repair_runs import BARRIER, RepairWorld, new_plan
from .semantic_knowledge import REALM

Doc = dict[str, Any]
RUNS = "/v1/engine/repair-runs"
OBLIGATIONS = "/v1/engine/repair-obligations"
PATHS = {operation: path for path, method, operation in REPAIR_ROUTES if method == "POST"}
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")
BARRIER_REF = {"schema_uri": "urn:enargeia:schema:F6:1.0.0", **BARRIER.to_json()}


def plan_of(
    name: str = "policy-plan", version: str = "1", *, root: str = ROOT,
    change: Callable[[Doc], None] | None = None, **members: Any,
) -> NewPlan:  # fmt: skip
    """A whole plan that ``root`` pays for, by default the fixture root."""

    def bound(body: Doc) -> None:
        body["limits"]["binding_ref"]["id"] = root
        if change is not None:
            change(body)

    return new_plan(name=name, version=version, change=bound, **members)


@dataclass
class PlannerInMemory:
    """The plans that a planner made. ``None`` where it has not this exact one."""

    plans: list[NewPlan] = field(default_factory=list)

    def made(self, plan: NewPlan) -> NewPlan:
        self.plans.append(plan)
        return plan

    def containment(self, conn: Any, tenant_id: str, ref: VersionRef) -> Any | None:
        records = (plan.containment for plan in self.plans)
        return next((r for r in records if r["artifact"] == ref.to_json()), None)

    def plan(self, conn: Any, tenant_id: str, ref: VersionRef) -> NewPlan | None:
        return next((p for p in self.plans if p.plan["artifact"] == ref.to_json()), None)


class StoreInMemory(RepairStore):
    """The transactions of the owner over the rows in memory. ``commits``: what the next COMMITs
    answer: whether the step stands, when they do not answer."""

    def __init__(self, world: RowsWorld) -> None:
        self.world, self.scope_id = world, "A"
        self.members: set[str] = set()
        self.control: Any = None
        self.commits: list[bool] = []
        self.between: Callable[[], None] | None = None  # after a read, before the witness

    def context(self, tenant_id: str) -> CurrentContext:
        found = replace(context(self.scope_id, tenant_id), policy_epoch=self.world.conn.epoch)
        return found if self.control is None else replace(found, control=self.control)

    def refuse_control(self) -> None:
        self.control = CONTROL_UNAVAILABLE

    def read(self, tenant_id: str, view: Callable[[Any, CurrentContext], Any]) -> Any:
        now = self.context(tenant_id)
        found = view(self.world.conn, now)
        if self.between is not None:
            self.between()
        require_current(
            self.world.conn, replace(self.context(tenant_id), policy_epoch=now.policy_epoch)
        )
        return found

    def act(
        self, tenant_id: str, work: Callable[[Any, CurrentContext], OwnerResult]
    ) -> OwnerResult:
        stands = self.commits.pop(0) if self.commits else None
        try:
            with self.world.conn.transaction():
                done = work(self.world.conn, self.context(tenant_id))
                require_owner_result(done)
                if stands is False:
                    raise RepairOutcomeUnknown("synthetic: no answer, and nothing stands")
        except RepairOutcomeUnknown:
            raise
        if stands:
            raise RepairOutcomeUnknown("synthetic: no answer, and the step stands")
        return done

    def is_member(self, conn: Any, principal_id: str, tenant_id: str) -> bool:
        return principal_id in self.members


@dataclass
class RepairsProvider(NormalizationProvider):
    """The fixture provider with the grant of the repair reads and commands."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    repairs: RepairsOwner | None = None
    also: frozenset[str] = frozenset()  # further budget roots of the caller, each admitted

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        known = budget_root_id in self.also
        return "admitted" if known else super().budget_root(scope, budget_root_id)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.repairs is not None
        return self.repairs.target_head(operation_id, path_parameters, scope)


class MountedRepairs:
    """The owner with everything that it asks, for the repairs of one tenant."""

    def __init__(self, monkeypatch: Any, tenant: str, *, planner: bool = True) -> None:
        self.tenant = tenant
        self.world = rows_world(monkeypatch, tenant)
        self.store = StoreInMemory(self.world)
        self._mount(self.store, planner)

    def _mount(self, store: RepairStore, planner: bool) -> None:
        self.planner = PlannerInMemory()
        standing = CommandStanding(AUTHORITY, self.world.actor().producer, RETENTION)
        self.owner = RepairsOwner(
            store, standing, catalog(), runs=self.world.runs,
            planner=self.planner if planner else None,
        )  # fmt: skip

    def member(self, principal_id: str) -> None:
        """Somebody who may have the next step of an obligation."""
        self.store.members.add(principal_id)

    def begin(self, name: str = "policy-plan", run: str = "repair-1", **members: Any) -> RunView:
        """A repair that a worker asked for, each by a job of its own."""
        actor = self.world.actor() if run == "repair-1" else self.world.another_job(f"job-{run}")
        return self.world.request(
            plan_of(name, **members), run=run, effect=f"{run}-effect", actor=actor
        )

    def run(self, run_id: str = "repair-1") -> RunView:
        now = context("A", self.tenant)
        return read_repair(self.world.conn, now, run_id, witnessed=False).run

    def obligation(self, layer: str, run_id: str = "repair-1") -> tuple[str, Doc]:
        """The identifier of the run's first obligation in ``layer``, and its exact reference."""
        detail = read_repair(self.world.conn, context("A", self.tenant), run_id, witnessed=False)
        key = next(key for key in sorted(detail.actions) if key[0] == layer)
        name = obligation_id((run_id, *key))
        assert name is not None
        return name, obligation_ref(name, detail.run, detail.actions[key]).wire()

    def control_input(self, run_id: str = "repair-1", *basis: Doc, **changes: Any) -> Doc:
        """A control of the run at its present revision."""
        target = run_ref(self.run(run_id)).wire()
        return {"target_ref": target, "checkpoint_ref": None, "basis_refs": list(basis)} | changes


class StoredRepairs(MountedRepairs):
    """The same owner over PostgreSQL, by its own store: a fresh installation in the canonical
    transaction's starting state, committed for ``tenant``. ``connect`` opens a connection of its
    owner, whom no row is withheld from."""

    world: RepairWorld  # type: ignore[assignment]

    def __init__(self, connect: Callable[[], Any], tenant: str) -> None:
        self.tenant = tenant
        conn = connect()
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant,))
        conn.commit()
        room = limits(child_jobs=12, attempts=12)  # each command costs its root one of both
        commits = CommitWorld(conn, tenant=tenant, approved=room).seed()
        self.world = RepairWorld(commits, tenant=tenant)
        conn.commit()
        jobs = JobStore(connect, available_witness, lambda grant: frozenset({"A"}))
        self._mount(RepairStore(jobs, connect, "A"), planner=True)

    def member(self, principal_id: str) -> None:
        budget_member(self.world.conn, principal_id, self.tenant, AUTHORITY)
        self.world.conn.commit()

    def run(self, run_id: str = "repair-1") -> RunView:
        try:
            return super().run(run_id)
        finally:
            self.world.conn.rollback()

    def obligation(self, layer: str, run_id: str = "repair-1") -> tuple[str, Doc]:
        try:
            return super().obligation(layer, run_id)
        finally:
            self.world.conn.rollback()


def disposition(
    ref: Doc, owner: str, state: str = "assigned", *receipts: Doc, **changes: Any
) -> Doc:
    due = (datetime.now(UTC) + timedelta(days=3650)).isoformat().replace("+00:00", "Z")
    return {
        "obligation_ref": ref, "owner_id": owner, "next_due_at": due, "disposition": state,
        "effect_receipt_refs": list(receipts), "remaining_children": [],
    } | changes  # fmt: skip


def context_body(tenant_id: str | None, **guard: Any) -> Doc:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic repair fixture; no live authority"
    body["guard"]["scope"]["purpose"] = REPAIRS_PURPOSE
    return body


def command_target(operation: str, tenant_id: str | None, identifier: str | None = None) -> Doc:
    named = [] if identifier is None else [{"name": "id", "value": identifier}]
    return {"operation_id": operation, "path_parameters": named, "realm": REALM,
            "tenant_id": tenant_id, "purpose": REPAIRS_PURPOSE}  # fmt: skip


__all__ = [
    "BARRIER_REF",
    "OBLIGATIONS",
    "PATHS",
    "PROTOCOL",
    "RUNS",
    "MountedRepairs",
    "PlannerInMemory",
    "RepairsProvider",
    "StoreInMemory",
    "StoredRepairs",
    "command_target",
    "context_body",
    "disposition",
    "plan_of",
]
