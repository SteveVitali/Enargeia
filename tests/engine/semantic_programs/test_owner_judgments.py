"""SEM02B repair round 1 (ADR-204): withheld uses stay forbidden, task inputs are judged by their
sole owner, only the emission rules and model programs the closure cites enter a program, the
manifest states the whole closure (C201 refs, D202 VersionRefs, roles), a compile's rule
judgments share one walk, the request is schema-validated, and each check has a test that fails
when it is removed."""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal
from engine.semantic_programs import (
    Closure,
    ManifestIndex,
    ProgramRefusal,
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
from engine.task_configuration import BUDGET_KIND, POLICY_KIND
from tests.support.bounded_process import bounded
from tests.support.interpreter import MODEL_REFS, literal
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import ProgramsWorld
from tests.support.semantic_rules import artifact_ref, condition, read
from tests.support.task_configuration import POPULATION, budget_body, policy_body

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
    assert (refused.kind, refused.code) == ("invalid", "budget_profile_unread")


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


# --- W3: only the emission rules an edge cites ------------------------------------------------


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


def test_an_uncited_emission_rule_is_ignored(full_programs: ProgramsWorld) -> None:
    """Review MINOR-2 / audit F1: a rule no edge cites (here one narrowing the broad edge's
    target with a derived, model-classified value) is never bound, declared or stochastic."""
    world = full_programs
    edge = world.base.mapping_body()["edges"][0]
    narrowing = _record_emission(world, _emission_body(
        world, predicate_ref=copy.deepcopy(edge["target_predicate_ref"]),
        value_expression=_model_node(),
    ))  # fmt: skip
    mapping = world.proposed_mapping()
    plain = world.compile(_compile_request(world, mapping)).program.document()
    widened_request = _compile_request(world, mapping, emissions=[narrowing])
    widened = world.compile(widened_request).program.document()
    keep = [k for k in plain if k not in ("artifact", "dependency_manifest_ref")]
    assert {k: plain[k] for k in keep} == {k: widened[k] for k in keep}
    assert narrowing not in widened["emission_rule_refs"] and widened["deterministic"] is True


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
    monkeypatch.setattr(programs.mappings.resolver, "active_ontology", lambda realm, ref: False)
    with pytest.raises(ProgramRefusal) as refused:
        reader.leaf(dict(ontology), "/x")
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
