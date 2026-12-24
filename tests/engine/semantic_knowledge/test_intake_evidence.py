"""The production evidence source: profiles cite real evidence views of ``engine.semantic_intake``
by exact ref; current use is judged by the intake owner again at every act; a view is reviewed
only once validated."""

from __future__ import annotations

import copy

import pytest

from engine.review_decisions import ReviewDecisionBook, ReviewRefusal, ReviewTargets
from engine.semantic_knowledge import (
    IntakeEvidence,
    KnowledgePackages,
    KnowledgeRefusal,
    ProfileReviewTarget,
    SourceProfiles,
)
from tests.support.semantic_intake import REALM, IntakeWorld, intake_world
from tests.support.semantic_knowledge import (
    FixtureArtifacts,
    FixtureUse,
    KnowledgeWorld,
    claim,
    evidence_item,
    knowledge_world,
    profile_body,
)


def world() -> tuple[IntakeWorld, KnowledgeWorld]:
    intake = intake_world()
    evidence = IntakeEvidence(intake.intake, intake.views)
    book = ReviewDecisionBook()
    references = knowledge_world().references
    profiles = SourceProfiles(evidence, book, references=references, clock=intake.tick)
    targets = ReviewTargets().with_target("SemanticMappingProfile", ProfileReviewTarget(profiles))
    knowledge = KnowledgeWorld(
        evidence,
        FixtureArtifacts(),
        references,
        FixtureUse(),
        None,
        {},
        book,
        targets,
        profiles,  # type: ignore[arg-type]
        KnowledgePackages(FixtureArtifacts(), None),
        intake.clock,  # type: ignore[arg-type]
    )
    knowledge.tick = intake.tick  # type: ignore[method-assign]
    return intake, knowledge


def test_a_profile_over_a_real_view_is_proposed_and_reviewed_once_validated() -> None:
    intake, knowledge = world()
    view = intake.assemble(intake.deliver(intake.packet()))
    scoped = {  # a profile is scoped within its view (ADR-180 §4)
        "scope": copy.deepcopy(view.document()["scope"]),
        "workload_binding": copy.deepcopy(view.document()["workload_binding"]),
    }
    body = profile_body(copy.deepcopy(dict(view.ref)), **scoped)
    state = knowledge.propose(knowledge.create_profile(body))
    with pytest.raises(ReviewRefusal) as caught:
        knowledge.review(state)
    assert caught.value.code == "evidence_view_not_validated"
    intake.views.validate(
        REALM, view.view_id, tenant_id=intake.tenant, actor="checker", now=intake.tick()
    )
    assert knowledge.review(state).document["decision"] == "reviewed"


def test_a_held_source_makes_the_view_no_longer_current() -> None:
    intake, knowledge = world()
    view = intake.assemble(intake.deliver(intake.packet()))
    intake.hold()
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.create_profile(profile_body(copy.deepcopy(dict(view.ref))))
    assert (caught.value.kind, caught.value.code) == ("forbidden", "use_not_current")


def test_evidence_absent_from_a_real_view_is_never_cited() -> None:
    intake, knowledge = world()
    view = intake.assemble(intake.deliver(intake.packet()))
    body = profile_body(
        copy.deepcopy(dict(view.ref)),
        claims=[claim("g", "documented", support=[evidence_item("/title")])],
    )
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.create_profile(body)
    assert caught.value.code == "evidence_not_in_view"
    other = copy.deepcopy(dict(view.ref)) | {"version": "2"}
    with pytest.raises(KnowledgeRefusal) as absent:
        knowledge.create_profile(profile_body(other))
    assert absent.value.code == "evidence_view_unresolved"
