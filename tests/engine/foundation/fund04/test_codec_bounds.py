"""FUND04 consumer impact of the REPAIR01B codec bounds (ADR-022 §§2-3, ADR-023 §2).

FUND04 seals every Evaluation and Binding through ``cjson.encode`` (``evaluate._canonical``).
Since REPAIR01B that encode refuses a number whose canonical token exceeds ``MAX_NUMERIC_TOKEN``
and a value nested deeper than ``MAX_NESTING_DEPTH``. These tests pin what FUND04 does then:

* an over-long number is reachable (a ``PolicySource`` may report any integer epoch): sealing
  raises ``CodecError`` (``reject_numeric_token_limit``), never a crash or another error, and no
  evaluation is returned;
* over-deep nesting is not reachable: every record FUND04 seals is validated first against a
  closed schema whose deepest admitted value is far below the bound, and the sealing encoder
  itself refuses such a value with ``CodecError`` (``reject_nesting_depth``).

No FUND04 code is changed; this only records the impact.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from typing import Any

import pytest

from engine.foundation.fund02.cjson import MAX_NESTING_DEPTH, MAX_NUMERIC_TOKEN, CodecError
from engine.foundation.fund04 import Evaluation, evaluate_use
from engine.foundation.fund04.evaluate import POLICY_BINDING, _canonical
from engine.foundation.fund04.records import USE_EVALUATION
from engine.foundation.fund04.registry import PolicySnapshot
from engine.foundation.fund04.schemas import _resolve

from .conftest import T1, World

# 4097 significant digits: the canonical token (``1.11…1e4096``) exceeds the 4096 bound.
LONG_EPOCH = int("1" * (MAX_NUMERIC_TOKEN + 1))


@dataclasses.dataclass(frozen=True)
class _EpochSource:
    """A PolicySource reporting the registry's current snapshot at another epoch."""

    world: World
    epoch: int

    def snapshot(self) -> PolicySnapshot | None:
        snapshot = self.world.registry.snapshot()
        assert snapshot is not None
        return dataclasses.replace(snapshot, epoch=self.epoch)


@pytest.fixture
def ready(world: World) -> World:
    world.decide()
    world.entitle()
    return world


def test_an_ordinary_epoch_still_seals(ready: World) -> None:
    outcome = evaluate_use(ready.request(), _EpochSource(ready, 10**6), ready.control, T1)
    assert isinstance(outcome, Evaluation) and outcome.sealed


def test_an_over_long_epoch_makes_sealing_raise_codec_error(ready: World) -> None:
    source = _EpochSource(ready, LONG_EPOCH)
    with pytest.raises(CodecError) as caught:
        evaluate_use(ready.request(), source, ready.control, T1)
    assert caught.value.code == "reject_numeric_token_limit"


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
    """The deepest value (``[]`` is 1) the closed FUND04 schema admits; fails if unbounded."""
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
def test_no_record_fund04_seals_can_reach_the_nesting_bound(definition: str) -> None:
    uri, schema = _resolve(definition, "")
    depth = _max_depth(schema, uri)
    assert depth < MAX_NESTING_DEPTH // 8, (definition, depth)
