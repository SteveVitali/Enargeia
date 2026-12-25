"""The owner's own read and head guards, below the HTTP adapter: a tenantless grant never acts
platform-wide (403 ``platform_scope_required``, D-OPS03-10), identifiers and queries are bounded,
lists page by an opaque record cursor, and the item head is given only for the caller's record."""

from __future__ import annotations

from dataclasses import replace

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, PathParameter
from engine.workbench.semantic_proposals import SEMANTIC_PROPOSALS_PURPOSE, SemanticProposalsOwner
from tests.support.semantic_knowledge import T0, TENANT
from tests.support.semantic_proposals import ProposalsWorld, proposals_grant, proposals_world


@pytest.fixture
def owned() -> tuple[ProposalsWorld, SemanticProposalsOwner]:
    world = proposals_world()
    owner = SemanticProposalsOwner(
        world.mappings, world.joins, world.contracts, world.extensions, catalog()
    )
    return world, owner


def _grant(tenant: str | None = TENANT):  # type: ignore[no-untyped-def]
    scope = proposals_grant("principal", TENANT, "scope", T0, SEMANTIC_PROPOSALS_PURPOSE)
    return replace(scope, tenant_id=tenant, realm="synthetic")


def _refused(act):  # type: ignore[no-untyped-def]
    with pytest.raises(CommandRefusal) as caught:
        act()
    return caught.value


def test_a_tenantless_grant_is_platform_scope_required(
    owned: tuple[ProposalsWorld, SemanticProposalsOwner],
) -> None:
    _, owner = owned
    found = _refused(lambda: owner.read("sem_c04_1", _grant(None), "", {}, T0))
    assert (found.status, found.guard) == (403, "platform_scope_required")


def test_identifiers_and_item_queries_are_bounded(
    owned: tuple[ProposalsWorld, SemanticProposalsOwner],
) -> None:
    _, owner = owned
    for identifier in ("", "x" * 257, "a\x00b"):
        assert (
            _refused(lambda i=identifier: owner.read("sem_c04_2", _grant(), i, {}, T0)).status
            == 400
        )
    query = _refused(lambda: owner.read("sem_c12_2", _grant(), "x", {"limit": "1"}, T0))
    assert query.status == 400
    assert _refused(lambda: owner.read("sem_c04_2", _grant(), "absent", {}, T0)).status == 404


def test_lists_page_by_record_cursor(
    owned: tuple[ProposalsWorld, SemanticProposalsOwner],
) -> None:
    world, owner = owned
    made = [world.create_extension() for _ in range(3)]
    first = owner.read("sem_c12_1", _grant(), "", {"limit": "2"}, T0)
    ids = {m.record_id for m in made}
    assert len(first["items"]) == 2 and first["next_cursor"] in ids
    rest = owner.read("sem_c12_1", _grant(), "", {"cursor": first["next_cursor"]}, T0)
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None
    gone = _refused(lambda: owner.read("sem_c12_1", _grant(), "", {"cursor": "unknown"}, T0))
    assert gone.status == 410


def test_the_item_head_is_only_the_callers(
    owned: tuple[ProposalsWorld, SemanticProposalsOwner],
) -> None:
    world, owner = owned
    state = world.create_mapping()
    path = (PathParameter("id", state.record_id),)
    head = owner.target_head("sem_c04_6", path, _grant())
    assert head is not None and head.owner_head_refs[0].digest == state.head.ref["digest"]
    assert owner.target_head("sem_c04_6", path, _grant("tenant-b")) is None
    assert owner.target_head("sem_c04_6", path, _grant(None)) is None
    assert owner.target_head("sem_c12_5", path, _grant()) is None
