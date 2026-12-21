"""Suppression and recovery test support: the injected provider and a seeded F6 world.

``ContainmentProvider`` is the injected ``CommandProvider`` of the C201-UI17 route and browser
tests: for any signed-in principal, a grant of exactly the UI17 operations and the protocol's own
reads under the containment purpose (another purpose: none), the owner's (absent) target heads
and an admitted fixture budget root. ``seed_world`` records synthetic lineage, dispositions, a
proposed barrier and a queued propagation run, all of the signed-in tenant, in an F6 authority.
Fixture providers and synthetic records are engineered stand-ins, never current-control or
source evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.provenance import ProvenanceAuthority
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
from engine.workbench.containment import CONTAINMENT_PURPOSE, ContainmentOwner
from engine.workbench.registration import GrantScope

from .provenance import barrier, budget, derived, directive, keep, manifest, rv
from .use_policy import T0

REALM = "synthetic"
BUDGET_ROOT = "containment-root"
PROTOCOL_OPERATIONS = frozenset({"e201_precondition_read", "e201_ops_1", "e201_ops_2"})
CONTAINMENT_OPERATIONS = PROTOCOL_OPERATIONS | frozenset(f"c201_ui17_{i}" for i in range(1, 5))
PERMISSIONS = frozenset(
    {
        "engine.commands.inspect",
        "engine.operations.lookup",
        "engine.operations.read",
        "engine.operations.inspect",
        "engine.operations.control",
        "engine.operations.plan",
    }
)


def grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> GrantScope:
    operations = CONTAINMENT_OPERATIONS if purpose == CONTAINMENT_PURPOSE else frozenset()
    scope = GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=purpose,
        operations=operations,
        permissions=PERMISSIONS,
        policy_epoch="5",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


@dataclass
class ContainmentProvider:
    """The injected ``CommandProvider`` of the C201-UI17 tests."""

    owner: ContainmentOwner
    realm: str = REALM
    generation: int = 2
    root: BudgetRootState = "admitted"
    epoch: str = "5"
    removed: frozenset[str] = frozenset()
    narrowed: dict[str, frozenset[str]] = field(default_factory=dict)  # principal -> operations

    @property
    def complete_readiness(self) -> object | None:
        return None

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        operations = self.narrowed.get(context.principal_id, scope.operations)
        return replace(scope, permissions=scope.permissions - self.removed, operations=operations)

    def control_generation(self, tenant_id: str, now: datetime) -> int:
        return self.generation

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return self.owner.target_head(operation_id, path_parameters, scope)

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.root if budget_root_id == BUDGET_ROOT else "absent"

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


def seed_world(found: ProvenanceAuthority, tenant_id: str, now: datetime = T0) -> None:
    """Synthetic lineage A -> O private to ``tenant_id``, a proposed barrier of that tenant on R1
    and a queued run behind another of its barriers bound to the run's directive, all learned an
    hour before ``now``."""
    learned = now - timedelta(hours=1)
    keep(found)
    found.lineage.record(manifest("LM-A", origin="tenant_private", tenant_id=tenant_id))
    found.lineage.record(derived("LM-O", "LM-A") | {"tenant_id": tenant_id})
    found.barriers.propose(barrier("B-run", learned_at=learned, tenant_id=tenant_id))
    found.install_barrier("B-run", rv("B-run"), [], learned)
    found.start_run("RUN-1", directive(affected=("LM-A",)), "B-run", budget(), learned)
    found.barriers.propose(
        barrier("B-1", resources=("R1",), learned_at=learned, tenant_id=tenant_id)
    )


def plan_body(name: str = "rehearsed-restore", version: str = "1", **change: Any) -> dict[str, Any]:
    """A closed E201 ``RecoveryPlanDraft`` (synthetic refs; nothing is restored)."""
    e201 = "urn:enargeia:phase2:E201:contracts:1"

    def ref(kind: str, identifier: str) -> dict[str, Any]:
        return {"schema_uri": e201, "kind": kind, "id": identifier}

    body = {
        "name": name,
        "version": version,
        "expected_previous": None,
        "deployment_id": "deployment-synthetic",
        "backup_ref": ref("BackupSet", "backup-1"),
        "backup_digest": "a" * 64,
        "backup_point": "2030-01-01T00:00:00Z",
        "expected_schema_digest": "b" * 64,
        "expected_release_digest": "c" * 64,
        "old_incarnation": "inc-1",
        "new_incarnation": "inc-2",
        "scope_refs": [ref("ControlScope", "scope-a")],
        "network_isolation": True,
        "witness_endpoint_ref": ref("WitnessEndpoint", "witness-1"),
        "original_frontier_ref": ref("IntentFrontier", "frontier-1"),
        "required_controls": ["current_barriers_applied"],
        "retention_disposition_ref": {"schema_uri": e201, "kind": "RetentionDisposition",
                                      "id": "RD-keep", "version": "1", "digest": "d" * 64},
        "negative_canary_refs": [ref("Canary", "withdrawn-body")],
        "positive_canary_refs": [],
        "max_elapsed_ms": 60000,
    }  # fmt: skip
    return body | change
