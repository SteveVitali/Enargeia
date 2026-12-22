"""What an activation may rely on and record (ADR-141 §§5-6): only decisions its review relied
on, never an empty projection, the epoch it was judged at (compare-and-set), an independent
evaluator; one realm per resource binding; a lost outcome stays recorded; a held source never
advances; exact references; an atomic binding; a fixed purpose-class map."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.admission import (
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    ActivationInput,
    AdmissionRefusal,
    Cited,
    ProposalBody,
    TriageInput,
)
from engine.use_policy import SourceHold, StoreUnavailable
from tests.support.admission import (
    REALM,
    TENANT,
    AdmissionWorld,
    cited,
    qualified_world,
    use_scope,
)
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import FP_EXCLUDED, R1, R2, R3, T0, resource_json

ZEROS = "0" * 64


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    return qualified_world()


def test_a_decision_of_another_purpose_class_is_not_relied_on(world) -> None:
    world.decide()
    proposal = world.propose()
    world.policy.decide("D-restricted", scope=use_scope(), activate=False,
                        purpose_class="campaign")  # fmt: skip
    review = world.review()
    assert tuple(review.evaluation.record["reason_codes"]) == ("lifecycle_not_admitted",)
    other = world.cite_decision(world.registry.history("decision", "D-restricted")[-1].decision.ref)
    with refused("invalid", "decision_not_relied_on"):
        world.activate(proposal, decisions=(other,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_review_with_an_empty_projection_is_not_admissible(world) -> None:
    scope = use_scope(field_policies=(FP_EXCLUDED,))
    decision = world.decide(scope)
    proposal = world.propose(scope)
    review = world.review(scope)
    with refused("conflict", "evaluation_not_admissible"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_policy_moving_between_the_check_and_the_write_refuses_the_activation(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    original = world.registry.record_transition

    def racing(value: Any, **kw: Any) -> int:
        world.registry.record_resource(resource_json("R-race"), actor="agent", now=world.clock)
        return original(value, **kw)

    world.registry.record_transition = racing  # type: ignore[method-assign]
    with refused("conflict", "evaluation_stale"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_the_evaluator_is_neither_the_proposal_nor_the_candidate_author(world) -> None:
    decision = world.decide()
    proposal = world.propose(actor="assessor")
    for author in ("assessor", "author"):
        review = world.review(actor=author)
        with refused("forbidden", "self_review"):
            world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_resource_id_is_bound_in_one_realm_only(world) -> None:
    other = world.catalog.create_object("realm-2", catalog_object(), "x", "c", T0, tenant_id="t2")
    with refused("conflict", "resource_bound_elsewhere"):
        world.desk.bind("realm-2", other.ref.id, (world.cite_resource(),), "assessor", "c",
                        world.tick())  # fmt: skip


def test_a_lost_activation_outcome_stays_recorded(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()

    def lost(*args: Any, **kwargs: Any) -> int:
        raise StoreUnavailable("commit outcome lost", unknown=True)

    world.registry.record_transition = lost  # type: ignore[method-assign]
    with pytest.raises(StoreUnavailable):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None
    (activation,) = state.activations
    assert activation.outcome_unknown and activation.transition == ("qualified", "active")
    assert len(world.desk.reliance(REALM, world.candidate_id, world.tick())) == 1
    with refused("conflict", "proposal_activated"):
        world.propose(previous=proposal.ref)


def test_a_protected_hold_stops_the_metadata_review() -> None:
    world = AdmissionWorld()
    world.walk("access_reviewed")
    world.bind()
    world.triage()
    world.registry.install_hold(
        SourceHold("H-legal", frozenset({R1}), frozenset(), "legal", True, "operator", T0),
        now=world.tick(),
    )
    with refused("conflict", "source_held"):
        world.triage()
    assert world.readiness() == "provenance_checked"


def test_a_placeholder_digest_is_never_an_exact_reference(world) -> None:
    zero = Cited(cited("Rubric", "x").schema_uri, "Rubric", "x", "1", ZEROS)
    with refused("invalid", "reference_digest_placeholder"):
        world.review(instruments=(zero,))
    body = ProposalBody("p", "v", None, world.cite_resource(), use_scope(), (zero,), (), (),
                        "admit", "operator")  # fmt: skip
    with refused("invalid", "reference_digest_placeholder"):
        world.desk.propose(REALM, body, "assessor", "c", world.tick(), tenant_id=TENANT)
    given = TriageInput(world.head(), "abstain", (world.cite_resource(),), (zero,), ())
    with refused("invalid", "reference_digest_placeholder"):
        world.desk.triage(REALM, world.candidate_id, given, "assessor", "c", world.tick(),
                          tenant_id=TENANT)  # fmt: skip
    proposal = world.propose()
    activation = ActivationInput(proposal.ref, "abstain", (), None, (zero,), ())
    with refused("invalid", "reference_digest_placeholder"):
        world.desk.activate(REALM, activation, "operator", "c", world.tick(), tenant_id=None)


def test_instrument_citations_are_bounded(world) -> None:
    many = tuple(cited("Instrument", f"terms-{i}") for i in range(65))
    with refused("invalid", "instrument_refs_excess"):
        world.review(instruments=many)
    world.review(instruments=many[:64])


def test_a_refused_binding_records_nothing(world) -> None:
    before = world.desk.state(REALM, world.candidate_id)
    original = world.catalog.bind_source

    def failing(realm: str, candidate: str, resource_id: str, *args: Any, **kw: Any) -> Any:
        if resource_id == R3.id:
            raise StoreUnavailable("store down", unknown=False)
        return original(realm, candidate, resource_id, *args, **kw)

    world.catalog.bind_source = failing  # type: ignore[method-assign]
    with refused("unavailable", "policy_store_unavailable"):
        world.bind((R2, R3))
    assert world.desk.state(REALM, world.candidate_id) == before


def test_the_purpose_class_map_is_fixed(world) -> None:
    with pytest.raises(AttributeError):
        world.desk.purpose_classes = {}  # type: ignore[misc]
    with pytest.raises(TypeError):
        world.desk.purpose_classes["marketing"] = "general"  # type: ignore[index]


def test_an_unresolved_resource_of_a_proposal_answers_as_unbound(world) -> None:
    forged = Cited(RESOURCE_SCHEMA, RESOURCE_KIND, R1.id, R1.version, "f" * 64)
    body = ProposalBody("p", "v", None, forged, use_scope(), (), (), (), "admit", "operator")
    with refused("invalid", "resource_unbound"):
        world.desk.propose(REALM, body, "assessor", "c", world.tick(), tenant_id=TENANT)


def test_only_a_qualified_or_paused_version_is_activated() -> None:
    early = AdmissionWorld()
    early.walk("provenance_checked")
    early.bind()
    early.walk("rights_reviewed")
    decision = early.decide()
    proposal = early.propose()
    review = early.review()
    with refused("conflict", "resource_not_qualified"):
        early.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert early.lifecycle() == "rights_reviewed"


def test_a_decision_expired_since_the_review_is_not_current(world) -> None:
    until = world.clock + timedelta(hours=1)
    world.policy.decide("D-short", scope=use_scope(), activate=False, review_by=until)
    decision = world.cite_decision(world.registry.history("decision", "D-short")[-1].decision.ref)
    proposal = world.propose()
    review = world.review()  # the decision still matches: only the lifecycle step is missing
    assert tuple(review.evaluation.record["reason_codes"]) == ("lifecycle_not_admitted",)
    with refused("conflict", "decision_not_current"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref,
                       now=until + timedelta(minutes=1))  # fmt: skip
    assert world.lifecycle() == "qualified"
