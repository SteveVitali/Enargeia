"""Only a record's own tenant changes it; a shared record needs a platform scope no grant has.

Every catalog record keeps the tenant whose grant created it. Another tenant's revise, retire,
re-freeze (group revision) or member resolution is refused ``record_of_another_tenant``; a tenant
caller on a shared (tenantless) record is refused ``platform_scope_required`` (the ADR-133 §5 /
D-OPS03-10 rule); both before any change. Catalog objects are read by every tenant; a source group
only by its own tenant (or by every tenant when shared), and dependents never name another
tenant's group. The recorded ``producer_id`` is scoped to the record's tenant, so one principal's
records in two tenants never share it. ADR-139 §§1, 3.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.source_catalog import CatalogRefusal, SourceCatalog
from tests.support.source_catalog import catalog_object, revision, source_group

T0 = datetime(2030, 1, 1, tzinfo=UTC)
REALM = "synthetic"
A, B = "tenant-a", "tenant-b"
BASIS = ({"schema_uri": "urn:x", "kind": "Disposition", "id": "d-1"},)


def _world(owner: str | None = A) -> tuple[SourceCatalog, Any, Any]:
    catalog = SourceCatalog()
    obj = catalog.create_object(REALM, catalog_object(), "alice", "c", T0, tenant_id=owner)
    body = source_group([obj.body()["ref"]])
    group = catalog.create_group(REALM, body, "alice", "g", T0, tenant_id=owner)
    return catalog, obj, group


Change = Callable[[SourceCatalog, Any, Any, str | None], object]
CHANGES: list[Any] = [
    pytest.param(
        lambda c, o, g, t: c.revise_object(
            REALM, o.ref.id, revision(o.body()), "bob", "x", T0, tenant_id=t
        ),
        id="revise-object",
    ),
    pytest.param(
        lambda c, o, g, t: c.retire_object(
            REALM, o.ref.id, o.ref, BASIS, "bob", "x", T0, tenant_id=t
        ),
        id="retire-object",
    ),
    pytest.param(
        lambda c, o, g, t: c.revise_group(REALM, g.ref.id, g.body(), "bob", "x", T0, tenant_id=t),
        id="refreeze-group",
    ),
    pytest.param(
        lambda c, o, g, t: c.resolve_group(
            REALM, g.ref.id, g.ref, BASIS, "bob", "x", T0, tenant_id=t
        ),
        id="resolve-group",
    ),
    pytest.param(
        lambda c, o, g, t: c.retire_group(
            REALM, g.ref.id, g.ref, BASIS, "bob", "x", T0, tenant_id=t
        ),
        id="retire-group",
    ),
]


def _events(catalog: SourceCatalog, *records: Any) -> list[int]:
    return [len(catalog.record(REALM, r.ref.id).events) for r in records]  # type: ignore[union-attr]


@pytest.mark.parametrize("change", CHANGES)
def test_another_tenant_never_changes_a_record(change: Change) -> None:
    catalog, obj, group = _world(A)
    with pytest.raises(CatalogRefusal) as raised:
        change(catalog, obj, group, B)
    assert (raised.value.kind, raised.value.code) == ("forbidden", "record_of_another_tenant")
    assert _events(catalog, obj, group) == [1, 1]
    change(catalog, obj, group, A)  # the owning tenant may


@pytest.mark.parametrize("change", CHANGES)
def test_a_tenant_never_changes_a_shared_record(change: Change) -> None:
    catalog, obj, group = _world(None)
    with pytest.raises(CatalogRefusal) as raised:
        change(catalog, obj, group, A)
    assert (raised.value.kind, raised.value.code) == ("forbidden", "platform_scope_required")
    assert _events(catalog, obj, group) == [1, 1]
    change(catalog, obj, group, None)  # a platform-scope caller (the process owner) may


@pytest.mark.parametrize("change", CHANGES)
def test_a_platform_caller_never_changes_a_tenant_record(change: Change) -> None:
    catalog, obj, group = _world(A)
    with pytest.raises(CatalogRefusal, match="record_of_another_tenant"):
        change(catalog, obj, group, None)
    assert _events(catalog, obj, group) == [1, 1]


def test_a_group_is_read_by_its_own_tenant_and_never_named_to_another() -> None:
    catalog, obj, group = _world(A)
    assert [g.record_id for g in catalog.groups(REALM, tenant_id=A)] == [group.ref.id]
    assert catalog.groups(REALM, tenant_id=B) == ()
    assert catalog.dependents(REALM, obj.ref.id, tenant_id=A) == (group.ref,)
    assert catalog.dependents(REALM, obj.ref.id, tenant_id=B) == ()
    state = catalog.record(REALM, group.ref.id)
    assert state is not None and state.tenant_id == A
    assert state.visible_to(A) and not state.visible_to(B) and not state.visible_to(None)
    shared = catalog.create_group(
        REALM, source_group([obj.body()["ref"]]), "p", "s", T0, tenant_id=None
    )
    assert [g.record_id for g in catalog.groups(REALM, tenant_id=B)] == [shared.ref.id]
    objects = catalog.objects(REALM)
    assert [o.record_id for o in objects] == [obj.ref.id] and objects[0].visible_to(B)


def test_the_producer_never_links_a_principal_across_tenants() -> None:
    catalog = SourceCatalog()

    def producer(tenant: str | None, actor: str = "alice") -> str:
        made = catalog.create_object(REALM, catalog_object(), actor, "c", T0, tenant_id=tenant)
        return str(made.body()["envelope"]["producer_id"])

    in_a, again_in_a, in_b = producer(A), producer(A), producer(B)
    assert in_a == again_in_a  # stable within the record's tenant
    assert in_b != in_a and producer(None) not in (in_a, in_b)
    assert producer(A, "bob") != in_a
    assert "alice" not in in_a and in_a.startswith("producer-")
