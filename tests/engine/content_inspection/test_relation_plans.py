"""Relation plans in accepted content: told with their change and their effect, counted, and never
with another's (ADR-312 §5). Synthetic fixture state only."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from tests.support.content_inspection import ContentWorld, content, effect, pinning, plan
from tests.support.normalization import AT
from tests.support.release_holds import FixtureHolds
from tests.support.semantic_eligibility import TENANT

PLAN = ("RelationPlan", "edge", "1")


def holding(*plans: Any, effects: Any = None) -> ContentWorld:
    """One change that holds the assertion ``a`` and ``plans``."""
    world = ContentWorld()
    edges = [effect("a")] if effects is None else effects
    world.records.accept("g", content("ContentManifest", "m", edges, relation_plans=list(plans)))
    return world


def commit(world: ContentWorld) -> Any:
    return world.reader().reading(world.conn, TENANT, AT).commit("g")


def code(world: ContentWorld) -> str:
    with pytest.raises(CommitRefusal) as caught:
        commit(world)
    return caught.value.code


def test_a_plan_is_told_with_its_change_and_its_effect() -> None:
    edge = plan("edge", effect("a"))
    found = commit(holding(edge))
    assert found.whole and found.body["relation_plans"] == [edge]
    assert found.change.plans == (PLAN,)


def test_a_partition_with_a_plan_is_told() -> None:
    edge, world = plan("edge", effect("a")), ContentWorld()
    parts = [
        content("PartitionContent", "p-0", [effect("a")], partition_id="0"),
        content("PartitionContent", "p-1", [], partition_id="1", relation_plans=[edge]),
    ]
    world.records.accept("g", pinning("m", parts), *parts)
    assert commit(world).whole
    told = (
        world.reader().reading(world.conn, TENANT, AT).partition(("PartitionContent", "p-1", "1"))
    )
    assert told.body["relation_plans"] == [edge]


def test_a_plan_is_withheld_with_its_effect_and_while_a_repair_names_it() -> None:
    world = holding(plan("edge", effect("a")))
    world.use.denied.add("use-a")
    assert code(world) == "content_absent"
    world.use.denied.clear()
    world.holds = FixtureHolds(lambda node: False, lambda node, scope: node == PLAN)
    assert code(world) == "content_absent"
    world.holds = FixtureHolds(lambda node: False, lambda node, scope: None)
    assert code(world) == "content_unknown"


def test_a_plan_that_the_change_did_not_accept_is_not_told() -> None:
    world = holding(plan("edge", effect("a")))
    own = world.records.changes[TENANT, "g"].artifacts
    gone = {node: at for node, at in own.items() if node != PLAN}
    for artifacts in (gone, gone | {("RelationPlan", "another", "1"): own[PLAN]}):
        world.records.alter("g", artifacts=artifacts)
        assert code(world) == "accepted_rows_differ"


def test_a_plan_whose_effect_is_no_assertion_of_its_change_is_not_told() -> None:
    assert code(holding(plan("edge", effect("b")))) == "accepted_rows_differ"
    without = plan("edge", effect("a"))
    world = holding(without | {"effect": None, "decision": "candidate"})
    assert code(world) == "accepted_rows_differ"
