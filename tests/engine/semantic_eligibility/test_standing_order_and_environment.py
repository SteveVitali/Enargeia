"""AC1: who recorded a promotion, when each record was recorded, in which environment and in which
transaction. A valid reference is not enough: each is read from its owner and compared now."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import phase_guard
from engine.evaluation_runs.vocabulary import EVIDENCE_CLASS
from engine.semantic_eligibility import EligibilityRefusal, Held
from engine.semantic_eligibility.records import RETRYABLE
from engine.semantic_eligibility.vocabulary import OBSERVED_AS
from engine.semantic_rules import freeze, plain
from tests.support.semantic_eligibility import (
    ACTIVATION,
    EVALUATION,
    LOCKED,
    MANIFEST,
    NOW,
    PROMOTED,
    PROMOTER,
    PROMOTION,
    RECORDED,
    REPLAY,
    STATUS,
    AssertionWorld,
    FakeConnection,
    JourneyChain,
    content_context,
    item,
    journey_chain,
    production_chain,
    succeeding,
)

Found = tuple[str, str, str]
TICK = timedelta(microseconds=1)
PRO, EVA = "/promotion_decision_ref", "/evaluation_refs/0"


def refusal(act: Callable[[], object]) -> Found:
    with pytest.raises(EligibilityRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code, caught.value.pointer


def current(chain: JourneyChain, connection: Any, **act: Any) -> Any:
    return chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act(**act))


def refused(chain: JourneyChain, connection: Any, **act: Any) -> Found:
    return refusal(lambda: current(chain, connection, **act))


# --- who promoted ----------------------------------------------------------------------------


def test_everyone_who_recorded_the_promotion_must_hold_the_authority_now(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    both = frozenset({PROMOTER, "a-second-promoter"})
    chain.answers["promotion"] = replace(chain.held(PROMOTION), author_ids=both)
    assert refused(chain, connection) == ("forbidden", "authority_denied", "/authority_ref")
    chain.given.clear()
    chain.answers["may_promote"] = True
    found = current(chain, connection)
    assert {given[2] for given in chain.asked_with("may_promote")} == both
    assert {f"promoter|{name}" for name in both} <= set(found.basis)


def test_a_promoter_whose_role_was_withdrawn_no_longer_carries_the_activation(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    check = chain.check()
    held = current(chain, connection)
    chain.answers["may_promote"] = False
    assert refusal(lambda: check.confirm(connection, held, NOW))[1] == "authority_denied"


def test_another_promoter_with_the_same_authority_is_another_judgement(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.answers["may_promote"] = True
    check, held = chain.check(), current(chain, connection)
    chain.authors[PROMOTION] = "another-promoter"
    assert refusal(lambda: check.confirm(connection, held, NOW))[1] == "eligibility_changed"


# --- the order in time -----------------------------------------------------------------------


def test_a_promotion_rests_only_on_what_was_locked_before_it(connection: FakeConnection) -> None:
    chain = production_chain()
    chain.locked_at = chain.recorded[PROMOTION] = PROMOTED  # at the same instant
    current(chain, connection)
    chain.locked_at = PROMOTED + TICK
    assert refused(chain, connection) == ("invalid", "promotion_precedes_evidence", PRO)
    chain.locked_at = NOW.replace(minute=15, second=1)  # and after the activation took effect
    assert refused(chain, connection)[1:] == ("activation_precedes_evidence", "/effective_at")
    chain.locked_at = NOW + TICK
    assert refused(chain, connection) == (
        "unavailable", "clock_behind_records", f"{EVA}/locked_at",
    )  # fmt: skip


def test_a_promotion_follows_the_evaluation_it_rests_on(connection: FakeConnection) -> None:
    chain = production_chain()
    chain.locked_at = RECORDED
    chain.recorded[PROMOTION] = LOCKED.replace(second=0) - TICK  # completed at 12:14:00
    assert refused(chain, connection) == ("invalid", "promotion_precedes_evidence", PRO)
    chain.recorded[PROMOTION] = LOCKED.replace(second=0)
    current(chain, connection)


def test_a_lock_that_was_replaced_is_another_judgement(connection: FakeConnection) -> None:
    chain = production_chain()
    held = current(chain, connection)
    chain.locked_at = LOCKED + TICK
    found = refusal(lambda: chain.check().confirm(connection, held, NOW))
    assert found[1] == "eligibility_changed"


PRIOR = "/expected_previous_binding_ref"


def test_a_promotion_never_cites_an_activation_recorded_after_it(
    connection: FakeConnection,
) -> None:
    chain = succeeding(journey_chain())
    chain.recorded["activation-0"] = RECORDED  # with the promotion that cites it
    current(chain, connection)
    chain.recorded["activation-0"] = RECORDED + TICK
    assert refused(chain, connection) == ("invalid", "promotion_precedes_evidence", PRO)
    chain.recorded["activation-0"] = NOW - timedelta(minutes=1)  # and after its successor's effect
    assert refused(chain, connection)[1:] == ("activation_precedes_evidence", "/effective_at")
    chain.recorded["activation-0"] = NOW + TICK
    assert refused(chain, connection) == ("unavailable", "clock_behind_records", PRIOR)
    del chain.recorded["activation-0"]  # nobody says when: not shown to be before
    assert refused(chain, connection) == ("unavailable", "recorded_at_unknown", PRIOR)


@pytest.mark.parametrize(
    ("effective_at", "found"),
    [
        ("2026-11-12T12:12:00Z", None),
        ("2026-11-12T12:12:01Z", ("invalid", "promotion_precedes_evidence", PRO)),
        ("2026-11-12T12:19:00Z", ("invalid", "activation_precedes_evidence", "/effective_at")),
        ("2026-11-12T12:20:01Z", ("unavailable", "clock_behind_records",
                                  f"{PRIOR}/effective_at")),
    ],
)  # fmt: skip
def test_a_promotion_never_cites_an_activation_not_yet_in_effect(
    connection: FakeConnection, effective_at: str, found: Found | None
) -> None:
    chain = succeeding(journey_chain())
    chain.reseal("activation-0", lambda b: b.update(effective_at=effective_at))
    if found is None:
        current(chain, connection)
    else:
        assert refused(chain, connection) == found


# --- the environment -------------------------------------------------------------------------


@pytest.mark.parametrize("activating", [False, True])
def test_production_succeeds_no_fixture_activation(
    connection: FakeConnection, activating: bool
) -> None:
    def judge(chain: JourneyChain) -> Any:
        if not activating:
            return current(chain, connection)
        chain.head = chain.ref("activation-0")
        return chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())

    judge(succeeding(production_chain()))
    chain = succeeding(production_chain())
    chain.reseal("activation-0", lambda b: b.update(environment="synthetic_contract_fixture"))
    assert refusal(lambda: judge(chain)) == (
        "forbidden", "environment_mismatch", "/expected_previous_binding_ref/environment",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("ran_in", "evidence_class", "code"),
    [
        ("admitted_source", "source_observed", None),
        ("human_study", "human_observed", None),
        ("staging", "source_observed", "fixture_evidence_only"),  # nobody declared it
        ("admitted_source", "runtime_observed", "evidence_class_mismatch"),
        ("admitted_source", "human_observed", "evidence_class_mismatch"),
        ("human_study", "source_observed", "evidence_class_mismatch"),
    ],
)
def test_production_takes_evidence_of_the_kind_its_run_could_observe(
    connection: FakeConnection, ran_in: str, evidence_class: str, code: str | None
) -> None:
    chain = production_chain()
    chain.run_environment = ran_in
    chain.reseal(EVALUATION, lambda b: b.update(evidence_class=evidence_class))
    if code is None:
        current(chain, connection)
    else:
        assert refused(chain, connection)[:2] == ("forbidden", code)


def test_the_observing_environments_are_the_run_owners() -> None:
    fixture = {"synthetic", "runtime_fixture"}
    assert dict(OBSERVED_AS) == {k: v for k, v in EVIDENCE_CLASS.items() if k not in fixture}


# --- the impact, the candidate and the exact reference ---------------------------------------


@pytest.mark.parametrize("activating", [False, True])
def test_an_impact_that_names_what_it_changes_and_no_head_is_not_an_unchanged_one(
    connection: FakeConnection, activating: bool
) -> None:
    chain = succeeding(journey_chain())
    chain.reseal(REPLAY, lambda b: b.update(expected_head_refs=[]))

    def judge() -> Any:
        if not activating:
            return current(chain, connection)
        chain.head = chain.ref("activation-0")
        return chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())

    assert refusal(judge) == (
        "invalid", "expected_heads_missing", "/replay_impact_ref/expected_head_refs",
    )  # fmt: skip
    chain.head = chain.ref(ACTIVATION)
    chain.reseal(REPLAY, lambda b: b.update(affected_assertion_ids=[]))  # it changes nothing
    judge()


def edited(chain: JourneyChain) -> dict[str, Any]:
    """The activation's body changed under the digest it was sealed with."""
    return {**chain.held(ACTIVATION).body, "expires_at": "2026-11-12T23:00:00Z"}


def test_a_candidates_own_digest_is_not_trusted(connection: FakeConnection) -> None:
    chain = journey_chain(active=False)
    copied = Held(edited(chain), str(chain.ref(ACTIVATION)["digest"]))
    judge = chain.check().require_activatable
    assert refusal(lambda: judge(connection, copied, chain.act())) == (
        "stale", "record_not_exact", "/",
    )  # fmt: skip
    for answer in (None, 3):
        chain.answers["sealed_digest"] = answer
        found = refusal(lambda: judge(connection, chain.held(ACTIVATION), chain.act()))
        assert found == ("unavailable", "activation_identity_unknown", "/")
    chain.answers.clear()
    chain.fails = {"sealed_digest"}
    found = refusal(lambda: judge(connection, chain.held(ACTIVATION), chain.act()))
    assert found == ("unavailable", "activation_identity_unknown", "/")


def test_an_altered_eligible_is_not_confirmed(connection: FakeConnection) -> None:
    chain = journey_chain(active=False)
    check = chain.check()
    held = check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
    altered = replace(held, binding=freeze(edited(chain)))
    assert refusal(lambda: check.confirm(connection, altered, NOW))[1] == "record_not_exact"


def test_references_are_compared_with_their_schema_version(connection: FakeConnection) -> None:
    chain = journey_chain()
    chain.reseal(PROMOTION, lambda b: b["readout_refs"][0].update(schema_version="2"))
    assert refused(chain, connection)[1:] == ("promotion_of_another", f"{PRO}/readout_refs")
    chain = journey_chain()

    def another(body: dict[str, Any]) -> None:
        (entry,) = [e for e in body["entries"] if e["ref"]["id"] == "emit-native-status"]
        entry["ref"]["schema_version"] = "2"

    chain.reseal(MANIFEST, another)
    assert refused(chain, connection)[1] == "dependency_not_pinned"


# --- the scopes ------------------------------------------------------------------------------


def test_a_scope_that_is_only_read_is_locked_in_the_same_pass_and_has_its_own_epoch(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    connection.rows["A"] = (4, True, False)  # another epoch than the binding's
    current(chain, connection, scope_ids=("B",), read_scope_ids=("A", "B"))
    modes = [s.rsplit("FOR ", 1)[1] for s in connection.statements]
    assert (connection.locked, modes) == (["A", "B"], ["SHARE", "UPDATE"])
    connection.rows["A"] = (4, False, False)
    found = refused(chain, connection, scope_ids=("B",), read_scope_ids=("A",))
    assert found[1] == "control_unavailable"


@pytest.mark.parametrize("epoch", [3, 4])
def test_two_owned_scopes_at_different_epochs_are_never_eligible(
    chain: JourneyChain, connection: FakeConnection, epoch: int
) -> None:
    """A binding states one epoch (C202) and the kernel keeps one per scope: D-SEM04E-6."""
    connection.rows["B"] = (4, True, False)
    chain.reseal(ACTIVATION, lambda b: b.update(policy_epoch=epoch))
    assert refused(chain, connection)[1] == "policy_epoch_changed"


# --- the transaction -------------------------------------------------------------------------


def test_an_eligible_is_good_for_no_other_transaction(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    held = current(chain, connection)
    connection.transaction = "741"
    asked = len(chain.asked)
    found = refusal(lambda: chain.check().confirm(connection, held, NOW))
    assert found == ("conflict", "transaction_changed", "/") and len(chain.asked) == asked


def test_a_transaction_that_ends_during_the_last_question_judges_nothing(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    def ends(name: str) -> None:
        if name == "may_promote":
            connection.closed = True

    def restarts(name: str) -> None:
        if name == "may_promote":
            connection.transaction = "741"

    chain.before = restarts
    assert refused(chain, connection) == ("conflict", "transaction_changed", "/")
    chain.before = ends
    assert refused(chain, connection) == ("invalid", "transaction_required", "/")


def test_an_unnamed_transaction_is_unknown(chain: JourneyChain, connection: FakeConnection) -> None:
    connection.transaction = None
    assert refused(chain, connection) == ("unavailable", "transaction_unknown", "/")


def test_no_connection_and_nothing_judged_are_typed_refusals(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    assert refused(chain, None) == ("invalid", "transaction_required", "/")
    nothing: Any = None
    found = refusal(lambda: chain.check().confirm(connection, nothing, NOW))
    assert found == ("invalid", "eligible_invalid", "/")


# --- a database error that asks for the transaction again ------------------------------------

AGAIN = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)


def test_the_retryable_errors_are_exactly_the_kernels() -> None:
    assert RETRYABLE == phase_guard.RETRIED == AGAIN


@pytest.mark.parametrize("error", AGAIN)
@pytest.mark.parametrize(
    "question", ["generation", "binding", "active", "replay", "promotion", "plan", "heads_current"]
)
def test_a_store_that_must_be_asked_again_keeps_its_error(
    connection: FakeConnection, error: type[Exception], question: str
) -> None:
    chain = succeeding(journey_chain())
    chain.head = chain.ref("activation-0")

    def raises(name: str) -> None:
        if name == question:
            raise error

    chain.before = raises
    with pytest.raises(error):
        chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())


@pytest.mark.parametrize("error", AGAIN)
@pytest.mark.parametrize("question", ["binding", "placed", "located", "resolve", "clock", "use"])
def test_the_handler_lets_it_through_to_the_kernel_too(
    chain: JourneyChain, connection: FakeConnection, error: type[Exception], question: str
) -> None:
    def raises(name: str) -> None:
        if name == question:
            raise error

    chain.before = raises
    world = AssertionWorld(chain)
    with pytest.raises(error):
        world.handler().judge(connection, content_context(), (item(world.assertion(STATUS)),))


@pytest.mark.parametrize("error", AGAIN)
def test_a_scope_row_that_must_be_read_again_keeps_its_error(
    chain: JourneyChain, connection: FakeConnection, monkeypatch: pytest.MonkeyPatch,
    error: type[Exception],
) -> None:  # fmt: skip
    def locked(query: bytes, params: Any = ()) -> Any:
        raise error

    monkeypatch.setattr(connection, "execute", locked)
    with pytest.raises(error):
        current(chain, connection)


def test_what_was_judged_is_plain_again(chain: JourneyChain, connection: FakeConnection) -> None:
    """``confirm`` hashes the judged body as it was read: freezing it changes no member."""
    assert plain(current(chain, connection).binding) == chain.held(ACTIVATION).body
