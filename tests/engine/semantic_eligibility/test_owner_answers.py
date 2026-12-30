"""AC1: an owner that is unreachable, unknown, malformed or not connected refuses ``unavailable``
(or ``absent``) with a typed code, whichever question it was asked."""

from __future__ import annotations

from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.semantic_eligibility import (
    UNCONNECTED,
    ActiveHead,
    EligibilityRefusal,
    SemanticEligibility,
    StoredControls,
)
from tests.support.semantic_eligibility import (
    ACTIVATION,
    FakeConnection,
    JourneyChain,
    Witness,
    journey_chain,
)

# Each question, the code of an owner that said nothing and, for a record, that it has none.
QUESTIONS = {
    "generation": ("control_generation_unknown", None),
    "binding": ("activation_unknown", "activation_unresolved"),
    "active": ("active_head_unknown", None),
    "compiled": ("program_unknown", "program_unresolved"),
    "profile_review": ("review_unknown", "review_unresolved"),
    "join": ("join_unknown", "join_unresolved"),
    "policy": ("task_policy_unknown", "task_policy_unresolved"),
    "may_review": ("reviewer_standing_unknown", None),
    "evaluation": ("evaluation_unknown", "evaluation_unresolved"),
    "replay": ("replay_unknown", "replay_unresolved"),
    "plan": ("plan_unknown", None),
    "promotion": ("promotion_unknown", "promotion_unresolved"),
    "may_promote": ("authority_unknown", None),
}


def refusal(chain: JourneyChain, connection: Any, check: Any = None) -> tuple[str, str]:
    with pytest.raises(EligibilityRefusal) as caught:
        (check or chain.check()).require_current(connection, chain.ref(ACTIVATION), chain.act())
    return caught.value.kind, caught.value.code


@pytest.mark.parametrize("question", QUESTIONS)
def test_an_owner_that_raises_said_nothing(
    chain: JourneyChain, connection: FakeConnection, question: str
) -> None:
    chain.fails = {question}
    assert refusal(chain, connection) == ("unavailable", QUESTIONS[question][0])


@pytest.mark.parametrize("question", QUESTIONS)
@pytest.mark.parametrize("answer", ["yes", 1, {"ref": None}])
def test_a_malformed_answer_is_no_answer(
    chain: JourneyChain, connection: FakeConnection, question: str, answer: Any
) -> None:
    if question == "generation" and answer == 1:
        answer = 3.0  # an integer is a generation; its equal float is not
    chain.answers = {question: answer}
    assert refusal(chain, connection) == ("unavailable", QUESTIONS[question][0])


@pytest.mark.parametrize("question", QUESTIONS)
def test_no_answer_is_absent_or_unknown_and_never_a_default(
    chain: JourneyChain, connection: FakeConnection, question: str
) -> None:
    unknown, absent = QUESTIONS[question]
    chain.answers = {question: None}
    expected = ("absent", absent) if absent else ("unavailable", unknown)
    assert refusal(chain, connection) == expected


def test_a_boolean_is_no_generation(chain: JourneyChain, connection: FakeConnection) -> None:
    chain.answers = {"generation": True}
    assert refusal(chain, connection) == ("unavailable", "control_generation_unknown")


def test_the_questions_are_every_question_the_check_asks(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    assert set(chain.asked) == {*QUESTIONS, "require_program_current"}


def test_nothing_is_eligible_with_the_owners_the_runtime_ships(
    connection: FakeConnection,
) -> None:
    """Each unconnected owner alone is enough, and so is the shipped control witness."""
    chain = journey_chain()
    connected = {"owners": chain, "stores": chain, "standing": chain,
                 "controls": StoredControls(Witness, chain)}  # fmt: skip
    for part, unconnected, code in (
        ("stores", UNCONNECTED, "activation_unknown"),
        ("standing", UNCONNECTED, "reviewer_standing_unknown"),
        ("controls", StoredControls(Witness, UNCONNECTED), "control_generation_unknown"),
        ("controls", StoredControls(lambda c, s: CONTROL_UNAVAILABLE, chain),
         "control_unavailable"),
    ):  # fmt: skip
        check = SemanticEligibility(**{**connected, part: unconnected})  # type: ignore[arg-type]
        assert refusal(chain, connection, check) == ("unavailable", code)


def test_the_unconnected_owners_answer_unknown_to_every_question(
    connection: FakeConnection,
) -> None:
    ref = journey_chain().ref(ACTIVATION)
    assert UNCONNECTED.active(connection, "r", "t", {}) is None  # type: ignore[arg-type]
    assert UNCONNECTED.heads_current(connection, "r", "t", ()) is None  # type: ignore[arg-type]
    assert UNCONNECTED.plan(connection, "r", "t", ref) is None  # type: ignore[arg-type]
    now = journey_chain().act().now
    assert UNCONNECTED.may_promote("r", "t", ref, {}, "e", now) is None
    assert UNCONNECTED.may_review("r", "t", "p", ref, "role", now) is None
    for ask in (UNCONNECTED.promotion, UNCONNECTED.replay, UNCONNECTED.binding):
        with pytest.raises(ConnectionError):
            ask(connection, "r", "t", ref)  # type: ignore[arg-type]


def test_a_head_naming_no_activation_is_not_the_absence_of_a_head(
    connection: FakeConnection,
) -> None:
    chain = journey_chain(active=False)
    chain.answers["active"] = None  # unknown: never read as an empty slot
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())
    assert caught.value.code == "active_head_unknown"
    chain.answers["active"] = ActiveHead(None)
    chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())
