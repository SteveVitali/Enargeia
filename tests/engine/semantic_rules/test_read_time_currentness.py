"""Currentness: what a record cites is judged again at every read; a cited artifact no longer
pinned, no longer reviewed, or a cited record whose own citations no longer hold, is named as an
omission (never hidden), unknown authority is reported as unknown (never as current), and the
record itself never changes."""

from __future__ import annotations

from engine.semantic_rules import Currentness
from tests.support.semantic_rules import (
    GEOMETRY_REFS,
    REALM,
    TENANT,
    TRANSFORM_OPERATORS,
    RulesWorld,
    condition,
    read,
    registry_body,
)


def test_a_current_record_has_no_omission(rules: RulesWorld) -> None:
    recorded = rules.registry()
    assert rules.rules.currentness(REALM, recorded) == Currentness((), False)


def test_an_unpinned_or_unreviewed_operator_artifact_is_named(rules: RulesWorld) -> None:
    recorded = rules.registry()
    before = recorded.document()
    entry = registry_body()["operators"][0]
    rules.artifacts.unpin(TENANT, entry["contract_ref"])
    rules.artifacts.pin(TENANT, entry["implementation_ref"], "recorded")
    judged = rules.rules.currentness(REALM, recorded)
    assert judged.omissions == (
        "reference_unresolved:/operators/0/contract_ref",
        "reference_not_reviewed:/operators/0/implementation_ref",
    )
    assert recorded.document() == before


def test_unknown_authority_is_unknown_never_current(rules: RulesWorld) -> None:
    recorded = rules.registry()
    rules.artifacts.unknown = True
    assert rules.rules.currentness(REALM, recorded) == Currentness((), True)


def test_a_cited_record_that_no_longer_holds_makes_its_citer_stale(rules: RulesWorld) -> None:
    rules.registry(*TRANSFORM_OPERATORS)
    geometry = rules.transform("normalize_geometry")
    node = {
        "op": "normalize_geometry",
        "input": read("permit:/fields/geom"),
        "transform_rule_ref": dict(geometry.ref),
    }
    rule = rules.rule(condition({"op": "is_known", "input": node}))
    assert rules.rules.currentness(REALM, rule) == Currentness((), False)
    rules.artifacts.unpin(TENANT, dict(GEOMETRY_REFS)["pipeline_ref"])
    assert rules.rules.currentness(REALM, geometry).omissions == (
        "reference_unresolved:/config/pipeline_ref",
    )
    assert rules.rules.currentness(REALM, rule).omissions == (f"cited_stale:{geometry.record_id}",)
    rules.artifacts.unknown = True
    assert rules.rules.currentness(REALM, rule) == Currentness((), True)
