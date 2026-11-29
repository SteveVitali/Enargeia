"""The policy-record validator accepts only JSON text: a string or member name holding a lone
surrogate (U+D800-U+DFFF alone, which no JSON text can encode) is refused with its ``SchemaError``,
as the shared schema validator refuses it as non-JSON. A character outside the Basic Multilingual
Plane is one code point, never a surrogate, and stays valid. See ADR-108 §8 (finding F-030).
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.use_policy import Evaluation, evaluate_use
from engine.use_policy.record_schemas import SchemaError, validate
from engine.use_policy.records import USE_EVALUATION
from tests.support.use_policy import T1, World


@pytest.fixture
def record(policy_world: World) -> dict[str, Any]:
    policy_world.decide()
    policy_world.entitle()
    outcome = evaluate_use(policy_world.request(), policy_world.registry, policy_world.control, T1)
    assert isinstance(outcome, Evaluation)
    value = outcome.to_json()
    validate(USE_EVALUATION, value)
    return value


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("\ud800", id="lone-high-surrogate"),
        pytest.param("\udc00", id="lone-low-surrogate"),
        pytest.param("use-eval-\udc00", id="appended-low-surrogate"),
        pytest.param("\ud83d" + "\ude00", id="two-surrogate-code-points"),
    ],
)
def test_a_string_holding_a_surrogate_is_refused(record: dict[str, Any], text: str) -> None:
    with pytest.raises(SchemaError, match="lone surrogate"):
        validate(USE_EVALUATION, {**record, "id": text})


def test_a_nested_string_holding_a_surrogate_is_refused(record: dict[str, Any]) -> None:
    """The refusal applies at every depth (here a request-scope actor)."""
    scope = {**record["request_scope"], "actors": ["svc-\ud800"]}
    with pytest.raises(SchemaError, match="lone surrogate"):
        validate(USE_EVALUATION, {**record, "request_scope": scope})


def test_a_member_name_holding_a_surrogate_is_refused(record: dict[str, Any]) -> None:
    with pytest.raises(SchemaError, match="lone surrogate"):
        validate(USE_EVALUATION, {**record, "id\ud800": "x"})


def test_a_character_outside_the_basic_plane_is_valid(record: dict[str, Any]) -> None:
    """Control: an astral character (one code point) is ordinary JSON text."""
    validate(USE_EVALUATION, {**record, "id": "use-eval-\U0001f600"})
