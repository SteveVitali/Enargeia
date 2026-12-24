"""SEM01B repair round 1 (ADR-179 §§3, 5, 6) at profiles: evidence classes are separated; cited
references resolve through the reference seam; an approval records the required unresolved
claims it leaves and its rubric still resolves; a decision never carries over to a rewrite; one
exact version takes one decision even under concurrent reviews; a profile's use is judged again
at read."""

from __future__ import annotations

import copy
import threading
from typing import Any

import pytest

from engine.review_decisions import ReviewRefusal
from engine.semantic_knowledge import KnowledgeRefusal, ProfileState, claim_obligation
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    artifact_ref,
    claim,
    evidence_item,
    profile_body,
    unshared,
)

DOC = evidence_item("/title")
DATA = evidence_item("/rows/0", "publisher_observation")
MODEL = evidence_item("/guess", "model_hypothesis")
HUMAN = evidence_item("/adjudicated", "human_adjudication")
OTHER_REVIEWER = "principal-reviewer-2"


def refused(knowledge: KnowledgeWorld, body: Any) -> KnowledgeRefusal:
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.create_profile(body)
    return caught.value


def view(knowledge: KnowledgeWorld) -> dict[str, Any]:
    return knowledge.evidence.add([DOC, DATA, MODEL, HUMAN])


# --- R5: evidence classes ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("basis", "support", "code"),
    [
        ("observed_pattern", [MODEL], "observed_pattern_without_its_evidence_class"),
        ("observed_pattern", [DOC], "observed_pattern_without_its_evidence_class"),
        ("documented", [DATA], "documented_without_its_evidence_class"),
        ("documented", [MODEL], "hypothesis_as_documentation"),
    ],
)
def test_a_basis_needs_an_item_of_its_own_evidence_class(
    knowledge: KnowledgeWorld, basis: str, support: list[dict[str, Any]], code: str
) -> None:
    body = profile_body(view(knowledge), claims=[claim("c", basis, support=support)])
    caught = refused(knowledge, body)
    assert (caught.code, caught.pointer) == (code, "/claims/0/support")


@pytest.mark.parametrize(
    ("basis", "support"),
    [
        ("documented", [HUMAN]),
        ("documented", [MODEL, DOC]),
        ("observed_pattern", [MODEL, DATA]),
    ],
)
def test_a_basis_with_its_class_is_kept(
    knowledge: KnowledgeWorld, basis: str, support: list[dict[str, Any]]
) -> None:
    body = profile_body(view(knowledge), claims=[claim("c", basis, support=support)])
    assert knowledge.create_profile(body).head.document()["claims"][0]["support"] == support


def test_one_item_never_both_supports_and_contradicts_a_claim(knowledge: KnowledgeWorld) -> None:
    item = claim("c", "documented", support=[MODEL, DOC], contrary=[DOC])
    caught = refused(knowledge, profile_body(view(knowledge), claims=[item]))
    assert (caught.code, caught.pointer) == ("evidence_both_ways", "/claims/0/contrary")


# --- R6: references resolve through the seam ---------------------------------------------------


@pytest.mark.parametrize(
    ("member", "pointer"),
    [
        ("assurance_policy_ref", "/assurance_policy_ref"),
        ("mapping_proposal_refs", "/mapping_proposal_refs/0"),
        ("joinability_proposal_refs", "/joinability_proposal_refs/0"),
        ("workload_binding", "/workload_binding"),
    ],
)
def test_an_unresolved_reference_is_refused(
    knowledge: KnowledgeWorld, member: str, pointer: str
) -> None:
    body = profile_body(view(knowledge))
    invented = artifact_ref("AssurancePolicy", "made-up")
    if member.endswith("_refs"):
        body[member] = [invented]
    elif member == "workload_binding":
        body[member] = body[member] | {"oracle_status": "implemented_not_run"}
    else:
        body[member] = invented
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code, caught.pointer) == (
        "invalid",
        "reference_unresolved",
        pointer,
    )
    knowledge.references.add(member, invented if member != "workload_binding" else body[member])
    if member.endswith("_refs"):
        knowledge.references.add(member, invented)
    if member == "workload_binding":  # a profile's workload is its view's (ADR-180 §4)
        body["packet_ref"] = knowledge.evidence.add([DOC], workload_binding=body[member])
    assert knowledge.create_profile(body).head.document()[member] == body[member]


def test_without_a_reference_seam_nothing_is_recorded(knowledge: KnowledgeWorld) -> None:
    knowledge.profiles.references = None
    caught = refused(knowledge, profile_body(view(knowledge)))
    assert (caught.kind, caught.code) == ("unavailable", "references_unavailable")


def proposed(knowledge: KnowledgeWorld) -> ProfileState:
    body = profile_body(
        knowledge.evidence.add([DOC]),
        claims=[claim("grain"), claim("k", "documented", "key", support=[DOC])],
        required_unresolved_claims=["grain"],
    )
    return knowledge.propose(knowledge.create_profile(body))


def test_an_approval_records_every_required_unresolved_claim(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    with pytest.raises(ReviewRefusal) as caught:
        knowledge.review(state, remaining=[])
    assert caught.value.code == "required_unresolved_not_recorded"
    stale = claim_obligation(state.head.ref | {"version": "0"}, "grain")
    with pytest.raises(ReviewRefusal):
        knowledge.review(state, remaining=[stale])
    record = knowledge.review(state)
    [owed] = record.document["required_unresolveds"]
    assert owed.endswith(f"MeaningClaim:grain@1#{state.head.ref['digest']}")


def test_a_rejection_needs_no_obligations(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    assert knowledge.review(state, "reject", remaining=[]).document["decision"] == "reject"


def test_a_rubric_that_no_longer_resolves_blocks_the_review(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    knowledge.references.drop("assurance_policy_ref", state.head.document()["assurance_policy_ref"])
    with pytest.raises(ReviewRefusal) as caught:
        knowledge.review(state)
    assert (caught.value.code, caught.value.pointer) == (
        "evidence_unavailable",
        "/input/rubric_ref",
    )


def test_reviewed_needs_its_rubric_to_resolve(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    rubric = state.head.document()["assurance_policy_ref"]
    knowledge.references.drop("assurance_policy_ref", rubric)
    problems = knowledge.profiles.evidence_problems(REALM, TENANT, state.head, knowledge.tick())
    assert problems == ["assurance_policy_unresolved"]


# --- R7: snapshots and concurrent reviews --------------------------------------------------------


def revise(knowledge: KnowledgeWorld, state: ProfileState, body: dict[str, Any]) -> ProfileState:
    return knowledge.profiles.revise(
        REALM,
        state.profile_id,
        unshared(body),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )


def test_a_reviewed_snapshot_never_carries_over_to_a_rewrite(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    record = knowledge.review(state)
    snapshot = state.head.document() | {
        "review_state": "reviewed",
        "review_decision_ref": dict(record.document["artifact"]),
    }
    rewrite = copy.deepcopy(snapshot)
    rewrite["claims"][1]["statement"] = "a different meaning"
    with pytest.raises(KnowledgeRefusal) as caught:
        revise(knowledge, state, rewrite)
    assert (caught.value.code, caught.value.pointer) == ("review_snapshot_changed", "/review_state")
    after = revise(knowledge, state, snapshot)
    assert after.head.document()["review_state"] == "reviewed"


def test_two_concurrent_opposite_reviews_record_one(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    target = knowledge.targets.target("SemanticMappingProfile")
    assert target is not None
    original = target.check
    gate = threading.Barrier(2)

    def slow(subject: Any, decision: str, review: Any) -> Any:
        found = original(subject, decision, review)
        gate.wait(timeout=10)  # both reviews pass the guard before either appends
        return found

    target.check = slow  # type: ignore[method-assign]
    results: list[Any] = []

    def run(decision: str, who: str) -> None:
        try:
            results.append(knowledge.review(state, decision, reviewer=who))
        except ReviewRefusal as refusal:
            results.append(refusal)

    threads = [
        threading.Thread(target=run, args=("approve", "principal-reviewer")),
        threading.Thread(target=run, args=("reject", OTHER_REVIEWER)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    refusals = [r for r in results if isinstance(r, ReviewRefusal)]
    assert len(results) == 2 and len(refusals) == 1
    assert (refusals[0].kind, refusals[0].code) == ("conflict", "candidate_already_decided")
    assert len(knowledge.profiles.decisions_on(REALM, TENANT, state.head.ref)) == 1


# --- R4a: a read judges the view's use again ------------------------------------------------------


def test_current_use_is_judged_again_at_read(knowledge: KnowledgeWorld) -> None:
    state = proposed(knowledge)
    knowledge.profiles.current_use(REALM, TENANT, state, knowledge.tick())
    knowledge.evidence.set(state.head.document()["packet_ref"], current=False)
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.profiles.current_use(REALM, TENANT, state, knowledge.tick())
    assert (caught.value.kind, caught.value.code) == ("forbidden", "use_not_current")
    knowledge.evidence.unavailable = True
    with pytest.raises(KnowledgeRefusal) as unknown:
        knowledge.profiles.current_use(REALM, TENANT, state, knowledge.tick())
    assert unknown.value.kind == "unavailable"


# --- ADR-180 §4: a profile is scoped within its cited view -------------------------------------


@pytest.mark.parametrize(
    ("member", "value"),
    [
        ("task_kind", "another_task"),
        ("family_ids", ["synthetic_fixture", "H1"]),
        ("source_refs", [artifact_ref("dataset", "invented-source")]),
        ("jurisdictions", ["invented-jurisdiction"]),
        ("representation_versions", ["invented-representation"]),
        ("relation_class", "another_relation"),
        ("consequence_class", "another_consequence"),
        ("population_ref", artifact_ref("CoverageAssessment", "invented-population")),
    ],
)
def test_a_profile_scoped_beyond_its_view_is_refused(
    knowledge: KnowledgeWorld, member: str, value: Any
) -> None:
    body = profile_body(view(knowledge))
    body["scope"] = body["scope"] | {member: value}
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code, caught.pointer) == (
        "invalid",
        "scope_beyond_view",
        f"/scope/{member}",
    )


def test_a_profile_scoped_within_its_view_is_kept(knowledge: KnowledgeWorld) -> None:
    pinned = profile_body(view(knowledge))["scope"]
    source = artifact_ref("dataset", "source-1")
    broad = pinned | {
        "family_ids": ["synthetic_fixture", "H1"],
        "source_refs": [source, artifact_ref("dataset", "source-2")],
        "jurisdictions": ["j1", "j2"],
        "representation_versions": ["r1", "r2"],
    }
    cited = knowledge.evidence.add([DOC], scope=broad)
    narrow = pinned | {"source_refs": [source], "jurisdictions": ["j2"]}
    body = profile_body(cited, scope=narrow)
    assert knowledge.create_profile(body).head.document()["scope"] == narrow


def test_a_profile_whose_workload_differs_from_its_views_is_refused(
    knowledge: KnowledgeWorld,
) -> None:
    body = profile_body(view(knowledge))
    body["workload_binding"] = body["workload_binding"] | {"workload_ids": ["Q14", "Q15"]}
    knowledge.references.add("workload_binding", body["workload_binding"])
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code, caught.pointer) == (
        "invalid",
        "workload_binding_differs",
        "/workload_binding",
    )
    cited = knowledge.evidence.add([DOC], workload_binding=body["workload_binding"])
    kept = knowledge.create_profile(body | {"packet_ref": cited})
    assert kept.head.document()["workload_binding"] == body["workload_binding"]
