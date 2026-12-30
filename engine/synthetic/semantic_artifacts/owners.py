"""The existing owners' static rules, asked over the journey's semantic bodies.

Every leg runs an owner's own public check on the exact body, with what the owner would read
answered from the journey (``answers``), and reports the owner's refusal by its own code at the
body's place in the journey:

* ``engine.semantic_rules`` for the semantic rules and the imported operator registry;
* ``engine.semantic_knowledge`` for the source profiles over their evidence views;
* ``engine.semantic_proposals`` for the joinability proposals, the approved joins and the mapping
  with every emission rule the program declares;
* ``engine.semantic_programs`` for the emission rules, the closure manifest, the walk from the
  program's roots, the program those inputs compile to and the compile record;
* ``engine.task_configuration`` for the task policy and its budget.

Where an owner refuses the first thing it meets, the leg reports it and asks again: over a private
copy that repairs only the refused manifest member, or past the one refused reference. So a pinned
source conflict never hides a later one. The repaired copy is dropped; no body changes.

The owners' judgements that need a transaction, a clock or an appointment (whether an activation
is eligible now) are never asked here: ``checks`` holds the relations the bodies must have for
them, and the execution oracle adapter owes the act (D-DATA00J1-1).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from functools import partial
from typing import Any, Final, cast

from engine.codec import typed_problems
from engine.ontology import OntologyRegistry
from engine.semantic_knowledge import KnowledgeRefusal, SourceProfiles
from engine.semantic_programs import (
    Closure,
    CompilerTarget,
    EmissionRuleRegistry,
    ManifestIndex,
    ProgramRefusal,
    approved_joins,
    check_manifest,
    closure_is_stochastic,
    compile_record_body,
    compile_roots,
    project_program,
    walk_closure,
)
from engine.semantic_proposals import JoinContracts, MappingProposals, ProposalRefusal
from engine.semantic_rules import RuleRefusal, plain
from engine.synthetic import REALM
from engine.synthetic.execution_journey import JourneyProblem, guarded, utc_instant
from engine.task_configuration import ConfigurationRefusal

from .answers import (
    AUTHOR,
    TENANT,
    JourneyAnswers,
    JourneyConfigurations,
    JourneyJoins,
    JourneyProfiles,
    JourneyResolver,
    JourneyRules,
)
from .bodies import Body, HeldBody, JourneyBodies, references

REFUSALS: Final = (
    ConfigurationRefusal, KnowledgeRefusal, ProgramRefusal, ProposalRefusal, RuleRefusal,
)  # fmt: skip
OPERATION: Final = "synthetic-journey-check"
# The walk's bound: far above the 74 entries the journey's manifest holds.
MAX_CLOSURE: Final = 10_000


class _Owners:
    """The owners over one selection, every one judging at the activation's own instant."""

    def __init__(self, bodies: JourneyBodies) -> None:
        self.bodies = bodies
        self.at: datetime = utc_instant(bodies.only("ActivationBinding").body["effective_at"])
        self.answers = JourneyAnswers(bodies)
        self.rules = JourneyRules(self.answers, self.at)
        self.profiles = JourneyProfiles(self.answers, self.at)
        self.resolver = JourneyResolver(
            self.rules, self.profiles, self.answers, self.answers, ontology=OntologyRegistry()
        )
        self.resolver.refused = []
        self.joins = JourneyJoins(self.resolver, self.answers, self.at)


def _ask(
    check: str, held: HeldBody, judge: Callable[..., object], *args: Any, **named: Any
) -> list[JourneyProblem]:
    """The refusal of ``held`` by the owner's ``judge``, by its code, or nothing."""
    try:
        judge(*args, **named)
    except REFUSALS as refusal:
        return [JourneyProblem(check, held.pointer + (refusal.pointer or ""), refusal.code)]
    return []


def _command(o: _Owners, held: HeldBody) -> dict[str, Any]:
    """Under what an owner's throwaway registry records ``held`` while it checks it."""
    return {"tenant_id": TENANT, "actor": AUTHOR, "command_id": held.id, "now": o.at}


def rule_problems(o: _Owners) -> list[JourneyProblem]:
    found = []
    for held in o.bodies:
        if held.kind in ("SemanticRule", "OperatorRegistryVersion"):
            found += _ask(
                "owner:semantic_rules", held, o.rules.create, REALM, held.kind, plain(held.body),
                operation_id=OPERATION, **_command(o, held),
            )  # fmt: skip
    return found


def emission_problems(o: _Owners) -> list[JourneyProblem]:
    create = EmissionRuleRegistry(o.rules).create
    found = []
    for held in o.bodies.of_kind("EmissionRule"):
        body, command = plain(held.body), _command(o, held)
        found += _ask("owner:emission_rules", held, create, REALM, body, **command)
    return found


def profile_problems(o: _Owners) -> list[JourneyProblem]:
    book = cast(Any, o.answers)
    create = SourceProfiles(o.answers, book, references=o.answers, clock=lambda: o.at).create
    found = []
    for held in o.bodies.of_kind("SemanticMappingProfile"):
        body, command = plain(held.body), _command(o, held)
        found += _ask("owner:source_profiles", held, create, REALM, body, **command)
    return found


def joinability_problems(o: _Owners) -> list[JourneyProblem]:
    """Each proposal's own rules, then whether every source profile it rests on is reviewed."""
    check = "owner:joinability"
    found = []
    for held in o.bodies.of_kind("JoinabilityProposal"):
        found += _ask(check, held, o.joins.check, REALM, TENANT, held.body, o.at)
        for i, ref in enumerate(held.body["source_profile_refs"]):
            at = f"/source_profile_refs/{i}"
            if not o.resolver.reviewed(REALM, ref, at):
                detail = f"profile_not_reviewed: {ref['id']}"
                found.append(JourneyProblem(check, held.pointer + at, detail))
    return found


def contract_problems(o: _Owners) -> list[JourneyProblem]:
    """Each approved join against its proposal and its review, one contract to an approval."""
    record = JoinContracts(o.joins).record
    found = []
    for held in o.bodies.of_kind("ApprovedJoinContract"):
        body, command = plain(held.body), _command(o, held)
        found += _ask("owner:join_contracts", held, record, REALM, body, **command)
    return found


def mapping_problems(o: _Owners) -> list[JourneyProblem]:
    """The mapping's own rules, then every emission rule the program declares."""
    check, book = "owner:mapping", cast(Any, o.answers)
    mappings = MappingProposals(o.resolver, o.joins, book, emissions=o.answers, clock=lambda: o.at)
    held, program = o.bodies.only("MappingProposal"), o.bodies.only("SemanticProgram")
    o.resolver.refused = []
    judged = _ask(check, held, mappings.check, REALM, TENANT, held.body, o.at)
    found = [
        JourneyProblem(check, f"{held.pointer}{pointer}", f"{refusal.code}: {name}")
        for pointer, name, refusal in o.resolver.refused
    ]
    found += judged
    for i, ref in enumerate(program.body["emission_rule_refs"]):
        found += _ask(
            check, program, mappings.program_emission, REALM, TENANT, ref, held.body,
            f"/emission_rule_refs/{i}",
        )  # fmt: skip
    return found


def policy_problems(o: _Owners) -> list[JourneyProblem]:
    """The task policy over its budget; a policy that allows no model asks neither a processor
    authority nor a retrieval package, so none is given."""
    none = cast(Any, None)
    held = o.bodies.only("TaskPolicyVersion")
    create = JourneyConfigurations(o.answers, none, o.answers, none).create
    return _ask(
        "owner:task_policy", held, create, REALM, held.kind, plain(held.body),
        operation_id=OPERATION, **_command(o, held),
    )  # fmt: skip


# --- the closure, the program and the compile record --------------------------------------


class _Reader:
    """The walk's reader: a descriptor (or the other producer's document) is a leaf."""

    def __init__(self, answers: JourneyAnswers) -> None:
        self._answers = answers

    def body(self, ref: Mapping[str, Any], pointer: str) -> Body | None:
        found = self._answers.bodies.find(plain(ref))
        return None if found is None or found.kind == "ArtifactDescriptor" else found.body

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        if not self._answers.holds(plain(ref)):
            raise ProgramRefusal("invalid", "leaf_unresolved", pointer)


def _repair(manifest: dict[str, Any], refusal: ProgramRefusal, bodies: JourneyBodies) -> str | None:
    """Set right, in the private copy, the one entry member the owner refused: the definition an
    entry names, or what its body cites and it leaves out. What was wrong, or ``None`` when there
    is nothing to repair."""
    parts = (refusal.pointer or "").split("/")
    if len(parts) != 4 or parts[1] != "entries":
        return None
    entry = manifest["entries"][int(parts[2])]
    if refusal.code == "manifest_schema_def_mismatch":
        stated, entry["schema_def"] = entry["schema_def"], entry["ref"]["kind"]
        return f"{entry['ref']['id']} as {stated}"
    held = bodies.find(entry["ref"])
    if refusal.code != "manifest_requires_incomplete" or held is None:
        return None
    missing: list[Any] = []
    for _, ref in references(held.body, ""):
        if ref not in entry["requires"] and ref not in missing:
            missing.append(plain(ref))
    entry["requires"] = [*entry["requires"], *missing]
    names = ", ".join(str(ref["id"]) for ref in missing)
    return f"{entry['ref']['id']} without {names}" if missing else None


def _until_accepted[Answer](
    o: _Owners, held: HeldBody, manifest: dict[str, Any], ask: Callable[[], Answer]
) -> tuple[list[JourneyProblem], Answer | None]:
    """The owner's refusals of the manifest one after the other, each repaired in the copy before
    asking again, and its answer once nothing repairable is left. Each entry has two repairable
    members, so the loop ends."""
    found: list[JourneyProblem] = []
    for _ in range(2 * len(manifest["entries"]) + 1):
        try:
            return found, ask()
        except ProgramRefusal as refusal:
            wrong = _repair(manifest, refusal, o.bodies)
            detail = refusal.code if wrong is None else f"{refusal.code}: {wrong}"
            at = held.pointer + (refusal.pointer or "")
            found.append(JourneyProblem("owner:closure", at, detail))
            if wrong is None:
                return found, None
    return found, None


def program_problems(o: _Owners) -> list[JourneyProblem]:
    """The manifest, the walk from the program's own roots, the program they compile to and the
    compile record, each by the program owner's functions."""
    held, program = o.bodies.only("DependencyManifest"), o.bodies.only("SemanticProgram")
    body = program.body
    manifest = plain(held.body)
    found, _ = _until_accepted(o, held, manifest, lambda: check_manifest(manifest))
    request = {
        "proposal_ref": body["mapping_proposal_ref"],
        "compiler_ref": body["compiler_ref"],
        "operator_registry_ref": body["operator_registry_ref"],
        "dependency_manifest_ref": body["dependency_manifest_ref"],
    }
    target = CompilerTarget(
        body["runtime_ref"], body["transform_library_ref"], body["input_schema_ref"],
        body["output_schema_ref"], body["budget_profile_ref"],
    )  # fmt: skip
    reader = _Reader(o.answers)

    def walk() -> Closure:
        index = ManifestIndex.of(manifest)
        roots = compile_roots(
            request, target, index.of_kind("EmissionRule"), index.of_kind("ApprovedJoinContract")
        )
        return walk_closure(roots, index, reader, limit=MAX_CLOSURE)

    refused, closure = _until_accepted(o, held, manifest, walk)
    found += refused
    if closure is not None:
        found += _projection_problems(o, program, request, target, manifest, closure)
    found += _compile_problems(o, program, request)
    return found


def _projection_problems(
    o: _Owners,
    program: HeldBody,
    request: Mapping[str, Any],
    target: CompilerTarget,
    manifest: Mapping[str, Any],
    closure: Closure,
) -> list[JourneyProblem]:
    check, mapping = "owner:program", o.bodies.only("MappingProposal").body
    try:
        projected = project_program(
            request, mapping, target, ManifestIndex.of(manifest), closure,
            approved_joins(mapping, closure), deterministic=not closure_is_stochastic(closure),
        )  # fmt: skip
    except ProgramRefusal as refusal:
        return [JourneyProblem(check, program.pointer + (refusal.pointer or ""), refusal.code)]
    return _differences(check, program, projected)


def _compile_problems(
    o: _Owners, program: HeldBody, request: Mapping[str, Any]
) -> list[JourneyProblem]:
    held = o.bodies.only("CompileRecord")
    compiled_at = utc_instant(held.body["compiled_at"])
    return _differences(
        "owner:compile_record", held, compile_record_body(request, program.ref, compiled_at)
    )


def _differences(check: str, held: HeldBody, expected: Mapping[str, Any]) -> list[JourneyProblem]:
    """Every member of ``held`` that is not what the owner makes of its inputs."""
    stated = {k: v for k, v in held.body.items() if k != "artifact"}
    names = [*expected, *(k for k in stated if k not in expected)]
    return [
        JourneyProblem(check, f"{held.pointer}/{name}", "not what the owner makes of its inputs")
        for name in names
        if name not in stated
        or name not in expected
        or typed_problems(plain(expected[name]), plain(stated[name]))
    ]


LEGS: Final[tuple[tuple[str, Callable[[_Owners], list[JourneyProblem]]], ...]] = (
    ("owner:semantic_rules", rule_problems),
    ("owner:emission_rules", emission_problems),
    ("owner:source_profiles", profile_problems),
    ("owner:joinability", joinability_problems),
    ("owner:join_contracts", contract_problems),
    ("owner:mapping", mapping_problems),
    ("owner:task_policy", policy_problems),
    ("owner:closure", program_problems),
)


def owner_problems(bodies: JourneyBodies) -> list[JourneyProblem]:
    """Every leg's refusals, in ``LEGS`` order; a body a leg cannot read is its problem."""
    owners: list[_Owners] = []

    def connect() -> list[JourneyProblem]:
        owners.append(_Owners(bodies))
        return []

    found = guarded("owner:instant", connect)
    for owner in owners:
        for check, leg in LEGS:
            found += guarded(check, partial(leg, owner))
    return found
