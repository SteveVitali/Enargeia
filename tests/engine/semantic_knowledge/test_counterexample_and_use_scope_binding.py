"""SEM01B repair round 2 (ADR-180 §§1-2): every declared counterexample is indexed and tagged
with what it is about (the concept of each package definition that cites it), at authoring and
again at retrieval; a manifest entry's ``use_scope_ref`` names the desk's use review exactly."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from engine.semantic_knowledge import (
    DEFINITION_KIND,
    MANIFEST_KIND,
    USE_SCOPE_VERSION,
    DeskEntryUse,
    KnowledgeRefusal,
    PackageState,
    RetrievalTrace,
    use_scope_ref,
)
from engine.use_policy import body_sha256
from tests.support.semantic_intake import intake_world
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

PERMIT, REVISION = "permits/permit", "permits/permit_revision"


def create(knowledge: KnowledgeWorld, body: Any) -> PackageState:
    return knowledge.packages.create(
        REALM,
        unshared(body),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )


def refused(knowledge: KnowledgeWorld, body: Any) -> KnowledgeRefusal:
    with pytest.raises(KnowledgeRefusal) as caught:
        create(knowledge, body)
    return caught.value


def retrieve(knowledge: KnowledgeWorld, state: PackageState, concepts: Sequence[str]) -> Any:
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


def cited_package(
    knowledge: KnowledgeWorld, tags: Sequence[str] | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """A package whose permit definition cites its counterexample (E201
    ``counterexample_refs``); the manifest lists the definition and, unless ``tags`` is
    ``None``, the counterexample tagged ``tags``. Returns the body and the counterexample."""
    counter = knowledge.artifacts.add("CounterExample", {"text": "an application"})
    cites = definition(PERMIT, "A permit.") | {"counterexample_refs": [e201(counter)]}
    defined = knowledge.artifacts.add(DEFINITION_KIND, cites)
    entries = [manifest_entry(defined, [PERMIT])]
    if tags is not None:
        entries.append(manifest_entry(counter, tags))
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries))
    body = knowledge.package_body() | {
        "definition_refs": [defined],
        "counterexample_refs": [counter],
        "retrieval_manifest_ref": listed,
    }
    return body, counter


def replace_manifest(knowledge: KnowledgeWorld, body: Any, entries: list[Any]) -> None:
    """The seam answers another manifest body under the package's exact manifest ref."""
    ref = body["retrieval_manifest_ref"]
    key = next(k for k in knowledge.artifacts.bodies if k[2] == ref["id"])
    knowledge.artifacts.bodies[key] = manifest(entries)


# --- F1: a declared counterexample is indexed -------------------------------------------------


def test_a_declared_counterexample_the_manifest_never_lists_is_refused(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    listed = knowledge.artifacts.add(
        MANIFEST_KIND, manifest([manifest_entry(body["definition_refs"][0], [PERMIT])])
    )
    caught = refused(knowledge, body | {"retrieval_manifest_ref": listed})
    assert (caught.kind, caught.code, caught.pointer) == (
        "invalid",
        "counterexample_unindexed",
        "/counterexample_refs/0",
    )


def test_a_counterexample_listed_without_a_concept_tag_is_unindexed(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    entries = [
        manifest_entry(body["definition_refs"][0], [PERMIT]),
        manifest_entry(body["counterexample_refs"][0], []),
    ]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries))
    caught = refused(knowledge, body | {"retrieval_manifest_ref": listed})
    assert (caught.code, caught.pointer) == ("counterexample_unindexed", "/counterexample_refs/0")


def test_a_counterexample_is_tagged_with_the_concept_of_each_definition_citing_it(
    knowledge: KnowledgeWorld,
) -> None:
    body, _ = cited_package(knowledge, [REVISION])
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code, caught.pointer) == (
        "invalid",
        "counterexample_concept_mismatch",
        "/counterexample_refs/0",
    )
    body, _ = cited_package(knowledge, [PERMIT, REVISION])
    create(knowledge, body)  # a tag beyond what it is about is the author's (a module type)


def test_a_counterexample_that_stops_being_indexed_makes_the_contrary_space_incomplete(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    state = create(knowledge, body)
    replace_manifest(knowledge, body, [manifest_entry(body["definition_refs"][0], [PERMIT])])
    trace: RetrievalTrace = retrieve(knowledge, state, [PERMIT])
    counter = body["counterexample_refs"][0]
    assert trace.contrary == () and trace.contrary_complete is False
    assert [r["id"] for r in trace.unindexed_contrary] == [counter["id"]]
    assert trace.contrary_missing == 1
    assert f"unindexed_contrary:{counter['id']}@1" in trace.omissions()
    assert "contrary_incomplete" in trace.omissions()
    assert trace.document()["unindexed_contrary_entries"][0]["id"] == counter["id"]


def test_a_retagged_counterexample_is_unindexed_only_for_what_it_is_about(
    knowledge: KnowledgeWorld,
) -> None:
    body, counter = cited_package(knowledge, [PERMIT])
    state = create(knowledge, body)
    defined = body["definition_refs"][0]
    replace_manifest(
        knowledge,
        body,
        [manifest_entry(defined, [PERMIT]), manifest_entry(counter, [REVISION])],
    )
    about = retrieve(knowledge, state, [PERMIT])
    assert about.contrary_complete is False
    assert [r["id"] for r in about.unindexed_contrary] == [counter["id"]]
    other = retrieve(knowledge, state, [REVISION])
    assert other.contrary_complete is True and other.unindexed_contrary == ()
    assert [h.artifact_ref["id"] for h in other.contrary] == [counter["id"]]


# --- F2: the use scope ref is exact -----------------------------------------------------------


def test_the_desk_entry_use_resolves_the_use_scope_by_id_version_and_digest() -> None:
    intake = intake_world()
    desk = intake.contracts.desk
    use = DeskEntryUse(desk)
    review = desk.review(REALM, intake.metadata_review)
    assert review is not None
    exact = use_scope_ref(review)
    assert exact == {
        "schema_uri": "urn:enargeia:phase2:E201:contracts:1",
        "kind": "UseScope",
        "id": intake.metadata_review,
        "version": USE_SCOPE_VERSION,
        "digest": body_sha256(review.scope),
    }
    assert use.use(REALM, intake.tenant, exact, intake.tick()) == "permit"
    unversioned = {k: v for k, v in exact.items() if k not in ("version", "digest")}
    for ref in (
        unversioned,
        exact | {"version": "999"},
        exact | {"digest": "f" * 64},
        exact | {"digest": "sha256:" + "f" * 64},
    ):
        assert use.use(REALM, intake.tenant, ref, intake.tick()) == "use_scope_not_exact"
