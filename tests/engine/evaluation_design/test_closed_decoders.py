"""The eleven closed E201 decoders agree with the one validator over a registry extended with the
E201 evaluation definitions (AC-AUTH; never a second production validator).

Every member of a valid synthetic body is deleted, replaced by each of a fixed set of wrong values,
and every object gains an undeclared member; each mutant must be accepted by the decoder exactly
when the oracle accepts it. The one deliberate difference: stored text never holds a NUL (the
decoders refuse it with ``nul_character``; JSON Schema has no such rule). The wrong values include
a digest with a trailing newline and an integral float (ADR-226 §3). The vocabularies are the
contract's own enums.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from engine.evaluation_design import (
    DesignRefusal,
    decode_confidence,
    decode_frame,
    decode_label,
    decode_manifest,
    decode_metric_policy,
    decode_minimum_sample,
    decode_promotion,
    decode_rubric,
    decode_rules,
    decode_split_policy,
    decode_strata,
)
from engine.evaluation_design import vocabulary as v
from tests.engine.evaluation_design.support import e201_defs, oracle_valid
from tests.support import evaluation_design as s

# ``"f" * 64 + "\n"``: a digest followed by a trailing newline (Python's ``$`` would accept it,
# the validator's ECMA-262 ``pattern`` does not); ``120.0``: an integral number, which JSON
# Schema's ``integer`` accepts (ADR-226 §3). Both are judged by both, in both directions.
WRONG: tuple[Any, ...] = (
    None, "", "x", 0, -1, 1.5, True, [], {}, "a" * 5000, "f" * 64 + "\n", 120.0,
)  # fmt: skip
Decoder = Callable[[Any], dict[str, Any]]


def _bodies() -> dict[str, tuple[Decoder, dict[str, Any]]]:
    world = s.design_world()
    frame = world.frozen()
    authored = {
        v.MINIMUM_SAMPLE_KIND: world.refs["minimum"],
        v.CONFIDENCE_KIND: world.refs["confidence"],
        v.PROMOTION_KIND: world.refs["promotion"],
    }
    rule = {"field": "jurisdiction", "operator": "eq", "values": ["US-NY"], "reason": "r"}
    gating = s.metric(threshold=0.5, direction="at_least")
    return {
        "EvaluationOpportunityManifest": (decode_manifest, s.manifest_body()),
        "StrataPolicy": (decode_strata, s.strata_body()),
        "EvaluationRuleSet": (decode_rules, s.rules_body(rules=[rule])),
        "MinimumSamplePolicy": (decode_minimum_sample, s.minimum_sample_body()),
        "ConfidenceMethod": (decode_confidence, s.confidence_body()),
        "PromotionPredicate": (decode_promotion, s.promotion_body()),
        "FrameDraft": (decode_frame, world.frame_body()),
        "LabelDecision": (decode_label, world.label_body(frame)),
        "EvaluationMetricPolicy": (
            decode_metric_policy,
            s.metric_policy_body(authored, metrics=[gating, s.metric("recall")]),
        ),
        "EvaluationSplitPolicy": (decode_split_policy, s.split_body()),
        "EvaluationRubric": (decode_rubric, s.rubric_body()),
    }


BODIES = _bodies()


def _paths(value: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    yield path
    if isinstance(value, dict):
        for key in value:
            yield from _paths(value[key], (*path, key))
    elif isinstance(value, list) and value:
        yield from _paths(value[0], (*path, 0))


def _mutants(body: dict[str, Any]) -> Iterator[tuple[str, Any]]:
    for path in _paths(body):
        holder: Any = body
        for key in path:
            holder = holder[key]
        if isinstance(holder, dict):
            mutant = copy.deepcopy(body)
            target: Any = mutant
            for key in path:
                target = target[key]
            target["undeclared"] = 1
            yield f"{path}+undeclared", mutant
        if not path:
            continue
        replacements: list[Any] = list(WRONG)
        if isinstance(path[-1], str):
            replacements.append(_DELETE)
        for wrong in replacements:
            mutant = copy.deepcopy(body)
            target = mutant
            for key in path[:-1]:
                target = target[key]
            if wrong is _DELETE:
                del target[path[-1]]
            else:
                target[path[-1]] = copy.deepcopy(wrong)
            yield f"{path}={'<deleted>' if wrong is _DELETE else repr(wrong)[:12]}", mutant


_DELETE = object()


def _decodes(decoder: Decoder, body: Any) -> bool:
    try:
        decoder(copy.deepcopy(body))
    except DesignRefusal:
        return False
    return True


@pytest.mark.parametrize("definition", sorted(BODIES))
def test_the_valid_body_passes_both(definition: str) -> None:
    decoder, body = BODIES[definition]
    assert _decodes(decoder, body)
    assert oracle_valid(copy.deepcopy(body), definition)


@pytest.mark.parametrize("definition", sorted(BODIES))
def test_every_mutant_is_decoded_exactly_when_the_oracle_accepts_it(definition: str) -> None:
    decoder, body = BODIES[definition]
    disagreements = [
        (name, decoded)
        for name, mutant in _mutants(body)
        if (decoded := _decodes(decoder, mutant)) != oracle_valid(copy.deepcopy(mutant), definition)
    ]
    assert disagreements == []
    assert sum(1 for _ in _mutants(body)) > 20


@pytest.mark.parametrize("definition", sorted(BODIES))
def test_a_nul_in_any_text_is_refused_though_the_schema_admits_it(definition: str) -> None:
    decoder, body = BODIES[definition]
    texts = 0
    codes: set[str] = set()
    for path in _paths(body):
        holder: Any = body
        for key in path:
            holder = holder[key]
        if not isinstance(holder, str) or not path:
            continue
        mutant = copy.deepcopy(body)
        target: Any = mutant
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = holder + "\x00"
        texts += 1
        with pytest.raises(DesignRefusal) as caught:
            decoder(mutant)
        codes.add(caught.value.code)
    assert texts > 0
    assert "nul_character" in codes


@pytest.mark.parametrize(
    ("definition", "member", "ours"),
    [
        ("LabelDecision", "verdict", v.VERDICTS),
        ("LabelDecision", "truth_basis", v.TRUTH_BASES),
        ("LabelDecision", "original_truth_verdict", v.TRUTH_VERDICTS),
        ("EvaluationSplitPolicy", "grouping_dimensions", v.GROUPING_DIMENSIONS),
        ("ConfidenceMethod", "method", v.CONFIDENCE_METHODS),
        ("EvaluationRuleSet", "combination", v.COMBINATIONS),
        ("FrameDraft", "query_ids", v.QUERY_IDS),
        ("FrameDraft", "correction_ids", v.CORRECTION_IDS),
    ],
)
def test_the_vocabularies_are_the_contracts_enums(
    definition: str, member: str, ours: tuple[str, ...]
) -> None:
    schema = e201_defs()[definition]["properties"][member]
    enum = schema.get("enum") or schema["items"]["enum"]
    assert tuple(enum) == tuple(ours)


def test_the_nested_vocabularies_are_the_contracts_enums() -> None:
    defs = e201_defs()
    metric = defs["EvaluationMetricPolicy"]["properties"]["metrics"]["items"]["properties"]
    assert tuple(metric["metric"]["enum"]) == v.METRICS
    assert tuple(metric["aggregation"]["enum"]) == v.AGGREGATIONS
    assert tuple(metric["direction"]["enum"]) == v.DIRECTIONS
    assert metric["unknown_rule"]["const"] == v.UNKNOWN_RULE
    policy = defs["EvaluationMetricPolicy"]["properties"]
    assert policy["fixed_error_priority"]["const"] == v.FIXED_ERROR_PRIORITY
    assert policy["author_can_lock"]["const"] is False
    assignment = defs["EvaluationSplitPolicy"]["properties"]["assignments"]["items"]["properties"]
    assert tuple(assignment["partition"]["enum"]) == v.PARTITIONS
    rule = defs["EvaluationRuleSet"]["properties"]["rules"]["items"]["properties"]
    assert tuple(rule["operator"]["enum"]) == v.RULE_OPERATORS
    # A rule's field is free text in the contract; the freeze evaluates exactly the opportunity's
    # scalar members and refuses any other (``rule_field_unknown``).
    assert rule["field"]["type"] == "string"
    opportunity = defs["EvaluationOpportunityManifest"]["properties"]["opportunities"]["items"]
    scalars = tuple(
        name
        for name, member in opportunity["properties"].items()
        if member.get("type") == "string"
        or [branch.get("type") for branch in member.get("anyOf", ())] == ["string", "null"]
    )
    assert scalars == v.OPPORTUNITY_FIELDS
    inspection = defs["EvaluationSplitInspection"]["properties"]
    assert tuple(inspection["contamination_state"]["enum"]) == v.CONTAMINATION_STATES


def test_a_decoded_body_carries_exactly_the_contract_members() -> None:
    for definition, (decoder, body) in BODIES.items():
        assert tuple(decoder(copy.deepcopy(body))) == tuple(
            e201_defs()[definition]["properties"]
        ), definition


def test_the_seeded_control_the_oracle_refuses_a_wrong_verdict() -> None:
    _, body = BODIES["LabelDecision"]
    assert not oracle_valid(body | {"verdict": "true"}, "LabelDecision")


def test_a_trailing_newline_digest_and_an_integral_float_are_judged_as_the_oracle_does() -> None:
    _, frame = BODIES["FrameDraft"]
    newline = copy.deepcopy(frame)
    newline["opportunity_manifest_ref"]["digest"] = "f" * 64 + "\n"
    assert not oracle_valid(copy.deepcopy(newline), "FrameDraft")
    assert not _decodes(decode_frame, newline)
    _, label = BODIES["LabelDecision"]
    integral = copy.deepcopy(label) | {"active_seconds": 120.0}
    assert oracle_valid(copy.deepcopy(integral), "LabelDecision")
    assert decode_label(integral)["active_seconds"] == 120
    _, promotion = BODIES["PromotionPredicate"]
    artifact = copy.deepcopy(promotion)
    artifact["max_scope"]["population_ref"]["digest"] = "e" * 64 + "\n"
    assert not oracle_valid(copy.deepcopy(artifact), "PromotionPredicate")
    assert not _decodes(decode_promotion, artifact)
