"""The policy-record validator accepts only JSON text: a string or member name holding a lone
surrogate (U+D800-U+DFFF alone, which no JSON text can encode) is refused with its ``SchemaError``,
as the shared schema validator refuses it as non-JSON. A character outside the Basic Multilingual
Plane is one code point, never a surrogate, and stays valid. A tuple is walked as an array, and a
container met again (cyclic or shared) is walked once, so the walk ends and the schema decides.
See ADR-108 §8 (finding F-030).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.use_policy import Evaluation, evaluate_use
from engine.use_policy.record_schemas import SchemaError, validate
from engine.use_policy.records import USE_EVALUATION
from tests.support.deadlines import time_limit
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


def test_a_string_holding_a_surrogate_inside_a_tuple_is_refused(record: dict[str, Any]) -> None:
    """A tuple is walked as an array (the schema accepts a tuple of clean strings here)."""
    clean = {**record["request_scope"], "actors": ("svc",)}
    validate(USE_EVALUATION, {**record, "request_scope": clean})
    scope = {**record["request_scope"], "actors": ("svc-\ud800",)}
    with pytest.raises(SchemaError, match="lone surrogate"):
        validate(USE_EVALUATION, {**record, "request_scope": scope})


def _cyclic_list() -> list[object]:
    cyclic: list[object] = ["svc"]
    cyclic.append(cyclic)
    return cyclic


def _cyclic_mapping() -> dict[str, object]:
    cyclic: dict[str, object] = {"k": "v"}
    cyclic["self"] = cyclic
    return cyclic


def _shared_dag(depth: int = 64) -> list[object]:
    """One container per level, each holding the level below twice: 2**depth paths."""
    node: list[object] = ["x"]
    for _ in range(depth):
        node = [node, node]
    return node


@pytest.mark.parametrize(
    ("where", "build", "refusal"),
    [
        pytest.param("extra", _cyclic_list, "unexpected properties", id="cyclic-list-member"),
        pytest.param("extra", _cyclic_mapping, "unexpected properties", id="cyclic-mapping"),
        pytest.param("extra", _shared_dag, "unexpected properties", id="shared-dag-member"),
        pytest.param("actors", _cyclic_list, "actors/1", id="cyclic-actors-array"),
    ],
)
def test_a_cyclic_or_shared_value_terminates_and_the_schema_decides(
    record: dict[str, Any], where: str, build: Callable[[], object], refusal: str
) -> None:
    """A container met again (cyclic, or shared at two paths) is walked once, so the JSON-text
    walk ends, and the value is then judged by the schema: an unconstrained member is refused as
    unexpected, a cycle inside a string array is refused at its non-string item."""
    value = build()  # built in the test, not at collection
    if where == "actors":
        instance = {**record, "request_scope": {**record["request_scope"], "actors": value}}
    else:
        instance = {**record, where: value}
    with time_limit(5), pytest.raises(SchemaError, match=refusal):
        validate(USE_EVALUATION, instance)


def test_a_surrogate_in_a_shared_container_is_refused(record: dict[str, Any]) -> None:
    """A shared container holding a lone surrogate is still refused: walking it once suffices."""
    shared = ["svc-\ud800"]
    scope = {**record["request_scope"], "actors": shared}
    with time_limit(5), pytest.raises(SchemaError, match="lone surrogate"):
        validate(USE_EVALUATION, {**record, "request_scope": scope, "extra": shared})
