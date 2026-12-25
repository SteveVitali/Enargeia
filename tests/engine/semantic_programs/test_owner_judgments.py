"""SEM02B repair round 1 (ADR-204): withheld uses stay forbidden, task inputs are judged by their
sole owner, only the emission rules and model programs the closure cites enter a program, the
manifest states the whole closure (C201 refs, D202 VersionRefs, roles), a compile's rule
judgments share one walk, the request is schema-validated, and each check has a test that fails
when it is removed."""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal
from engine.semantic_programs import (
    Closure,
    ManifestIndex,
    ProgramRefusal,
    body_refs,
    check_manifest,
    closure_is_stochastic,
    decode_request,
    draft_closure,
    walk_closure,
)
from engine.semantic_programs import compiler as compiler_module
from engine.semantic_programs import programs as programs_module
from engine.semantic_programs.compiler import _OwnerReader
from engine.semantic_proposals import ProposalRefusal
from engine.semantic_rules import Currentness
from engine.semantic_rules import registry as rules_registry
from engine.task_configuration import BUDGET_KIND, POLICY_KIND, PROGRAM_KIND, PROMPT_KIND
from tests.support.bounded_process import bounded
from tests.support.interpreter import MODEL_REFS, literal
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import ProgramsWorld, compiler_ref, journey_program, target_of
from tests.support.semantic_rules import artifact_ref, condition, read
from tests.support.task_configuration import (
    INPUT_SCHEMA,
    POPULATION,
    budget_body,
    e201,
    policy_body,
    program_body,
    prompt_body,
)

Doc = dict[str, Any]


def _refused(world: ProgramsWorld, request: Any) -> ProgramRefusal:
    with pytest.raises(ProgramRefusal) as refused:
        world.compile(request)
    return refused.value


def _compile_request(world: ProgramsWorld, mapping: Any, **draft: Any) -> Doc:
    return world.request(mapping, world.pin(world.draft(mapping, **draft)).ref)


def _reader(world: ProgramsWorld) -> _OwnerReader:
    walk = world.base.resolver.rules.currentness_walk(REALM, tenant_id=world.tenant)
    return _OwnerReader(world.compiler, REALM, world.tenant, world.now(), walk)


def _rule(world: ProgramsWorld, expression: Mapping[str, Any]) -> Any:
    return world.base.resolver.rules.create(
        REALM, "SemanticRule", json.loads(json.dumps(condition(expression))),
        tenant_id=world.tenant, actor="rule-author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip


def _gated(world: ProgramsWorld, rule: Any) -> Any:
    body = world.base.mapping_body()
    body["edges"][0]["condition_rule_refs"] = [dict(rule.ref)]
    return world.proposed_mapping(body)


def _model_node(**refs: Mapping[str, Any]) -> Doc:
    node: Doc = {"op": "model_classify", "inputs": [read("permit:/fields/status")],
                 "failure_behavior": "abstain"} | copy.deepcopy(MODEL_REFS)  # fmt: skip
    return node | {k: dict(v) for k, v in refs.items()}


class _Walk:
    """A walk answering one fixed judgment (a rule owner whose answer is unknown or stale)."""

    def __init__(self, answer: Currentness) -> None:
        self.answer = answer

    def currentness(self, recorded: Any) -> Currentness:
        return self.answer


# --- W1: a withheld use is forbidden, never stale ---------------------------------------------


def test_a_withheld_proposal_use_is_forbidden_at_compile_and_withheld_at_read(
    programs: ProgramsWorld,
) -> None:
    mapping = programs.proposed_mapping()
    compiled = programs.compile(_compile_request(programs, mapping))
    request = _compile_request(programs, mapping)
    population = programs.base.mapping_body()["scope"]["population_ref"]
    programs.base.references.drop(population, tenant=programs.tenant)
    refused = _refused(programs, request)
    assert (refused.kind, refused.pointer) == ("forbidden", "/proposal_ref")
    state = programs.programs.state(REALM, compiled, programs.now())
    assert state.withheld == refused.code and not state.unknown
    with pytest.raises(RuntimeRefusal) as seam:
        programs.programs.program(REALM, programs.tenant, compiled.program.ref)
    assert seam.value.kind == "stale"


@pytest.mark.parametrize("owner", ["joins", "contracts"])
def test_a_withheld_join_or_contract_use_is_forbidden(programs: ProgramsWorld, owner: str) -> None:
    """Audit M5/M6: the joinability proposal's and the contract's own ``current_use``."""
    join, contract = programs.approved_join()
    reader = _reader(programs)
    ref = join.head.ref if owner == "joins" else contract.head.ref
    target = programs.mappings.joins if owner == "joins" else programs.contracts

    def withheld(*args: Any) -> None:
        raise ProposalRefusal("forbidden", "use_not_current", "/")

    original = target.current_use
    target.current_use = withheld  # type: ignore[method-assign]
    try:
        with pytest.raises(ProgramRefusal) as refused:
            reader.body(dict(ref), "/dependency_manifest_ref")
    finally:
        target.current_use = original  # type: ignore[method-assign]
    assert (refused.value.kind, refused.value.code) == ("forbidden", "use_not_current")


# --- W2: task inputs through their sole owner -------------------------------------------------


def test_the_budget_profile_is_read_exactly_through_its_owner(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    request = _compile_request(programs, mapping)
    held = dict(programs.budgets.bodies)
    programs.budgets.bodies.clear()
    refused = _refused(programs, request)
    assert (refused.kind, refused.code) == ("stale", "budget_unresolved")
    programs.budgets.bodies.update(held)
    assert programs.compile(request).program.document()["budget_profile_ref"] == programs.budget_ref


def test_bounded_ops_needs_the_budget_profile_read(
    programs: ProgramsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``budget_profile_unread``: a budget judged only as a pinned leaf is never read."""
    mapping = programs.proposed_mapping()
    request = _compile_request(programs, mapping)
    programs.base.artifacts.pin(programs.tenant, programs.budget_ref)
    monkeypatch.setattr(
        compiler_module, "CONFIGURATION_KINDS", compiler_module.CONFIGURATION_KINDS - {BUDGET_KIND}
    )
    refused = _refused(programs, request)
    # a server-side misconfiguration, never the client's 422 (ADR-206 §7)
    assert (refused.kind, refused.code, refused.pointer) == (
        "misconfigured", "budget_profile_unread", None
    )  # fmt: skip


def test_a_model_program_only_pinned_is_refused(full_programs: ProgramsWorld) -> None:
    """Audit F2: a ModelProgramVersion its owner never recorded is never compiled."""
    world = full_programs
    unrecorded = artifact_ref("ModelProgramVersion", "never-recorded")
    world.base.artifacts.pin(world.tenant, unrecorded)
    rule = _rule(world, {"op": "eq", "left": _model_node(model_program_ref=unrecorded),
                         "right": read("permit:/fields/status")})  # fmt: skip
    mapping = _gated(world, rule)
    with pytest.raises(ProgramRefusal) as drafted:  # refused at the draft and at the compile
        world.draft(mapping)
    assert (drafted.value.kind, drafted.value.code) == ("stale", "dependency_unresolved")
    with pytest.raises(ProgramRefusal) as answered:  # the compile reads through this reader
        _reader(world).body(dict(unrecorded), "/x")
    assert (answered.value.kind, answered.value.code) == ("stale", "dependency_unresolved")


def test_a_cited_task_policy_is_judged_by_its_owner(full_programs: ProgramsWorld) -> None:
    world = full_programs
    program = world.model_program()
    model = dict(program.head.ref)
    budget = world.budgets.add(budget_body(), tenant=world.tenant)
    world.task_references.add(POPULATION, tenant=world.tenant)
    policy = world.configurations.create(
        REALM, POLICY_KIND, policy_body(budget, [model]), tenant_id=world.tenant,
        actor="policy-author", command_id=world.command(), operation_id="fixture",
        now=world.now(),
    )  # fmt: skip
    for ref in (model, dict(policy.head.ref)):
        world.base.artifacts.pin(world.tenant, ref)  # the rule owner's citation seam
    node = _model_node(model_program_ref=model, task_policy_ref=policy.head.ref)
    rule = _rule(world, {"op": "eq", "left": node, "right": read("permit:/fields/status")})
    mapping = _gated(world, rule)
    draft = world.draft(mapping)
    kinds = [e["ref"]["kind"] for e in draft["entries"]]
    assert {"TaskPolicyVersion", "ModelProgramVersion", "PromptVersion"} <= set(kinds)
    policy_entry = next(e for e in draft["entries"] if e["ref"]["kind"] == POLICY_KIND)
    assert model in policy_entry["requires"] and budget in policy_entry["requires"]
    request = world.request(mapping, world.pin(draft).ref)
    compiled = world.compile(request)
    assert compiled.program.document()["model_program_refs"] == [model]
    world.task_references.drop(POPULATION, tenant=world.tenant)
    refused = _refused(world, request)
    assert (refused.kind, refused.code) == ("stale", "dependency_not_current")


# --- W3 / ADR-206 §2: every declared emission rule, each judged by the emission ABI ------------


def _emission_body(world: ProgramsWorld, **action: Any) -> Doc:
    ref = world.base.mapping_body()["edges"][0]["emission_rule_ref"]
    found = world.emissions.resolve(REALM, ref, tenant_id=world.tenant)
    assert found is not None
    body = found.document()
    body["action"] |= action
    return body


def _record_emission(world: ProgramsWorld, body: Doc) -> Doc:
    recorded = world.emissions.create(
        REALM, body, tenant_id=world.tenant, actor="emission-author",
        command_id=world.command(), now=world.now(),
    )  # fmt: skip
    return dict(recorded.ref)


def test_every_declared_emission_rule_is_in_the_program(programs: ProgramsWorld) -> None:
    """Re-review finding 2 (ADR-206 §2): the manifest's emission rules are the program's, as
    the journey ``program-1`` declares ``emit-scoped-relation``, which no edge cites; an
    explicitly empty declaration leaves only the edge's own rule."""
    world = programs
    mapping = world.proposed_mapping()
    scoped = world.emission_refs["emit-scoped-relation"]
    cited = [e["emission_rule_ref"] for e in mapping.head.document()["edges"]]
    assert scoped not in cited
    declared = world.compile(_compile_request(world, mapping)).program.document()
    assert declared["emission_rule_refs"] == list(world.emission_refs.values())
    only_edges = world.compile(_compile_request(world, mapping, emissions=[]))
    assert only_edges.program.document()["emission_rule_refs"] == cited


def _uncited(world: ProgramsWorld, **action: Any) -> Doc:
    return _record_emission(world, _emission_body(world, **action))


def _abi_cases(world: ProgramsWorld) -> dict[str, tuple[Doc, str]]:
    edge = world.base.mapping_body()["edges"][0]
    target = copy.deepcopy(edge["target_predicate_ref"])
    world.base.references.add_native(target, tenant=world.tenant)  # only narrowing refuses it
    unvouched = artifact_ref("ArtifactDescriptor", "predicate.not-vouched-native")
    world.base.artifacts.pin(world.tenant, unvouched)
    selector = edge["emission_rule_ref"]
    found = world.emissions.resolve(REALM, selector, tenant_id=world.tenant)
    assert found is not None
    support = found.document()["action"]["support_selector_refs"][0]
    return {
        "derived_value": (_uncited(world, value_expression=_model_node()), "native_value_required"),
        "narrower_target": (_uncited(world, predicate_ref=target), "narrower_target_emitted"),
        "not_native": (_uncited(world, predicate_ref=unvouched), "emitted_predicate_not_native"),
        "role": (_uncited(world, valid_extent_rule_ref=support), "rule_wrong_kind"),
    }


@pytest.mark.parametrize("case", ["derived_value", "narrower_target", "not_native", "role"])
def test_a_declared_uncited_emission_rule_failing_the_abi_is_refused(
    full_programs: ProgramsWorld, case: str
) -> None:
    """Re-review finding 2 / round-1 protection (ADR-206 §2): a declared rule no edge cites is
    judged by the mapping owner's emission ABI (native value, narrowing, native predicate, the
    slots' rule kinds) and refused when it fails, never silently dropped; so it never emits a
    broad edge's narrower target as present."""
    world = full_programs
    rule, code = _abi_cases(world)[case]
    mapping = world.proposed_mapping()
    refused = _refused(world, _compile_request(world, mapping, emissions=[rule]))
    assert (refused.kind, refused.code, refused.pointer) == (
        "invalid", code, "/dependency_manifest_ref"
    )  # fmt: skip
    # the same rule cited by no manifest is never judged: the program compiles without it
    assert world.compile(_compile_request(world, mapping, emissions=[])).program


def test_a_declared_uncited_emission_rule_is_bound_and_decides_determinism(
    full_programs: ProgramsWorld,
) -> None:
    """A declared rule's expressions are bound over the exact registry and a model node in
    them makes the program stochastic (ADR-206 §2)."""
    world = full_programs
    mapping = world.proposed_mapping()
    stochastic = _uncited(world, subject_expression=_model_node())
    program = world.compile(_compile_request(world, mapping, emissions=[stochastic]))
    assert program.program.document()["deterministic"] is False
    assert program.program.document()["emission_rule_refs"] == [
        mapping.head.document()["edges"][0]["emission_rule_ref"], stochastic]  # fmt: skip


def test_a_declared_uncited_emission_rule_is_bound_over_the_registry(
    programs: ProgramsWorld,
) -> None:
    world = programs
    unbound = _uncited(world, subject_expression=literal("x"))
    mapping = world.proposed_mapping()
    refused = _refused(world, _compile_request(world, mapping, emissions=[unbound]))
    assert (refused.kind, refused.code) == ("invalid", "operator_not_bound")


def test_an_edge_cited_emission_rule_is_bound_over_the_registry(programs: ProgramsWorld) -> None:
    """Review M10 / audit M1: an emitting rule's expressions are bound over the exact registry
    (``literal`` is not an ``operators-1`` operator)."""
    world = programs
    bound = _record_emission(world, _emission_body(
        world, subject_expression=literal("x"),
    ))  # fmt: skip
    body = world.base.mapping_body()
    body["edges"][0]["emission_rule_ref"] = bound
    mapping = world.proposed_mapping(body)
    refused = _refused(world, _compile_request(world, mapping))
    assert (refused.kind, refused.code) == ("invalid", "operator_not_bound")


# --- W4: the manifest states the whole closure ------------------------------------------------

_C201 = {"kind": "SourceUnderstandingPacket", "id": "nope", "version": "1",
         "digest": {"algorithm": "sha256", "hex": "a" * 64, "subject": "manifest"}}  # fmt: skip
_VERSION = {"kind": "ArtifactDescriptor", "id": "conversion-evidence", "version": "1",
            "digest": "b" * 64}  # fmt: skip


class _Bodies:
    """A ``ClosureReader`` over fixed bodies (the rest are leaves)."""

    def __init__(self, bodies: Mapping[str, Doc]) -> None:
        self.bodies = bodies

    def body(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any] | None:
        return self.bodies.get(str(ref["id"]))

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        return None


def _root() -> tuple[Doc, Doc]:
    root = artifact_ref("TransformRule", "root")
    body = {"artifact": root, "config": {"parameters": {"conversion_evidence_ref": _VERSION}},
            "basis": [_C201]}  # fmt: skip
    return root, body


def test_version_refs_and_c201_refs_are_drafted_and_checked() -> None:
    root, body = _root()
    reader = _Bodies({"root": body})
    entries = draft_closure([("/", root)], reader, limit=10)
    assert [e["ref"]["id"] for e in entries] == ["root", "conversion-evidence"]
    pinned = _VERSION | {"schema_version": "1"}
    assert entries[0]["requires"] == [pinned, _C201] and entries[1]["ref"] == pinned
    manifest = {"entries": entries}
    check_manifest(manifest)
    walked = walk_closure([("/", root)], ManifestIndex.of(manifest), reader, limit=10)
    assert [r["id"] for r in walked.refs] == ["root", "conversion-evidence"]

    def refused(change: Any) -> ProgramRefusal:
        changed = copy.deepcopy(manifest)
        change(changed)
        with pytest.raises(ProgramRefusal) as error:
            walk_closure([("/", root)], ManifestIndex.of(changed), reader, limit=10)
        return error.value

    def fabricate(m: Doc) -> None:
        m["entries"][0]["requires"].append(_C201 | {"id": "fabricated"})

    def omit_c201(m: Doc) -> None:
        m["entries"][0]["requires"].remove(_C201)

    def omit_version(m: Doc) -> None:
        m["entries"][0]["requires"].remove(pinned)

    def substitute(m: Doc) -> None:
        m["entries"][1]["ref"]["digest"] = "c" * 64
        m["entries"][0]["requires"] = [m["entries"][1]["ref"], _C201]

    def leaf_requires(m: Doc) -> None:
        m["entries"][1]["requires"] = [root]

    assert refused(fabricate).code == "manifest_requires_not_cited"
    assert refused(omit_c201).code == "manifest_requires_incomplete"
    assert refused(omit_version).code == "manifest_requires_incomplete"
    assert (refused(substitute).kind, refused(substitute).code) == (
        "stale", "dependency_substituted"
    )  # fmt: skip
    assert refused(leaf_requires).code == "manifest_leaf_requires"
    without = copy.deepcopy(manifest)
    without["entries"] = without["entries"][:1]
    without["entries"][0]["requires"] = [_C201]
    with pytest.raises(ProgramRefusal) as missing:
        walk_closure([("/", root)], ManifestIndex.of(without), reader, limit=10)
    assert missing.value.code == "dependency_missing"


def test_a_fabricated_c201_ref_in_a_pinned_manifest_is_refused(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    draft = programs.draft(mapping)
    entry = next(e for e in draft["entries"] if e["ref"]["kind"] == "MappingProposal")
    entry["requires"].append(copy.deepcopy(_C201))
    refused = _refused(programs, programs.request(mapping, programs.pin(draft).ref))
    assert refused.code == "manifest_requires_not_cited"


@pytest.mark.parametrize(
    ("kind", "role", "schema_def", "code"),
    [
        ("MappingProposal", "model", "MappingProposal", "manifest_role_mismatch"),
        ("SemanticRule", "dependency", "BudgetProfile", "manifest_schema_def_mismatch"),
        ("ArtifactDescriptor", "budget", "ArtifactDescriptor", "manifest_role_mismatch"),
        ("ArtifactDescriptor", "dependency", "scenario/ModelProgramVersion",
         "manifest_schema_def_mismatch"),
    ],
)  # fmt: skip
def test_an_entry_role_and_schema_def_name_its_own_target(
    programs: ProgramsWorld, kind: str, role: str, schema_def: str, code: str
) -> None:
    """Audit F7: a role or schema definition naming another kind's target is refused."""
    body = programs.draft(programs.proposed_mapping())
    entry = next(e for e in body["entries"] if e["ref"]["kind"] == kind)
    entry["role"], entry["schema_def"] = role, schema_def
    with pytest.raises(ProgramRefusal) as refused:
        programs.pin(body)
    assert refused.value.code == code
    entry["role"], entry["schema_def"] = "dependency", f"registry/{kind}"
    programs.pin(body)


# --- W5: bounded work -------------------------------------------------------------------------


def _ladder(world: ProgramsWorld, layers: int) -> Any:
    def case(ref: Any) -> Doc:
        status = read("permit:/fields/status")
        return {"op": "case", "condition_rule_ref": dict(ref), "then": status,
                "else": {"op": "abstain", "reason": "x"}}  # fmt: skip

    a = _rule(world, {"op": "is_known", "input": read("permit:/fields/status")})
    b = _rule(world, {"op": "is_known", "input": read("permit:/fields/id")})
    for _ in range(layers - 1):
        a, b = (
            _rule(world, {"op": "eq", "left": case(a.ref), "right": case(b.ref)}),
            _rule(world, {"op": "eq", "left": case(b.ref), "right": case(a.ref)}),
        )
    return a


def _judgments(
    world: ProgramsWorld, monkeypatch: pytest.MonkeyPatch, layers: int
) -> tuple[int, int]:
    mapping = _gated(world, _ladder(world, layers))
    request = _compile_request(world, mapping)
    calls = {"n": 0}
    real = rules_registry.SemanticRules._currentness

    def counting(self: Any, realm: str, recorded: Any, seen: Any) -> Any:
        calls["n"] += 1
        return real(self, realm, recorded, seen)

    monkeypatch.setattr(rules_registry.SemanticRules, "_currentness", counting)
    compiled = world.compile(request)
    at_compile, calls["n"] = calls["n"], 0
    world.programs.program(REALM, world.tenant, compiled.program.ref)
    monkeypatch.setattr(rules_registry.SemanticRules, "_currentness", real)
    return at_compile, calls["n"]


@bounded(seconds=240, max_rss_mib=1024)
def test_rule_judgments_are_linear_in_the_closure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Audit F4: one walk per compile and per seam answer (a ladder of 2N rules each citing
    both rules below it: doubling N about doubles the judgments, never quadruples them)."""
    from tests.support.semantic_programs import programs_world

    small = _judgments(programs_world(full_registry=True), monkeypatch, 8)
    big = _judgments(programs_world(full_registry=True), monkeypatch, 16)
    for few, many in zip(small, big, strict=True):
        assert many <= 2.5 * few, (small, big)
    assert big[0] <= 8 * 32, big  # a few judgments per distinct rule, never one closure each


def test_a_tenant_holds_a_bounded_number_of_programs(
    programs: ProgramsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(programs_module, "PROGRAMS_PER_TENANT", 2)
    mapping = programs.proposed_mapping()
    for _ in range(2):
        programs.compile(_compile_request(programs, mapping))
    refused = _refused(programs, _compile_request(programs, mapping))
    assert (refused.kind, refused.code) == ("conflict", "program_limit_reached")
    assert len(programs.programs.programs(REALM, tenant_id=programs.tenant)) == 2


# --- W6: the request is schema-validated first ------------------------------------------------


@pytest.mark.parametrize(
    ("change", "pointer"),
    [
        (lambda r: r["dependency_manifest_ref"].update(digest="x"),
         "/dependency_manifest_ref/digest"),
        (lambda r: r["compiler_ref"].update(id=""), "/compiler_ref/id"),
        (lambda r: r.update(extra={}), "/extra"),
        (lambda r: r.pop("proposal_ref"), "/"),
        (lambda r: r["proposal_ref"].update(kind=1), "/proposal_ref/kind"),
    ],
)  # fmt: skip
def test_a_malformed_request_is_invalid_at_its_own_location(
    programs: ProgramsWorld, change: Any, pointer: str
) -> None:
    request = _compile_request(programs, programs.proposed_mapping())
    change(request)
    with pytest.raises(ProgramRefusal) as refused:
        decode_request(request)
    assert (refused.value.kind, refused.value.code, refused.value.pointer) == (
        "invalid", "compile_request_shape", pointer
    )  # fmt: skip


def test_a_non_plain_request_is_invalid(programs: ProgramsWorld) -> None:
    class Text(str):
        pass

    request = _compile_request(programs, programs.proposed_mapping())
    request["proposal_ref"]["id"] = Text(request["proposal_ref"]["id"])
    with pytest.raises(ProgramRefusal) as refused:
        decode_request(request)
    assert refused.value.code == "compile_request_shape"


# --- W7: checks each removed by a surviving mutant --------------------------------------------


def test_an_inactive_ontology_version_is_not_current(
    programs: ProgramsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Coordinator p1 / audit M11 (an ontology version a non-proposal body cites)."""
    ontology = programs.base.mapping_body()["ontology_refs"][0]
    reader = _reader(programs)
    reader.leaf(dict(ontology), "/x")
    reader.judge_leaves()  # leaves are judged after the walk (ADR-206 §5)
    monkeypatch.setattr(programs.mappings.resolver, "active_ontology", lambda realm, ref: False)
    reader = _reader(programs)
    reader.leaf(dict(ontology), "/x")
    with pytest.raises(ProgramRefusal) as refused:
        reader.judge_leaves()
    assert (refused.value.kind, refused.value.code) == ("stale", "dependency_not_current")


@pytest.mark.parametrize(
    ("answer", "kind", "code"),
    [
        (Currentness((), True), "unavailable", "current_authority_unknown"),
        (Currentness(("cited_stale:x",), False), "stale", "dependency_not_current"),
        (Currentness((), False, True), "stale", "dependency_not_current"),
    ],
)
def test_a_rule_body_must_be_current(
    programs: ProgramsWorld, answer: Currentness, kind: str, code: str
) -> None:
    """Coordinator p3 (unknown authority) and p4 (omissions, disabled)."""
    with pytest.raises(ProgramRefusal) as refused:
        programs.compiler.rule_body(REALM, programs.tenant, dict(programs.registry.ref), "/r",
                                    _Walk(answer))  # type: ignore[arg-type]  # fmt: skip
    assert (refused.value.kind, refused.value.code) == (kind, code)


def test_a_stale_cited_emission_rule_is_refused(programs: ProgramsWorld) -> None:
    """Coordinator e1: an emission's cited rule with omissions."""
    ref = programs.base.mapping_body()["edges"][0]["emission_rule_ref"]
    found = programs.emissions.resolve(REALM, ref, tenant_id=programs.tenant)
    assert found is not None
    stale = _Walk(Currentness(("cited_stale:x",), False))
    with pytest.raises(ProgramRefusal) as refused:
        programs.emissions.check(REALM, programs.tenant, found.document(), walk=stale)  # type: ignore[arg-type]
    assert (refused.value.kind, refused.value.code) == ("invalid", "emission_rule_ref_stale")
    unknown = _Walk(Currentness((), True))
    with pytest.raises(ProgramRefusal) as unavailable:
        programs.emissions.check(REALM, programs.tenant, found.document(), walk=unknown)  # type: ignore[arg-type]
    assert unavailable.value.kind == "unavailable"


def test_an_emission_body_is_judged_by_its_owner(
    programs: ProgramsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit M9: the reader runs the emission owner's ``check``."""
    ref = programs.base.mapping_body()["edges"][0]["emission_rule_ref"]

    def refuse(*args: Any, **kwargs: Any) -> None:
        raise ProgramRefusal("invalid", "emission_rule_ref_stale", "/action")

    monkeypatch.setattr(programs.emissions, "check", refuse)
    with pytest.raises(ProgramRefusal) as refused:
        _reader(programs).body(dict(ref), "/x")
    assert refused.value.code == "emission_rule_ref_stale"


def test_a_contract_must_be_its_exact_head(programs: ProgramsWorld) -> None:
    """Review M8: a manifest pinning the contract under a forged digest."""
    join, contract = programs.approved_join()
    mapping = programs.proposed_mapping(programs.base.mapping_body(join))
    draft = programs.draft(mapping, contracts=[contract.head.ref])
    forged = dict(contract.head.ref) | {"digest": "e" * 64}
    for entry in draft["entries"]:
        if entry["ref"]["kind"] == "ApprovedJoinContract":
            entry["ref"] = forged
    refused = _refused(programs, programs.request(mapping, programs.pin(draft).ref))
    assert (refused.kind, refused.code) == ("stale", "dependency_unresolved")


def test_a_review_decision_is_the_books_exact_decision(programs: ProgramsWorld) -> None:
    """Review M7 / audit M10: a decision the one review-decision book does not hold."""
    programs.approved_join()
    decision = programs.base.book.decisions(REALM, programs.tenant)[0].document["artifact"]
    reader = _reader(programs)
    assert reader.body(dict(decision), "/x") is not None
    with pytest.raises(ProgramRefusal) as refused:
        reader.body(dict(decision) | {"digest": "e" * 64}, "/x")
    assert (refused.value.kind, refused.value.code) == ("stale", "dependency_unresolved")


def test_a_model_node_in_any_read_body_is_stochastic() -> None:
    """Audit M3: a model node only in a body the edges do not bind (a contract's or an
    emission's cited rule); a registry version that only lists model operators is not."""
    node = {"op": "model_extract"}
    rule = ("SemanticRule", "r", "1", "d" * 64, "1")
    registry = ("OperatorRegistryVersion", "o", "1", "d" * 64, "1")
    assert closure_is_stochastic(Closure((), {rule: {"body": {"expression": node}}})) is True
    assert closure_is_stochastic(Closure((), {registry: {"operators": [node]}})) is False


# --- ADR-206: repair round 2 ------------------------------------------------------------------


def test_a_superseded_or_rejected_proposal_whose_record_is_withheld_is_forbidden(
    programs: ProgramsWorld,
) -> None:
    """Re-review finding 1 (ADR-206 §1): the proposal's owner is asked first, so a record it
    withholds is ``forbidden`` before ``proposal_superseded`` or ``proposal_not_compilable``."""
    world = programs
    population = world.base.mapping_body()["scope"]["population_ref"]
    for change in ("revise", "reject"):
        mapping = world.proposed_mapping()
        request = _compile_request(world, mapping)
        compiled = world.compile(request)
        if change == "revise":
            world.mappings.revise(
                REALM, mapping.record_id, world.base.mapping_body(), tenant_id=world.tenant,
                actor="principal-author", command_id=world.command(), now=world.now(),
            )  # fmt: skip
        else:
            world.base.review(mapping, "reject")
        state = world.programs.state(REALM, compiled, world.now())
        expected = "proposal_superseded" if change == "revise" else "proposal_not_compilable"
        assert (state.stale, state.withheld) == (expected, None), change
        world.base.references.drop(population, tenant=world.tenant)
        state = world.programs.state(REALM, compiled, world.now())
        assert state.withheld is not None and not state.unknown, change
        refused = _refused(world, request)
        assert (refused.kind, refused.pointer) == ("forbidden", "/proposal_ref"), change
        world.base.references.add(population, tenant=world.tenant)


def test_a_cited_task_policy_version_is_judged_as_recorded_not_as_its_head(
    full_programs: ProgramsWorld,
) -> None:
    """Re-review finding 3: the exact cited version is judged (the history sliced to it), so an
    omission only the head has never refuses it and one only it has always does."""
    world = full_programs
    model = dict(world.model_program().head.ref)
    world.task_references.add(POPULATION, tenant=world.tenant)
    first = world.budgets.add(budget_body(), tenant=world.tenant)
    policy = world.configurations.create(
        REALM, POLICY_KIND, policy_body(first, [model]), tenant_id=world.tenant,
        actor="policy-author", command_id=world.command(), operation_id="fixture",
        now=world.now(),
    )  # fmt: skip
    cited = dict(policy.head.ref)
    second = world.budgets.add(budget_body(), tenant=world.tenant)
    revised = world.configurations.revise(
        REALM, POLICY_KIND, policy.record_id, policy_body(second, [model]), expected=cited,
        tenant_id=world.tenant, actor="policy-author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip
    assert dict(revised.head.ref) != cited
    for ref in (model, cited):
        world.base.artifacts.pin(world.tenant, ref)
    node = _model_node(model_program_ref=model, task_policy_ref=cited)
    mapping = _gated(world, _rule(world, {"op": "eq", "left": node,
                                          "right": read("permit:/fields/status")}))  # fmt: skip
    request = _compile_request(world, mapping)
    held = dict(world.budgets.bodies)

    def without(budget: Doc) -> None:
        world.budgets.bodies.clear()
        world.budgets.bodies.update(held)
        del world.budgets.bodies[(world.tenant, budget["id"], "1")]

    without(second)  # only the head's budget is gone
    assert world.compile(request).program.document()["model_program_refs"] == [model]
    without(first)  # only the cited version's budget is gone
    refused = _refused(world, request)
    assert (refused.kind, refused.code) == ("stale", "dependency_not_current")


def _model_gated(world: ProgramsWorld, model: Doc) -> Any:
    world.base.artifacts.pin(world.tenant, model)  # the rule owner's citation seam
    node = _model_node(model_program_ref=model)
    rule = _rule(world, {"op": "eq", "left": node, "right": read("permit:/fields/status")})
    return _gated(world, rule)


def test_a_model_programs_prompt_is_read_and_its_citations_judged(
    full_programs: ProgramsWorld,
) -> None:
    """Re-review finding 4 (ADR-206 §4): the prompt is read exactly through its owner and its
    prohibitions and demonstrations are judged now (their E201 refs never enter a C202
    manifest, D-SEM02B-7)."""
    world = full_programs
    prohibition = artifact_ref("ArtifactDescriptor", "no-inferred-operator")
    world.task_references.add(prohibition, tenant=world.tenant)
    prompt = world.configurations.create(
        REALM, PROMPT_KIND, prompt_body(prohibition_refs=[e201(prohibition)]),
        tenant_id=world.tenant, actor="author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip
    model = world.configurations.create(
        REALM, PROGRAM_KIND, program_body(prompt.head.ref), tenant_id=world.tenant,
        actor="author", command_id=world.command(), operation_id="fixture", now=world.now(),
    )  # fmt: skip
    mapping = _model_gated(world, dict(model.head.ref))
    draft = world.draft(mapping)
    entry = next(e for e in draft["entries"] if e["ref"]["kind"] == PROMPT_KIND)
    assert entry["ref"] == dict(prompt.head.ref) and entry["requires"] == []
    request = world.request(mapping, world.pin(draft).ref)
    assert world.compile(request).program
    world.task_references.drop(prohibition, tenant=world.tenant)
    refused = _refused(world, request)
    assert (refused.kind, refused.code) == ("stale", "dependency_not_current")


def test_a_retrieval_packages_citations_enter_the_closure_and_are_judged(
    full_programs: ProgramsWorld,
) -> None:
    """Re-review finding 4 (ADR-206 §4): a model program's knowledge package is read exactly
    through its owner, unretired, and its C202 citations are manifest entries judged by their
    owners (here pinned artifacts)."""
    world = full_programs
    knowledge = world.base.knowledge
    package = knowledge.packages.create(
        REALM, json.loads(json.dumps(knowledge.package_body())), tenant_id=world.tenant,
        actor="author", command_id=knowledge.command(), now=knowledge.tick(),
    )  # fmt: skip
    body = package.head.document()
    cited = [r for _, r in body_refs(body)]
    for ref in cited:
        world.base.artifacts.pin(world.tenant, ref)
    model = dict(world.model_program(retrieval_package_refs=[dict(package.head.ref)]).head.ref)
    mapping = _model_gated(world, model)
    draft = world.draft(mapping)
    entry = next(e for e in draft["entries"] if e["ref"]["kind"] == "DomainKnowledgePackage")
    assert entry["ref"] == dict(package.head.ref)
    assert sorted(map(json.dumps, entry["requires"])) == sorted(map(json.dumps, cited))
    stated = {(e["ref"]["kind"], e["ref"]["id"]) for e in draft["entries"]}
    assert {(r["kind"], r["id"]) for r in cited} <= stated
    request = world.request(mapping, world.pin(draft).ref)
    assert world.compile(request).program
    definition = body["definition_refs"][0]
    world.base.artifacts.unpin(world.tenant, definition)
    refused = _refused(world, request)
    assert (refused.kind, refused.code) == ("stale", "dependency_unpinned")


def test_a_leaf_a_compiler_target_and_a_model_program_share_is_judged_by_the_rule_owner(
    full_programs: ProgramsWorld,
) -> None:
    """Re-review nit (a) (ADR-206 §5): a leaf is judged after the walk by one owner chosen from
    all that reached it; a compiler target's schema that a model program also cites is still a
    pinned artifact of the rule owner, whatever the visit order."""
    world = full_programs
    journey = journey_program()
    target = target_of(journey, world.budget_ref)
    shared = replace(target, input_schema_ref=copy.deepcopy(INPUT_SCHEMA))
    world.targets.add(compiler_ref(), shared, tenant=world.tenant)
    model = dict(world.model_program().head.ref)
    mapping = _model_gated(world, model)
    with pytest.raises(ProgramRefusal) as drafted:  # the draft judges its leaves too
        world.draft(mapping)
    assert (drafted.value.kind, drafted.value.code) == ("stale", "dependency_unpinned")
    world.base.artifacts.pin(world.tenant, INPUT_SCHEMA)
    request = _compile_request(world, mapping)
    assert world.compile(request).program.document()["input_schema_ref"] == INPUT_SCHEMA
    world.base.artifacts.unpin(world.tenant, INPUT_SCHEMA)
    refused = _refused(world, request)
    assert (refused.kind, refused.code) == ("stale", "dependency_unpinned")


class _CountingRefs(tuple):  # type: ignore[type-arg]
    iterations = 0

    def __iter__(self) -> Any:
        type(self).iterations += 1
        return super().__iter__()


def test_closure_holds_is_an_index_lookup() -> None:
    """Re-review nit (b) (ADR-206 §6): ``holds`` never scans the reached refs, and keeps the
    exact rule (a ``VersionRef`` on its four members)."""
    exact = artifact_ref("ArtifactDescriptor", "held")
    version = {k: exact[k] for k in ("kind", "id", "version", "digest")}
    refs = _CountingRefs([exact, artifact_ref("ArtifactDescriptor", "other")])
    closure = Closure(refs, {})
    before = _CountingRefs.iterations
    assert closure.holds(exact) and closure.holds(version)
    assert not closure.holds(exact | {"schema_version": "2"})
    assert not closure.holds(artifact_ref("ArtifactDescriptor", "absent"))
    assert _CountingRefs.iterations == before


def test_a_retired_package_is_not_current_however_it_is_reached(
    full_programs: ProgramsWorld,
) -> None:
    """ADR-206 §4: the reader judges a package itself (unretired), not only through a citing
    model program's availability."""
    world = full_programs
    knowledge = world.base.knowledge
    package = knowledge.packages.create(
        REALM, json.loads(json.dumps(knowledge.package_body())), tenant_id=world.tenant,
        actor="author", command_id=knowledge.command(), now=knowledge.tick(),
    )  # fmt: skip
    ref = dict(package.head.ref)
    assert _reader(world).body(ref, "/p") == package.head.document()
    knowledge.packages.retire(
        REALM, package.package_id, package.head.ref,
        [artifact_ref("DispositionBasis", "superseded")], tenant_id=world.tenant, actor="author",
        now=knowledge.tick(),
    )  # fmt: skip
    with pytest.raises(ProgramRefusal) as refused:
        _reader(world).body(ref, "/p")
    assert (refused.value.kind, refused.value.code) == ("stale", "dependency_not_current")
    other = ref | {"digest": "f" * 64}
    with pytest.raises(ProgramRefusal) as unresolved:
        _reader(world).body(other, "/p")
    assert unresolved.value.code == "dependency_unresolved"


# --- ADR-207: repair round 3 ------------------------------------------------------------------


def test_a_draft_over_a_withheld_proposal_is_forbidden(programs: ProgramsWorld) -> None:
    """Re-review 2 finding 1 (ADR-207 §1, probe ``test_p01``): ``draft_manifest`` asks the
    proposal's owner first, as every other path does, so it never reads a withheld record."""
    world = programs
    population = world.base.mapping_body()["scope"]["population_ref"]
    mapping = world.proposed_mapping()
    assert any(e["ref"]["kind"] == "MappingProposal" for e in world.draft(mapping)["entries"])
    world.base.references.drop(population, tenant=world.tenant)
    read: list[Any] = []
    resolve = world.mappings.resolve

    def counted(*args: Any, **kwargs: Any) -> Any:
        read.append(args)
        return resolve(*args, **kwargs)

    world.mappings.resolve = counted  # type: ignore[method-assign]
    try:
        with pytest.raises(ProgramRefusal) as refused:
            world.draft(mapping)
    finally:
        world.mappings.resolve = resolve  # type: ignore[method-assign]
    assert (refused.value.kind, refused.value.pointer) == ("forbidden", "/proposal_ref")
    assert read == []  # no proposal version was read
    world.base.references.add(population, tenant=world.tenant)
    assert world.draft(mapping)["entries"]


def test_a_declared_uncited_rule_reading_an_unmapped_selector_is_refused(
    full_programs: ProgramsWorld,
) -> None:
    """Re-review 2 finding 2 (ADR-207 §2, probe ``test_p02``): a program-level rule's selectors
    are compared with the proposal's ``unmapped_selectors`` exactly as an edge's rule is, so a
    program never emits from a field its reviewed proposal declares unmapped."""
    world = full_programs
    body = world.base.mapping_body()
    assert body["unmapped_selectors"] == ["physical_operating_state"]
    native = artifact_ref("ArtifactDescriptor", "predicate.source_operating_state")
    world.base.artifacts.pin(world.tenant, native)
    world.base.references.add_native(native, tenant=world.tenant)
    world.base.references.add(native, tenant=world.tenant)
    preserved = {"op": "preserve_native", "input": read("permit:/fields/physical_operating_state")}
    rule = _record_emission(world, _emission_body(
        world, predicate_ref=native, value_expression=preserved))  # fmt: skip
    mapping = world.proposed_mapping()
    refused = _refused(world, _compile_request(world, mapping, emissions=[rule]))
    assert (refused.kind, refused.code, refused.pointer) == (
        "invalid", "selector_mapped_and_unmapped", "/dependency_manifest_ref"
    )  # fmt: skip
    edge_body = copy.deepcopy(body)
    edge_body["edges"][0]["emission_rule_ref"] = rule
    with pytest.raises(ProposalRefusal) as edge:
        world.base.create_mapping(edge_body)
    assert edge.value.code == refused.code  # the same answer the edge's rule gets
    # the same rule over a field the proposal maps compiles
    kept = {"op": "preserve_native", "input": read("permit:/fields/status")}
    mapped = _record_emission(world, _emission_body(
        world, predicate_ref=native, value_expression=kept))  # fmt: skip
    assert world.compile(_compile_request(world, mapping, emissions=[mapped])).program


def _misconfigured(world: ProgramsWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    """After a compile: the compiler target's budget profile is no longer read by its owner."""
    world.base.artifacts.pin(world.tenant, world.budget_ref)
    monkeypatch.setattr(
        compiler_module, "CONFIGURATION_KINDS", compiler_module.CONFIGURATION_KINDS - {BUDGET_KIND}
    )


def test_a_misconfigured_target_is_unjudged_on_reads_and_at_the_seam(
    programs: ProgramsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review 2 finding 3 (ADR-207 §3): a compiled program whose target is now misconfigured
    is never served as stale: the reads see it unjudged with the compile's own code and the
    seam answers ``unavailable``."""
    world = programs
    compiled = world.compile(_compile_request(world, world.proposed_mapping()))
    _misconfigured(world, monkeypatch)
    state = world.programs.state(REALM, compiled, world.now())
    assert (state.stale, state.unknown, state.withheld, state.misconfigured) == (
        None, True, None, "budget_profile_unread"
    )  # fmt: skip
    with pytest.raises(RuntimeRefusal) as seam:
        world.programs.program(REALM, world.tenant, compiled.program.ref)
    assert (seam.value.kind, seam.value.code) == ("unavailable", "budget_profile_unread")
