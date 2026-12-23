"""Exact per-use review (AC2): the sole evaluator judges the exact per-act tuple the reviewer
submits; any other resource, field, actor, purpose, channel, processor, storage or time is not
admitted, a stale epoch is refused, and a revoked term is never served from an earlier result."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.admission import AdmissionRefusal
from engine.control import CONTROL_UNAVAILABLE
from tests.support.admission import OTHER, REALM, AdmissionWorld, cited, use_scope
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import (
    DAY,
    FP_ID,
    FP_PERSON,
    R2,
    T0,
    decision_json,
    kv,
    ref,
)


@pytest.fixture
def world() -> AdmissionWorld:
    """R1 bound to the candidate, an effective decision over the default exact scope, active."""
    # The purpose class map is fixed at construction (ADR-141 §6): it names "marketing" too.
    w = AdmissionWorld(purpose_classes={"reference-sync": "general", "marketing": "general"})
    w.walk("provenance_checked")
    w.bind()
    w.triage()
    w.decide()
    w.walk("active", decision="D-use")
    return w


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


def test_the_exact_tuple_is_permitted_and_recorded(world) -> None:
    review = world.review()
    assert review.evaluation.result == "permit" and review.evaluation.sealed
    assert review.candidates == (world.candidate_id,)
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.reviews == (review,)
    assert state.events[-1].action == "use_review_permit"
    assert world.desk.review(REALM, review.evaluation.id) is review


@pytest.mark.parametrize(
    "change",
    [
        {"actors": ("svc-other",)},
        {"purpose": "marketing"},
        {"channels": ("pull_api",)},
        {"processors": (kv("third-party"),)},
        {"act": "acquire_once"},
        {"field_policies": (FP_ID, FP_PERSON)},
    ],
    ids=["actor", "purpose", "channel", "processor", "act", "field"],
)
def test_any_other_tuple_is_not_permitted(world, change: dict[str, Any]) -> None:
    review = world.review(use_scope(**change))
    assert review.evaluation.result != "permit", review.evaluation.record["reason_codes"]


def test_another_storage_location_is_not_permitted(world) -> None:
    scope = use_scope()
    scope["storage_locations"] = [kv("eu-west")]
    assert world.review(scope).evaluation.result != "permit"


def test_another_resource_is_refused_before_evaluation(world) -> None:
    with refused("invalid", "resource_unbound"):
        world.review(use_scope(resources=(R2,)))


def test_a_stale_epoch_is_refused(world) -> None:
    epoch = world.registry.epoch
    with refused("stale", "policy_epoch_stale"):
        world.review(expected_epoch=epoch - 1)


def test_a_revoked_term_is_denied_on_the_next_review(world) -> None:
    first = world.review()
    assert first.evaluation.result == "permit"
    superseding = decision_json(
        "D-use", use_scope(), version="2", supersedes=ref("D-use"), record_state="suspended"
    )
    world.registry.record_decision(superseding, actor="assessor", purpose_class="general", now=T0)
    second = world.review()
    assert second.evaluation.result != "permit"
    assert world.desk.review(REALM, first.evaluation.id) is first  # history kept, not current
    assert first.evaluation.epoch != world.registry.epoch


def test_inputs_the_review_needs_are_exact(world) -> None:
    with refused("invalid", "instrument_missing"):
        world.review(instruments=())
    with refused("invalid", "lineage_incomplete"):
        world.review(lineage=())
    with refused("invalid", "lineage_incomplete"):
        world.review(lineage=(ref("LM"), ref("LM")))
    with refused("invalid", "purpose_class_unknown"):  # a purpose the map does not name
        world.review(use_scope(purpose="unmapped"))


def test_another_tenant_cannot_review_this_candidates_resources(world) -> None:
    with refused("invalid", "resource_unbound"):
        world.review(tenant_id=OTHER)


def test_unavailable_control_is_unknown_never_a_result(world) -> None:
    world.desk.control = CONTROL_UNAVAILABLE
    with refused("unavailable", "current_epoch_unavailable"):
        world.review()
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.reviews == ()


def test_a_time_past_the_decisions_review_deadline_is_not_permitted(world) -> None:
    world.clock = T0 + 100 * DAY  # the fixture dimensions are due for review at T0 + 90 days
    assert world.review().evaluation.result != "permit"


def test_an_expired_scope_window_is_not_permitted(world) -> None:
    world.clock = T0 + 200 * DAY
    scope = use_scope(valid_until=T0 + 100 * DAY)
    assert world.review(scope).evaluation.result != "permit"


def test_reviews_of_two_candidates_stay_apart(world) -> None:
    other = world.catalog.create_object(REALM, catalog_object(), "a", "c", T0, tenant_id="tenant-a")
    assert world.desk.state(REALM, other.ref.id) is None
    review = world.review()
    assert review.candidates == (world.candidate_id,)
    assert world.desk.state(REALM, other.ref.id) is None
    assert cited("Instrument", "terms-of-use") in review.instruments
    assert timedelta(0) <= review.evaluation.valid_until - review.at
