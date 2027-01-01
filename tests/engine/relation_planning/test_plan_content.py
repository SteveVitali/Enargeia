"""Relation plans as the content of a change: the kernel's own checks with the real handlers, up to
the first write. What PostgreSQL keeps is ``test_accepted_plans_pg``."""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.native_handles import Attachment
from engine.reconciliation import attachments
from engine.relation_planning import RelationRows
from engine.semantic_acceptance import Proposed
from engine.semantic_eligibility import PredicateOwners
from tests.support.canonical_commits import TENANT, FixtureUse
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
from tests.support.release_holds import FixtureHolds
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

    def outcome(
        self, effects: Any, *plans: Any, owners: Any = OWNERS, stored: Any = (), **judge: Any
    ) -> Any:
        """``stored``: the accepted plans that the database finds of the same question."""
        world = Later()
        proposal = plan_change(world, self.assertions, "edge", effects, *plans)
        conn = FirstChange(world.staged, {
            "SELECT DISTINCT source_record_id": [(PERMIT,), (LICENCE,)],
            "jsonb_build_array(a.body": list(stored),
        })  # fmt: skip
        bound = dict(zip((PERMIT, LICENCE), WITNESSES, strict=True))
        self.monkeypatch.setattr(
            attachments, "read_attachments",
            lambda _, t, record: (Attachment(f"bound-{record}", bound[record], "batch", "A", 2),),
        )  # fmt: skip
        validators = content_validators(
            plan_validator(self.assertions, self.plans, owners, **judge)
        )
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


def test_a_relation_that_is_accepted_or_open_is_not_accepted_again(content: Content) -> None:
    """Also for who did not come through ``PlanApplication``: by the stored rows, and by what this
    process knows of the question."""
    whole = [content.effect], content.body
    already = ("conflict", "relation_already_accepted")
    assert content.outcome(*whole, stored=[("another-plan",)]) == already
    realm = content.assertions.chain.realm
    plans, plan = content.plans, content.plan
    plans.sending(plan, object())
    later = journey_plan(plans, content.assertions, "later", UNTIL)
    other = [later.body()["effect"]], later.body()
    assert content.outcome(*other) == ("conflict", "relation_unsettled")
    assert content.outcome(*whole) is None  # the very plan that is open may be sent again
    plans.mark_applied(realm, plan, {"kind": "K", "id": "r"}, "applier", NOW)
    assert content.outcome(*other) == already


def test_the_uses_and_repairs_of_a_plan_are_asked_inside_the_transaction(
    content: Content,
) -> None:
    """The act asks the assertion's own use; the facts' other use and the repairs are asked here."""
    whole = [content.effect], content.body
    pairs: Any = content.plans.observations
    ((key, facts),) = pairs.pairs.items()
    (known,) = facts.uses
    fresh = copy.deepcopy(dict(known.binding))
    fresh["f1_evaluation"]["id"] = "use-of-the-fresh-facts"
    pairs.pairs[key] = replace(facts, uses=(replace(known, binding=fresh),))
    use = FixtureUse()
    assert content.outcome(*whole, use=use) is None
    use.denied.add("use-of-the-fresh-facts")
    assert content.outcome(*whole, use=use) == ("unavailable", "pair_facts_unknown")
    pairs.pairs[key] = facts
    held = FixtureHolds(lambda node: node[1] == WITNESSES[0])
    assert content.outcome(*whole, holds=held) == ("unavailable", "pair_facts_unknown")
    assert content.outcome(*whole, holds=None) == ("unavailable", "pair_facts_unknown")


def test_the_use_that_the_act_asks_itself_is_not_asked_twice(content: Content) -> None:
    """``AssertionHandler`` judges the same binding in the same scope (``current_use``)."""
    use = FixtureUse()
    use.denied.add(content.effect["current_policy_binding"]["f1_evaluation"]["id"])
    assert content.outcome([content.effect], content.body, use=use) is None


def test_a_predicate_without_an_owner_has_no_scope_to_be_accepted_in(content: Content) -> None:
    nobody = PredicateOwners({})
    found = content.outcome([content.effect], content.body, owners=nobody)
    assert found == ("unavailable", "predicate_owner_unregistered")


def test_a_plan_rests_on_the_activation_of_its_effect(content: Content) -> None:
    rows = RelationRows()
    assert rows.category == "relation_plans"
    conn: Any = None
    assert rows.activations(conn, [content.body], TENANT) == [content.effect["activation_ref"]]


def test_what_was_written_is_read_back_exactly(content: Content) -> None:
    """Another body, another digest, another commit and no row are each refused."""
    ref, body = content.body["artifact"], content.body
    exact = (body, ref["digest"], 3)
    cases = {
        "exact": (exact, None),
        "body": ((body | {"cardinality": "many_many"}, *exact[1:]), "plan_rows_differ"),
        "digest": ((body, "1" * 64, 3), "plan_rows_differ"),
        "commit": ((body, ref["digest"], 4), "plan_rows_differ"),
        "none": (None, "plan_rows_differ"),
    }
    for name, (row, code) in cases.items():
        found = SimpleNamespace(fetchone=lambda row=row: row)
        conn: Any = SimpleNamespace(execute=lambda *_, found=found: found)
        said = None
        try:
            RelationRows().require_written(conn, [Proposed("A", body)], {"A": 3}, TENANT)
        except CommitRefusal as refusal:
            said = refusal.code
        assert said == code, name
