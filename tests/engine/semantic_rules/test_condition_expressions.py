"""AC1 (rules): a condition rule's interpreted expression is bounded (depth and nodes), every
reference it makes resolves exactly as its slot types it (a normalization node names a recorded
transform of that operator; a ``case`` names a recorded condition rule; a grammar, conversion or
codebook bound to a recorded transform agrees with it; model, key and other artifacts are pinned),
and the trusted native-subject handle never feeds a value-deriving operator. Nothing is
evaluated."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_rules import (
    MAX_EXPRESSION_DEPTH,
    MAX_EXPRESSION_NODES,
    RULE_KIND,
    is_source_handle,
)
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    OTHER,
    TENANT,
    TRANSFORM_OPERATORS,
    RulesWorld,
    artifact_ref,
    condition,
    journey_instance,
    read,
)

FIELD = read("permit:/fields/status")
HANDLE = read("permit:$source_record")


@pytest.fixture
def registered(rules: RulesWorld) -> RulesWorld:
    rules.registry(*TRANSFORM_OPERATORS)
    return rules


def eq(left: Any, right: Any) -> dict[str, Any]:
    return {"op": "eq", "left": left, "right": right}


def normalize(ref: Any, value: Any = FIELD, op: str = "normalize_text") -> dict[str, Any]:
    return {"op": op, "input": value, "transform_rule_ref": dict(ref)}


def _nested(depth: int) -> dict[str, Any]:
    expression: dict[str, Any] = {"op": "is_known", "input": FIELD}
    for _ in range(depth - 2):
        expression = {"op": "not", "condition": expression}
    return expression


def test_the_journey_condition_records(rules: RulesWorld) -> None:
    assert rules.rule(journey_instance(10)).kind == RULE_KIND


def test_an_expression_at_its_depth_bound_records_one_deeper_is_refused(rules: RulesWorld) -> None:
    assert rules.rule(condition(_nested(MAX_EXPRESSION_DEPTH))).kind == RULE_KIND
    kind, code, pointer = refused(lambda: rules.rule(condition(_nested(MAX_EXPRESSION_DEPTH + 1))))
    assert (kind, code) == ("invalid", "expression_too_deep")
    assert pointer is not None and pointer.startswith("/body/expression/condition")


def test_an_expression_over_its_node_bound_is_refused(rules: RulesWorld) -> None:
    within = {"op": "all", "conditions": [{"op": "is_known", "input": FIELD}] * 511}
    assert rules.rule(condition(within)).kind == RULE_KIND  # 1 + 511 * 2 = 1023 nodes
    over = {"op": "all", "conditions": [{"op": "is_known", "input": FIELD}] * 512}
    assert refused(lambda: rules.rule(condition(over)))[:2] == ("invalid", "expression_too_large")
    assert MAX_EXPRESSION_NODES == 1024


@pytest.mark.parametrize(
    "expression",
    [
        pytest.param(eq(HANDLE, read("licence:$source_record")), id="compare-handles"),
        pytest.param(eq({"op": "preserve_native", "input": HANDLE}, FIELD), id="preserve-a-handle"),
        pytest.param({"op": "is_present", "input": HANDLE}, id="present-handle"),
    ],
)
def test_a_handle_may_be_compared_or_preserved(rules: RulesWorld, expression: Any) -> None:
    assert rules.rule(condition(expression)).kind == RULE_KIND


def _deriving(registered: RulesWorld) -> list[tuple[str, dict[str, Any]]]:
    text = registered.transform("normalize_text")
    return [
        ("normalize_text", normalize(text.ref, HANDLE)),
        (
            "parse_decimal",
            {
                "op": "parse_decimal",
                "input": HANDLE,
                "grammar_ref": artifact_ref("ArtifactDescriptor", "IR-input-fixture"),
                "invalid_behavior": "abstain",
            },
        ),
        (
            "compose_key",
            {
                "op": "compose_key",
                "components": [FIELD, HANDLE],
                "namespace_ref": artifact_ref("ArtifactDescriptor", "IR-input-fixture"),
                "epoch_ref": artifact_ref("ArtifactDescriptor", "IR-input-fixture"),
            },
        ),
        (
            "nested-under-preserve",
            normalize(text.ref, {"op": "preserve_native", "input": HANDLE}),
        ),
    ]


def test_a_handle_never_feeds_a_value_deriving_operator(registered: RulesWorld) -> None:
    for name, node in _deriving(registered):
        kind, code, pointer = refused(lambda node=node: registered.rule(condition(eq(node, FIELD))))
        assert (kind, code) == ("invalid", "source_handle_derived"), name
        assert pointer is not None and pointer.endswith("/selector"), name


def test_the_handle_selector_forms() -> None:
    assert is_source_handle("$source_record") and is_source_handle("permit:$source_record")
    assert not is_source_handle("permit:/fields/$source_record_id")


def test_a_normalization_names_a_recorded_transform_of_its_operator(registered: RulesWorld) -> None:
    text = registered.transform("normalize_text")
    geometry = registered.transform("normalize_geometry")
    assert registered.rule(condition(eq(normalize(text.ref), FIELD))).kind == RULE_KIND
    wrong = condition(eq(normalize(geometry.ref), FIELD))
    assert refused(lambda: registered.rule(wrong)) == (
        "invalid",
        "transform_operator_mismatch",
        "/body/expression/left/transform_rule_ref",
    )
    stale = condition(eq(normalize(dict(text.ref) | {"version": "2"}), FIELD))
    assert refused(lambda: registered.rule(stale))[1] == "reference_unresolved"
    pinned = condition(eq(normalize(artifact_ref("ArtifactDescriptor", "IR-input-fixture")), FIELD))
    assert refused(lambda: registered.rule(pinned))[1] == "reference_kind_not_allowed"


def test_a_transform_of_another_tenant_never_resolves(registered: RulesWorld) -> None:
    registered.registry(*TRANSFORM_OPERATORS, tenant=OTHER)
    theirs = registered.transform("normalize_text", tenant=OTHER)
    body = condition(eq(normalize(theirs.ref), FIELD))
    assert refused(lambda: registered.rule(body))[1] == "reference_unresolved"


def _case(ref: Any) -> dict[str, Any]:
    return {
        "op": "case",
        "condition_rule_ref": dict(ref),
        "then": FIELD,
        "else": {"op": "abstain", "reason": "x"},
    }


def test_a_case_names_a_recorded_condition_rule(rules: RulesWorld) -> None:
    guard = rules.rule(journey_instance(10))
    assert rules.rule(condition(eq(_case(guard.ref), FIELD))).kind == RULE_KIND
    selector = rules.rule(journey_instance(7))
    assert refused(lambda: rules.rule(condition(eq(_case(selector.ref), FIELD)))) == (
        "invalid",
        "condition_rule_not_condition",
        "/body/expression/left/condition_rule_ref",
    )


@pytest.mark.parametrize("standing", ["reviewed", "recorded"])
def test_a_case_never_takes_a_pinned_artifact_as_its_condition(
    rules: RulesWorld, standing: str
) -> None:
    """A ``case`` condition is a recorded condition rule of this owner, never a pinned artifact
    however it stands (review MINOR-1: the surviving mutant M16)."""
    pinned = artifact_ref("ArtifactDescriptor", "guard-fixture")
    rules.artifacts.pin(TENANT, pinned, standing)
    assert refused(lambda: rules.rule(condition(eq(_case(pinned), FIELD)))) == (
        "invalid",
        "reference_kind_not_allowed",
        "/body/expression/left/condition_rule_ref",
    )


def _parse_date(ref: Any, **node: Any) -> dict[str, Any]:
    return {
        "op": "parse_date",
        "input": FIELD,
        "grammar_ref": dict(ref),
        "precision": "day",
        "timezone_basis": "not_applicable",
        "invalid_behavior": "abstain",
    } | node


def test_a_grammar_bound_to_a_recorded_transform_agrees_with_it(registered: RulesWorld) -> None:
    grammar = registered.transform("parse_date")
    assert registered.rule(condition(eq(_parse_date(grammar.ref), FIELD))).kind == RULE_KIND
    for change in (
        {"precision": "month"},
        {"timezone_basis": "unknown"},
        {"invalid_behavior": "retain_unparsed"},
    ):
        body = condition(eq(_parse_date(grammar.ref, **change), FIELD))
        assert refused(lambda body=body: registered.rule(body))[1] == "grammar_mismatch", change
    decimal = registered.transform("parse_decimal")
    body = condition(eq(_parse_date(decimal.ref), FIELD))
    assert refused(lambda: registered.rule(body))[1] == "transform_operator_mismatch"


def test_a_conversion_bound_to_a_recorded_transform_agrees_with_it(registered: RulesWorld) -> None:
    unit = registered.transform("convert_unit")
    node = {
        "op": "convert_unit",
        "input": FIELD,
        "conversion_rule_ref": dict(unit.ref),
        "source_unit": "ft",
        "target_unit": "m",
        "basis": "international foot",
    }
    assert registered.rule(condition(eq(node, FIELD))).kind == RULE_KIND
    body = condition(eq(node | {"target_unit": "cm"}, FIELD))
    assert refused(lambda: registered.rule(body))[1] == "grammar_mismatch"


def test_a_grammar_may_be_a_pinned_artifact_but_must_resolve(registered: RulesWorld) -> None:
    pinned = artifact_ref("ArtifactDescriptor", "IR-input-fixture")
    assert registered.rule(condition(eq(_parse_date(pinned), FIELD))).kind == RULE_KIND
    absent = artifact_ref("ArtifactDescriptor", "grammar-unpinned")
    assert refused(lambda: registered.rule(condition(eq(_parse_date(absent), FIELD))))[1] == (
        "reference_unresolved"
    )


def _model(**refs: Any) -> dict[str, Any]:
    pinned = artifact_ref("ArtifactDescriptor", "IR-input-fixture")
    return {
        "op": "model_classify",
        "inputs": [FIELD],
        "model_program_ref": pinned,
        "task_policy_ref": pinned,
        "result_schema_ref": pinned,
        "failure_behavior": "abstain",
    } | refs


def test_a_model_node_cites_pinned_artifacts_only(rules: RulesWorld) -> None:
    assert rules.rule(condition(eq(_model(), FIELD))).kind == RULE_KIND
    guard = rules.rule(journey_instance(10))
    body = condition(eq(_model(model_program_ref=dict(guard.ref)), FIELD))
    assert refused(lambda: rules.rule(body))[1] == "reference_kind_not_allowed"
    body = condition(eq(_model(task_policy_ref=artifact_ref("TaskPolicyVersion", "p")), FIELD))
    assert refused(lambda: rules.rule(body)) == (
        "invalid",
        "reference_unresolved",
        "/body/expression/left/task_policy_ref",
    )
