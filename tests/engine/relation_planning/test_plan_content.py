"""Relation plans as the content of a change: the kernel's own checks with the real handlers, up to
the first write. What PostgreSQL keeps is ``test_accepted_plans_pg``."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.native_handles import Attachment
from engine.reconciliation import attachments
from engine.relation_planning import RelationRows
from engine.semantic_eligibility import PredicateOwners
from tests.support.canonical_commits import TENANT
from tests.support.canonical_content import content_validators, sealed
from tests.support.first_change import FirstChange, Later, Reached, go_through
from tests.support.relation_plan_changes import (
    OWNERS,
    WITNESSES,
    journey_plan,
    journey_plans,
    plan_change,
    plan_validator,
)
from tests.support.semantic_acceptance import LICENCE, PERMIT, UNTIL
from tests.support.semantic_eligibility import AssertionWorld

NOW = datetime(2026, 12, 31, 9, tzinfo=UTC)


class Content:
    """One recorded plan, and what the kernel says of a change that holds it."""

    def __init__(self, assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch) -> None:
        self.assertions, self.monkeypatch = assertions, monkeypatch
        self.plans = journey_plans(assertions)
        self.plan = journey_plan(self.plans, assertions, "edge", UNTIL)
        self.body = self.plan.body()
        self.effect = self.body["effect"]

    def outcome(self, effects: Any, *plans: Any, owners: Any = OWNERS) -> Any:
        world = Later()
        proposal = plan_change(world, self.assertions, "edge", effects, *plans)
        conn = FirstChange(world.staged, {
            "SELECT DISTINCT source_record_id": [(PERMIT,), (LICENCE,)],
        })  # fmt: skip
        bound = dict(zip((PERMIT, LICENCE), WITNESSES, strict=True))
        self.monkeypatch.setattr(
            attachments, "read_attachments",
            lambda _, t, record: (Attachment(f"bound-{record}", bound[record], "batch", "A", 2),),
        )  # fmt: skip
        validators = content_validators(plan_validator(self.assertions, self.plans, owners))
        try:
            go_through(self.monkeypatch, conn, proposal, validators, NOW)
        except Reached:
            return None
        except CommitRefusal as refusal:
            return refusal.disposition, refusal.code


@pytest.fixture
def content(assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch) -> Content:
    return Content(assertions, monkeypatch)


def test_a_recorded_plan_with_its_effect_reaches_the_write(content: Content) -> None:
    assert content.outcome([content.effect], content.body) is None


def test_a_plan_that_nobody_recorded_is_refused(content: Content) -> None:
    body = {k: v for k, v in content.body.items() if k != "artifact"}
    invented = sealed("RelationPlan", "invented", body)
    renamed = sealed("RelationPlan", content.plan.plan_id, body | {"cardinality": "many_many"})
    for other in (invented, renamed):
        assert content.outcome([content.effect], other) == ("invalid", "plan_unrecorded")


def test_a_plan_without_an_effect_is_no_accepted_content(content: Content) -> None:
    bare = journey_plan(content.plans, content.assertions, "bare", UNTIL, bare=True)
    assert bare.state.lifecycle == "supported"
    found = content.outcome([content.effect], bare.body())
    assert found == ("invalid", "plan_without_effect")


def test_the_effect_of_a_plan_is_exactly_one_assertion_of_the_change(content: Content) -> None:
    other = content.effect | {"output_grain": "another"}
    assert content.outcome([other], content.body) == ("invalid", "plan_effect_differs")
    another = content.effect | {"effect_id": "another"}
    assert content.outcome([another], content.body) == ("invalid", "plan_effect_differs")


def test_a_plan_is_judged_again_when_it_is_accepted(content: Content) -> None:
    pairs: Any = content.plans.observations
    contracts: Any = content.plans.contracts
    ((key, facts),) = pairs.pairs.items()
    whole = [content.effect], content.body
    pairs.pairs[key] = replace(facts, complete=None)
    assert content.outcome(*whole) == ("stale", "plan_no_longer_supported")
    pairs.answers = lambda: None
    assert content.outcome(*whole) == ("unavailable", "pair_facts_unknown")
    pairs.answers, pairs.pairs[key] = None, facts
    contracts.current = ConnectionError("synthetic")
    assert content.outcome(*whole) == ("unavailable", "join_contract_unknown")
    contracts.current = None
    assert content.outcome(*whole) is None
    journey_plan(content.plans, content.assertions, "later", UNTIL)
    assert content.outcome(*whole) == ("conflict", "plan_superseded")


def test_a_predicate_without_an_owner_has_no_scope_to_be_accepted_in(content: Content) -> None:
    nobody = PredicateOwners({})
    found = content.outcome([content.effect], content.body, owners=nobody)
    assert found == ("unavailable", "predicate_owner_unregistered")


def test_a_plan_rests_on_the_activation_of_its_effect(content: Content) -> None:
    rows = RelationRows()
    assert rows.category == "relation_plans"
    conn: Any = None
    assert rows.activations(conn, [content.body], TENANT) == [content.effect["activation_ref"]]
