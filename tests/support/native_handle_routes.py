"""Native-handle read owner support shared by the ARCH-C09 route tests and the browser test server:
the purpose's fixture grant and ``NativeHandlesProvider``, and ``mount_native_handles``, which
commits the D201 native-trace starting state for one tenant in a row-security database, registers
the trace's two handles through the library and builds the owner over it. Synthetic fixture state.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from engine.repair_runs import StoredHolds
from engine.security import SecurityContext
from engine.workbench import GrantScope
from engine.workbench.native_handles import (
    NATIVE_HANDLES_PURPOSE,
    NativeHandlesOwner,
    NativeHandleStore,
)

from .native_handles import NativeWorld, register
from .postgres import Connection, PgCluster, RowSecurityDb
from .source_catalog import REALM, CatalogProvider

SOURCE_RECORDS = "/v1/engine/source-records/"
NATIVE_HANDLE_OPERATIONS = frozenset({"e201_native_handle_read"})
NATIVE_HANDLE_PERMISSIONS = frozenset({"engine.knowledge.read"})


def native_handle_grant(
    principal_id: str, tenant_id: str | None, scope_ref: str, now: datetime, **changes: Any
) -> GrantScope:
    scope = GrantScope(
        principal_id=principal_id,
        # ``None`` builds the platform-scope grant the typed scope never names, so a test can
        # prove the reader refuses it (D-OPS03-10).
        tenant_id=tenant_id,  # type: ignore[arg-type]
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=NATIVE_HANDLES_PURPOSE,
        operations=NATIVE_HANDLE_OPERATIONS,
        permissions=NATIVE_HANDLE_PERMISSIONS,
        policy_epoch="5",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


@dataclass
class NativeHandlesProvider(CatalogProvider):
    """The catalog fixture provider with the native handle purpose's read."""

    platform: bool = False  # the grant names no tenant (platform scope)

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        tenant = None if self.platform else context.tenant_id
        scope = native_handle_grant(
            context.principal_id, tenant, context.principal_scope_ref, now,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)


def mount_native_handles(
    cluster: PgCluster, db: RowSecurityDb, tenant: str
) -> tuple[NativeHandlesOwner, Any]:
    """Seed and register the native trace for ``tenant`` in ``db``; the owner over it and the
    registration."""

    def connect() -> Connection:
        return cluster.connect(db.name, role=db.migrator)

    seed = connect()
    NativeWorld(seed, tenant=tenant).seed()
    seed.commit()
    seed.close()
    conn = connect()
    try:
        registration = register(conn, tenant=tenant)
    finally:
        conn.close()
    return NativeHandlesOwner(NativeHandleStore(connect), StoredHolds()), registration
