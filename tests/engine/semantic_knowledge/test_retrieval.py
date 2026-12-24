"""AC2 at retrieval: the trace keeps contrary hits, the searched, unsearched and truncated space
and ``no_candidate``; precedence is declared ontology scope, never rank; content is exact and
inspectable and never instruction authority."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from engine.semantic_knowledge import (
    DEFINITION_KIND,
    MANIFEST_KIND,
    KnowledgeRefusal,
    RetrievalTrace,
)
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    definition,
    e201,
    manifest,
    manifest_entry,
    unshared,
)


def retrieve(knowledge: KnowledgeWorld, body: Any, concepts: Sequence[str]) -> RetrievalTrace:
    state = knowledge.packages.create(
        REALM,
        unshared(body),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )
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


def test_contrary_hits_and_full_content_are_returned(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    trace = retrieve(knowledge, body, ["permits/permit"])
    document = trace.document()
    assert [h["precedence"] for h in document["hits"]] == ["ontology_definition", "counterexample"]
    assert document["contrary_hits"] == [e201(body["counterexample_refs"][0])]
    stored = knowledge.artifacts.artifact(REALM, TENANT, body["definition_refs"][0])
    assert document["hits"][0]["body"] == stored
    assert all(h["instruction_authority"] is False for h in document["hits"])
    assert document["ontology_refs"] == [knowledge.module]
    assert document["searched_entries"] == [
        e201(body["definition_refs"][0]),
        e201(body["counterexample_refs"][0]),
    ]
    assert document["no_candidate"] == [] and document["unsearched"] == []


def test_precedence_is_declared_scope_never_rank(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    overlay = knowledge.artifacts.add(
        DEFINITION_KIND, definition("permits/permit", "Local.", jurisdictions=["CA-ON-TOR"])
    )
    listed = knowledge.artifacts.add(
        MANIFEST_KIND,
        manifest(
            [
                manifest_entry(overlay, ["permits/permit"], priority=99),
                manifest_entry(body["definition_refs"][0], ["permits/permit"], priority=0),
                # Every declared counterexample is indexed (ADR-180 §1); this one elsewhere.
                manifest_entry(body["counterexample_refs"][0], ["permits/permit_revision"]),
            ]
        ),
    )
    trace = retrieve(
        knowledge,
        body | {"source_overlay_refs": [overlay], "retrieval_manifest_ref": listed},
        ["permits/permit"],
    )
    hits = trace.document()["hits"]
    assert [h["precedence"] for h in hits] == ["ontology_definition", "source_overlay"]
    assert [h["body"]["definition"] for h in hits] == ["A permit.", "Local."]  # both kept


@pytest.mark.parametrize(("limits", "kept"), [({"max_entries": 1}, 1), ({"max_bytes": 1}, 0)])
def test_entries_past_a_bound_are_named_truncated(
    knowledge: KnowledgeWorld, limits: dict[str, int], kept: int
) -> None:
    # Corrected in SEM01B repair round 1 (ADR-179 §1): the bound used to keep the definition and
    # truncate the counterexample; a counterexample is now charged first, so ``max_entries=1``
    # keeps it and truncates the definition, and a counterexample that cannot fit is named
    # ``truncated_contrary`` with the contrary space marked incomplete. Intent kept: every entry
    # past a bound is named truncated, never silently dropped.
    body = knowledge.package_body()
    entries = [
        manifest_entry(body["definition_refs"][0], ["permits/permit"]),
        manifest_entry(body["counterexample_refs"][0], ["permits/permit"]),
    ]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries, **limits))  # type: ignore[arg-type]
    trace = retrieve(knowledge, body | {"retrieval_manifest_ref": listed}, ["permits/permit"])
    assert len(trace.hits) == kept and len(trace.truncated) == 2 - kept
    assert trace.no_candidate == ()  # a truncated match is a candidate, not a missing one
    assert any(o.startswith("truncated:") for o in trace.omissions())
    assert [h.precedence for h in trace.hits] == ["counterexample"] * kept
    assert trace.contrary_complete is bool(kept)
    assert len(trace.truncated_contrary) == 1 - kept


def test_unsearched_space_and_no_candidate_are_reported(knowledge: KnowledgeWorld) -> None:
    trace = retrieve(
        knowledge,
        knowledge.package_body(),
        ["permits/permit", "permits/permit_revision", "zoning/parcel", "bare"],
    )
    assert trace.no_candidate == ("permits/permit_revision",)
    assert trace.unsearched == (("zoning/parcel", "out_of_scope"), ("bare", "out_of_scope"))


def test_an_embedding_manifest_is_never_executed(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    entries = [
        manifest_entry(body["definition_refs"][0], ["permits/permit"]),
        manifest_entry(body["counterexample_refs"][0], ["permits/permit"]),  # ADR-180 §1
    ]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries, method="approved_embedding"))
    trace = retrieve(knowledge, body | {"retrieval_manifest_ref": listed}, ["permits/permit"])
    assert trace.executed is False and trace.hits == () and trace.searched == ()
    assert trace.unsearched == (("permits/permit", "embedding_not_executed"),)


def test_an_artifact_gone_since_authoring_is_unavailable_not_skipped(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    state = knowledge.packages.create(
        REALM, unshared(body), tenant_id=TENANT, actor=AUTHOR, command_id="c", now=knowledge.tick()
    )
    knowledge.artifacts.drop(body["counterexample_refs"][0])
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.packages.retrieve(
            REALM,
            state.package_id,
            state.head.ref,
            ["permits/permit"],
            tenant_id=TENANT,
            actor=AUTHOR,
            command_id="r",
            now=knowledge.tick(),
        )
    assert (caught.value.kind, caught.value.code) == ("unavailable", "artifact_unavailable")


def test_a_retrieval_needs_a_query_and_the_exact_head(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    state = knowledge.packages.create(
        REALM, unshared(body), tenant_id=TENANT, actor=AUTHOR, command_id="c", now=knowledge.tick()
    )
    for target, concepts, code in (
        (state.head.ref, [], "retrieval_query_missing"),
        (body["rubric_refs"][0], ["permits/permit"], "target_differs"),
    ):
        with pytest.raises(KnowledgeRefusal) as caught:
            knowledge.packages.retrieve(
                REALM,
                state.package_id,
                target,
                concepts,
                tenant_id=TENANT,
                actor=AUTHOR,
                command_id="r",
                now=knowledge.tick(),
            )
        assert caught.value.code == code
    after = knowledge.packages.package(REALM, state.package_id, tenant_id=TENANT)
    assert after is not None and after.retrievals == ()
