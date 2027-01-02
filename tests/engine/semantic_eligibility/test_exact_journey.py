"""AC1/AC3: the exact pinned journey is eligible in its synthetic realm, and only there."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from engine.semantic_eligibility import Act, EligibilityRefusal, Held
from tests.support.semantic_eligibility import (
    ACTIVATION,
    EFFECT,
    EVALUATION,
    NOW,
    PROGRAM,
    PROMOTED,
    PROMOTION,
    REPLAY,
    FakeConnection,
    JourneyChain,
    executed,
    journey_chain,
    production_chain,
)


def refused(chain: JourneyChain, connection: Any, **act: Any) -> tuple[str, str, str]:
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act(**act))
    return caught.value.kind, caught.value.code, caught.value.pointer


def test_the_exact_current_activation_is_eligible_and_names_what_it_rests_on(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    found = chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    assert found.binding_ref == chain.ref(ACTIVATION)
    assert found.program["artifact"] == chain.ref(PROGRAM)
    rested = {line.split("|")[1] for line in found.basis}
    assert {
        "activation-1", "program-1", "dependency-closure-1", "compile-1", "mapping-proposal-1",
        "profile-review-1", "approved-join-1", "join-review-1", "task-policy-1", "evaluation-1",
        "replay-impact-1", "fixture-promotion-1",
    } <= rested  # fmt: skip


def test_the_same_binding_is_activatable_into_an_empty_slot(connection: FakeConnection) -> None:
    chain = journey_chain(active=False)
    found = chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())
    assert found.activating and "binding" not in chain.asked  # it is the caller's candidate
    assert "heads_current" not in chain.asked  # this impact names no expected head


def test_every_owner_is_asked_again_on_every_call(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    """The normal, retried and recovered paths are one call: no answer is remembered."""
    check, act = chain.check(), chain.act()
    check.require_current(connection, chain.ref(ACTIVATION), act)
    first = list(chain.asked)
    check.require_current(connection, chain.ref(ACTIVATION), act)
    assert chain.asked == first * 2
    chain.answers["may_promote"] = False
    assert refused(chain, connection)[1] == "authority_denied"


@pytest.mark.parametrize("realm", ["production", "evaluation"])
def test_the_fixture_activation_is_refused_in_every_other_realm(
    chain: JourneyChain, connection: FakeConnection, realm: str
) -> None:
    chain.realm = realm
    assert refused(chain, connection) == ("forbidden", "environment_mismatch", "/environment")


def test_a_production_activation_is_refused_in_the_synthetic_realm(
    connection: FakeConnection,
) -> None:
    chain = production_chain()
    chain.realm = "synthetic"
    assert refused(chain, connection)[1] == "environment_mismatch"


def test_an_unlisted_realm_has_no_environment(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.realm = "staging"
    assert refused(chain, connection)[:2] == ("forbidden", "realm_unknown")
    assert chain.asked == []


def test_the_production_rules_admit_only_executed_locked_independent_evidence(
    connection: FakeConnection,
) -> None:
    chain = production_chain()
    chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())  # the control

    def variant(edit: Any = None, **state: Any) -> tuple[str, str, str]:
        changed = production_chain()
        for name, value in state.items():
            setattr(changed, name, value)
        if edit is not None:
            changed.reseal(EVALUATION, edit)
        return refused(changed, connection)

    at = "/evaluation_refs/0"
    assert variant(locked=False) == ("forbidden", "evaluation_not_locked", at)
    for word in ("descriptive_only", "inconclusive", None):  # None: a run with no study protocol
        assert variant(eligibility=word) == ("forbidden", "readout_not_eligible", at)
    for environment in ("synthetic", "runtime_fixture", None):
        assert variant(run_environment=environment) == ("forbidden", "fixture_evidence_only", at)
    for basis in ("synthetic_expected", "model_proxy"):
        found = variant(lambda b, basis=basis: b.update(truth_basis=basis))
        assert found == ("forbidden", "truth_not_independent", f"{at}/truth_basis")
    for result in ("fail", "inconclusive"):
        found = variant(lambda b, result=result: b.update(result=result))
        assert found == ("forbidden", "evaluation_not_passed", f"{at}/result")
    assert variant(lambda b: b.update(completed_at=None))[1] == "evaluation_not_completed"
    found = variant(lambda b: b.update(completed_at="2026-11-12T12:15:00.000001Z"))
    assert found == ("invalid", "activation_precedes_evidence", "/effective_at")


def test_an_unexecuted_replay_never_authorizes_production(connection: FakeConnection) -> None:
    chain = production_chain()
    chain.reseal(REPLAY, lambda b: b.update(replay_status="design_expected_unexecuted"))
    assert refused(chain, connection)[1] == "replay_not_complete"


def test_an_executed_failing_or_unlocked_result_is_refused_in_the_synthetic_realm_too(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.reseal(EVALUATION, executed)
    chain.recorded[PROMOTION] = PROMOTED  # after the evaluation it rests on
    assert refused(chain, connection)[1] == "evaluation_not_locked"
    chain.locked = True
    assert refused(chain, connection)[1] == "readout_not_eligible"
    chain.eligibility = "eligible_scoped"
    chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    chain.reseal(EVALUATION, lambda b: b.update(result="inconclusive"))
    assert refused(chain, connection)[1] == "evaluation_not_passed"


@pytest.mark.parametrize(
    "edit",
    [
        lambda b: b.update(evidence_class="runtime_observed"),
        lambda b: b.update(result="pass"),
        lambda b: b.update(completed_at="2026-11-12T12:14:00Z"),
    ],
)
def test_a_half_executed_evaluation_is_neither_expected_nor_observed(
    chain: JourneyChain, connection: FakeConnection, edit: Any
) -> None:
    chain.reseal(EVALUATION, edit)
    assert refused(chain, connection)[1] == "evaluation_unexecuted"


def test_the_interval_is_half_open_and_exact(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    effective = NOW.replace(minute=15)
    expires = NOW.replace(day=13, minute=0)
    tick = timedelta(microseconds=1)
    # recorded at the very instant
    chain.recorded = dict.fromkeys((ACTIVATION, PROGRAM, REPLAY, PROMOTION), effective)
    for inside in (effective, expires - tick):
        chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act(now=inside))
    assert refused(chain, connection, now=effective - tick)[1] == "clock_behind_records"
    assert refused(chain, connection, now=expires)[1] == "activation_expired"


def test_an_activation_may_take_effect_at_the_instant_its_last_evidence_was_recorded(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.reseal(ACTIVATION, lambda b: b.update(effective_at="2026-11-12T12:12:00Z"))  # compile-1
    chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"now": NOW.replace(tzinfo=None)}, "instant_invalid"),
        ({"now": "2026-11-12T12:20:00Z"}, "instant_invalid"),
        ({"effect": ""}, "act_invalid"),
        ({"tenant_id": None}, "act_invalid"),
        ({"tenant_id": 3}, "act_invalid"),
        ({"scope_ids": ()}, "act_scopes_invalid"),
        ({"scope_ids": ["A"]}, "act_scopes_invalid"),
        ({"scope_ids": ("A", 3)}, "act_scopes_invalid"),
        ({"scope_ids": ("A", "")}, "act_scopes_invalid"),
        ({"read_scope_ids": ["B"]}, "act_scopes_invalid"),
        ({"read_scope_ids": ("",)}, "act_scopes_invalid"),
    ],
)
def test_an_act_that_names_nothing_is_refused_before_any_read(
    chain: JourneyChain, connection: FakeConnection, change: dict[str, Any], code: str
) -> None:
    assert refused(chain, connection, **change) == ("invalid", code, "/")
    assert (chain.asked, connection.locked) == ([], [])


def test_another_tenants_chain_is_absent(chain: JourneyChain, connection: FakeConnection) -> None:
    assert refused(chain, connection, tenant_id="tenant-other") == (
        "absent", "activation_unresolved", "/",
    )  # fmt: skip


def test_only_an_allowed_effect_is_eligible(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    found = refused(chain, connection, effect="merge_entities")
    assert found[:2] == ("forbidden", "effect_not_allowed") and EFFECT != "merge_entities"


def test_only_an_act_is_an_act(chain: JourneyChain, connection: FakeConnection) -> None:
    act = chain.act()
    likeness: Any = SimpleNamespace(**{n: getattr(act, n) for n in Act.__slots__})
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, chain.ref(ACTIVATION), likeness)
    assert caught.value.code == "act_invalid"


@pytest.mark.parametrize("body", [{}, {"artifact": "activation-1"}, {"artifact": None}])
def test_a_candidate_without_an_identity_is_no_activation(
    connection: FakeConnection, body: Any
) -> None:
    chain = journey_chain(active=False)
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_activatable(connection, Held(body, "0" * 64), chain.act())
    assert caught.value.code == "not_an_activation"


def test_a_revised_charter_supports_no_new_activation_and_ends_none(
    connection: FakeConnection,
) -> None:
    """The evaluation owner names a charter revised since; a claim made before stands (ADR-261)."""
    chain = production_chain()
    chain.charter_superseded = True
    chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    chain.head = None
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_activatable(connection, chain.held(ACTIVATION), chain.act())
    assert (caught.value.kind, caught.value.code) == ("stale", "evaluation_charter_superseded")


def test_a_record_no_owner_could_mean_is_a_typed_refusal(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    body: dict[str, Any] = dict(chain.held(PROGRAM).body)
    body["itself"] = body  # nothing asks for this case by name
    compiled = chain.compiled(chain.realm, chain.tenant, chain.ref(PROGRAM))
    endless = replace(compiled, program=replace(compiled.program, body=body))
    chain.answers["compiled"] = endless
    assert refused(chain, connection) == ("unavailable", "eligibility_unjudged", "/")
