"""AC1 at authoring: a profile keeps unresolved and contradicted claims as stated, cites only
evidence items of its exact current evidence view, and never authors review or activation."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.codec import owner_digest
from engine.semantic_knowledge import KnowledgeRefusal
from tests.support.semantic_knowledge import (
    REALM,
    TENANT,
    KnowledgeWorld,
    claim,
    evidence_item,
    profile_body,
    unshared,
)

DOC = evidence_item("/title")
CONTRA = evidence_item("/notes")
DATA = evidence_item("/rows/0", "publisher_observation")


def refused(knowledge: KnowledgeWorld, body: Any) -> KnowledgeRefusal:
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.create_profile(body)
    return caught.value


def test_unresolved_and_contradicted_claims_are_kept_exactly_as_authored(
    knowledge: KnowledgeWorld,
) -> None:
    view = knowledge.evidence.add([DOC, CONTRA, DATA])
    claims = [
        claim("grain", "unresolved"),
        claim("key", "contradicted", "key", support=[DOC], contrary=[CONTRA]),
        claim("codebook", "hypothesis", "codebook"),
        claim("time", "documented", "time_role", support=[DOC], contrary=[CONTRA]),
        # ADR-179 §3: an observed pattern rests on the publisher's data (was ``support=[DOC]``).
        claim("population", "observed_pattern", "source_population", support=[DATA]),
    ]
    claims[0]["alternatives"] = ["one row per permit", "one row per revision"]
    body = profile_body(view, claims=claims, required_unresolved_claims=["grain", "key"])
    state = knowledge.create_profile(body)
    recorded = state.head.document()
    assert {k: v for k, v in recorded.items() if k != "artifact"} == {
        k: v for k, v in body.items() if k != "artifact"
    }
    assert recorded["claims"][0]["alternatives"] == claims[0]["alternatives"]
    assert state.lifecycle == "draft"


def test_identity_is_the_servers_and_the_digest_is_the_logical_artifact_digest(
    knowledge: KnowledgeWorld,
) -> None:
    body = profile_body(knowledge.evidence.add())
    state = knowledge.create_profile(body)
    artifact = state.head.ref
    assert artifact["kind"] == "SemanticMappingProfile" and artifact["version"] == "1"
    assert artifact["id"] != body["artifact"]["id"]
    assert artifact["digest"] == owner_digest("logical-artifact/1", state.head.document()).hex


def test_a_revision_is_a_new_version_and_the_earlier_one_never_changes(
    knowledge: KnowledgeWorld,
) -> None:
    view = knowledge.evidence.add([DOC])
    state = knowledge.create_profile(profile_body(view))
    first = state.head.document()
    revised = profile_body(
        view, claims=[claim("grain", "documented", support=[DOC])], required_unresolved_claims=[]
    )
    after = knowledge.profiles.revise(
        REALM,
        state.profile_id,
        unshared(revised),
        tenant_id=TENANT,
        actor="principal-author",
        command_id="rev",
        now=knowledge.tick(),
    )
    assert [v.version for v in after.versions] == ["1", "2"]
    assert after.versions[0].document() == first
    assert [e.action for e in after.events] == ["created", "revised"]


@pytest.mark.parametrize(
    ("claims", "required", "code", "pointer"),
    [
        ([claim("g", "documented")], [], "claim_unsupported", "/claims/0/support"),
        ([claim("g", "observed_pattern")], [], "claim_unsupported", "/claims/0/support"),
        (
            [claim("g", "contradicted", support=[DOC])],
            [],
            "contradiction_without_contrary",
            "/claims/0/contrary",
        ),
        (
            [claim("g", "documented", support=[evidence_item("/title", "model_hypothesis")])],
            [],
            "hypothesis_as_documentation",
            "/claims/0/support",
        ),
        ([claim("g"), claim("g")], [], "claim_id_repeated", "/claims/1/claim_id"),
        ([claim("g")], ["missing"], "required_unresolved_unknown", "/required_unresolved_claims/0"),
        (
            [claim("g", "documented", support=[DOC])],
            ["g"],
            "required_unresolved_resolved",
            "/required_unresolved_claims/0",
        ),
    ],
)
def test_a_claim_rule_refuses_the_version(
    knowledge: KnowledgeWorld, claims: list[Any], required: list[str], code: str, pointer: str
) -> None:
    view = knowledge.evidence.add([DOC, evidence_item("/title", "model_hypothesis")])
    refusal = refused(
        knowledge, profile_body(view, claims=claims, required_unresolved_claims=required)
    )
    assert (refusal.kind, refusal.code, refusal.pointer) == ("invalid", code, pointer)


def test_cited_evidence_must_be_an_item_of_the_cited_view(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add([DOC])
    body = profile_body(
        view, claims=[claim("g", "documented", support=[CONTRA])], required_unresolved_claims=[]
    )
    refusal = refused(knowledge, body)
    assert (refusal.code, refusal.pointer) == ("evidence_not_in_view", "/claims/0/support/0")


def test_the_view_is_resolved_exactly_and_must_be_current(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add()
    other = copy.deepcopy(view) | {"digest": "b" * 64}
    assert refused(knowledge, profile_body(other)).code == "evidence_view_unresolved"
    wrong = copy.deepcopy(view) | {"kind": "SemanticPacket"}
    assert refused(knowledge, profile_body(wrong)).code == "packet_ref_wrong_kind"
    knowledge.evidence.set(view, current=False)
    refusal = refused(knowledge, profile_body(view))
    assert (refusal.kind, refusal.code) == ("forbidden", "use_not_current")


def test_review_and_activation_are_never_authored(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add()
    # SEAM-REVIEW-UNSUPPORTED: reviewed while grain stays required unresolved, no decision.
    refusal = refused(knowledge, profile_body(view, review_state="reviewed"))
    assert (refusal.code, refusal.pointer) == ("review_state_unsupported", "/review_state")
    activation = profile_body(view, activation_binding_ref=copy.deepcopy(view))
    assert refused(knowledge, activation).code == "activation_not_authorable"
    decision = profile_body(view, review_decision_ref=copy.deepcopy(view))
    assert refused(knowledge, decision).code == "review_decision_unresolved"


def test_a_reviewed_snapshot_may_carry_forward_a_recorded_decision(
    knowledge: KnowledgeWorld,
) -> None:
    view = knowledge.evidence.add()
    state = knowledge.propose(knowledge.create_profile(profile_body(view)))
    decision = knowledge.review(state).document
    carried = profile_body(
        view, review_state="reviewed", review_decision_ref=copy.deepcopy(dict(decision["artifact"]))
    )
    after = knowledge.profiles.revise(
        REALM,
        state.profile_id,
        carried,
        tenant_id=TENANT,
        actor="principal-author",
        command_id="rev",
        now=knowledge.tick(),
    )
    assert after.head.document()["review_state"] == "reviewed" and after.lifecycle == "draft"
    rejected = carried | {"review_state": "rejected"}
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.profiles.revise(
            REALM,
            state.profile_id,
            rejected,
            tenant_id=TENANT,
            actor="principal-author",
            command_id="rev2",
            now=knowledge.tick(),
        )
    assert caught.value.code == "review_state_unsupported"


def test_a_schema_invalid_profile_is_refused_before_anything_is_read(
    knowledge: KnowledgeWorld,
) -> None:
    view = knowledge.evidence.add()
    refusal = refused(knowledge, profile_body(view, review_state="self_approved_active"))
    assert (refusal.code, refusal.pointer) == ("profile_schema_invalid", "/review_state")
    assert knowledge.evidence.asked == []


def test_a_nul_in_any_text_is_refused(knowledge: KnowledgeWorld) -> None:
    view = knowledge.evidence.add()
    body = profile_body(view, claims=[claim("g\x00")], required_unresolved_claims=[])
    assert refused(knowledge, body).code == "nul_character"
