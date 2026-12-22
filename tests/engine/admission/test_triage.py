"""Candidate triage: metadata review advances catalog readiness only behind the recorded F1
review, binds the cited resources as one source, and never reaches a sample or a grant."""

from __future__ import annotations

import pytest

from engine.admission import AdmissionRefusal, Cited
from engine.source_catalog import METADATA_REVIEW_STEPS
from engine.use_policy import Evaluation, SourceHold, evaluate_use
from tests.support.admission import OTHER, REALM, TENANT, AdmissionWorld
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import FP_R2, R1, R2, T0, transition_json, value_input


@pytest.fixture
def world() -> AdmissionWorld:
    return AdmissionWorld()


def refused(kind: str, code: str) -> object:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


def test_approve_waits_for_the_recorded_f1_review_then_advances_one_step(world) -> None:
    with refused("conflict", "resource_review_pending"):
        world.triage()
    assert world.readiness() == "discovered"
    world.walk("provenance_checked")
    version = world.triage()
    assert version is not None and version.document["readiness"] == "provenance_checked"
    assert world.readiness() == "provenance_checked"
    assert version.document["health"] == "unknown"  # health is another axis, never touched
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.resources == (R1,)
    assert [e.action for e in state.events] == ["bind_resource", "triage_approve"]


def test_readiness_follows_the_metadata_review_path_and_stops_before_a_sample(world) -> None:
    world.walk("rights_reviewed")
    for expected in METADATA_REVIEW_STEPS.values():
        world.triage()
        assert world.readiness() == expected
    with refused("invalid", "sample_run_required"):
        world.triage()
    assert world.readiness() == "rights_reviewed"


def test_a_resource_behind_the_candidate_holds_the_readiness(world) -> None:
    world.walk("provenance_checked")
    world.triage()
    with refused("conflict", "resource_review_pending"):
        world.triage(resources=(R1, R2))  # R2 is still only discovered
    assert world.readiness() == "provenance_checked"


def test_other_decisions_are_recorded_without_any_change(world) -> None:
    before = world.head()
    epoch = world.registry.epoch
    for decision in ("reject", "abstain", "request_changes"):
        assert world.triage(decision) is None
    assert world.head() == before and world.registry.epoch == epoch
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.resources == ()
    assert [e.action for e in state.events] == [
        "triage_reject", "triage_abstain", "triage_request_changes",
    ]  # fmt: skip


def test_the_head_and_the_tenant_are_exact(world) -> None:
    world.walk("provenance_checked")
    stale = world.head()
    world.triage()
    with refused("conflict", "target_not_head"):
        world.triage(candidate=stale)
    with refused("forbidden", "record_of_another_tenant"):
        world.triage(tenant_id=OTHER)
    shared = world.catalog.create_object(REALM, catalog_object(), "p", "c", T0, tenant_id=None)
    world.candidate_id = shared.ref.id
    with refused("forbidden", "platform_scope_required"):
        world.triage(candidate=shared.ref)
    world.candidate_id = "catalog-object-absent"
    with refused("absent", "candidate_absent"):
        world.triage(candidate=shared.ref)


def test_a_retired_candidate_is_not_triaged(world) -> None:
    head = world.head()
    world.catalog.retire_object(
        REALM, world.candidate_id, head, ({"id": "basis"},), "a", "c", T0, tenant_id=TENANT
    )
    with refused("conflict", "candidate_retired"):
        world.triage(candidate=world.head())


def test_a_cited_resource_is_exact(world) -> None:
    world.walk("provenance_checked")
    good = world.cite_resource()
    for wrong in (
        Cited(good.schema_uri, good.kind, good.id, good.version, "f" * 64),
        Cited(good.schema_uri, good.kind, good.id, "9", good.digest),
        Cited(good.schema_uri, "F1.FieldPolicy", good.id, good.version, good.digest),
        Cited(good.schema_uri, good.kind, good.id),
    ):
        with refused("invalid", "resource_ref_unresolved"):
            world.triage(citations=(wrong,))
    assert world.readiness() == "discovered"


def test_a_resource_is_bound_to_one_candidate(world) -> None:
    world.walk("provenance_checked")
    world.triage()
    other = world.catalog.create_object(REALM, catalog_object(), "a", "c", T0, tenant_id=TENANT)
    world.candidate_id = other.ref.id
    with refused("conflict", "resource_bound_elsewhere"):
        world.triage(candidate=other.ref)


def test_an_unappointed_actor_binds_nothing(world) -> None:
    world.walk("provenance_checked")
    with refused("forbidden", "policy_authority_refused"):
        world.triage(actor="nobody")
    snapshot = world.registry.snapshot()
    assert snapshot is not None and R1.id not in snapshot.source_identity
    assert world.readiness() == "discovered"


def test_a_paused_resource_blocks_the_review(world) -> None:
    world.walk("provenance_checked")
    now = world.tick()
    world.registry.record_transition(
        transition_json(R1, "provenance_checked", "quarantined", "assessor", "source_assessor",
                        now),
        now=now,
    )  # fmt: skip
    with refused("conflict", "resource_blocked"):
        world.triage()


def test_the_production_binding_makes_a_hold_follow_the_candidate(world) -> None:
    """D-REPAIR01A-2 through its production caller: a hold on R1 blocks R2 once triage has
    bound both as recordings of the candidate; before the binding it does not."""
    world.walk("provenance_checked")
    world.walk("provenance_checked", resource=R2)
    world.policy.decide("D-r2", resources=(R2,), field_policies=(FP_R2,), activate=False)
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected", True, "collector", T0)
    world.registry.install_hold(hold, now=world.tick())

    def serve_r2() -> Evaluation:
        request = world.policy.request([value_input(R2, ["PERMIT_NUM"])], field_policies=[FP_R2])
        outcome = evaluate_use(request, world.registry, world.policy.control, world.tick())
        assert isinstance(outcome, Evaluation)
        return outcome

    assert "source_hold" not in serve_r2().record["reason_codes"]
    world.triage(resources=(R1, R2))
    assert "source_hold" in serve_r2().record["reason_codes"]
