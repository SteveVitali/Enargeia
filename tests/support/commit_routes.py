"""Commit-owner support shared by the ARCH-C03 route tests and the browser test server: the
commit purpose's fixture grant and ``CommitsProvider``, a ``LosingStore`` that loses one commit
acknowledgement after its effect, the E201 command bodies, and ``mount_commits``, which commits
the D201 two-scope starting state for one tenant in a storage database and builds the owner over
it. Synthetic fixture state only.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from engine.canonical_commits import (
    Acceptance,
    ChangeProposal,
    CommitOutcomeUnknown,
    CurrentGates,
    SubtypeValidators,
)
from engine.repair_runs import StoredHolds
from engine.security import SecurityContext
from engine.workbench import GrantScope
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import BudgetRootState
from engine.workbench.commits import COMMITS_PURPOSE, CommitsOwner, CommitStore

from .canonical_commits import ROOT, CommitWorld, FixtureUse, gates, validators
from .postgres import Connection, PgCluster, StorageDb
from .source_catalog import REALM, CatalogProvider

COMMITS = "/v1/engine/commits"
COMMIT_OPERATIONS = frozenset(
    {"e201_precondition_read", "e201_ops_1", "e201_ops_2", "e201_canonical_commit",
     "arch_c03_1", "arch_c03_2", "arch_c03_3", "arch_c03_4"}
)  # fmt: skip
COMMIT_PERMISSIONS = frozenset(
    {"engine.commands.inspect", "engine.operations.lookup", "engine.operations.read",
     "engine.knowledge.commit"}
)  # fmt: skip


def commit_grant(
    principal_id: str, tenant_id: str | None, scope_ref: str, now: datetime, **changes: Any
) -> GrantScope:
    scope = GrantScope(
        principal_id=principal_id,
        # ``None`` builds the platform-scope grant the typed scope never names, so a test can
        # prove every reader refuses it (D-OPS03-10).
        tenant_id=tenant_id,  # type: ignore[arg-type]
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=COMMITS_PURPOSE,
        operations=COMMIT_OPERATIONS,
        permissions=COMMIT_PERMISSIONS,
        policy_epoch="5",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


@dataclass
class CommitsProvider(CatalogProvider):
    """The catalog fixture provider with the commit purpose's operations and permissions, and the
    commit's original root admitted."""

    platform: bool = False  # the grant names no tenant (platform scope)

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        tenant = None if self.platform else context.tenant_id
        scope = commit_grant(context.principal_id, tenant, context.principal_scope_ref, now,
                             policy_epoch=self.epoch)  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.root if budget_root_id == ROOT else "absent"


class LosingStore(CommitStore):
    """A store whose next act, once armed, commits and then loses the acknowledgement."""

    armed = False

    def accept(self, proposal: ChangeProposal, tenant_id: str) -> Acceptance:
        accepted = super().accept(proposal, tenant_id)
        if self.armed:
            self.armed = False
            raise CommitOutcomeUnknown("the commit acknowledgement was lost")
        return accepted


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic canonical commit fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": COMMITS_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str | None) -> dict[str, Any]:
    return {
        "operation_id": "e201_canonical_commit",
        "path_parameters": [],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": COMMITS_PURPOSE,
    }


def mount_commits(
    cluster: PgCluster,
    db: StorageDb,
    tenant: str,
    *,
    installed: bool = True,
    use: FixtureUse | None = None,
    current: CurrentGates | None = None,
) -> tuple[CommitsOwner, LosingStore]:
    """Commit the two-scope starting state of ``tenant`` in ``db``; the owner over a
    ``LosingStore`` on it (the trusted handler installed unless ``installed`` is false)."""

    def connect() -> Connection:
        return cluster.connect(db.name, role=db.migrator)

    seed = connect()
    CommitWorld(seed, tenant=tenant).seed()
    seed.commit()
    seed.close()
    chosen = validators() if installed else SubtypeValidators()
    store = LosingStore(connect, current or gates(use), chosen, "rd-synthetic", holds=StoredHolds())
    return CommitsOwner(store, catalog()), store
