"""Pinned dependency manifests (AC1): exact, closed, acyclic, never naming what binds them."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_programs import MANIFEST_KIND, ProgramRefusal, check_manifest
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import MANIFEST_INDEX, ProgramsWorld
from tests.support.semantic_rules import journey_instance


def _refused(programs: ProgramsWorld, body: Any) -> ProgramRefusal:
    with pytest.raises(ProgramRefusal) as refused:
        programs.pin(body)
    return refused.value


def test_a_drafted_closure_pins_under_a_server_identity(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    draft = programs.draft(mapping)
    pinned = programs.pin(draft)
    assert pinned.ref["kind"] == MANIFEST_KIND and pinned.ref["id"] != "draft"
    assert pinned.ref["digest"] != "0" * 64
    assert pinned.document()["entries"] == draft["entries"]
    assert programs.manifests.resolve(REALM, pinned.ref, tenant_id=programs.tenant)
    other = dict(pinned.ref) | {"digest": "e" * 64}
    assert programs.manifests.resolve(REALM, other, tenant_id=programs.tenant) is None
    assert programs.manifests.resolve(REALM, pinned.ref, tenant_id="another-tenant") is None


def test_the_draft_requires_exactly_each_read_body_citation(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    entries = programs.draft(mapping)["entries"]
    by_id = {e["ref"]["id"]: e for e in entries}
    head = mapping.head.document()
    assert by_id[mapping.record_id]["requires"]
    assert {r["id"] for r in by_id[mapping.record_id]["requires"]} >= {
        head["profile_ref"]["id"], head["evidence_view_ref"]["id"],
        head["edges"][0]["emission_rule_ref"]["id"],
    }  # fmt: skip
    assert all(e["role"] == "dependency" and e["schema_def"] == e["ref"]["kind"] for e in entries)


def test_a_repeated_entry_is_refused(programs: ProgramsWorld) -> None:
    body = programs.draft(programs.proposed_mapping())
    twin = copy.deepcopy(body["entries"][0])
    twin["ref"]["digest"] = "a" * 64
    body["entries"].append(twin)
    assert _refused(programs, body).code == "manifest_entry_repeated"


@pytest.mark.parametrize("kind", ["SemanticProgram", "CompileRecord", "ActivationBinding",
                                  "EvaluationBinding", "DependencyManifest"])  # fmt: skip
def test_an_entry_naming_a_later_artifact_is_refused(programs: ProgramsWorld, kind: str) -> None:
    body = programs.draft(programs.proposed_mapping())
    later = {"id": "later", "version": "1", "kind": kind, "schema_version": "1",
             "digest": "b" * 64}  # fmt: skip
    body["entries"].append({"ref": later, "role": "dependency", "schema_def": kind,
                            "requires": []})  # fmt: skip
    assert _refused(programs, body).code == "manifest_names_later_artifact"


def test_a_required_ref_outside_the_manifest_is_refused(programs: ProgramsWorld) -> None:
    body = programs.draft(programs.proposed_mapping())
    leaf = next(e for e in body["entries"] if e["requires"])
    body["entries"] = [e for e in body["entries"] if e["ref"] != leaf["requires"][0]]
    refused = _refused(programs, body)
    assert (refused.code, refused.pointer.split("/requires")[0].startswith("/entries/")) == (
        "manifest_not_closed", True
    )  # fmt: skip


def test_a_requires_cycle_is_refused(programs: ProgramsWorld) -> None:
    body = programs.draft(programs.proposed_mapping())
    first = next(e for e in body["entries"] if e["requires"])
    child = next(e for e in body["entries"] if e["ref"] == first["requires"][0])
    child["requires"].append(copy.deepcopy(first["ref"]))
    assert _refused(programs, body).code == "manifest_cycle"
    selfish = programs.draft(programs.proposed_mapping())
    leaf = selfish["entries"][-1]
    leaf["requires"] = [copy.deepcopy(leaf["ref"])]
    assert _refused(programs, selfish).code == "manifest_cycle"


@pytest.mark.parametrize(
    "change",
    [
        {"resolution": "latest"},
        {"closure_complete": False},
        {"cycles_allowed": True},
        {"entries": []},
        {"extra": 1},
    ],
)
def test_a_manifest_outside_its_schema_is_refused(
    programs: ProgramsWorld, change: dict[str, Any]
) -> None:
    body = programs.draft(programs.proposed_mapping()) | change
    refused = _refused(programs, body)
    assert (refused.kind, refused.code) == ("invalid", "manifest_schema_invalid")


def test_c201_refs_are_kept_by_shape_and_never_coerced() -> None:
    manifest = journey_instance(MANIFEST_INDEX)
    check_manifest(manifest)  # its views require C201 refs the manifest does not hold locally
    structured = [r for e in manifest["entries"] for r in e["requires"]
                  if isinstance(r["digest"], dict)]  # fmt: skip
    assert structured
    coerced = copy.deepcopy(manifest)
    for entry in coerced["entries"]:
        for i, required in enumerate(entry["requires"]):
            if isinstance(required["digest"], dict):  # the same handle as a local ArtifactRef
                entry["requires"][i] = {"id": required["id"], "version": required["version"],
                                        "kind": required["kind"], "schema_version": "1",
                                        "digest": "c" * 64}  # fmt: skip
    with pytest.raises(ProgramRefusal) as refused:
        check_manifest(coerced)
    assert refused.value.code == "manifest_not_closed"
