"""AC1/AC2 (rule bodies): an evidence selector names each selector once; a valid-extent rule's
selectors follow its mode and an ``unknown`` extent never claims a known endpoint (F3: "no
proposal invents known intervals"); a multiplicity rule has a measure rule exactly when it
aggregates a declared measure and deduplicates by each witness once."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_rules import RULE_KIND
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import TENANT, RulesWorld, artifact_ref, journey_instance

SELECTOR, EXTENT, MULTIPLICITY = 7, 9, 13


def _rule(index: int, **body: Any) -> dict[str, Any]:
    rule = journey_instance(index)
    rule["body"] |= body
    return rule


@pytest.mark.parametrize(
    ("rule", "code", "pointer"),
    [
        pytest.param(
            _rule(SELECTOR, cell_or_region_selectors=["/fields/status", "/fields/status"]),
            "selector_repeated",
            "/body/cell_or_region_selectors/1",
            id="selector-twice",
        ),
        pytest.param(
            _rule(EXTENT, start_selector="permit:/fields/start"),
            "extent_selector_mismatch",
            "/body/start_selector",
            id="unknown-mode-with-start",
        ),
        pytest.param(
            _rule(EXTENT, mode="point_from_field"),
            "extent_selector_mismatch",
            "/body/start_selector",
            id="point-without-start",
        ),
        pytest.param(
            _rule(EXTENT, mode="interval_from_fields", start_selector="permit:/fields/a"),
            "extent_selector_mismatch",
            "/body/end_selector",
            id="interval-without-end",
        ),
        pytest.param(
            _rule(
                EXTENT,
                mode="point_from_field",
                start_selector="permit:/fields/a",
                end_selector="permit:/fields/b",
            ),
            "extent_selector_mismatch",
            "/body/end_selector",
            id="point-with-end",
        ),
        pytest.param(
            _rule(MULTIPLICITY, aggregate="declared_measure"),
            "measure_rule_mismatch",
            "/body/measure_rule_ref",
            id="measure-without-rule",
        ),
        pytest.param(
            _rule(
                MULTIPLICITY, deduplicate_witnesses_by=["permit.occurrence", "permit.occurrence"]
            ),
            "witness_repeated",
            "/body/deduplicate_witnesses_by/1",
            id="witness-twice",
        ),
    ],
)
def test_an_inconsistent_rule_body_is_refused(
    rules: RulesWorld, rule: dict[str, Any], code: str, pointer: str
) -> None:
    assert refused(lambda: rules.rule(rule)) == ("invalid", code, pointer)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param(
            {"mode": "point_from_field", "start_selector": "permit:/fields/a"}, id="point"
        ),
        pytest.param(
            {
                "mode": "interval_from_fields",
                "start_selector": "permit:/fields/a",
                "end_selector": "permit:/fields/b",
            },
            id="interval",
        ),
        pytest.param({"mode": "explicit_relation_scope"}, id="relation-scope"),
    ],
)
def test_each_extent_mode_records_with_its_selectors(rules: RulesWorld, changes: Any) -> None:
    assert rules.rule(_rule(EXTENT, **changes)).kind == RULE_KIND


@pytest.mark.parametrize(
    ("path", "value", "pointer"),
    [
        pytest.param(("kind",), "state_interval", "/body/extent/kind", id="interval-kind"),
        pytest.param(("start", "state"), "known", "/body/extent/start/state", id="known-start"),
        pytest.param(("end", "state"), "known", "/body/extent/end/state", id="known-end"),
    ],
)
def test_an_unknown_extent_never_claims_a_known_endpoint(
    rules: RulesWorld, path: tuple[str, ...], value: str, pointer: str
) -> None:
    rule = _rule(EXTENT)
    node = rule["body"]["extent"]
    for name in path[:-1]:
        node = node[name]
    node[path[-1]] = value
    assert refused(lambda: rules.rule(rule)) == (
        "invalid",
        "extent_invents_known_interval",
        pointer,
    )


def test_a_declared_measure_with_its_rule_records(rules: RulesWorld) -> None:
    """The measure rule resolves exactly (ADR-186 §4: it is a pinned artifact, never a record of
    this owner, which has no measure rule kind; was a recorded condition rule before)."""
    measure = artifact_ref("ArtifactDescriptor", "measure-fixture")
    rules.artifacts.pin(TENANT, measure)
    rule = _rule(MULTIPLICITY, aggregate="declared_measure", measure_rule_ref=measure)
    assert rules.rule(rule).kind == RULE_KIND
    rule["body"]["measure_rule_ref"] = measure | {"digest": "e" * 64}
    assert refused(lambda: rules.rule(rule))[1] == "reference_unresolved"


@pytest.mark.parametrize("index", [10, 13], ids=["condition-rule", "multiplicity-rule"])
def test_a_recorded_rule_is_never_a_measure_rule(rules: RulesWorld, index: int) -> None:
    """No rule body kind of this owner is a measure rule (ADR-186 §4, audit F4)."""
    recorded = rules.rule(journey_instance(index))
    rule = _rule(MULTIPLICITY, aggregate="declared_measure", measure_rule_ref=dict(recorded.ref))
    assert refused(lambda: rules.rule(rule)) == (
        "invalid",
        "reference_kind_not_allowed",
        "/body/measure_rule_ref",
    )


def test_a_transform_is_never_a_measure_rule(rules: RulesWorld) -> None:
    rules.registry("lookup_codebook")
    lookup = rules.transform("lookup_codebook")
    rule = _rule(MULTIPLICITY, aggregate="declared_measure", measure_rule_ref=dict(lookup.ref))
    assert refused(lambda: rules.rule(rule))[1] == "reference_kind_not_allowed"
