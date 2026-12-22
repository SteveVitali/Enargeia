"""Recorded history is immutable: no read snapshot and no caller value aliases it.

A retirement's or a member resolution's basis is frozen when it is recorded: changing the dicts the
caller passed changes nothing, and a read snapshot's basis cannot be assigned to. A parent cycle is
refused even when it closes through an earlier (non-head) version. ADR-139 §§2, 9.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.source_catalog import CatalogRefusal, SourceCatalog
from tests.support.source_catalog import catalog_object, revision, source_group

T0 = datetime(2030, 1, 1, tzinfo=UTC)
REALM = "synthetic"
TENANT = "tenant-a"


def _basis() -> tuple[dict[str, Any], ...]:
    return ({"schema_uri": "urn:x", "kind": "Disposition", "id": "d-1", "nested": {"v": "1"}},)


def _assert_frozen(catalog: SourceCatalog, record_id: str, given: tuple[dict[str, Any], ...]):
    given[0]["id"] = "changed by the caller"
    given[0]["nested"]["v"] = "changed by the caller"
    state = catalog.record(REALM, record_id)
    assert state is not None
    stored = state.events[-1].basis
    assert stored[0]["id"] == "d-1" and stored[0]["nested"]["v"] == "1"
    with pytest.raises(TypeError):
        stored[0]["id"] = "tampered"  # type: ignore[index]
    with pytest.raises(TypeError):
        stored[0]["nested"]["v"] = "tampered"
    again = catalog.record(REALM, record_id)
    assert again is not None and again.events[-1].basis[0]["id"] == "d-1"


def test_a_retirement_basis_is_frozen_on_record() -> None:
    catalog = SourceCatalog()
    made = catalog.create_object(REALM, catalog_object(), "a", "c", T0, tenant_id=TENANT)
    basis = _basis()
    catalog.retire_object(REALM, made.ref.id, made.ref, basis, "a", "r", T0, tenant_id=TENANT)
    _assert_frozen(catalog, made.ref.id, basis)


def test_a_resolution_basis_is_frozen_on_record() -> None:
    catalog = SourceCatalog()
    made = catalog.create_object(REALM, catalog_object(), "a", "c", T0, tenant_id=TENANT)
    group = catalog.create_group(
        REALM, source_group([made.body()["ref"]]), "a", "g", T0, tenant_id=TENANT
    )
    basis = _basis()
    catalog.resolve_group(REALM, group.ref.id, group.ref, basis, "a", "r", T0, tenant_id=TENANT)
    _assert_frozen(catalog, group.ref.id, basis)


def test_a_parent_cycle_through_an_earlier_version_is_refused() -> None:
    """P@1; X@1 names P@1; X is revised to X@2 with no parent. P may not now name X@1: that
    version still names P, so P would be its own ancestor."""
    catalog = SourceCatalog()
    p1 = catalog.create_object(
        REALM, catalog_object("publisher", ["P"]), "a", "c", T0, tenant_id=TENANT
    )
    x1 = catalog.create_object(
        REALM,
        catalog_object("publishing_system", ["X"], parents=[p1.body()["ref"]]),
        "a",
        "c",
        T0,
        tenant_id=TENANT,
    )
    catalog.revise_object(
        REALM, x1.ref.id, revision(x1.body(), parent_refs=[]), "a", "r", T0, tenant_id=TENANT
    )
    with pytest.raises(CatalogRefusal) as raised:
        catalog.revise_object(
            REALM,
            p1.ref.id,
            revision(p1.body(), parent_refs=[x1.body()["ref"]]),
            "a",
            "r",
            T0,
            tenant_id=TENANT,
        )
    assert ("/parent_refs/0", "parent_cycle") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
    state = catalog.record(REALM, p1.ref.id)
    assert state is not None and len(state.versions) == 1
