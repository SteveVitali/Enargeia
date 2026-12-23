"""Acquisition streams are source-group members resolved by their owner for the group's own
tenant (D-DISC01A-9, D-DISC01A-6 stream leg).

Once ``register_stream_members`` installs the resolver, a group of the tenant's exact current
stream versions freezes; a superseded or retired version is refused or marked as such when the
group is re-frozen; another tenant's stream is absent to the group, so it can neither be probed
nor frozen into it. ADR-150 §6.
"""

from __future__ import annotations

import pytest

from engine.source_catalog import CatalogRef, CatalogRefusal
from tests.support.native_contracts import OTHER, REALM, TENANT, ContractWorld
from tests.support.source_catalog import source_group


def _member(ref_document: dict[str, object]) -> CatalogRef:
    return CatalogRef.of(ref_document)  # type: ignore[arg-type]


def test_stream_members_are_refused_until_their_owner_registers(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    stream = world.create_stream()
    with pytest.raises(CatalogRefusal) as raised:
        world.catalog.create_group(REALM, source_group([stream.ref.document()]), "e", "g",
                                   world.now, tenant_id=TENANT)  # fmt: skip
    assert "member_kind_unavailable" in {p.code for p in raised.value.problems}


def test_a_group_freezes_exact_current_stream_versions(contracts_world: ContractWorld) -> None:
    world = contracts_world
    world.contracts.register_stream_members()
    stream = world.create_stream()
    group = world.catalog.create_group(REALM, source_group([stream.ref.document()]), "e", "g",
                                       world.now, tenant_id=TENANT)  # fmt: skip
    assert [m.state for m in group.members] == ["current"]
    revised = world.contracts.revise_stream(REALM, stream.ref.id, stream.body(), "e", "c",
                                            world.now, tenant_id=TENANT)  # fmt: skip
    resolved = world.catalog.resolve_group(REALM, group.ref.id, group.ref, (), "e", "r",
                                           world.now, tenant_id=TENANT)  # fmt: skip
    assert [m.state for m in resolved.members] == ["superseded"]
    world.contracts.retire_stream(REALM, stream.ref.id, revised.ref, ({"id": "d"},), "e", "r",
                                  world.now, tenant_id=TENANT)  # fmt: skip
    again = world.catalog.resolve_group(REALM, group.ref.id, resolved.ref, (), "e", "r",
                                        world.now, tenant_id=TENANT)  # fmt: skip
    assert [m.state for m in again.members] == ["retired"]


def test_another_tenants_stream_is_absent_to_the_group(contracts_world: ContractWorld) -> None:
    world = contracts_world
    world.contracts.register_stream_members()
    stream = world.create_stream()
    member = _member(stream.ref.document())
    assert world.contracts.stream_member_state(REALM, OTHER, member) == "absent"
    assert world.catalog.member_state(REALM, member, tenant_id=OTHER) == "absent"
    with pytest.raises(CatalogRefusal) as raised:
        world.catalog.create_group(REALM, source_group([stream.ref.document()]), "o", "g",
                                   world.now, tenant_id=OTHER)  # fmt: skip
    assert "member_absent" in {p.code for p in raised.value.problems}
    inexact = stream.ref.document() | {"version": "7"}
    assert world.contracts.stream_member_state(REALM, TENANT, _member(inexact)) == "absent"
