"""Admission proposals and activation: a draft grants nothing; an activation relies only on
current exact decisions and a current admissible use review; policy changes are detected and
quarantine reliance until a new review resumes it (REQ-POL-0007)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import FIELD_POLICY_KIND, FIELD_POLICY_SCHEMA, AdmissionRefusal, Cited
from engine.use_policy import DIMENSIONS, body_sha256
from tests.support.admission import OTHER, REALM, TENANT, AdmissionWorld, cited, use_scope
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import DAY, FP_ID, FP_R2, R1, R2, T0, decision_json, dim, ref


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    """R1 bound to the candidate and qualified; an effective exact-use decision recorded."""
    # The purpose class map is fixed at construction (ADR-141 §6): it names "other" too.
    w = AdmissionWorld(purpose_classes={"reference-sync": "general", "other": "general"})
    w.walk("provenance_checked")
    w.bind()
    w.triage()
    w.walk("qualified")
    return w


def admit(world: AdmissionWorld) -> tuple[Any, Cited, Any]:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    return proposal, decision, review


def test_a_proposal_is_a_draft_that_records_no_policy_fact(world) -> None:
    epoch = world.registry.epoch
    first = world.propose()
    second = world.propose(previous=first.ref)
    assert world.registry.epoch == epoch and world.lifecycle() == "qualified"
    assert (first.number, second.number) == ("1", "2") and first.digest != second.digest
    assert second.artifact_id == first.artifact_id and second.previous == first.ref
    with refused("conflict", "expected_previous_stale"):
        world.propose(previous=first.ref)
    with refused("invalid", "resource_unbound"):  # another tenant learns nothing of it
        world.propose(previous=second.ref, tenant_id=OTHER)
    assert world.desk.proposal(REALM, first.artifact_id) == (first, second)


def test_a_proposal_names_a_bound_resource_inside_its_scope(world) -> None:
    from tests.support.use_policy import R2

    with refused("invalid", "resource_unbound"):
        world.propose(resource=R2)
    with refused("invalid", "scope_excludes_resource"):
        world.propose(use_scope(resources=(R2,)))
    with refused("invalid", "resource_unbound"):
        world.propose(tenant_id=OTHER)


def test_the_review_owner_activates_on_current_terms(world) -> None:
    proposal, decision, review = admit(world)
    assert set(review.evaluation.record["reason_codes"]) == {"lifecycle_not_admitted"}
    activation = world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert activation.transition == ("qualified", "active") and world.lifecycle() == "active"
    assert activation.decisions == (ref("D-use"),)
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert (reliance.state, reliance.reasons) == ("current", ())


def test_independence_and_the_exact_head_are_required(world) -> None:
    proposal, decision, review = admit(world)
    kw = {"decisions": (decision,), "evaluation": review.ref}
    with refused("forbidden", "self_review"):
        world.activate(proposal, actor="assessor", **kw)
    with refused("forbidden", "review_owner_differs"):
        world.activate(proposal, actor="evaluator", **kw)
    with refused("absent", "proposal_absent"):
        world.activate(proposal, tenant_id=OTHER, **kw)
    world.propose(previous=proposal.ref)
    with refused("conflict", "target_not_head"):
        world.activate(proposal, **kw)
    assert world.lifecycle() == "qualified"


def test_stale_or_unrelated_reliance_is_refused(world) -> None:
    proposal, decision, review = admit(world)
    with refused("invalid", "decision_required"):
        world.activate(proposal, evaluation=review.ref)
    with refused("invalid", "evaluation_required"):
        world.activate(proposal, decisions=(decision,))
    other_scope = world.review(use_scope(actors=("svc-other",)))
    with refused("invalid", "evaluation_scope_differs"):
        world.activate(proposal, decisions=(decision,), evaluation=other_scope.ref)
    forged = Cited(decision.schema_uri, decision.kind, decision.id, decision.version, "a" * 64)
    with refused("invalid", "decision_unresolved"):
        world.activate(proposal, decisions=(forged,), evaluation=review.ref)
    # Any later write advances the epoch: the earlier review is history, not authority.
    world.registry.record_resource(
        {**dict(world.registry.snapshot().resources[R1].raw), "id": "R9"},  # type: ignore[union-attr]
        actor="agent", now=world.tick(),
    )  # fmt: skip
    with refused("conflict", "evaluation_stale"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_review_with_any_other_missing_duty_is_not_admissible(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    world.policy.decide("D-other", scope=use_scope(purpose="other"), activate=False)
    narrower = world.propose(use_scope(purpose="other"))
    review = world.review(use_scope(purpose="other"))
    with refused("invalid", "decision_scope_differs"):
        world.activate(narrower, decisions=(decision,), evaluation=review.ref)
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="2", supersedes=ref("D-use"),
                      record_state="suspended"),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    review = world.review()
    assert set(review.evaluation.record["reason_codes"]) != {"lifecycle_not_admitted"}
    with refused("conflict", "decision_not_current"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_other_decisions_and_dispositions_execute_no_transition(world) -> None:
    proposal, decision, review = admit(world)
    for verdict in ("abstain", "request_changes", "reject"):
        assert world.activate(proposal, verdict).transition is None
    deny = world.propose(previous=proposal.ref, disposition="deny")
    review = world.review()
    assert world.activate(deny, decisions=(decision,), evaluation=review.ref).transition is None
    assert world.lifecycle() == "qualified"


def test_a_policy_change_requires_review_before_resumed_use(world) -> None:
    """REQ-POL-0007: detect a withdrawn term, keep prior decisions, quarantine the reliance and
    resume only after a new current review and decision."""
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="2", supersedes=ref("D-use"),
                      record_state="suspended"),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert reliance.state == "review_required" and reliance.reasons
    suspended = world.activate(proposal, "reject")
    assert suspended.transition == ("active", "suspended") and world.lifecycle() == "suspended"
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert reliance.state == "paused"
    # The old terms are never treated as current: the prior decision is withdrawn.
    with refused("conflict", "decision_not_current"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    # A new effective decision and a new review resume the use.
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="3", supersedes=ref("D-use", "2")),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    renewed = world.cite_decision(ref("D-use", "3"))
    # The paused proposal never resumes itself: a resumption is a versioned repair with new
    # evidence (C201 §5; ADR-141 §2, amending this test's original same-proposal resumption).
    with refused("conflict", "repair_required"):
        world.activate(proposal, decisions=(renewed,), evaluation=review.ref)
    repair = world.propose(evidence=(cited("Evidence", "renewed-terms"),))
    with refused("conflict", "evaluation_stale"):  # the review saw the old terms
        world.activate(repair, decisions=(renewed,), evaluation=review.ref)
    fresh = world.review()
    resumed = world.activate(repair, decisions=(renewed,), evaluation=fresh.ref)
    assert resumed.transition == ("suspended", "active") and world.lifecycle() == "active"
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and len(state.activations) == 3  # every decision kept


def test_an_already_active_or_unqualified_resource_is_refused(world) -> None:
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    with refused("conflict", "already_active"):
        world.activate(proposal, decisions=(decision,), evaluation=world.review().ref)
    early = AdmissionWorld()
    early.walk("provenance_checked")
    early.bind()
    early.triage()
    proposal, decision, review = admit(early)
    with refused("conflict", "resource_not_qualified"):
        early.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_an_unappointed_review_owner_changes_no_lifecycle(world) -> None:
    decision = world.decide()
    proposal = world.propose(review_owner="nobody")
    review = world.review()
    with refused("forbidden", "policy_authority_refused"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref, actor="nobody")
    assert world.lifecycle() == "qualified"
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.activations == ()


def test_a_review_naming_another_missing_duty_is_not_admissible(world) -> None:
    """A hold on R1 makes the exact review name ``source_hold`` besides the lifecycle step: the
    decisions are current and the registry would accept the step, but the desk refuses it."""
    from engine.use_policy import SourceHold

    proposal, decision, _ = admit(world)
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected", True, "collector", T0)
    world.registry.install_hold(hold, now=world.tick())
    review = world.review()
    assert "source_hold" in review.evaluation.record["reason_codes"]
    with refused("conflict", "evaluation_not_admissible"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_tenant_grant_never_executes_a_shared_lifecycle_step(world) -> None:
    """The F1 lifecycle is shared: a tenant's approval is refused until platform scope exists
    (D-OPS03-10); its other decisions are recorded."""
    proposal, decision, review = admit(world)
    with refused("forbidden", "platform_scope_required"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref, tenant_id=TENANT)
    assert world.activate(proposal, "abstain", tenant_id=TENANT).transition is None
    assert world.lifecycle() == "qualified"


def test_only_the_proposal_behind_the_activation_suspends_it(world) -> None:
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    other = world.propose()  # a second admit draft of the same use
    deny = world.propose(disposition="deny")
    for draft in (other, deny):
        assert world.activate(draft, "reject").transition is None
    assert world.lifecycle() == "active"
    assert world.activate(proposal, "reject").transition == ("active", "suspended")


def test_every_other_resource_of_the_scope_must_already_be_active(world) -> None:
    world.bind((R2,))
    world.walk("qualified", resource=R2)
    scope = use_scope(resources=(R1, R2), field_policies=(FP_ID, FP_R2))
    decision = world.decide(scope)
    proposal = world.propose(scope)
    review = world.review(scope, lineage=(ref("LM-R1"), ref("LM-R2")))
    with refused("conflict", "scope_resource_not_active"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_the_evaluator_is_not_the_approver(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    review = world.review(actor="operator")
    with refused("forbidden", "self_review"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_another_tenants_review_is_never_relied_on(world) -> None:
    other = world.catalog.create_object(REALM, catalog_object(), "x", "c", T0, tenant_id=OTHER)
    own = world.candidate_id
    world.candidate_id = other.ref.id
    world.bind((R2,))
    world.walk("rights_reviewed", resource=R2)
    foreign = world.review(use_scope(resources=(R2,), field_policies=(FP_R2,)), tenant_id=OTHER)
    world.candidate_id = own
    decision = world.decide()
    proposal = world.propose()
    with refused("invalid", "evaluation_unresolved"):
        world.activate(proposal, decisions=(decision,), evaluation=foreign.ref)


def test_an_expired_permit_is_refused(world) -> None:
    scope = use_scope(act="derive")
    early = {name: dim(name, review_by=T0 + DAY) for name in DIMENSIONS}
    world.policy.decide("D-derive", scope=scope, activate=False, dims=early)
    decision = world.cite_decision(ref("D-derive"))
    proposal = world.propose(scope)
    review = world.review(scope)
    assert review.evaluation.result == "permit"
    with refused("conflict", "evaluation_expired"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref, now=T0 + 2 * DAY)


def test_a_proposal_cites_exact_field_policies_of_its_scope_and_keeps_its_candidate(
    world,
) -> None:
    from engine.admission import ProposalBody

    snapshot = world.registry.snapshot()
    assert snapshot is not None

    def body(policies: tuple[Cited, ...], resource: Cited, previous: Cited | None = None):
        return ProposalBody("p", "v", previous, resource, use_scope(), (), policies, (), "admit",
                            "operator")  # fmt: skip

    def policy(version, digest: str | None = None) -> Cited:
        raw = snapshot.field_policies[version].raw
        return Cited(FIELD_POLICY_SCHEMA, FIELD_POLICY_KIND, version.id, version.version,
                     digest or body_sha256(raw))  # fmt: skip

    resource = world.cite_resource()
    exact = world.desk.propose(REALM, body((policy(FP_ID),), resource), "assessor", "c1",
                               world.tick(), tenant_id=TENANT)  # fmt: skip
    with refused("invalid", "field_policy_unresolved"):
        world.desk.propose(REALM, body((policy(FP_ID, "f" * 64),), resource), "assessor", "c2",
                           world.tick(), tenant_id=TENANT)  # fmt: skip
    with refused("invalid", "field_policy_outside_scope"):
        world.desk.propose(REALM, body((policy(FP_R2),), resource), "assessor", "c3",
                           world.tick(), tenant_id=TENANT)  # fmt: skip
    second = world.catalog.create_object(REALM, catalog_object(), "x", "c", T0, tenant_id=TENANT)
    world.candidate_id = second.ref.id
    world.bind((R2,))
    moved = ProposalBody(
        "p", "v", exact.ref, world.cite_resource(R2),
        use_scope(resources=(R2,), field_policies=(FP_R2,)), (), (), (), "admit", "operator",
    )  # fmt: skip
    with refused("invalid", "proposal_candidate_changed"):
        world.desk.propose(REALM, moved, "assessor", "c4", world.tick(), tenant_id=TENANT)


def test_an_unknown_policy_store_outcome_is_never_a_refusal(world) -> None:
    """A transition whose commit outcome is unknown may be stored: it is re-raised as it is
    (the shared protocol then reports the outcome unknown), never mapped to a refusal."""
    from engine.use_policy import StoreUnavailable

    proposal, decision, review = admit(world)

    def lost(*args: Any, **kwargs: Any) -> int:
        raise StoreUnavailable("commit outcome lost", unknown=True)

    world.registry.record_transition = lost  # type: ignore[method-assign]
    with pytest.raises(StoreUnavailable):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)

    def refused_write(*args: Any, **kwargs: Any) -> int:
        raise StoreUnavailable("store down before the write", unknown=False)

    world.registry.record_transition = refused_write  # type: ignore[method-assign]
    with refused("unavailable", "policy_store_unavailable"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_an_activated_proposal_is_never_revised(world) -> None:
    """A revision could otherwise shield the activated use from its own suspension."""
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    with refused("conflict", "proposal_activated"):
        world.propose(previous=proposal.ref, disposition="deny")
    assert world.activate(proposal, "reject").transition == ("active", "suspended")
