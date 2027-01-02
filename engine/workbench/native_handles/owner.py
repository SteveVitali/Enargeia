"""The ARCH-C09 ``e201_native_handle_read`` owner: ``GET /v1/engine/source-records/{id}``.

The read answers the E201 ``Wire_e201_native_handle_read`` (``state``: the E201 ``ResourceState``;
``document``: the exact stored D201 ``SourceRecordHandleV2``) under the ``native handles``
purpose and the ``engine.knowledge.read`` permission, after the shared current-scope check (the
caller's grant, current policy epoch and control). A handle is the caller's tenant's when its
registration group is (``engine.native_handles.read_handle``); any other identifier is a uniform
404 ``source_record_absent`` (never a hint that it exists elsewhere). A stored body whose
body digest no longer verifies is 503 ``handle_body_unverified``, never a
substitute. A grant with no tenant is 403 ``platform_scope_required`` (D-OPS03-10). The handle is
immutable, so the state names no action; it links to the registration's commit group receipt.
One that an open repair names, itself or by an observation or batch that it names, is absent too,
and never says why (``held_records``; ADR-356, ADR-358).
Nothing is connected in the shipped runtime (``Runtime.native_handles`` is ``None``): typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final, TypeVar

import psycopg

from engine.codec import D201_SCHEMA_ID
from engine.native_handles import HANDLE_KIND, HandleView, read_handle
from engine.normalization import ReleaseHolds
from engine.security import SecurityContext

from ..commands import CommandRefusal, CommandService, Ref
from ..held_records import held_records
from ..registration import GrantScope
from ..resources import wire_time

NATIVE_HANDLES_PURPOSE: Final = "native handles"
READ: Final = "e201_native_handle_read"
READS: Final = (READ,)
_ID_MAX: Final = 256  # the OpenAPI path parameter's maxLength
_SNAPSHOT: Final = b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, false)"
T = TypeVar("T")


class NativeHandleStore:
    """One fresh connection per read: a ``REPEATABLE READ, READ ONLY`` snapshot rolled back, with
    the caller's server-derived tenant as ``app.tenant_id``; a database error is a typed 503."""

    def __init__(self, connect: Callable[[], Any]) -> None:
        self.connect = connect

    def read(self, tenant_id: str, view: Callable[[Any], T]) -> T:
        try:
            conn = self.connect()
        except psycopg.Error:
            raise CommandRefusal("dependency_unavailable", 503, "native_handle_store") from None
        try:
            conn.execute(_TENANT, (tenant_id,))
            conn.commit()
            conn.execute(_SNAPSHOT)
            return view(conn)
        except psycopg.Error:
            raise CommandRefusal("dependency_unavailable", 503, "native_handle_store") from None
        finally:
            conn.rollback()
            conn.close()


class NativeHandlesOwner:
    """The owner of the native handle read (module docstring)."""

    def __init__(self, store: NativeHandleStore, holds: ReleaseHolds | None) -> None:
        self.store = store
        self.holds = holds

    def provides(self, operation_id: str) -> bool:
        return operation_id in READS

    def read(self, grant: GrantScope, identifier: str, now: datetime) -> dict[str, Any]:
        if grant.tenant_id is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        tenant = grant.tenant_id

        def told(conn: Any) -> HandleView | None:
            held = held_records(self.holds, conn, tenant)
            found = read_handle(conn, tenant, identifier)
            if found is None:
                return None
            names = found.body() if found.verified else {}  # a damaged body names nothing
            return None if held.handle(identifier, names, found.scope_id) else found

        view = self.store.read(tenant, told)
        if view is None:
            raise CommandRefusal("absent", 404, "source_record_absent")
        if not view.verified:
            raise CommandRefusal("dependency_unavailable", 503, "handle_body_unverified")
        return {"state": _state(view, grant, now), "document": view.body()}


def _state(view: HandleView, grant: GrantScope, now: datetime) -> dict[str, Any]:
    return {
        "ref": Ref(D201_SCHEMA_ID, HANDLE_KIND, view.source_record_id).wire(),
        "etag": view.body_sha256,
        "lifecycle": "registered",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [],
        "actions": [],
        "links": [
            {"rel": "registration", "operation_id": "arch_c03_2", "resource_id": view.group_id}
        ],
    }


def read_native_handle(
    service: CommandService,
    owner: NativeHandlesOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve the native handle read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    if query:
        raise CommandRefusal("invalid_request", 400, "query_parameters")
    now = service.clock()
    grant = service.scope_for(context, NATIVE_HANDLES_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "native_handles_unavailable")
    return owner.read(grant, identifier, now)
