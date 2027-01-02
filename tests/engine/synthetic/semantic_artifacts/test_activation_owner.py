"""The real current-eligibility owner judges the same chain: an independent reading of the
relations the static checks restate. It refuses the committed activation for the pinned reason
alone, and every other broken relation both refuse."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_eligibility import EligibilityRefusal, Eligible
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import OWNED_SELECTORS, SemanticArtifacts
from engine.synthetic.semantic_artifacts.checks import relation_problems
from tests.engine.synthetic.mutations import Mutation, combined, put
from tests.engine.synthetic.semantic_artifacts.activation_chain import ACTIVATION, artifact_chain
from tests.engine.synthetic.semantic_artifacts.support import (
    bodies_of,
    cite,
    place,
    reseal,
)
from tests.support.network_guard import forbid_network
from tests.support.semantic_eligibility import FakeConnection

APPROVED = cite("nyc-promotion", "/required_approval_refs", "nyc-profile-review", "review-BIN",
                "review-BBL", "review-BUSINESS", many=True)  # fmt: skip


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    forbid_network(monkeypatch)


def _judged(selection: dict[str, Any], contracts: PopulatedFixture, mutate: Mutation) -> Any:
    """The owner's answer about the activation of the changed, resealed bodies."""
    mutate(selection)
    reseal(selection)
    chain = artifact_chain(selection, contracts)
    return chain.check().require_current(FakeConnection(), chain.ref(ACTIVATION), chain.act())


def test_the_committed_activation_lacks_two_approvals(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    with pytest.raises(EligibilityRefusal) as refused:
        _judged(semantic_selection, journey_fixture, lambda selection: None)
    assert refused.value.code == "approvals_not_exact"


def test_with_every_approval_named_the_chain_holds(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    """Nothing else in the chain is broken: the pinned conflict is the whole reason."""
    assert isinstance(_judged(semantic_selection, journey_fixture, APPROVED), Eligible)


BROKEN = [
    pytest.param(put(place("nyc-activation", "/state"), "suspended"),
                 "activation_not_active", id="state"),
    pytest.param(put(place("nyc-activation", "/expires_at"), "2026-11-13T12:00:01Z"),
                 "activation_outlives_policy", id="outlives-policy"),
    pytest.param(combined(put(place("nyc-activation", "/expires_at"), "2026-11-13T12:00:01Z"),
                          put(place("nyc-task", "/expiry"), "2026-11-14T12:00:00Z")),
                 "activation_outlives_promotion", id="outlives-promotion"),
    pytest.param(put(place("nyc-promotion", "/decision"), "deny"),
                 "promotion_not_allowed", id="decision"),
    pytest.param(cite("nyc-promotion", "/rollback_plan_ref", "nyc-rollback"), None,
                 id="unchanged"),
    pytest.param(put(place("review-BBL", "/independent_of_author"), False),
                 "review_not_independent", id="independence"),
    pytest.param(put(place("review-BBL", "/required_unresolveds"), ["x"]),
                 "review_unresolved_required", id="unresolved"),
    pytest.param(cite("nyc-promotion", "/proposal_ref", "proposal-BIN"),
                 "promotion_of_another", id="promotion"),
    pytest.param(put(place("nyc-replay", "/complete_scope"), False),
                 "impact_incomplete", id="impact"),
]  # fmt: skip


@pytest.mark.parametrize(("mutate", "code"), BROKEN)
def test_the_owner_and_the_relation_checks_agree(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture,
    mutate: Mutation, code: str | None,
) -> None:  # fmt: skip
    """With the approvals repaired, a broken relation is refused by the owner under the code the
    static check reports, and an unbroken chain by neither."""
    change = combined(mutate, reseal, APPROVED)
    if code is None:
        assert isinstance(_judged(semantic_selection, journey_fixture, change), Eligible)
    else:
        with pytest.raises(EligibilityRefusal) as refused:
            _judged(semantic_selection, journey_fixture, change)
        assert refused.value.code == code
    static = {p.detail for p in relation_problems(bodies_of(semantic_selection, journey_fixture))}
    assert (code in static) is (code is not None)


@pytest.mark.parametrize(
    ("member", "code"),
    [
        pytest.param("policy_epoch", "policy_epoch_changed", id="epoch"),
        pytest.param("control_generation", "control_generation_changed", id="generation"),
    ],
)
def test_the_current_control_is_the_owners_to_judge(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture, member: str, code: str
) -> None:
    """A changed epoch or generation is refused against current control, which only the owner
    reads: no static check vouches for it."""
    changed = [put(place("nyc-activation", f"/{member}"), 4)]
    if member == "control_generation":
        changed.append(put(place("nyc-promotion", "/current_control_generation"), 4))
    with pytest.raises(EligibilityRefusal) as refused:
        _judged(semantic_selection, journey_fixture, combined(*changed, reseal, APPROVED))
    assert refused.value.code == code


def test_a_changed_head_is_the_owners_to_judge(
    semantic_artifacts: SemanticArtifacts, journey_fixture: PopulatedFixture
) -> None:
    """An activation that is no longer the slot's current one is refused by its owner."""
    selection = {s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}
    combined(APPROVED, reseal)(selection)
    chain = artifact_chain(selection, journey_fixture)
    chain.head = None
    with pytest.raises(EligibilityRefusal) as refused:
        chain.check().require_current(FakeConnection(), chain.ref(ACTIVATION), chain.act())
    assert refused.value.kind == "conflict"
