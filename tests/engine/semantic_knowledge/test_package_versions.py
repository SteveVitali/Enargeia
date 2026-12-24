"""AC2 at authoring: a package is a manifest of separate exact versions (served ontology module
versions, authored artifacts of the declared kinds), with conflicts and scope made explicit, and
retirement stops new use while history stays."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.ontology import decode_module_version
from engine.schemas import C202, SchemaValidator, Selection, schema_registry
from engine.semantic_knowledge import (
    DEFINITION_KIND,
    MANIFEST_KIND,
    KnowledgeRefusal,
    PackageState,
    decode_package,
)
from tests.support.ontology import organizations
from tests.support.semantic_knowledge import (
    AUTHOR,
    REALM,
    TENANT,
    KnowledgeWorld,
    artifact_ref,
    definition,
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


def refused(knowledge: KnowledgeWorld, body: Any) -> KnowledgeRefusal:
    with pytest.raises(KnowledgeRefusal) as caught:
        create(knowledge, body)
    return caught.value


def test_a_package_records_its_exact_versions_with_a_server_identity(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    state = create(knowledge, body)
    recorded = state.head.document()
    assert recorded["ontology_refs"] == [knowledge.module]
    assert {k: v for k, v in recorded.items() if k != "artifact"} == {
        k: v for k, v in body.items() if k != "artifact"
    }
    assert state.head.ref["kind"] == "DomainKnowledgePackage" and state.lifecycle == "draft"


def test_an_ontology_ref_must_name_a_served_exact_version(knowledge: KnowledgeWorld) -> None:
    module = knowledge.module
    stale = refused(
        knowledge, knowledge.package_body(ontology_refs=[module | {"digest": "c" * 64}])
    )
    assert (stale.code, stale.pointer) == ("ontology_version_unresolved", "/ontology_refs/0")
    wrong = refused(knowledge, knowledge.package_body(ontology_refs=[module | {"kind": "Module"}]))
    assert wrong.code == "ontology_ref_wrong_kind"
    draft = decode_module_version(organizations())  # registered, never reviewed or active
    record = knowledge.ontology.create(REALM, draft, "ontology-author", "org", knowledge.tick())
    unserved = artifact_ref(
        "OntologyVersion", record.ref.id, str(record.ref.version), str(record.ref.digest)
    )
    found = refused(knowledge, knowledge.package_body(ontology_refs=[unserved]))
    assert found.code == "ontology_version_not_current"


def test_every_cited_artifact_resolves_exactly_with_its_kind(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    missing = copy.deepcopy(body["counterexample_refs"][0]) | {"version": "9"}
    found = refused(knowledge, body | {"counterexample_refs": [missing]})
    assert (found.code, found.pointer) == ("artifact_unresolved", "/counterexample_refs/0")
    found = refused(knowledge, body | {"definition_refs": body["rubric_refs"]})
    assert (found.code, found.pointer) == ("artifact_ref_wrong_kind", "/definition_refs/0")
    bad = knowledge.artifacts.add(DEFINITION_KIND, {"concept_id": "permits/permit"})
    found = refused(knowledge, body | {"definition_refs": [bad]})
    assert (found.code, found.pointer) == ("definition_shape", "/definition_refs/0")
    found = refused(knowledge, body | {"retrieval_manifest_ref": body["rubric_refs"][0]})
    assert found.code == "artifact_ref_wrong_kind"


def test_two_differing_domain_definitions_of_one_concept_conflict(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    other = knowledge.artifacts.add(DEFINITION_KIND, definition("permits/permit", "A licence."))
    found = refused(knowledge, body | {"definition_refs": [*body["definition_refs"], other]})
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "definition_conflict",
        "/definition_refs/1",
    )


def test_a_source_overlay_of_a_defined_concept_states_its_scope(
    knowledge: KnowledgeWorld,
) -> None:
    body = knowledge.package_body()
    unscoped = knowledge.artifacts.add(DEFINITION_KIND, definition("permits/permit", "Local."))
    found = refused(knowledge, body | {"source_overlay_refs": [unscoped]})
    assert (found.code, found.pointer) == ("overlay_unscoped", "/source_overlay_refs/0")
    scoped = knowledge.artifacts.add(
        DEFINITION_KIND, definition("permits/permit", "Local.", jurisdictions=["CA-ON-TOR"])
    )
    assert create(knowledge, body | {"source_overlay_refs": [scoped]}).lifecycle == "draft"


def test_every_manifest_entry_names_a_member_of_the_package(knowledge: KnowledgeWorld) -> None:
    body = knowledge.package_body()
    stray = knowledge.artifacts.add(DEFINITION_KIND, definition("permits/other", "Other."))
    listed = knowledge.artifacts.add(MANIFEST_KIND, manifest([manifest_entry(stray, ["x"])]))
    found = refused(knowledge, body | {"retrieval_manifest_ref": listed})
    assert (found.code, found.pointer) == (
        "retrieval_entry_outside_package",
        "/retrieval_manifest_ref/entries/0",
    )
    shaped = knowledge.artifacts.add(MANIFEST_KIND, manifest([]) | {"include_contrary": False})
    found = refused(knowledge, body | {"retrieval_manifest_ref": shaped})
    assert (found.code, found.pointer) == ("manifest_shape", "/retrieval_manifest_ref")


def oracle() -> SchemaValidator:
    registry = schema_registry().extend(
        "SEMANTIC-KNOWLEDGE-TEST-ORACLE", [Selection(C202, "/$defs/DomainKnowledgePackage")]
    )
    return SchemaValidator(registry)


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"ontology_refs": []},
        {"counterexample_refs": []},
        {"rubric_refs": []},
        {"incompatibilities": [""]},
        {"extra": 1},
        {"artifact": {"id": "x"}},
        {
            "definition_refs": [
                {"id": "d", "version": "1", "kind": "K", "schema_version": "1", "digest": "XYZ"}
            ]
        },
    ],
)
def test_the_closed_package_decoder_agrees_with_the_one_validator(
    knowledge: KnowledgeWorld, change: dict[str, Any]
) -> None:
    body = unshared(knowledge.package_body() | change)
    expected = (
        oracle()
        .validate(
            body,
            C202.uri,
            "/$defs/DomainKnowledgePackage",
            version=C202.version,
            digest=C202.sha256,
        )
        .valid
    )
    try:
        decode_package(body)
        decoded = True
    except KnowledgeRefusal:
        decoded = False
    assert decoded is expected


def test_retirement_needs_a_disposition_and_stops_new_use_only(
    knowledge: KnowledgeWorld,
) -> None:
    state = create(knowledge, knowledge.package_body())
    packages = knowledge.packages
    with pytest.raises(KnowledgeRefusal) as missing:
        packages.retire(
            REALM,
            state.package_id,
            state.head.ref,
            [],
            tenant_id=TENANT,
            actor="operator",
            now=knowledge.tick(),
        )
    assert missing.value.code == "disposition_missing"
    trace = packages.retrieve(
        REALM,
        state.package_id,
        state.head.ref,
        ["permits/permit"],
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id="r1",
        now=knowledge.tick(),
    )
    basis = [artifact_ref("DispositionRequest", "disposition-1")]
    retired = packages.retire(
        REALM,
        state.package_id,
        state.head.ref,
        basis,
        tenant_id=TENANT,
        actor="operator",
        now=knowledge.tick(),
    )
    assert retired.lifecycle == "retired" and retired.retirement_basis[0]["id"] == "disposition-1"
    for act in (
        lambda: packages.retrieve(
            REALM,
            state.package_id,
            state.head.ref,
            ["permits/permit"],
            tenant_id=TENANT,
            actor=AUTHOR,
            command_id="r2",
            now=knowledge.tick(),
        ),
        lambda: packages.revise(
            REALM,
            state.package_id,
            unshared(state.head.document()),
            tenant_id=TENANT,
            actor=AUTHOR,
            command_id="v2",
            now=knowledge.tick(),
        ),
        lambda: packages.propose(
            REALM,
            state.package_id,
            state.head.ref,
            tenant_id=TENANT,
            actor=AUTHOR,
            now=knowledge.tick(),
        ),
    ):
        with pytest.raises(KnowledgeRefusal) as caught:
            act()
        assert (caught.value.kind, caught.value.code) == ("conflict", "package_retired")
    assert packages.retrieval(REALM, trace.trace_id, tenant_id=TENANT) == trace
    assert [e.action for e in retired.events][-1] == "retired"
    assert retired.head.document() == state.head.document()


def test_propose_is_declared_only_from_draft(knowledge: KnowledgeWorld) -> None:
    state = create(knowledge, knowledge.package_body())
    after = knowledge.packages.propose(
        REALM,
        state.package_id,
        state.head.ref,
        tenant_id=TENANT,
        actor=AUTHOR,
        now=knowledge.tick(),
    )
    assert after.lifecycle == "proposed"
    with pytest.raises(KnowledgeRefusal) as caught:
        knowledge.packages.propose(
            REALM,
            state.package_id,
            state.head.ref,
            tenant_id=TENANT,
            actor=AUTHOR,
            now=knowledge.tick(),
        )
    assert caught.value.code == "transition_not_declared"
