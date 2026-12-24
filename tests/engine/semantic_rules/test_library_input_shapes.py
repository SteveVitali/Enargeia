"""AC1/AC2 (in-process callers): before any walk reads a body, the library refuses with a typed
``RuleRefusal`` what is not one plain JSON tree, by the one validator's exact-type rule: a shared
subtree (which a copy would expand exponentially), a cycle, a tuple or any other non-plain
container (a NUL inside one included), a subclass, a non-text member name and nesting deeper than
the codec's bound; each refusal is quick (ADR-186 §6; audit F7)."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

import pytest

from engine.codec import MAX_NESTING_DEPTH
from engine.semantic_rules import (
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
    decode_registry,
    decode_rule,
    decode_transform,
    require_plain,
)
from tests.engine.semantic_rules.support import refused
from tests.support.deadlines import time_limit
from tests.support.semantic_rules import (
    TENANT,
    RulesWorld,
    artifact_ref,
    journey_instance,
    read,
    registry_body,
    rule_body,
    transform_body,
)

DECODERS = [decode_rule, decode_transform, decode_registry]


def _shared_chain(depth: int) -> dict[str, Any]:
    node: dict[str, Any] = {"op": "is_present", "input": read("permit:/fields/a")}
    for _ in range(depth):
        node = {"op": "all", "conditions": [node, node]}  # the same object twice
    return {
        "artifact": artifact_ref(RULE_KIND, "x"),
        "body": {"kind": "condition", "expression": node, "unknown_result": "unknown"},
    }


def _create(rules: RulesWorld, kind: str, body: Any) -> Any:
    rules.commands += 1
    return rules.rules.create(
        "synthetic",
        kind,
        body,
        tenant_id=TENANT,
        actor="author",
        command_id=f"shape-{rules.commands}",
        operation_id="fixture",
        now=rules.rules.clock(),
    )


@pytest.mark.parametrize("depth", [1, 17, 60])
def test_a_shared_subtree_is_refused_before_it_is_expanded(rules: RulesWorld, depth: int) -> None:
    """Depth 60 would be 2**60 nodes once copied: refused at once, at the second path."""
    with time_limit(5):
        kind, code, pointer = refused(lambda: _create(rules, RULE_KIND, _shared_chain(depth)))
    assert (kind, code) == ("invalid", "value_shared")
    assert pointer is not None and pointer.endswith("/conditions/1")


def test_a_cycle_is_refused(rules: RulesWorld) -> None:
    node: dict[str, Any] = {"op": "not"}
    node["condition"] = node
    body = rule_body({"kind": "condition", "expression": node, "unknown_result": "unknown"})
    with time_limit(5):
        assert refused(lambda: _create(rules, RULE_KIND, body)) == (
            "invalid",
            "value_cyclic",
            "/body/expression/condition",
        )


class _Text(str):
    pass


class _Dict(dict[str, Any]):
    pass


@pytest.mark.parametrize(
    ("value", "pointer"),
    [
        pytest.param(("/fields/a\x00b",), "/body/cell_or_region_selectors", id="nul-in-tuple"),
        pytest.param(("/fields/a",), "/body/cell_or_region_selectors", id="tuple"),
        pytest.param(frozenset({"/fields/a"}), "/body/cell_or_region_selectors", id="set"),
        pytest.param([_Text("/fields/a")], "/body/cell_or_region_selectors/0", id="str-subclass"),
        pytest.param([b"/fields/a"], "/body/cell_or_region_selectors/0", id="bytes"),
    ],
)
def test_a_non_plain_value_is_refused(rules: RulesWorld, value: Any, pointer: str) -> None:
    body = journey_instance(7)
    body["body"]["cell_or_region_selectors"] = value
    assert refused(lambda: _create(rules, RULE_KIND, body)) == (
        "invalid",
        "value_not_plain",
        pointer,
    )


@pytest.mark.parametrize(
    "container",
    [
        pytest.param(lambda d: OrderedDict(d), id="ordered-dict"),
        pytest.param(lambda d: _Dict(d), id="dict-subclass"),
    ],
)
def test_a_non_plain_mapping_is_refused(rules: RulesWorld, container: Any) -> None:
    body = journey_instance(7)
    body["body"] = container(body["body"])
    assert refused(lambda: _create(rules, RULE_KIND, body)) == (
        "invalid",
        "value_not_plain",
        "/body",
    )


def test_a_non_text_member_name_is_refused(rules: RulesWorld) -> None:
    body: dict[Any, Any] = journey_instance(7)
    body["body"][1] = "x"
    assert refused(lambda: _create(rules, RULE_KIND, body))[:2] == ("invalid", "value_not_plain")


def test_a_nul_in_a_member_name_is_refused(rules: RulesWorld) -> None:
    body = journey_instance(7)
    body["body"]["a\x00"] = "x"
    assert refused(lambda: _create(rules, RULE_KIND, body)) == (
        "invalid",
        "nul_character",
        "/body/a\x00",
    )


def test_nesting_deeper_than_the_codec_bound_is_refused() -> None:
    value: Any = "leaf"
    for _ in range(MAX_NESTING_DEPTH + 1):
        value = [value]
    with time_limit(5):
        assert refused(lambda: require_plain(value))[:2] == ("invalid", "value_too_deep")
    shallow: Any = "leaf"
    for _ in range(MAX_NESTING_DEPTH):
        shallow = [shallow]
    require_plain(shallow)


@pytest.mark.parametrize(
    ("kind", "body"),
    [
        pytest.param(RULE_KIND, journey_instance(7), id="rule"),
        pytest.param(TRANSFORM_KIND, transform_body("normalize_text"), id="transform"),
        pytest.param(REGISTRY_KIND, registry_body(), id="registry"),
    ],
)
def test_every_decoder_refuses_a_shared_container(kind: str, body: dict[str, Any]) -> None:
    decoder = {RULE_KIND: decode_rule, TRANSFORM_KIND: decode_transform}.get(kind, decode_registry)
    body["shared"] = body["artifact"]  # the same object under two names
    assert refused(lambda: decoder(body))[:2] == ("invalid", "value_shared")


@pytest.mark.parametrize("decoder", DECODERS)
def test_every_decoder_refuses_a_tuple(decoder: Any) -> None:
    assert refused(lambda: decoder(("x",))) == ("invalid", "value_not_plain", "/")
