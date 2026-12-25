"""The compiler's closure and projection against the C202 review journey itself (AC1, AC-AUTH).

The journey states the closure (``dependency-closure-1``), the program (``program-1``) and the
compile record (``compile-1``). The walk reads the journey's own bodies (never the compiler's
owners), so this proves the closure rule and the projection on the contract's authored oracle:
every reference each body cites is named by its entry's ``requires``, every reached reference is
an exact entry, the program the compiler would record is ``program-1`` exactly and the compile
record is ``compile-1`` exactly (each but its own identity).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

import pytest

from engine.codec import C202ArtifactRef, verify_fixture_identity
from engine.semantic_programs import (
    CHECKS,
    EXECUTION_MODE,
    LATER_KINDS,
    ManifestIndex,
    ProgramRefusal,
    approved_joins,
    body_refs,
    check_manifest,
    closure_is_stochastic,
    compile_record_body,
    compile_roots,
    exact_key,
    is_artifact_ref,
    project_program,
    walk_closure,
)
from tests.support.semantic_programs import (
    COMPILE_INDEX,
    MANIFEST_INDEX,
    PROGRAM_INDEX,
    target_of,
)
from tests.support.semantic_rules import journey_instance

# The kinds whose bodies the compiler reads through their owners (the rest are leaves).
READ_KINDS = frozenset(
    {"MappingProposal", "JoinabilityProposal", "ApprovedJoinContract", "SemanticRule",
     "TransformRule", "OperatorRegistryVersion", "EmissionRule", "SemanticMappingProfile",
     "SemanticEvidenceView", "TaskPolicyVersion", "ModelProgramVersion", "BudgetProfile",
     "SemanticReviewDecision"}
)  # fmt: skip


def _artifacts() -> dict[tuple[str, str], dict[str, Any]]:
    found: dict[tuple[str, str], dict[str, Any]] = {}
    index = 0
    while True:
        try:
            body = journey_instance(index)
        except IndexError:
            return found
        if isinstance(body, dict) and "artifact" in body:
            found[(body["artifact"]["kind"], body["artifact"]["id"])] = body
        index += 1


class JourneyReader:
    """A ``ClosureReader`` over the journey's own bodies."""

    def __init__(self) -> None:
        self.bodies = _artifacts()
        self.leaves: list[str] = []

    def body(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any] | None:
        if ref["kind"] not in READ_KINDS:
            return None
        found = self.bodies[(ref["kind"], ref["id"])]
        assert exact_key(found["artifact"]) == exact_key(ref)
        return found

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        self.leaves.append(str(ref["id"]))


def _request(program: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "proposal_ref": program["mapping_proposal_ref"],
        "compiler_ref": program["compiler_ref"],
        "operator_registry_ref": program["operator_registry_ref"],
        "dependency_manifest_ref": program["dependency_manifest_ref"],
    }


def test_the_journey_identities_hold_under_the_fixture_codec() -> None:
    for index in (MANIFEST_INDEX, PROGRAM_INDEX, COMPILE_INDEX):
        body = journey_instance(index)
        ref = C202ArtifactRef(**body["artifact"])
        assert verify_fixture_identity(ref, body) == ref.digest


def test_each_entry_requires_exactly_what_its_body_cites() -> None:
    """The closure rule is the contract's: an entry's local ``requires`` are its body's cited
    ``ArtifactRef`` values (a C201 ``Ref`` is never one); a leaf requires nothing."""
    manifest = journey_instance(MANIFEST_INDEX)
    bodies = _artifacts()
    for entry in manifest["entries"]:
        ref = entry["ref"]
        stated = [json.dumps(r, sort_keys=True) for r in entry["requires"] if is_artifact_ref(r)]
        body = bodies.get((ref["kind"], ref["id"]))
        cited = [] if body is None else [json.dumps(r, sort_keys=True) for _, r in body_refs(body)]
        assert sorted(stated) == sorted(cited), ref["id"]
        assert all(
            not is_artifact_ref(r) for r in entry["requires"] if isinstance(r["digest"], dict)
        )


def test_the_journey_manifest_is_closed_acyclic_and_excludes_later_artifacts() -> None:
    manifest = journey_instance(MANIFEST_INDEX)
    check_manifest(manifest)
    assert not {e["ref"]["kind"] for e in manifest["entries"]} & LATER_KINDS


def test_the_compiled_program_is_the_journey_program() -> None:
    program = journey_instance(PROGRAM_INDEX)
    manifest = journey_instance(MANIFEST_INDEX)
    index = ManifestIndex.of(manifest)
    request = _request(program)
    target = target_of(program)
    roots = compile_roots(request, target, index.of_kind("ApprovedJoinContract"))
    reader = JourneyReader()
    closure = walk_closure(roots, index, reader, limit=10_000)
    proposal = reader.bodies[("MappingProposal", "mapping-proposal-1")]
    joins = approved_joins(proposal, closure)
    stochastic = closure_is_stochastic(closure)
    projected = project_program(
        request, proposal, target, index, closure, joins, deterministic=not stochastic
    )
    # program-1 also declares ``emit-scoped-relation``, which no edge of mapping-proposal-1 (and
    # no other journey body) cites: this compiler declares only the rules an edge cites
    # (ADR-204 §3, review MINOR-2 / audit F1; the packet conflict is D-SEM02B-7).
    cited = [edge["emission_rule_ref"] for edge in proposal["edges"]]
    assert all(r["id"] != "emit-scoped-relation" for r in cited)
    assert (
        projected["emission_rule_refs"]
        == [r for r in program["emission_rule_refs"] if r in cited]
        == [r for r in program["emission_rule_refs"] if r["id"] == "emit-native-status"]
    )
    expected = {k: v for k, v in program.items() if k != "artifact"}
    assert projected == expected | {"emission_rule_refs": projected["emission_rule_refs"]}
    assert program["execution_mode"] == EXECUTION_MODE
    # every reached reference is an exact entry; every interpreted body the program names is read
    reached = {r["id"] for r in closure.refs}
    for name in ("mapping_proposal_ref", "source_profile_ref", "operator_registry_ref",
                 "budget_profile_ref", "compiler_ref", "runtime_ref"):  # fmt: skip
        assert program[name]["id"] in reached, name
    assert {r["id"] for r in projected["emission_rule_refs"]} <= reached
    assert {r["id"] for r in program["approved_join_refs"]} <= reached
    read = {key[1] for key in closure.bodies}
    assert {"mapping-proposal-1", "permit-profile-1", "approved-join-1", "emit-native-status",
            "preserve-native", "operators-1", "join-proposal-1"} <= read  # fmt: skip


def test_the_compile_record_is_the_journey_compile_record() -> None:
    program = journey_instance(PROGRAM_INDEX)
    record = journey_instance(COMPILE_INDEX)
    at = datetime.fromisoformat(record["compiled_at"].replace("Z", "+00:00"))
    body = compile_record_body(_request(program), program["artifact"], at)
    assert body == {k: v for k, v in record.items() if k != "artifact"}
    assert record["checks"] == list(CHECKS)


@pytest.mark.parametrize("dropped", ["preserve-native", "emit-native-status", "operators-1",
                                     "program-runtime_ref", "approved-join-1"])  # fmt: skip
def test_a_journey_closure_missing_one_entry_is_refused(dropped: str) -> None:
    program = journey_instance(PROGRAM_INDEX)
    manifest = journey_instance(MANIFEST_INDEX)
    full = ManifestIndex.of(manifest)
    manifest["entries"] = [e for e in manifest["entries"] if e["ref"]["id"] != dropped]
    index = ManifestIndex.of(manifest)
    contracts = full.of_kind("ApprovedJoinContract")
    roots = compile_roots(_request(program), target_of(program), contracts)
    with pytest.raises(ProgramRefusal) as refused:
        walk_closure(roots, index, JourneyReader(), limit=10_000)
    assert refused.value.code == "dependency_missing"


def test_a_journey_closure_with_a_substituted_entry_is_refused() -> None:
    program = journey_instance(PROGRAM_INDEX)
    manifest = journey_instance(MANIFEST_INDEX)
    for entry in manifest["entries"]:
        if entry["ref"]["id"] == "preserve-native":
            entry["ref"]["digest"] = "f" * 64
    index = ManifestIndex.of(manifest)
    roots = compile_roots(_request(program), target_of(program), [])
    with pytest.raises(ProgramRefusal) as refused:
        walk_closure(roots, index, JourneyReader(), limit=10_000)
    assert (refused.value.kind, refused.value.code) == ("stale", "dependency_substituted")


def test_a_journey_entry_whose_requires_omit_a_citation_is_refused() -> None:
    program = journey_instance(PROGRAM_INDEX)
    manifest = journey_instance(MANIFEST_INDEX)
    for entry in manifest["entries"]:
        if entry["ref"]["id"] == "emit-native-status":
            entry["requires"] = entry["requires"][1:]
    index = ManifestIndex.of(manifest)
    roots = compile_roots(_request(program), target_of(program), [])
    with pytest.raises(ProgramRefusal) as refused:
        walk_closure(roots, index, JourneyReader(), limit=10_000)
    assert refused.value.code == "manifest_requires_incomplete"


def test_a_closure_past_its_bound_is_refused_not_truncated() -> None:
    program = journey_instance(PROGRAM_INDEX)
    index = ManifestIndex.of(journey_instance(MANIFEST_INDEX))
    roots = compile_roots(_request(program), target_of(program), [])
    whole = walk_closure(roots, index, JourneyReader(), limit=10_000)
    assert len(whole.refs) > 2
    with pytest.raises(ProgramRefusal) as refused:
        walk_closure(roots, index, JourneyReader(), limit=len(whole.refs) - 1)
    assert (refused.value.kind, refused.value.code) == ("invalid", "closure_too_large")
    assert walk_closure(roots, index, JourneyReader(), limit=len(whole.refs)).refs == whole.refs
