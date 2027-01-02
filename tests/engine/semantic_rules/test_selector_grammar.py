"""AC1 (the trusted handle): every selector a rule or transform reads is parsed structurally as
``[alias ":"] ("$source_record" | JSON pointer)``, never matched as text. One that cannot be
classified is refused (``selector_malformed``): a path into the handle, a whitespace variant, a
pointer holding the handle's text. The handle never reaches a deriving or key operator in any form:
an expression read under a deriving node, a ``compose_key`` transform's component, a
``valid_extent`` endpoint; nor is it an evidence cell (ADR-186 §2; review MAJOR-2, audit F3)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_rules import TRANSFORM_KIND, is_source_handle, parse_selector
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    KEY_EPOCH,
    KEY_NAMESPACE,
    TENANT,
    RulesWorld,
    condition,
    journey_instance,
    read,
    transform_body,
)

SELECTOR, EXTENT = 7, 9

# Forms that name the handle but are not exactly it, or that cannot be classified at all.
MALFORMED = [
    pytest.param("$source_record/ordered_key_values/0", id="path-into-handle"),
    pytest.param("permit:$source_record/ordered_key_values/0", id="alias-path-into-handle"),
    pytest.param("permit:$source_record/source_subject/id", id="alias-subject-path"),
    pytest.param("permit:$source_record ", id="trailing-space"),
    pytest.param(" permit:$source_record", id="leading-space"),
    pytest.param("permit: $source_record", id="space-after-alias"),
    pytest.param("permit:\t$source_record", id="tab-after-alias"),
    pytest.param("permit :$source_record", id="space-before-colon"),
    pytest.param("$source_record\n", id="trailing-newline"),
    pytest.param("permit:/fields/$source_record_id", id="handle-text-in-pointer"),
    pytest.param("permit:/$source_record", id="handle-as-pointer-token"),
    pytest.param("a:b:$source_record", id="two-aliases"),
    pytest.param("permit:", id="empty-target"),
    pytest.param("permit", id="no-target"),
    pytest.param("fields/a", id="relative-path"),
    pytest.param("permit:/fields/a~2", id="bad-escape"),
    pytest.param("permit:/fields/a~", id="dangling-escape"),
    pytest.param("$other", id="other-dollar-name"),
    pytest.param("1permit:/fields/a", id="alias-starts-with-digit"),
]
HANDLES = ["$source_record", "permit:$source_record", "licence:$source_record"]


def _key_node(selector: str) -> dict[str, Any]:
    return {
        "op": "compose_key",
        "components": [read(selector)],
        "namespace_ref": {**copy.deepcopy(KEY_NAMESPACE), "schema_version": "1"},
        "epoch_ref": {**copy.deepcopy(KEY_EPOCH), "schema_version": "1"},
    }


@pytest.fixture
def keyed(rules: RulesWorld) -> RulesWorld:
    for pinned in (KEY_NAMESPACE, KEY_EPOCH):
        rules.artifacts.pin(TENANT, {**pinned, "schema_version": "1"})
    return rules


@pytest.mark.parametrize(
    ("selector", "alias", "handle"),
    [
        ("$source_record", None, True),
        ("permit:$source_record", "permit", True),
        ("/fields/a", None, False),
        ("permit:/fields/a", "permit", False),
        ("permit:/fields/a:b", "permit", False),
        ("/fields/a:b", None, False),
        ("permit:/fields/a~1b~0c", "permit", False),
        ("permit:/fields/with space", "permit", False),
        ("permit://", "permit", False),
    ],
)
def test_selector_forms_are_classified(selector: str, alias: str | None, handle: bool) -> None:
    parsed = parse_selector(selector, "/selector")
    assert (parsed.alias, parsed.handle) == (alias, handle)
    assert is_source_handle(selector) is handle


@pytest.mark.parametrize("selector", MALFORMED)
def test_an_unclassifiable_selector_names_nothing(selector: str) -> None:
    assert refused(lambda: parse_selector(selector, "/s")) == (
        "invalid",
        "selector_malformed",
        "/s",
    )
    assert not is_source_handle(selector)


@pytest.mark.parametrize("selector", MALFORMED)
def test_an_unclassifiable_read_is_refused_even_where_nothing_derives(
    rules: RulesWorld, selector: str
) -> None:
    body = condition({"op": "is_present", "input": read(selector)})
    assert refused(lambda: rules.rule(body)) == (
        "invalid",
        "selector_malformed",
        "/body/expression/input/selector",
    )


@pytest.mark.parametrize("selector", MALFORMED)
def test_no_form_of_the_handle_feeds_compose_key(keyed: RulesWorld, selector: str) -> None:
    body = condition({"op": "is_known", "input": _key_node(selector)})
    assert refused(lambda: keyed.rule(body))[1] == "selector_malformed"


@pytest.mark.parametrize("selector", HANDLES)
def test_the_exact_handle_never_feeds_compose_key(keyed: RulesWorld, selector: str) -> None:
    body = condition({"op": "is_known", "input": _key_node(selector)})
    assert refused(lambda: keyed.rule(body)) == (
        "invalid",
        "source_handle_derived",
        "/body/expression/input/components/0/selector",
    )


@pytest.mark.parametrize("selector", HANDLES)
def test_the_handle_may_still_be_compared_and_tested(rules: RulesWorld, selector: str) -> None:
    body = condition({"op": "is_present", "input": read(selector)})
    assert rules.rule(body).document()["body"]["expression"]["input"]["selector"] == selector


@pytest.mark.parametrize(
    ("selector", "code"),
    [
        *[pytest.param(h, "source_handle_derived", id=f"handle-{h}") for h in HANDLES],
        *[pytest.param(m.values[0], "selector_malformed", id=m.id) for m in MALFORMED],
    ],
)
def test_a_key_transform_component_never_reads_the_handle(
    rules: RulesWorld, selector: str, code: str
) -> None:
    rules.registry("compose_key")
    body = transform_body("compose_key")
    body["config"]["parameters"]["components"].append(
        {"selector": selector, "native_type": "string", "preserve_literal": True}
    )
    assert refused(lambda: rules.create(TRANSFORM_KIND, body)) == (
        "invalid",
        code,
        "/config/parameters/components/1/selector",
    )


@pytest.mark.parametrize("member", ["start_selector", "end_selector"])
@pytest.mark.parametrize(
    ("selector", "code"),
    [
        *[pytest.param(h, "source_handle_derived", id=f"handle-{h}") for h in HANDLES],
        pytest.param("permit:$source_record/valid_from", "selector_malformed", id="path"),
        pytest.param("permit:$source_record ", "selector_malformed", id="whitespace"),
    ],
)
def test_an_extent_endpoint_never_reads_the_handle(
    rules: RulesWorld, member: str, selector: str, code: str
) -> None:
    rule = journey_instance(EXTENT)
    rule["body"] |= {
        "mode": "interval_from_fields",
        "start_selector": "permit:/fields/start",
        "end_selector": "permit:/fields/end",
    }
    assert rules.rule(copy.deepcopy(rule)).kind == "SemanticRule"  # the control records
    rule["body"][member] = selector
    assert refused(lambda: rules.rule(rule)) == ("invalid", code, f"/body/{member}")


@pytest.mark.parametrize(
    ("selector", "code"),
    [
        *[pytest.param(h, "source_handle_not_allowed", id=f"handle-{h}") for h in HANDLES],
        pytest.param("/$source_record/x", "selector_malformed", id="path"),
        pytest.param("fields/status", "selector_malformed", id="relative"),
    ],
)
def test_an_evidence_selector_never_names_the_handle(
    rules: RulesWorld, selector: str, code: str
) -> None:
    rule = journey_instance(SELECTOR)
    rule["body"]["cell_or_region_selectors"].append(selector)
    index = len(rule["body"]["cell_or_region_selectors"]) - 1
    assert refused(lambda: rules.rule(rule)) == (
        "invalid",
        code,
        f"/body/cell_or_region_selectors/{index}",
    )
