"""SEM01B repair round 1 (ADR-179) at retrieval: counterexamples are charged to the bounds first
and a contrary space that cannot fit is said to be incomplete; the pinned ontology versions are
checked again at use; each entry's use is judged now; queried concepts are types of the cited
modules and are searched once."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from engine.ontology import REVIEW_RUBRIC, impact
from engine.semantic_knowledge import (
    MANIFEST_KIND,
    DeskEntryUse,
    KnowledgePackages,
    KnowledgeRefusal,
    PackageState,
    RetrievalTrace,
    use_scope_ref,
)
from engine.semantic_knowledge.records import EntryUse
from tests.support.semantic_intake import intake_world
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    manifest,
    manifest_entry,
    unshared,
)


def create(knowledge: KnowledgeWorld, body: Any) -> PackageState:
    return knowledge.packages.create(
        REALM,
        unshared(body),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )


def retrieve_from(
    knowledge: KnowledgeWorld, state: PackageState, concepts: Sequence[str]
) -> RetrievalTrace:
    return knowledge.packages.retrieve(
        REALM,
        state.package_id,
        state.head.ref,
        list(concepts),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )


def counters(knowledge: KnowledgeWorld, count: int) -> list[dict[str, Any]]:
    return [
        knowledge.artifacts.add("CounterExample", {"text": f"counter {i}"}) for i in range(count)
    ]


def bounded(
    knowledge: KnowledgeWorld,
    supporting: int,
    contrary: Sequence[tuple[dict[str, Any], int]],
    **limits: int,
) -> tuple[dict[str, Any], PackageState]:
    """A package whose manifest lists the definition (``supporting`` 1) before every
    counterexample, under ``limits``."""
    body = knowledge.package_body()
    refs = [ref for ref, _ in contrary]
    entries = [manifest_entry(body["definition_refs"][0], ["permits/permit"])][:supporting]
    entries += [manifest_entry(ref, ["permits/permit"], priority) for ref, priority in contrary]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries, **limits))
    body |= {"counterexample_refs": refs, "retrieval_manifest_ref": listed}
    return body, create(knowledge, body)


# --- R1: contrary hits under a bound ---------------------------------------------------------


def test_a_bound_never_drops_a_counterexample_while_keeping_a_definition(
    knowledge: KnowledgeWorld,
) -> None:
    [counter] = counters(knowledge, 1)
    body, state = bounded(knowledge, 1, [(counter, 0)], max_entries=1)
    trace = retrieve_from(knowledge, state, ["permits/permit"])
    assert [h.precedence for h in trace.hits] == ["counterexample"]
    assert trace.contrary_complete and trace.truncated_contrary == ()
    assert [r["id"] for r in trace.truncated] == [body["definition_refs"][0]["id"]]
    assert "contrary_incomplete" not in trace.omissions()


def test_contrary_hits_past_the_bound_are_named_and_the_space_incomplete(
    knowledge: KnowledgeWorld,
) -> None:
    first, second = counters(knowledge, 2)
    _, state = bounded(knowledge, 1, [(first, 0), (second, 0)], max_entries=1)
    trace = retrieve_from(knowledge, state, ["permits/permit"])
    document = trace.document()
    assert [h["precedence"] for h in document["hits"]] == ["counterexample"]
    assert [r["id"] for r in document["truncated_contrary_entries"]] == [second["id"]]
    assert document["contrary_complete"] is False
    assert f"truncated_contrary:{second['id']}@1" in trace.omissions()
    assert "contrary_incomplete" in trace.omissions()
    assert trace.contrary_missing == 1


def test_a_byte_bound_no_counterexample_fits_is_never_zero_contrary_silently(
    knowledge: KnowledgeWorld,
) -> None:
    [counter] = counters(knowledge, 1)
    _, state = bounded(knowledge, 1, [(counter, 0)], max_bytes=1)
    trace = retrieve_from(knowledge, state, ["permits/permit"])
    assert trace.hits == () and not trace.contrary_complete
    assert [r["id"] for r in trace.truncated_contrary] == [counter["id"]]


def test_the_higher_priority_counterexample_is_kept_within_one_precedence(
    knowledge: KnowledgeWorld,
) -> None:
    low, high = counters(knowledge, 2)
    _, state = bounded(knowledge, 0, [(low, 1), (high, 5)], max_entries=1)
    trace = retrieve_from(knowledge, state, ["permits/permit"])
    assert [h.artifact_ref["id"] for h in trace.hits] == [high["id"]]
    assert [r["id"] for r in trace.truncated_contrary] == [low["id"]]


def test_a_counterexample_also_declared_elsewhere_is_contrary(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    counter = body["counterexample_refs"][0]
    doubled = body | {"positive_example_refs": [counter], "definition_refs": [counter]}
    for ref in (counter, body["counterexample_refs"][0]):
        assert KnowledgePackages._declared(doubled, ref) == "counterexample"


# --- R3: pinned ontology versions at use ---------------------------------------------------


def test_retrieval_after_the_module_stops_being_served_is_refused(
    knowledge: KnowledgeWorld,
) -> None:
    state = create(knowledge, knowledge.package_body())
    module = knowledge.ontology.module(REALM, "permits")
    assert module is not None and module.active is not None
    impact_ref, _ = impact(module, module.active, "suspend")
    knowledge.ontology.suspend(
        REALM,
        "permits",
        module.active.ref,
        "ontology-operator",
        (REVIEW_RUBRIC, impact_ref),
        "ont-suspend",
        knowledge.tick(),
    )
    with pytest.raises(KnowledgeRefusal) as caught:
        retrieve_from(knowledge, state, ["permits/permit"])
    assert (caught.value.kind, caught.value.code) == ("conflict", "ontology_version_not_current")
    assert caught.value.pointer == "/ontology_refs/0"
    assert knowledge.packages.package(REALM, state.package_id, tenant_id=TENANT).retrievals == ()  # type: ignore[union-attr]


# --- R4b: each entry's use is judged now -----------------------------------------------------


def test_an_entry_whose_use_is_not_permitted_is_withheld_with_its_reason(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    entries = [
        manifest_entry(body["definition_refs"][0], ["permits/permit"]),
        manifest_entry(body["counterexample_refs"][0], ["permits/permit"], scope="held"),
    ]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries))
    state = create(knowledge, body | {"retrieval_manifest_ref": listed})
    knowledge.use.denied["held"] = "use_deny"
    trace = retrieve_from(knowledge, state, ["permits/permit"])
    assert [h.precedence for h in trace.hits] == ["ontology_definition"]
    assert trace.document()["withheld_entries"] == [
        {
            "artifact_ref": entries[1]["artifact_ref"],
            "reason": "use_deny",
            "contrary": True,
        }
    ]
    counter = body["counterexample_refs"][0]["id"]
    assert f"withheld:{counter}@1:use_deny" in trace.omissions()
    assert not trace.contrary_complete and trace.no_candidate == ()
    assert set(knowledge.use.asked) == {"scope-1", "held"}


def test_without_an_entry_use_judge_a_retrieval_is_unavailable(
    knowledge: KnowledgeWorld,
) -> None:
    state = create(knowledge, knowledge.package_body())
    knowledge.packages.use = None
    with pytest.raises(KnowledgeRefusal) as caught:
        retrieve_from(knowledge, state, ["permits/permit"])
    assert (caught.value.kind, caught.value.code) == ("unavailable", "entry_use_unavailable")


def test_the_desk_entry_use_evaluates_the_recorded_review_through_use_policy() -> None:
    intake = intake_world()
    use: EntryUse = DeskEntryUse(intake.contracts.desk)
    recorded = intake.contracts.desk.review(REALM, intake.metadata_review)
    assert recorded is not None
    ref = use_scope_ref(recorded)  # the exact ref (ADR-180 §2)
    assert use.use(REALM, intake.tenant, ref, intake.tick()) == "permit"
    assert use.use(REALM, "tenant-x", ref, intake.tick()) == "use_scope_unknown"
    assert use.use(REALM, intake.tenant, ref | {"id": "nope"}, intake.tick()) == (
        "use_scope_unknown"
    )
    wrong = ref | {"kind": "UseEvaluation"}
    assert use.use(REALM, intake.tenant, wrong, intake.tick()) == "use_scope_wrong_kind"
    intake.hold()
    denied = use.use(REALM, intake.tenant, ref, intake.tick())
    assert denied != "permit" and denied.startswith("use_")


# --- R8: typed concepts, deduplicated ---------------------------------------------------------


@pytest.mark.parametrize("concept", ["permits/", "permits/no_such_type", "permits/permit/extra"])
def test_a_concept_of_a_cited_module_that_is_not_its_type_is_refused(
    knowledge: KnowledgeWorld, concept: str
) -> None:
    state = create(knowledge, knowledge.package_body())
    with pytest.raises(KnowledgeRefusal) as caught:
        retrieve_from(knowledge, state, ["permits/permit", concept])
    assert (caught.value.code, caught.value.pointer) == ("concept_unknown", "/input/basis_refs/1")


def test_a_repeated_concept_is_searched_and_reported_once(knowledge: KnowledgeWorld) -> None:
    state = create(knowledge, knowledge.package_body())
    trace = retrieve_from(knowledge, state, ["permits/permit_revision"] * 3 + ["zoning/x"] * 2)
    assert trace.concepts == ("permits/permit_revision", "zoning/x")
    assert trace.omissions().count("no_candidate:permits/permit_revision") == 1
    assert trace.unsearched == (("zoning/x", "out_of_scope"),)
