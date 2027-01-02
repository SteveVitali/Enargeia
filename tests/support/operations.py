"""Recovery and barrier test support: live control requests, the operations provider and an
in-memory control state for the browser suite.

``LiveRequestBook`` holds the operator's live pinned ``RequestContext`` values in memory (the
intended snapshot is never durable) and names each by its ``G5.ControlMutation`` reference.
``OperationsProvider`` is the injected ``CommandProvider`` of the operations tests: one grant scope
for the operations purpose (``grant``; a test narrows it), the owner's own target heads and an
admitted fixture budget root. ``MemoryControlState`` is a ``ControlState`` with no database for the
browser suite's server: it walks the same G5 phase names and can lose a write's answer
(``lose_next``), so the mounted view and the direct HTTP routes show one receipt. Fixture
providers and states are engineered stand-ins, never current-control evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.current_control import READMISSION, DeploymentRequest, RequestContext
from engine.execution import Claim
from engine.security import SecurityContext
from engine.workbench.commands import (
    Absence,
    BudgetRootState,
    Namespace,
    PathParameter,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.operations import (
    CONTROL_REQUEST_KIND,
    OPERATIONS_PURPOSE,
    ControlEvent,
    ControlOutcome,
    OperationsOwner,
    PlanBinding,
    RecoveryCheck,
    ScopeControl,
)
from engine.workbench.registration import GrantScope

REALM = "synthetic"
BUDGET_ROOT = "operations-root"
G5 = "urn:enargeia:schema:G5:1.0.0"
OPERATIONS = frozenset(
    {
        "e201_precondition_read",
        "e201_ops_1",
        "e201_ops_2",
        "arch_c15_1",
        "arch_c15_2",
        "arch_c15_3",
        "arch_c15_4",
        "arch_c15_5",
        "arch_c15_6",
        "arch_c16_1",
        "arch_c16_2",
        "arch_c16_3",
        "arch_c16_4",
        "arch_c16_5",
    }
)
PERMISSIONS = frozenset(
    {
        "engine.operations.inspect",
        "engine.commands.inspect",
        "engine.operations.read",
        "engine.operations.lookup",
        "engine.operations.validate",
        "engine.operations.cutover",
        "engine.operations.plan",
        "engine.operations.control",
    }
)


def operations_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, **changes: Any
) -> GrantScope:
    scope = GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=OPERATIONS_PURPOSE,
        operations=OPERATIONS,
        permissions=PERMISSIONS,
        policy_epoch="7",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


def request_ref(context: RequestContext | DeploymentRequest) -> Ref:
    m = context.deployment.mutation if isinstance(context, DeploymentRequest) else context.mutation
    return Ref(G5, CONTROL_REQUEST_KIND, m.mutation_id, str(m.expected_revision + 1), m.fingerprint)


class LiveRequestBook:
    """The live pinned control requests (``LiveRequests``: one scope's or a cross-scope
    request) and the controller's one G4 claim they run under, in memory only."""

    def __init__(self, claim: Claim | None = None) -> None:
        self.requests: dict[Ref, RequestContext | DeploymentRequest] = {}
        self.root_claim = claim

    def claim(self, ref: Ref) -> Claim | None:
        return self.root_claim if self.resolve(ref) is not None else None

    def put(self, context: RequestContext | DeploymentRequest) -> Ref:
        ref = request_ref(context)
        self.requests[ref] = context
        return ref

    def resolve(self, ref: Ref) -> RequestContext | DeploymentRequest | None:
        found = [c for r, c in self.requests.items() if (r.kind, r.id) == (ref.kind, ref.id)]
        return found[0] if found else None

    def readmission(self, deployment_id: str, old: str, new: str) -> Ref | None:
        for ref, request in self.requests.items():
            if isinstance(request, DeploymentRequest):
                m = request.deployment.mutation
                if (request.deployment.intended.deployment_id, m.operation,
                        m.old_incarnation, m.next_incarnation) == (
                        deployment_id, READMISSION, old, new):  # fmt: skip
                    return ref
        return None


class OperationsProvider:
    """The injected ``CommandProvider`` of the operations tests (module docstring)."""

    realm = REALM

    @property
    def complete_readiness(self) -> object | None:
        return None

    def __init__(self, grant: GrantScope, owner: OperationsOwner) -> None:
        self.grant = grant
        self.owner = owner
        self.generation = 0
        self.root = "admitted"
        self.root_id = BUDGET_ROOT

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
        return (
            "admitted" if budget_root_id == self.root_id and self.root == "admitted" else "absent"
        )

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


def context_body(tenant_id: str, *, generation: int = 0, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated operations fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "7",
            "expected_control_generation": generation,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": OPERATIONS_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "authority_refs": [],
            **{"budget_root_id": BUDGET_ROOT, **guard},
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
        "purpose": OPERATIONS_PURPOSE,
    }


DIGEST = "c" * 64
FENCE = "fence:fixture"  # the in-memory recovery fence's nonce


def fixture_ref(kind: str, identifier: str) -> dict[str, str]:
    return {
        "schema_uri": "urn:enargeia:phase2:E201:fixture-state:2",
        "kind": kind,
        "id": identifier,
    }


def rehearsal_body(
    name: str = "nightly",
    version: str = "1",
    *,
    previous: Any = None,
    deployment: str = "dep",
    old: str = "inc-1",
    scopes: tuple[str, ...] = (),
) -> dict[str, Any]:
    plan = {
        "name": f"{name} plan",
        "version": version,
        "expected_previous": None,
        "deployment_id": deployment,
        "backup_ref": fixture_ref("Backup", "b1"),
        "backup_digest": DIGEST,
        "backup_point": "2026-11-29T00:00:00Z",
        "expected_schema_digest": DIGEST,
        "expected_release_digest": DIGEST,
        "old_incarnation": old,
        "new_incarnation": "inc-2",
        "scope_refs": [
            {"schema_uri": "urn:enargeia:schema:G2:control_scope", "kind": "ControlScope", "id": s}
            for s in scopes
        ],
        "network_isolation": True,
        "witness_endpoint_ref": fixture_ref("Witness", "w1"),
        "original_frontier_ref": fixture_ref("Frontier", "f1"),
        "required_controls": ["deny"],
        "retention_disposition_ref": fixture_ref("Retention", "r1"),
        "negative_canary_refs": [],
        "positive_canary_refs": [],
        "max_elapsed_ms": 60000,
    }
    return {
        "name": name,
        "version": version,
        "expected_previous": previous,
        "plan": plan,
        "rehearsal_only": True,
        "isolated_target_ref": fixture_ref("Target", "isolated"),
        "failure_injections": ["stale_witness"],
        "observe_metrics": ["lost_interval_ms"],
    }


# --- the browser suite's in-memory control state ----------------------------------------------


@dataclass
class _Scope:
    available: bool = True
    open_phase: str | None = None
    prepare: int = 0
    settled: int = 0
    events: list[ControlEvent] = field(default_factory=list)


class MemoryControlState:
    """A database-free ``ControlState`` for the browser suite (module docstring)."""

    def __init__(self, scope_ids: tuple[str, ...]) -> None:
        self.scopes_by_id = {s: _Scope() for s in scope_ids}
        self.requests: dict[str, tuple[str, str, bool, str]] = {}
        self._lose = 0
        self.fenced = False
        self.reset_only = False  # the frontier is incomplete: RB7 is the only way back
        self.incarnation = "inc-1"
        self.retired: tuple[str, ...] = ()
        self.barriers: set[str] = set()  # the scopes a semantic barrier contains
        self.at = datetime(2026, 11, 29, tzinfo=UTC)

    def lose_next(self) -> None:
        self._lose += 1

    def request(self, scope_id: str, operation: str, available: bool, actor: str) -> Ref:
        mutation_id = f"m-{len(self.requests) + 1}"
        self.requests[mutation_id] = (scope_id, operation, available, actor)
        return Ref(G5, CONTROL_REQUEST_KIND, mutation_id, "1", DIGEST)

    def scopes(self, grant: GrantScope) -> tuple[ScopeControl, ...]:
        return tuple(
            ScopeControl(
                scope_id=i,
                deployment_id="dep",
                incarnation=self.incarnation,
                deployment_blocked=self.fenced,
                recovery_fenced=self.fenced,
                control_available=s.available,
                barrier_installed=i in self.barriers,
                mirror_pending=s.open_phase is not None,
                witness_revision=s.settled,
                prepare_generation=s.prepare,
                settled_generation=s.settled,
                open_phase=s.open_phase,
                review_at=self.at,
                installed_at=self.at if s.events else None,
                floor=None,
                retired=i in self.retired,
            )
            for i, s in sorted(self.scopes_by_id.items())
        )

    def events(self, grant: GrantScope, scope_id: str) -> tuple[ControlEvent, ...] | None:
        scope = self.scopes_by_id.get(scope_id)
        return None if scope is None else tuple(scope.events)

    def control(self, grant: GrantScope, request: Ref, budget_root_id: str) -> ControlOutcome:
        from engine.workbench.commands import CommandRefusal

        found = self.requests.get(request.id)
        if found is None:
            raise CommandRefusal("absent", 404, "control_request_absent")
        scope_id, operation, available, actor = found
        if actor != grant.principal_id:
            raise CommandRefusal("forbidden", 403, "control_actor_differs")
        if budget_root_id != BUDGET_ROOT:
            raise CommandRefusal("conflict", 409, "control_budget_root_differs")
        scope = self.scopes_by_id[scope_id]
        if scope_id in self.retired:  # RB7 retired it: never mutated again (ADR-116)
            raise CommandRefusal("conflict", 409, "control:scope_retired")
        if scope.open_phase is not None:
            raise CommandRefusal("conflict", 409, "control:open_intent")
        scope.prepare += 1
        scope.available = False
        phase = "pending_unknown" if self._lose else "completed"
        self._lose = max(0, self._lose - 1)
        scope.open_phase = None if phase == "completed" else phase
        if phase == "completed":
            scope.settled += 1
            scope.available = available
        scope.events.append(
            ControlEvent(
                scope.prepare,
                request.id,
                phase,
                operation,
                "operator",
                self.at,
                f"ev-{request.id}",
                DIGEST,
            )
        )
        return ControlOutcome(phase, scope_id, request.id, scope.prepare, None, phase)

    def recovery_check(self, grant: GrantScope, plan: PlanBinding) -> RecoveryCheck:
        if not self.fenced:
            return RecoveryCheck(None, ("recovery_fence_absent",), None)
        if self.reset_only:
            return RecoveryCheck("reset_only", ("open_intents",), "frontier:fixture", FENCE)
        return RecoveryCheck("selective", (), "frontier:fixture", FENCE)

    def readmit(
        self, grant: GrantScope, plan: PlanBinding, budget_root_id: str, fence_nonce: str | None
    ) -> ControlOutcome:
        """RB7 in memory (ADR-116): every current scope retired (never listed again) and one new
        scope per retired one (``<old>.<new incarnation>``) readmitted into the plan's new
        incarnation; the deployment reopens."""
        from engine.workbench.commands import CommandRefusal

        if budget_root_id != BUDGET_ROOT:
            raise CommandRefusal("conflict", 409, "control_budget_root_differs")
        if not self.fenced:
            raise CommandRefusal("conflict", 409, "control:recovery_fence_absent")
        if fence_nonce != FENCE:
            raise CommandRefusal("conflict", 409, "control:fence_differs")
        retired = tuple(sorted(s for s in self.scopes_by_id if s not in self.retired))
        if set(plan.scope_ids) != set(retired):  # RB7 retires exactly the plan's scopes
            raise CommandRefusal("conflict", 409, "readmission_request_differs")
        admitted = tuple(sorted(f"{s}.{plan.new_incarnation}" for s in retired))
        self.retired += retired
        for scope in self.scopes_by_id.values():  # retired: denied for good, still readable
            scope.available = False
        self.scopes_by_id.update({s: _Scope(prepare=1, settled=1) for s in admitted})
        self.incarnation = plan.new_incarnation
        self.fenced = False  # the old scopes are retired: the new incarnation serves new ones
        return ControlOutcome("completed", "@deployment", "readmission-1", None, None,
                              "completed", "ev-readmission-1", retired, admitted)  # fmt: skip


__all__ = [
    "BUDGET_ROOT",
    "LiveRequestBook",
    "MemoryControlState",
    "OperationsProvider",
    "command_target",
    "context_body",
    "operations_grant",
    "rehearsal_body",
    "request_ref",
]
