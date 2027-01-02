"""AC1 (operator binding): a transform's ``operator_contract_ref`` and the implementation its
registry version binds are citations. At create the contract must be a reviewed pinned artifact
and at least one registry version binding it for the operator must itself be current; at every
read both are judged again. A transform whose binding no longer holds is ``disabled`` and names
why; a record citing a stale record of this owner is refused at create and reads ``disabled``
(ADR-186 §1; review MAJOR-1, audit F1)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_rules import REGISTRY_KIND, TRANSFORM_KIND, Currentness
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    REALM,
    TENANT,
    RulesWorld,
    artifact_ref,
    condition,
    read,
    registry_body,
    transform_body,
)

CONTRACT = artifact_ref("ArtifactDescriptor", "contract-normalize_text")
IMPLEMENTATION = artifact_ref("ArtifactDescriptor", "implementation-normalize_text")


def _text_rule(transform: Any) -> dict[str, Any]:
    node = {
        "op": "normalize_text",
        "input": read("permit:/fields/name"),
        "transform_rule_ref": dict(transform.ref),
    }
    return condition({"op": "is_known", "input": node})


@pytest.fixture
def bound(rules: RulesWorld) -> tuple[RulesWorld, Any, Any, Any]:
    """A registry binding ``normalize_text``, a transform on it and a rule citing that transform."""
    registry = rules.registry("normalize_text")
    transform = rules.transform("normalize_text")
    rule = rules.rule(_text_rule(transform))
    assert rules.rules.currentness(REALM, transform) == Currentness((), False, False)
    return rules, registry, transform, rule


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param("recorded", "reference_not_reviewed", id="contract-review-withdrawn"),
        pytest.param("absent", "reference_unresolved", id="contract-withdrawn"),
    ],
)
def test_a_transform_is_never_created_on_a_contract_that_no_longer_holds(
    rules: RulesWorld, change: str, code: str
) -> None:
    rules.registry("normalize_text")
    if change == "absent":
        rules.artifacts.unpin(TENANT, CONTRACT)
    else:
        rules.artifacts.pin(TENANT, CONTRACT, change)
    assert refused(lambda: rules.transform("normalize_text")) == (
        "invalid",
        code,
        "/operator_contract_ref",
    )


def test_a_transform_is_never_created_on_a_stale_registry_version(rules: RulesWorld) -> None:
    """The contract is still reviewed, but the only registry version binding it no longer holds
    (its implementation was withdrawn): the binding is stale."""
    rules.registry("normalize_text")
    rules.artifacts.unpin(TENANT, IMPLEMENTATION)
    assert refused(lambda: rules.transform("normalize_text")) == (
        "invalid",
        "operator_registration_stale",
        "/operator_contract_ref",
    )


def test_one_current_binding_registry_version_suffices(rules: RulesWorld) -> None:
    """Two registry versions bind the contract through different implementations: while one of
    them is current, so is the binding."""
    stale = rules.registry("normalize_text")
    later = artifact_ref("ArtifactDescriptor", "implementation-normalize_text", "2")
    rules.artifacts.pin(TENANT, later)
    body = registry_body("normalize_text")
    body["operators"][-1]["implementation_ref"] = later
    current = rules.create(REGISTRY_KIND, body)
    rules.artifacts.unpin(TENANT, IMPLEMENTATION)
    assert rules.rules.currentness(REALM, stale).omissions
    assert rules.rules.currentness(REALM, current).omissions == ()
    transform = rules.transform("normalize_text")
    assert rules.rules.currentness(REALM, transform) == Currentness((), False, False)
    rules.artifacts.unpin(TENANT, later)  # now neither holds: both are named
    named = tuple(sorted(f"cited_stale:{r.record_id}" for r in (stale, current)))
    assert rules.rules.currentness(REALM, transform) == Currentness(named, False, True)


def test_a_withdrawn_contract_review_shows_at_read(bound: Any) -> None:
    rules, registry, transform, rule = bound
    rules.artifacts.pin(TENANT, CONTRACT, "recorded")
    judged = rules.rules.currentness(REALM, transform)
    assert judged == Currentness(
        ("reference_not_reviewed:/operator_contract_ref", f"cited_stale:{registry.record_id}"),
        False,
        True,
    )
    assert rules.rules.currentness(REALM, rule) == Currentness(
        (f"cited_stale:{transform.record_id}",), False, True
    )


def test_a_withdrawn_implementation_shows_at_read(bound: Any) -> None:
    """The transform cites no implementation itself: the registry version it is bound through
    does, and that version is judged at the transform's every read."""
    rules, registry, transform, rule = bound
    rules.artifacts.unpin(TENANT, IMPLEMENTATION)
    assert rules.rules.currentness(REALM, transform) == Currentness(
        (f"cited_stale:{registry.record_id}",), False, True
    )
    assert rules.rules.currentness(REALM, rule).disabled
    rules.artifacts.pin(TENANT, IMPLEMENTATION)  # pinned again: current again
    assert rules.rules.currentness(REALM, rule) == Currentness((), False, False)


def test_unknown_binding_authority_is_unknown(bound: Any) -> None:
    rules, _, transform, _ = bound
    rules.artifacts.unknown = True
    assert rules.rules.currentness(REALM, transform) == Currentness((), True, False)
    assert refused(lambda: rules.transform("normalize_text")) == (
        "unavailable",
        "current_authority_unknown",
        "/operator_contract_ref",
    )


def test_a_rule_citing_a_stale_transform_is_refused_at_create(bound: Any) -> None:
    rules, _, transform, _ = bound
    rules.artifacts.unpin(TENANT, IMPLEMENTATION)
    assert refused(lambda: rules.rule(_text_rule(transform))) == (
        "invalid",
        "cited_stale",
        "/body/expression/input/transform_rule_ref",
    )


def test_a_record_citing_a_stale_rule_is_refused_at_create(bound: Any) -> None:
    rules, _, _, rule = bound
    rules.artifacts.unpin(TENANT, IMPLEMENTATION)  # the rule is stale through its transform
    case = {
        "op": "case",
        "condition_rule_ref": dict(rule.ref),
        "then": read("permit:/fields/a"),
        "else": read("permit:/fields/b"),
    }
    body = condition({"op": "is_known", "input": case})
    assert refused(lambda: rules.rule(body)) == (
        "invalid",
        "cited_stale",
        "/body/expression/input/condition_rule_ref",
    )


def test_unknown_authority_over_a_cited_record_refuses_its_citer(bound: Any) -> None:
    rules, _, transform, _ = bound
    rules.artifacts.unknown = True
    assert refused(lambda: rules.rule(_text_rule(transform))) == (
        "unavailable",
        "current_authority_unknown",
        "/body/expression/input/transform_rule_ref",
    )


def test_a_transform_bound_through_another_operators_entry_is_never_current(
    rules: RulesWorld,
) -> None:
    """The binding is per operator: a registry entry of another operator never binds."""
    rules.registry("parse_date")
    body = transform_body(
        "normalize_text",
        operator_contract_ref=artifact_ref("ArtifactDescriptor", "contract-parse_date"),
    )
    assert refused(lambda: rules.create(TRANSFORM_KIND, body))[1] == (
        "operator_contract_unregistered"
    )
