"""The use-policy seal under the codec's bounds (ADR-022 §§2-3, ADR-023 §2).

The gate seals every Evaluation and Binding through the codec's canonical ``encode``
(``gate._canonical``). That encode refuses a number whose canonical token exceeds
``MAX_NUMERIC_TOKEN`` and a value nested deeper than ``MAX_NESTING_DEPTH``. These tests pin what
the evaluator does then:

* an over-long number is reachable (a ``PolicySource`` may report any integer epoch): the
  evaluator and the gate treat that source as unavailable and return the exact F3
  ``PolicyGateFailure`` (``policy_service_unavailable``) before sealing anything, never a crash
  (ADR-131; before it, sealing raised ``CodecError``);
* over-deep nesting is not reachable: every record the gate seals is validated first against a
  closed schema whose deepest admitted value is far below the bound, and the sealing encoder
  itself refuses such a value with ``CodecError`` (``reject_nesting_depth``).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from typing import Any

import pytest

from engine.codec.canonical_json import MAX_NESTING_DEPTH, MAX_NUMERIC_TOKEN, CodecError
from engine.use_policy import (
    POLICY_BINDING,
    Evaluation,
    GateFailure,
    RecordVersion,
    ReleaseAudience,
    evaluate_use,
    gate,
    sealable_epoch,
)
from engine.use_policy.gate import _canonical
from engine.use_policy.record_schemas import _resolve
from engine.use_policy.records import USE_EVALUATION
from engine.use_policy.registry_records import PolicySnapshot
from tests.support.use_policy import T1, World

# 4097 significant digits: the canonical token (``1.11…1e4096``) exceeds the 4096 bound.
LONG_EPOCH = int("1" * (MAX_NUMERIC_TOKEN + 1))


@dataclasses.dataclass(frozen=True)
class _EpochSource:
    """A PolicySource reporting the registry's current snapshot at another epoch."""

    policy_world: World
    epoch: int

    def snapshot(self) -> PolicySnapshot | None:
        snapshot = self.policy_world.registry.snapshot()
        assert snapshot is not None
        return dataclasses.replace(snapshot, epoch=self.epoch)


@pytest.fixture
def ready(policy_world: World) -> World:
    policy_world.decide()
    policy_world.entitle()
    return policy_world


def test_an_ordinary_epoch_still_seals(ready: World) -> None:
    outcome = evaluate_use(ready.request(), _EpochSource(ready, 10**6), ready.control, T1)
    assert isinstance(outcome, Evaluation) and outcome.sealed


def test_an_over_long_epoch_is_an_unavailable_policy_source(ready: World) -> None:
    """A source whose epoch cannot be sealed is unavailable: the exact F3 failure, no evaluation
    and no exception (D-REPAIR01A-3)."""
    source = _EpochSource(ready, LONG_EPOCH)
    outcome = evaluate_use(ready.request(), source, ready.control, T1)
    assert isinstance(outcome, GateFailure)
    assert outcome.record["reason_code"] == "policy_service_unavailable"
    assert outcome.record["payload"] is None and outcome.record["execution_eligible"] is False


# The boundary: an all-nines integer of k digits encodes as ``9.9…9e<k-1>`` (k + 6 characters
# for k of four digits), so 4090 nines is the longest such token within the 4096 bound.
LONGEST_SEALABLE = 10 ** (MAX_NUMERIC_TOKEN - 6) - 1


@pytest.mark.parametrize(
    ("epoch", "sealable"),
    [
        pytest.param(LONGEST_SEALABLE, True, id="4090-nines-token-at-the-bound"),
        pytest.param(LONGEST_SEALABLE * 10 + 9, False, id="4091-nines-token-past-the-bound"),
        pytest.param(LONG_EPOCH, False, id="4097-significant-digits"),
        pytest.param(-1, False, id="negative"),
        pytest.param(True, False, id="bool-is-not-an-epoch"),
    ],
)
def test_the_epoch_bound_is_the_codec_bound(epoch: Any, sealable: bool) -> None:
    assert sealable_epoch(epoch) is sealable


def test_the_gate_refuses_an_unsealable_current_epoch(ready: World) -> None:
    evaluation = evaluate_use(ready.request(), ready.registry, ready.control, T1)
    assert isinstance(evaluation, Evaluation)
    result = gate(
        evaluation, act="serve", stage="serve", policy=_EpochSource(ready, LONG_EPOCH),
        control=ready.control, retention_ref=RecordVersion("RD-1", "1"), retention_allowed=True,
        evidence_locator="synthetic://evaluation",
        release=ReleaseAudience("tenant-a", frozenset({"tenant-a"}), frozenset({"pull_api"})),
        now=T1,
    )  # fmt: skip
    assert isinstance(result, GateFailure)
    assert result.record["reason_code"] == "policy_service_unavailable"


def _nested(depth: int) -> Any:
    value: Any = None
    for _ in range(depth):
        value = [value]
    return value


def test_the_sealing_encoder_refuses_over_deep_nesting_with_codec_error() -> None:
    _canonical({"x": _nested(MAX_NESTING_DEPTH - 1)})  # depth 128 (the object is one level)
    with pytest.raises(CodecError) as caught:
        _canonical({"x": _nested(MAX_NESTING_DEPTH)})
    assert caught.value.code == "reject_nesting_depth"


def _max_depth(schema: Mapping[str, Any], base: str, stack: frozenset[str] = frozenset()) -> int:
    """The deepest value (``[]`` is 1) the closed record schema admits; fails if unbounded."""
    if "$ref" in schema:
        assert schema["$ref"] not in stack, f"recursive schema {schema['$ref']}"
        uri, target = _resolve(schema["$ref"], base)
        return _max_depth(target, uri, stack | {schema["$ref"]})
    branches = [*schema.get("anyOf", []), *schema.get("oneOf", [])]
    if branches:
        return max(_max_depth(branch, base, stack) for branch in branches)
    if "const" in schema or "enum" in schema:
        return 0  # the extracted schemas' constants and enums are scalars
    kind = schema.get("type")
    if kind == "object":
        assert schema.get("additionalProperties") is False, "an open object is unbounded"
        properties = schema.get("properties", {}).values()
        return 1 + max((_max_depth(p, base, stack) for p in properties), default=0)
    if kind == "array":
        assert "items" in schema, "an untyped array is unbounded"
        return 1 + _max_depth(schema["items"], base, stack)
    assert kind in {"string", "integer", "number", "boolean", "null"}, schema
    return 0


@pytest.mark.parametrize("definition", [USE_EVALUATION, POLICY_BINDING])
def test_no_sealed_record_can_reach_the_nesting_bound(definition: str) -> None:
    uri, schema = _resolve(definition, "")
    depth = _max_depth(schema, uri)
    assert depth < MAX_NESTING_DEPTH // 8, (definition, depth)
