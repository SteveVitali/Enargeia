"""AC3: the one fixture-schema validator (DATA00F0's ``schema_validator``) checks the pinned review
journey's typed rule and operator-registry bodies; this owner decodes exactly those bodies through
it, and a wrong, incomplete or substituted body is refused. Passing is structural conformance only:
no eligibility, compilation or activation is claimed."""

from __future__ import annotations

from typing import Any

import pytest

from engine.schemas import C202, schema_validator
from engine.semantic_rules import RuleRefusal, decode_registry, decode_rule
from engine.synthetic import REALM as JOURNEY_REALM
from engine.synthetic.contract_cases import check_contract_cases
from engine.synthetic.review_journey import load_journey
from tests.support.semantic_rules import OPERATORS_INDEX, RULE_INDEXES, journey_instance

OWNED = {f"/x_review_journey/artifacts/{i}" for i in (*RULE_INDEXES, OPERATORS_INDEX)}


def _valid(instance: Any, definition: str) -> bool:
    result = schema_validator().validate(
        instance, C202.uri, f"/$defs/{definition}", version=C202.version, digest=C202.sha256
    )
    return bool(result.valid)


def test_the_journey_cases_of_these_kinds_pass_the_one_validator() -> None:
    """The contract-case run over the pinned journey passes, and its outcomes for the eight rules
    and the operator registry are schema-validated passes; its qualification claims no
    eligibility."""
    report = check_contract_cases(load_journey(realm=JOURNEY_REALM))
    assert report.passed
    owned = [o for o in report.outcomes if o.assignment.case_selector in OWNED]
    assert len(owned) == len(OWNED) == 9
    assert all(o.passed and o.valid and o.expected_valid and o.schema_validated for o in owned)
    assert "no runtime eligibility" in report.qualification


@pytest.mark.parametrize("index", RULE_INDEXES)
def test_each_journey_rule_decodes_exactly_through_the_validator(index: int) -> None:
    instance = journey_instance(index)
    assert _valid(instance, "SemanticRule")
    assert decode_rule(instance) == instance


def test_the_journey_registry_decodes_exactly_through_the_validator() -> None:
    instance = journey_instance(OPERATORS_INDEX)
    assert _valid(instance, "OperatorRegistryVersion")
    assert decode_registry(instance) == instance


def _without(body: dict[str, Any], member: str) -> dict[str, Any]:
    return {k: v for k, v in body.items() if k != member}


@pytest.mark.parametrize(
    ("body", "decoder", "code"),
    [
        pytest.param(
            journey_instance(17), decode_rule, "rule_schema_invalid", id="emission-as-rule"
        ),
        pytest.param(
            journey_instance(6), decode_registry, "registry_schema_invalid", id="rule-as-registry"
        ),
        pytest.param(
            _without(journey_instance(6), "body"), decode_rule, "rule_schema_invalid", id="no-body"
        ),
        pytest.param(
            _without(journey_instance(OPERATORS_INDEX), "result_abi"),
            decode_registry,
            "registry_schema_invalid",
            id="no-result-abi",
        ),
        pytest.param(
            journey_instance(6) | {"extra": True}, decode_rule, "rule_schema_invalid", id="extra"
        ),
    ],
)
def test_a_wrong_incomplete_or_substituted_body_is_refused(
    body: dict[str, Any], decoder: Any, code: str
) -> None:
    with pytest.raises(RuleRefusal) as refused:
        decoder(body)
    assert (refused.value.kind, refused.value.code) == ("invalid", code)
