"""AC1 at review: a profile version is reviewed only from ``proposed``, by an independent
reviewer, over its exact current evidence view; ``reviewed`` needs complete validated evidence."""

from __future__ import annotations

import copy

import pytest

from engine.review_decisions import ReviewRefusal
from engine.semantic_knowledge import KnowledgeRefusal, ProfileState
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    claim,
    evidence_item,
    profile_body,
)

DOC = evidence_item("/title")


def proposed(knowledge: KnowledgeWorld, lifecycle: str = "valid") -> ProfileState:
    view = knowledge.evidence.add([DOC], lifecycle=lifecycle)
    body = profile_body(view, claims=[claim("g"), claim("k", "documented", "key", support=[DOC])])
    return knowledge.propose(knowledge.create_profile(body))


def refusal(
    knowledge: KnowledgeWorld, state: ProfileState, decision: str = "approve", **kwargs: object
) -> ReviewRefusal:
    with pytest.raises(ReviewRefusal) as caught:
        knowledge.review(state, decision, **kwargs)  # type: ignore[arg-type]
    return caught.value


def current(knowledge: KnowledgeWorld, state: ProfileState) -> ProfileState:
    found = knowledge.profiles.profile(REALM, state.profile_id, tenant_id=TENANT)
    assert found is not None
    return found


def test_a_reviewed_decision_over_complete_evidence_moves_the_version(
    knowledge: KnowledgeWorld,
) -> None:
    state = proposed(knowledge)
    record = knowledge.review(state)
    assert record.document["decision"] == "reviewed"
    assert record.document["canonical_activation"] is False
    assert record.document["subject_ref"] == dict(state.head.ref)
    after = current(knowledge, state)
    assert after.lifecycle == "reviewed" and after.head.document() == state.head.document()
    assert after.decisions[0]["artifact"] == record.document["artifact"]


@pytest.mark.parametrize(
    ("decision", "lifecycle"), [("reject", "rejected"), ("request_changes", "needs_evidence")]
)
def test_reject_and_needs_evidence_need_no_complete_evidence(
    knowledge: KnowledgeWorld, decision: str, lifecycle: str
) -> None:
    state = proposed(knowledge, lifecycle="assembled")
    knowledge.review(state, decision)
    assert current(knowledge, state).lifecycle == lifecycle


def test_reviewed_needs_a_validated_view(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge, lifecycle="assembled")
    assert refusal(knowledge, state).code == "evidence_view_not_validated"


def test_reviewed_needs_the_view_still_current(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    knowledge.evidence.set(state.head.document()["packet_ref"], current=False)
    assert refusal(knowledge, state).code == "use_not_current"


def test_only_a_proposed_version_is_reviewed(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add()
    draft = knowledge.create_profile(profile_body(view))
    assert refusal(knowledge, draft).code == "profile_not_proposed"
    state = proposed(knowledge)
    knowledge.review(state, "reject")
    assert refusal(knowledge, state, reviewer="principal-second").code == "profile_not_proposed"


def test_the_author_never_reviews(knowledge: KnowledgeWorld) -> None:
    assert refusal(knowledge, proposed(knowledge), reviewer=AUTHOR).code == "self_review"


def test_the_readout_is_the_profiles_view_and_the_impact_the_profile(
    knowledge: KnowledgeWorld,
) -> None:
    state = proposed(knowledge)
    other = knowledge.evidence.add([DOC])
    assert refusal(knowledge, state, readouts=[other]).code == "evidence_unavailable"
    elsewhere = knowledge.create_profile(profile_body(other))  # now some profile cites it
    assert refusal(knowledge, state, readouts=[other]).code == "readout_not_profile_evidence"
    found = refusal(knowledge, state, impact_ref=elsewhere.head.ref)
    assert found.code == "impact_not_profile"


def test_a_revision_after_proposal_makes_the_cited_candidate_stale(
    knowledge: KnowledgeWorld,
) -> None:
    state = proposed(knowledge)
    body = state.head.document()
    knowledge.profiles.revise(
        REALM,
        state.profile_id,
        body,
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id="rev",
        now=knowledge.tick(),
    )
    assert refusal(knowledge, state).code == "candidate_changed"


def test_propose_is_declared_only_from_draft_on_the_exact_head(
    knowledge: KnowledgeWorld,
) -> None:
    view = knowledge.evidence.add()
    state = knowledge.create_profile(profile_body(view))
    with pytest.raises(KnowledgeRefusal) as wrong:
        knowledge.profiles.propose(
            REALM,
            state.profile_id,
            copy.deepcopy(view),
            tenant_id=TENANT,
            actor=AUTHOR,
            now=knowledge.tick(),
        )
    assert (wrong.value.kind, wrong.value.code) == ("invalid", "target_differs")
    knowledge.propose(state)
    with pytest.raises(KnowledgeRefusal) as again:
        knowledge.propose(state)
    assert (again.value.kind, again.value.code) == ("conflict", "transition_not_declared")


def test_propose_needs_the_view_to_resolve_and_be_current(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add()
    state = knowledge.create_profile(profile_body(view))
    knowledge.evidence.set(view, current=False)
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.propose(state)
    assert caught.value.code == "use_not_current"
    assert current(knowledge, state).lifecycle == "draft"


def test_another_tenants_profile_is_never_a_review_subject(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add(tenant="tenant-b")
    other = knowledge.profiles.create(
        REALM,
        profile_body(view),
        tenant_id="tenant-b",
        actor=AUTHOR,
        command_id="b",
        now=knowledge.tick(),
    )
    assert refusal(knowledge, other).code == "review_subject_absent"
