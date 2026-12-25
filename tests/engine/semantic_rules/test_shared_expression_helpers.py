"""The rule owner's shared helpers for other semantic owners (ADR-188 §1): ``decode_c202`` is the
one C202 decoding path, ``value_citations`` walks a value ``IRExpression`` with the same bounds and
handle rule as a condition, ``value_selectors`` lists the selectors it reads and
``SemanticRules.judge_citations`` judges another owner's citations exactly as the owner's own."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_rules import (
    Citation,
    RuleRefusal,
    decode_c202,
    value_citations,
    value_selectors,
)
from tests.support.semantic_rules import REALM, TENANT, journey_instance, rules_world

EMISSION_INDEX = 17


def _read(selector: str) -> dict[str, Any]:
    return {"op": "read", "selector": selector}


def test_decode_c202_validates_through_the_one_validator() -> None:
    body = journey_instance(EMISSION_INDEX)
    assert decode_c202(body, "EmissionRule", "emission_schema_invalid") == body
    with pytest.raises(RuleRefusal) as caught:
        decode_c202({**body, "extra": 1}, "EmissionRule", "emission_schema_invalid")
    assert (caught.value.kind, caught.value.code) == ("invalid", "emission_schema_invalid")


def test_value_selectors_lists_reads_in_document_order() -> None:
    expression = {
        "op": "compose_key",
        "components": [_read("permit:/fields/a"), {"op": "preserve_native",
                                                    "input": _read("permit:/fields/b")}],
    }  # fmt: skip
    assert value_selectors(expression) == ["permit:/fields/a", "permit:/fields/b"]
    assert value_selectors(_read("permit:$source_record")) == ["permit:$source_record"]


def test_value_citations_keep_the_handle_rule() -> None:
    action = journey_instance(EMISSION_INDEX)["action"]
    assert value_citations(action["value_expression"], "/v") == []
    assert value_citations(action["subject_expression"], "/s") == []
    fed = {"op": "normalize_text", "input": _read("permit:$source_record"),
           "transform_rule_ref": action["valid_extent_rule_ref"]}  # fmt: skip
    with pytest.raises(RuleRefusal) as caught:
        value_citations(fed, "/v")
    assert caught.value.pointer == "/v/input/selector"


def test_value_citations_name_each_reference_and_slot() -> None:
    ref = journey_instance(EMISSION_INDEX)["action"]["valid_extent_rule_ref"]
    expression = {"op": "normalize_text", "input": _read("permit:/fields/name"),
                  "transform_rule_ref": ref}  # fmt: skip
    (citation,) = value_citations(expression, "/e")
    assert (citation.pointer, citation.slot) == (
        "/e/transform_rule_ref",
        "transform:normalize_text",
    )


def test_judge_citations_is_the_owners_own_judge() -> None:
    world = rules_world()
    recorded = world.rule(journey_instance(6))
    citation = Citation("/e/condition_rule_ref", dict(recorded.ref), "condition_rule")
    with pytest.raises(RuleRefusal) as caught:
        world.rules.judge_citations(REALM, [citation], tenant_id=TENANT)
    assert caught.value.code == "condition_rule_not_condition"
    condition = world.rule(journey_instance(10))
    world.rules.judge_citations(
        "synthetic",
        [Citation("/e/condition_rule_ref", dict(condition.ref), "condition_rule")],
        tenant_id=TENANT,
    )
    unresolved = Citation("/e/x", {**dict(condition.ref), "digest": "0" * 64}, "condition_rule")
    with pytest.raises(RuleRefusal) as missing:
        world.rules.judge_citations(REALM, [unresolved], tenant_id=TENANT)
    assert missing.value.code == "reference_unresolved"
