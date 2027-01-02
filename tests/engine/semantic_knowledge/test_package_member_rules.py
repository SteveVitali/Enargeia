"""SEM01B repair round 1 (ADR-179 §2) at package authoring: each member takes its one kind and an
artifact is declared once; manifest concept tags are the definition body's concept and types of
the cited modules; a conflict compares the whole meaning; overlays are scoped refinements; seam
bodies that are not plain JSON text are typed refusals."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_knowledge import DEFINITION_KIND, MANIFEST_KIND, KnowledgeRefusal
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    definition,
    manifest,
    manifest_entry,
    unshared,
)


def refused(knowledge: KnowledgeWorld, body: Any) -> KnowledgeRefusal:
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.packages.create(
            REALM,
            unshared(body),
            tenant_id=TENANT,
            actor=AUTHOR,
            command_id=knowledge.command(),
            now=knowledge.tick(),
        )
    return caught.value


def accepted(knowledge: KnowledgeWorld, body: Any) -> None:
    knowledge.packages.create(
        REALM,
        unshared(body),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )


@pytest.mark.parametrize(
    ("member", "kind"),
    [
        ("rule_refs", DEFINITION_KIND),
        ("positive_example_refs", "CounterExample"),
        ("counterexample_refs", MANIFEST_KIND),
        ("rubric_refs", "LabelRubric"),
    ],
)
def test_each_member_takes_only_its_own_kind(
    knowledge: KnowledgeWorld, member: str, kind: str
) -> None:
    other = knowledge.artifacts.add(kind, definition("permits/permit", "A permit APPLICATION."))
    body = knowledge.package_body()
    caught = refused(knowledge, body | {member: [*body[member], other]})
    assert caught.code == "artifact_ref_wrong_kind"
    assert caught.pointer == f"/{member}/{len(body[member])}"


def test_every_member_kind_is_accepted(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    rule = knowledge.artifacts.add("KnowledgeRule", {"text": "a revision follows a permit"})
    example = knowledge.artifacts.add("PositiveExample", {"text": "permit 1"})
    accepted(knowledge, body | {"rule_refs": [rule], "positive_example_refs": [example]})


def test_an_artifact_is_declared_in_one_member_only(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    caught = refused(knowledge, body | {"source_overlay_refs": body["definition_refs"]})
    assert (caught.code, caught.pointer) == ("artifact_declared_twice", "/source_overlay_refs/0")


def test_a_manifest_tag_is_the_definitions_own_concept(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    entries = [manifest_entry(body["definition_refs"][0], ["permits/permit_revision"])]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries))
    caught = refused(knowledge, body | {"retrieval_manifest_ref": listed})
    assert caught.code == "manifest_concept_mismatch"
    assert caught.pointer == "/retrieval_manifest_ref/entries/0"


def test_a_manifest_tag_is_a_type_of_a_cited_module(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    entries = [manifest_entry(body["counterexample_refs"][0], ["permits/no_such_type"])]
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest(entries))
    caught = refused(knowledge, body | {"retrieval_manifest_ref": listed})
    assert caught.code == "manifest_concept_unknown"


@pytest.mark.parametrize(
    "member",
    ["identity_criteria", "temporal_meaning", "roles", "prohibited_inferences", "codebook_entries"],
)
def test_two_definitions_differing_in_any_meaning_member_conflict(
    knowledge: KnowledgeWorld, member: str
) -> None:
    changed: dict[str, Any] = {
        "identity_criteria": ["issuer, number and year"],
        "temporal_meaning": "valid from approval",
        "roles": ["object"],
        "prohibited_inferences": ["a permit is not a licence"],
        "codebook_entries": [{"native_code": "P", "meaning": "permit", "evidence_refs": []}],
    }
    rival = definition("permits/permit", "A permit.") | {member: changed[member]}
    other = knowledge.artifacts.add(DEFINITION_KIND, rival)
    body = knowledge.package_body()
    caught = refused(knowledge, body | {"definition_refs": [*body["definition_refs"], other]})
    assert (caught.kind, caught.code) == ("conflict", "definition_conflict")


def test_definitions_differing_only_in_name_do_not_conflict(knowledge: KnowledgeWorld) -> None:
    same = definition("permits/permit", "A permit.") | {"name": "another name", "version": "2"}
    other = knowledge.artifacts.add(DEFINITION_KIND, same)
    body = knowledge.package_body()
    accepted(knowledge, body | {"definition_refs": [*body["definition_refs"], other]})


def test_an_overlay_refines_a_domain_definition(knowledge: KnowledgeWorld) -> None:
    overlay = knowledge.artifacts.add(
        DEFINITION_KIND, definition("permits/permit_revision", "Local.", jurisdictions=["NYC"])
    )
    caught = refused(knowledge, knowledge.package_body(source_overlay_refs=[overlay]))
    assert (caught.code, caught.pointer) == ("overlay_without_definition", "/source_overlay_refs/0")


def test_an_unscoped_overlay_is_refused_without_a_domain_definition(
    knowledge: KnowledgeWorld,
) -> None:
    overlay = knowledge.artifacts.add(DEFINITION_KIND, definition("permits/permit_revision", "L."))
    caught = refused(knowledge, knowledge.package_body(source_overlay_refs=[overlay]))
    assert caught.code == "overlay_unscoped"


@pytest.mark.parametrize(("scopes", "conflict"), [(["NYC"], True), (["Boston"], False)])
def test_overlapping_overlays_that_differ_conflict(
    knowledge: KnowledgeWorld, scopes: list[str], conflict: bool
) -> None:
    first = knowledge.artifacts.add(
        DEFINITION_KIND, definition("permits/permit", "Local.", jurisdictions=["NYC", "LA"])
    )
    second = knowledge.artifacts.add(
        DEFINITION_KIND, definition("permits/permit", "Other.", jurisdictions=scopes)
    )
    body = knowledge.package_body(source_overlay_refs=[first, second])
    if conflict:
        caught = refused(knowledge, body)
        assert (caught.kind, caught.code) == ("conflict", "overlay_conflict")
    else:
        accepted(knowledge, body)


# --- R8: seam bodies that are not plain JSON text are typed refusals ---------------------------


@pytest.mark.parametrize(
    ("value", "code"),
    [("a \ud800 text", "lone_surrogate"), (1.5, "artifact_not_plain_json")],
)
def test_a_seam_body_that_is_not_plain_json_text_is_refused(
    knowledge: KnowledgeWorld, value: Any, code: str
) -> None:
    body = knowledge.package_body()
    key = next(
        k for k in knowledge.artifacts.bodies if k[2] == body["counterexample_refs"][0]["id"]
    )
    knowledge.artifacts.bodies[key] = {"text": value}
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code, caught.pointer) == ("invalid", code, "/counterexample_refs/0")


def test_a_seam_body_that_turns_bad_after_creation_is_unavailable_at_retrieval(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    state = knowledge.packages.create(
        REALM, unshared(body), tenant_id=TENANT, actor=AUTHOR, command_id="c1", now=knowledge.tick()
    )
    key = next(
        k for k in knowledge.artifacts.bodies if k[2] == body["counterexample_refs"][0]["id"]
    )
    knowledge.artifacts.bodies[key] = {"text": "\udfff"}
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.packages.retrieve(
            REALM,
            state.package_id,
            state.head.ref,
            ["permits/permit"],
            tenant_id=TENANT,
            actor=AUTHOR,
            command_id="c2",
            now=knowledge.tick(),
        )
    assert (caught.value.kind, caught.value.code) == ("unavailable", "artifact_unavailable")


@pytest.mark.parametrize(
    ("member", "value", "code"),
    [
        ("priority", 10**5000, "manifest_shape"),  # past the interpreter digit limit
        ("priority", 2**53, "manifest_shape"),
        ("max_entries", 2**53, "manifest_shape"),
        ("max_bytes", 10**5000, "manifest_shape"),
    ],
    ids=["priority-5000-digits", "priority-2^53", "max_entries-2^53", "max_bytes-5000-digits"],
)
def test_huge_manifest_integers_are_typed_refusals(
    knowledge: KnowledgeWorld, member: str, value: int, code: str
) -> None:
    body = knowledge.package_body()
    entry = manifest_entry(body["definition_refs"][0], ["permits/permit"])
    listed_body = manifest([entry])
    if member == "priority":
        listed_body["entries"][0]["priority"] = value
    else:
        listed_body[member] = value
    key = next(
        k for k in knowledge.artifacts.bodies if k[2] == body["retrieval_manifest_ref"]["id"]
    )
    knowledge.artifacts.bodies[key] = listed_body
    caught = refused(knowledge, body)
    assert (caught.kind, caught.code) == ("invalid", code)


def test_a_lone_surrogate_in_a_library_package_body_is_refused(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body(prohibited_inferences=["no \ud800 inference"])
    caught = refused(knowledge, body)
    assert (caught.code, caught.pointer) == ("lone_surrogate", "/prohibited_inferences/0")
