"""The compile act (AC1, AC2): only interpreted IR, the exact pinned transitive closure, typed
refusals for every missing, stale, substituted, unpinned or wrong reference; never activation."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_programs import (
    CHECKS,
    COMPILE_KIND,
    EXECUTION_MODE,
    PROGRAM_KIND,
    ProgramRefusal,
    has_model_node,
)
from tests.support.interpreter import MODEL_REFS
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import ProgramsWorld
from tests.support.semantic_rules import artifact_ref, condition, read
from tests.support.task_configuration import PROCESSOR


def _refused(programs: ProgramsWorld, request: Any, **kw: Any) -> ProgramRefusal:
    with pytest.raises(ProgramRefusal) as refused:
        programs.compile(request, **kw)
    return refused.value


def _ready(programs: ProgramsWorld, **draft: Any) -> tuple[Any, dict[str, Any]]:
    mapping = programs.proposed_mapping()
    return mapping, programs.draft(mapping, **draft)


def _without(manifest: dict[str, Any], identifier: str) -> dict[str, Any]:
    manifest["entries"] = [e for e in manifest["entries"] if e["ref"]["id"] != identifier]
    for entry in manifest["entries"]:
        entry["requires"] = [r for r in entry["requires"] if r.get("id") != identifier]
    return manifest


def test_a_compile_records_one_immutable_program_and_its_compile_record(
    programs: ProgramsWorld,
) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    compiled = programs.compile(programs.request(mapping, manifest.ref))
    program, record = compiled.program.document(), compiled.compile_record.document()
    assert compiled.program.ref["kind"] == PROGRAM_KIND
    assert compiled.compile_record.ref["kind"] == COMPILE_KIND
    assert program["execution_mode"] == EXECUTION_MODE and program["deterministic"] is True
    assert program["mapping_proposal_ref"] == dict(mapping.head.ref)
    assert program["mapping_edges"] == mapping.head.document()["edges"]
    assert program["dependency_manifest_ref"] == dict(manifest.ref)
    # only the emission rules an edge cites (ADR-204 §3; was every manifest emission rule)
    cited = [e["emission_rule_ref"] for e in mapping.head.document()["edges"]]
    assert program["emission_rule_refs"] == [r for i, r in enumerate(cited) if r not in cited[:i]]
    assert record["program_ref"] == program["artifact"]
    assert record["dependency_manifest_ref"] == program["dependency_manifest_ref"]
    assert (record["status"], record["checks"], record["diagnostic_refs"]) == (
        "passed", list(CHECKS), []
    )  # fmt: skip
    # immutable copies, never shared; the lifecycle of the proposal is unchanged (no activation)
    program["mapping_edges"].clear()
    assert compiled.program.document()["mapping_edges"]
    state = programs.mappings.proposal(REALM, mapping.record_id, tenant_id=programs.tenant)
    assert state is not None and state.lifecycle == "proposed"
    # the manifest names neither the program nor its compile record (no self-reference)
    kinds = {e["ref"]["kind"] for e in manifest.document()["entries"]}
    assert not kinds & {PROGRAM_KIND, COMPILE_KIND}


def test_two_compiles_of_the_same_inputs_are_two_identical_programs(
    programs: ProgramsWorld,
) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    first = programs.compile(programs.request(mapping, manifest.ref))
    second = programs.compile(programs.request(mapping, manifest.ref))
    assert first.program.ref["id"] != second.program.ref["id"]
    strip = lambda body: {k: v for k, v in body.items() if k != "artifact"}  # noqa: E731
    assert strip(first.program.document()) == strip(second.program.document())


@pytest.mark.parametrize("member", ["proposal_ref", "compiler_ref", "operator_registry_ref",
                                    "dependency_manifest_ref"])  # fmt: skip
def test_a_request_without_an_exact_ref_is_refused(programs: ProgramsWorld, member: str) -> None:
    mapping, draft = _ready(programs)
    request = programs.request(mapping, programs.pin(draft).ref)
    del request[member]["schema_version"]
    assert _refused(programs, request).code == "compile_request_shape"
    request = programs.request(mapping, programs.pin(draft).ref) | {"execution_mode": "x"}
    assert _refused(programs, request).code == "compile_request_shape"


def test_a_missing_or_inexact_manifest_is_refused(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    absent = dict(manifest.ref) | {"id": "manifest-none"}
    refused = _refused(programs, programs.request(mapping, absent))
    assert (refused.kind, refused.code) == ("absent", "manifest_absent")
    inexact = dict(manifest.ref) | {"digest": "0" * 63 + "1"}
    refused = _refused(programs, programs.request(mapping, inexact))
    assert (refused.kind, refused.code) == ("stale", "manifest_not_exact")
    other = programs.request(mapping, manifest.ref)
    refused = _refused(programs, other, tenant="tenant-other")
    assert refused.kind == "absent"  # another tenant's manifest is never resolved


def test_only_a_current_compilable_head_compiles(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    request = programs.request(mapping, manifest.ref)
    wrong = copy.deepcopy(request)
    wrong["proposal_ref"]["kind"] = "JoinabilityProposal"
    assert _refused(programs, wrong).code == "proposal_wrong_kind"
    wrong = copy.deepcopy(request)
    wrong["proposal_ref"]["id"] = "mapping-none"
    assert _refused(programs, wrong).code == "proposal_absent"
    wrong = copy.deepcopy(request)
    wrong["proposal_ref"]["digest"] = "9" * 64
    assert _refused(programs, wrong).code == "proposal_not_exact"
    draft_state = programs.base.create_mapping()
    unproposed = programs.request(draft_state, programs.pin(programs.draft(draft_state)).ref)
    refused = _refused(programs, unproposed)
    assert (refused.kind, refused.code) == ("conflict", "proposal_not_compilable")


def test_a_superseded_proposal_is_refused(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    request = programs.request(mapping, manifest.ref)
    revised = programs.mappings.revise(
        REALM, mapping.record_id, programs.base.mapping_body(),
        tenant_id=programs.tenant, actor="principal-author", command_id=programs.command(),
        now=programs.now(),
    )  # fmt: skip
    assert revised.head.ref != mapping.head.ref
    refused = _refused(programs, request)
    assert (refused.kind, refused.code) == ("stale", "proposal_superseded")


def test_the_registry_and_compiler_must_be_exact_and_known(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    request = programs.request(mapping, programs.pin(draft).ref)
    wrong = copy.deepcopy(request)
    wrong["operator_registry_ref"]["kind"] = "SemanticRule"
    assert _refused(programs, wrong).code == "registry_wrong_kind"
    wrong = copy.deepcopy(request)
    wrong["operator_registry_ref"]["digest"] = "8" * 64
    assert _refused(programs, wrong).code == "dependency_unresolved"
    wrong = copy.deepcopy(request)
    wrong["compiler_ref"]["digest"] = "7" * 64
    refused = _refused(programs, wrong)
    assert (refused.kind, refused.code) == ("absent", "compiler_unknown")
    programs.targets.unknown = True
    refused = _refused(programs, request)
    assert refused.kind == "unavailable"


@pytest.mark.parametrize("which", ["emission", "rule", "profile", "view", "registry", "runtime",
                                   "budget", "population"])  # fmt: skip
def test_a_reached_dependency_missing_from_the_manifest_is_refused(
    programs: ProgramsWorld, which: str
) -> None:
    mapping, draft = _ready(programs)
    head = mapping.head.document()
    target = {
        "emission": head["edges"][0]["emission_rule_ref"]["id"],
        "rule": next(
            e["ref"]["id"] for e in draft["entries"] if e["ref"]["kind"] == "SemanticRule"
        ),
        "profile": head["profile_ref"]["id"],
        "view": head["evidence_view_ref"]["id"],
        "registry": programs.registry.ref["id"],
        "runtime": "program-runtime_ref",
        "budget": "fixture-budget",
        "population": head["scope"]["population_ref"]["id"],
    }[which]
    manifest = programs.pin(_without(draft, target))
    refused = _refused(programs, programs.request(mapping, manifest.ref))
    assert (refused.kind, refused.code) == ("invalid", "dependency_missing")


def test_a_substituted_dependency_version_is_refused(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    rule = next(e["ref"] for e in draft["entries"] if e["ref"]["kind"] == "SemanticRule")
    original = copy.deepcopy(rule)
    for entry in draft["entries"]:  # the manifest stays closed: every mention moves together
        for ref in (entry["ref"], *entry["requires"]):
            if ref == original:
                ref["digest"] = "5" * 64
    refused = _refused(programs, programs.request(mapping, programs.pin(draft).ref))
    assert (refused.kind, refused.code) == ("stale", "dependency_substituted")


def test_an_entry_not_stating_what_its_body_cites_is_refused(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    for entry in draft["entries"]:
        if entry["ref"]["id"] == mapping.record_id:
            entry["requires"] = entry["requires"][1:]
    refused = _refused(programs, programs.request(mapping, programs.pin(draft).ref))
    assert refused.code == "manifest_requires_incomplete"


def test_an_unpinned_leaf_is_refused_at_compile(programs: ProgramsWorld) -> None:
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    population = mapping.head.document()["scope"]["population_ref"]
    programs.base.artifacts.unpin(programs.tenant, population)
    refused = _refused(programs, programs.request(mapping, manifest.ref))
    assert refused.kind == "stale"
    programs.base.artifacts.pin(programs.tenant, population)
    runtime = next(e["ref"] for e in draft["entries"] if e["ref"]["id"] == "program-runtime_ref")
    programs.base.artifacts.unpin(programs.tenant, runtime)
    refused = _refused(programs, programs.request(mapping, manifest.ref))
    assert (refused.kind, refused.code) == ("stale", "dependency_unpinned")
    programs.base.artifacts.pin(programs.tenant, runtime)
    programs.base.artifacts.unknown = True
    refused = _refused(programs, programs.request(mapping, manifest.ref))
    assert refused.kind == "unavailable"


def test_a_stale_cited_rule_is_refused(programs: ProgramsWorld) -> None:
    """A rule whose own pinned citation is withdrawn is no longer current (the rule owner's
    currentness): the proposal, and so the compile, no longer holds."""
    mapping, draft = _ready(programs)
    manifest = programs.pin(draft)
    registry = programs.registry.document()
    contract = registry["operators"][0]["contract_ref"]
    programs.base.artifacts.unpin(programs.tenant, contract)
    refused = _refused(programs, programs.request(mapping, manifest.ref))
    assert refused.kind == "stale"


def test_an_unreferenced_extra_entry_does_not_change_the_program(
    programs: ProgramsWorld,
) -> None:
    mapping, draft = _ready(programs)
    plain = programs.compile(programs.request(mapping, programs.pin(draft).ref))
    extra = artifact_ref("ArtifactDescriptor", "unrelated-scenario-evidence")
    draft["entries"].append({"ref": extra, "role": "evidence", "schema_def": "scenario/descriptor",
                             "requires": []})  # fmt: skip
    widened = programs.compile(programs.request(mapping, programs.pin(draft).ref))
    keep = ("mapping_edges", "emission_rule_refs", "approved_join_refs", "deterministic")
    assert {k: plain.program.document()[k] for k in keep} == {
        k: widened.program.document()[k] for k in keep
    }


def test_joins_must_be_the_proposals_approved_contracts(programs: ProgramsWorld) -> None:
    mapping, contract, compiled = programs.joined()
    assert compiled.program.document()["approved_join_refs"] == [dict(contract.head.ref)]
    # a proposal over a join with no approved contract pinned
    refused = _refused(
        programs, programs.request(mapping, programs.pin(programs.draft(mapping)).ref)
    )
    assert refused.code == "join_unapproved"
    # a contract approving another proposal's join
    _, foreign = programs.approved_join()
    plain_mapping = programs.proposed_mapping()
    draft = programs.draft(plain_mapping, contracts=[foreign.head.ref])
    refused = _refused(programs, programs.request(plain_mapping, programs.pin(draft).ref))
    assert refused.code == "join_not_of_proposal"


def test_determinism_is_computed_over_the_transitive_closure(
    full_programs: ProgramsWorld,
) -> None:
    world = full_programs
    rules = world.base.resolver.rules
    model = {"op": "model_classify", "inputs": [read("permit:/fields/status")],
             "failure_behavior": "abstain"} | copy.deepcopy(MODEL_REFS)  # fmt: skip
    plain_program = world.compiled().program.document()
    assert plain_program["deterministic"] is True and plain_program["model_program_refs"] == []
    edge = world.base.mapping_body()
    edge["edges"][0]["source_expression"] = model
    assert world.compiled(world.proposed_mapping(edge)).program.document()["deterministic"] is False
    gated = rules.create(
        REALM, "SemanticRule",
        condition({"op": "eq", "left": model, "right": read("permit:/fields/status")}),
        tenant_id=world.tenant, actor="rule-author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip
    body = world.base.mapping_body()
    body["edges"][0]["condition_rule_refs"] = [dict(gated.ref)]
    transitive = world.compiled(world.proposed_mapping(body)).program.document()
    assert has_model_node(transitive["mapping_edges"]) is False  # only the cited rule holds it
    assert transitive["deterministic"] is False
    # A model program enters only as something the closure cites, read through its sole owner
    # (ADR-204 §§2-3; it was every manifest ModelProgramVersion entry, pinned as a leaf).
    recorded = world.model_program()
    model_program = dict(recorded.head.ref)
    world.base.artifacts.pin(world.tenant, model_program)  # the rule owner's citation seam
    cites = {"op": "model_classify", "inputs": [read("permit:/fields/status")],
             "failure_behavior": "abstain"} | copy.deepcopy(MODEL_REFS)  # fmt: skip
    cites["model_program_ref"] = model_program
    rule = rules.create(
        REALM, "SemanticRule",
        condition({"op": "eq", "left": cites, "right": read("permit:/fields/status")}),
        tenant_id=world.tenant, actor="rule-author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip
    body = world.base.mapping_body()
    body["edges"][0]["condition_rule_refs"] = [dict(rule.ref)]
    mapping = world.proposed_mapping(body)
    declared = world.compiled(mapping).program.document()
    assert declared["deterministic"] is False and declared["model_program_refs"] == [model_program]
    # an uncited model program in the manifest is ignored: never declared, never stochastic
    ignored = world.compiled(models=[model_program]).program.document()
    assert ignored["deterministic"] is True and ignored["model_program_refs"] == []
    manifest = world.pin(world.draft(mapping))
    world.processor.set(PROCESSOR, "processor_revoked", tenant=world.tenant)
    with pytest.raises(ProgramRefusal) as refused:
        world.compile(world.request(mapping, manifest.ref))
    assert (refused.value.kind, refused.value.code) == ("stale", "dependency_not_current")


def test_an_unbound_operator_is_refused(programs: ProgramsWorld) -> None:
    rules = programs.base.resolver.rules
    rule = rules.create(
        REALM, "SemanticRule",
        condition({"op": "eq", "left": read("permit:/fields/status"),
                   "right": {"op": "literal", "value": "P"}}),
        tenant_id=programs.tenant, actor="rule-author", command_id=programs.command(),
        operation_id="fixture", now=programs.now(),
    )  # fmt: skip
    body = programs.base.mapping_body()
    body["edges"][0]["condition_rule_refs"] = [dict(rule.ref)]
    mapping = programs.proposed_mapping(body)
    refused = _refused(
        programs, programs.request(mapping, programs.pin(programs.draft(mapping)).ref)
    )
    assert (refused.kind, refused.code) == ("invalid", "operator_not_bound")
