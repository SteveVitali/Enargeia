"""AC1: what the check asks each owner with. A fake that ignores its arguments would let the check
ask about nothing, so every argument is compared with the act's or the chain's own value."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.semantic_eligibility import Held
from tests.support.semantic_eligibility import (
    ACTIVATION,
    EVALUATION,
    JOIN,
    JOIN_REVIEW,
    NOW,
    POLICY,
    PROFILE,
    PROFILE_REVIEW,
    PROGRAM,
    PROMOTER,
    PROMOTION,
    REPLAY,
    FakeConnection,
    JourneyChain,
    approved_for,
    journey_chain,
    succeeding,
)

AT = NOW + timedelta(seconds=7)


@pytest.fixture
def asked(connection: FakeConnection) -> tuple[JourneyChain, Any]:
    """A successor's activation judged for its own tenant, effect, instant, role and scope."""
    chain = approved_for(succeeding(journey_chain()), jurisdictions=["one-jurisdiction"])
    chain.tenant = "tenant-of-the-act"
    chain.reseal(POLICY, lambda b: b.update(required_review_role="another-role"))
    chain.reseal(PROMOTION, lambda b: b.update(allowed_effects=["activate_safe_class"]))
    chain.answers |= {"may_review": True, "may_promote": True}
    chain.head = chain.ref("activation-0")
    act = chain.act(now=AT, effect="activate_safe_class")
    chain.check().require_activatable(connection, chain.held(ACTIVATION), act)
    return chain, act


def test_every_record_owner_is_asked_for_exactly_the_pinned_reference(
    asked: tuple[JourneyChain, Any],
) -> None:
    chain, act = asked
    who = (act.realm, "tenant-of-the-act")
    ref = chain.ref
    assert chain.asked_with("compiled") == [(*who, ref(PROGRAM))]
    assert chain.asked_with("require_program_current") == [(*who, ref(PROGRAM), AT)]
    assert chain.asked_with("profile_review") == [(*who, ref(PROFILE))]
    assert chain.asked_with("join") == [(*who, ref(JOIN), AT)]
    assert chain.asked_with("policy") == [(*who, ref(POLICY), AT)]
    assert chain.asked_with("evaluation") == [(*who, ref(EVALUATION), AT)]
    assert chain.asked_with("binding") == [(*who, ref("activation-0"))]
    assert chain.asked_with("replay") == [(*who, ref(REPLAY))]
    assert chain.asked_with("promotion") == [(*who, ref(PROMOTION))]
    activation = chain.records[ACTIVATION]
    assert chain.asked_with("active") == [(*who, activation, True)]  # its row will be written
    assert chain.asked_with("sealed_digest") == [(activation,)]
    replay, promotion = chain.records[REPLAY], chain.records[PROMOTION]
    assert chain.asked_with("heads_current") == [(*who, replay["expected_head_refs"])]
    plans = [replay["repair_plan_ref"], promotion["rollback_plan_ref"]]
    assert chain.asked_with("plan") == [(*who, plan) for plan in plans]
    assert chain.asked_with("generation") == [("A",), ("B",)]


def test_only_an_activator_asks_for_the_slot_it_will_write(connection: FakeConnection) -> None:
    chain = journey_chain()
    held = chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    chain.check().confirm(connection, held, NOW)
    assert [given[-1] for given in chain.asked_with("active")] == [False, False]
    chain = journey_chain(active=False)
    check = chain.check()
    held = check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
    check.confirm(connection, held, NOW)
    assert [given[-1] for given in chain.asked_with("active")] == [True, True]


def test_the_authority_is_asked_for_the_recorded_promoter_the_exact_scope_and_the_effect(
    asked: tuple[JourneyChain, Any],
) -> None:
    chain, act = asked
    activation = chain.records[ACTIVATION]
    assert activation["scope"]["jurisdictions"] == ["one-jurisdiction"]
    assert chain.asked_with("may_promote") == [(
        act.realm, "tenant-of-the-act", PROMOTER, activation["authority_ref"],
        activation["scope"], "activate_safe_class", AT,
    )]  # fmt: skip


def test_each_reviewers_role_is_the_policys_under_the_authority_each_decided_with(
    asked: tuple[JourneyChain, Any],
) -> None:
    chain, act = asked
    reviews = [chain.records[n] for n in (PROFILE_REVIEW, JOIN_REVIEW)]
    assert chain.asked_with("may_review") == [
        (act.realm, "tenant-of-the-act", r["reviewer_id"], r["reviewer_authority_ref"],
         "another-role", AT)
        for r in reviews
    ]  # fmt: skip


def test_a_candidate_is_the_callers_and_never_looked_up(connection: FakeConnection) -> None:
    chain = journey_chain(active=False)
    held = chain.held(ACTIVATION)
    assert type(held) is Held
    chain.check().require_activatable(connection, held, chain.act())
    assert chain.asked_with("binding") == []
