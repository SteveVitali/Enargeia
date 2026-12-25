"""A relation is scope-qualified (ADR-190 §3): edges whose scopes are disjoint may relate one
source differently; overlapping or identical scopes are still ``relation_contradicted``."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_proposals import scopes_disjoint
from tests.support.semantic_knowledge import REALM, TENANT, profile_body
from tests.support.semantic_proposals import ProposalsWorld, _review_profile

from .support import refused

Doc = dict[str, Any]


def _wide(world: ProposalsWorld) -> Doc:
    """A mapping over a reviewed profile and view scoped to jurisdictions ``J-A`` and ``J-B``,
    with two edges on one source and target: ``equivalent_in_scope`` and ``approximate``."""
    k = world.knowledge
    scope = world.scope
    scope["jurisdictions"] = ["J-A", "J-B"]
    item = world.mapping_body()["edges"][0]["support"][0]
    view = k.evidence.add([item], identifier="view-wide", scope=scope, tenant=TENANT)
    profile = k.propose(k.create_profile(profile_body(view), tenant=TENANT), tenant=TENANT)
    _review_profile(k, profile, TENANT)
    found = k.profiles.profile(REALM, profile.profile_id, tenant_id=TENANT)
    assert found is not None
    body = world.mapping_body(profile_ref=dict(found.head.ref), evidence_view_ref=dict(view))
    body["scope"] = copy.deepcopy(scope)
    first = body["edges"][0]
    first["scope"] = copy.deepcopy(scope)
    second = copy.deepcopy(first)
    second["edge_id"] = "P-other-scope"
    second["relation"] = "approximate"
    body["edges"] = [first, second]
    return body


@pytest.mark.parametrize(
    ("first", "second", "ok"),
    [
        (["J-A"], ["J-B"], True),
        (["J-A", "J-B"], ["J-B"], False),
        (["J-A"], ["J-A"], False),
        ([], ["J-B"], False),
    ],
)
def test_contradiction_is_judged_where_edge_scopes_overlap(
    proposals: ProposalsWorld, first: list[str], second: list[str], ok: bool
) -> None:
    body = _wide(proposals)
    body["edges"][0]["scope"]["jurisdictions"] = first
    body["edges"][1]["scope"]["jurisdictions"] = second
    if ok:
        assert proposals.create_mapping(body).head.version == "1"
    else:
        found = refused(lambda: proposals.create_mapping(body))
        assert (found.code, found.pointer) == ("relation_contradicted", "/edges/1/relation")


def test_scopes_are_disjoint_only_by_a_listed_member_without_a_common_item(
    proposals: ProposalsWorld,
) -> None:
    base = proposals.scope
    other = copy.deepcopy(base) | {"jurisdictions": ["J-B"]}
    assert not scopes_disjoint(base, other)  # an empty list claims no restriction
    assert scopes_disjoint(base | {"jurisdictions": ["J-A"]}, other)
    assert not scopes_disjoint(base | {"task_kind": "elsewhere"}, base)  # fails closed
    ref = {"id": "s", "version": "1", "kind": "SourceRecord", "schema_version": "1",
           "digest": "3" * 64}  # fmt: skip
    assert not scopes_disjoint(base | {"source_refs": [ref]}, base | {"source_refs": [dict(ref)]})


@pytest.mark.parametrize(
    ("member", "mine", "theirs"),
    [
        ("family_ids", ["H3"], ["H4"]),
        ("source_refs", [{"id": "s-1", "version": "1"}], [{"id": "s-2", "version": "1"}]),
        ("representation_versions", ["rep-1"], ["rep-2"]),
    ],
)
def test_every_listed_scope_member_can_show_two_scopes_disjoint(
    proposals: ProposalsWorld, member: str, mine: list[object], theirs: list[object]
) -> None:
    """ADR-190 §3 (re-review NIT-4): each listed member, not only jurisdictions, shows two
    scopes disjoint when both list items and none is common; a shared item overlaps."""
    base = proposals.scope
    assert scopes_disjoint(base | {member: mine}, base | {member: theirs})
    assert not scopes_disjoint(base | {member: mine}, base | {member: mine + theirs})
