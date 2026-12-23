"""AC1: metadata admission never allows row acquisition, and catalog readiness, per-use
admission, operational health and evidence availability move independently."""

from __future__ import annotations

from engine.admission import CandidateAdmissionState
from tests.support.admission import REALM, AdmissionWorld, use_scope
from tests.support.use_policy import R1, transition_json


def test_metadata_admission_does_not_admit_acquiring_rows() -> None:
    world = AdmissionWorld()
    world.walk("rights_reviewed")
    world.bind()
    for _ in range(3):
        world.triage()
    assert world.readiness() == "rights_reviewed"
    document = use_scope(act="access_document", channels=("internal_research",))
    world.decide(document, object_id="D-metadata")
    assert world.review(document).evaluation.result == "permit"
    for act in ("acquire_once", "acquire_recurring"):
        review = world.review(use_scope(act=act))
        assert review.evaluation.result != "permit"
        assert "no_matching_decision" in review.evaluation.record["reason_codes"]
    assert world.lifecycle() == "rights_reviewed"


def test_triage_moves_readiness_only() -> None:
    world = AdmissionWorld()
    world.walk("access_reviewed")
    world.bind()
    lifecycle = world.lifecycle()
    world.triage()
    world.triage()
    state = world.catalog.record(REALM, world.candidate_id)
    assert state is not None
    assert state.head.document["readiness"] == "access_reviewed"
    assert state.head.document["health"] == "unknown"  # the operations owner's axis
    assert world.lifecycle() == lifecycle  # triage records no F1 lifecycle step


def test_a_paused_use_leaves_readiness_and_health_alone() -> None:
    world = AdmissionWorld()
    world.walk("provenance_checked")
    world.bind()
    world.triage()
    head = world.head()
    now = world.tick()
    world.registry.record_transition(
        transition_json(R1, "provenance_checked", "quarantined", "assessor", "source_assessor",
                        now),
        now=now,
    )  # fmt: skip
    assert world.head() == head and world.lifecycle() == "quarantined"


def test_the_admission_records_hold_no_rows() -> None:
    """Availability: a candidate's admission state carries metadata decisions and references
    only; there is no field through which a row could be returned."""
    fields = set(CandidateAdmissionState.__dataclass_fields__)
    assert fields == {
        "candidate_id", "tenant_id", "resources", "events", "reviews", "proposals", "activations",
    }  # fmt: skip
