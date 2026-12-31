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
source conflict never hides a later one. The repaired copy is dropped; no body changes. After
``MAX_REPAIRS`` refusals the owner is asked no more, and that is a problem.

An owner's refusal is a problem of its leg wherever it is raised (``_run_leg``): it never leaves
this module, what the leg found before it is kept and the other legs still judge.

The owners' judgements that need a transaction, a clock or an appointment (whether an activation
is eligible now) are never asked here: ``checks`` holds the relations the bodies must have for
them, and the execution oracle adapter owes the act (D-DATA00J1-1).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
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
from engine.synthetic.execution_journey import JourneyProblem, utc_instant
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
Problems = Iterator[JourneyProblem]
# The walk's bound: far above the 74 entries the journey's manifest holds.
MAX_CLOSURE: Final = 10_000
# The refusals of one manifest repaired one by one (the journey's has 8): each repair asks the
# owner again from the first entry, so without a bound the work grows with the entries' square.
MAX_REPAIRS: Final = 32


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
) -> Problems:
    """The refusal of ``held`` by the owner's ``judge``, by its code, or nothing; a body the owner
    cannot read is a problem of that body, and the leg goes on."""
    try:
        judge(*args, **named)
    except REFUSALS as refusal:
        yield JourneyProblem(check, held.pointer + (refusal.pointer or ""), refusal.code)
    except Exception as exc:
        yield JourneyProblem(check, held.pointer, f"unevaluable: {type(exc).__name__}: {exc}")


def _command(o: _Owners, held: HeldBody) -> dict[str, Any]:
    """Under what an owner's throwaway registry records ``held`` while it checks it."""
    return {"tenant_id": TENANT, "actor": AUTHOR, "command_id": held.id, "now": o.at}


def rule_problems(o: _Owners) -> Problems:
    for held in o.bodies:
        if held.kind in ("SemanticRule", "OperatorRegistryVersion"):
            yield from _ask(
                "owner:semantic_rules", held, o.rules.create, REALM, held.kind, plain(held.body),
                operation_id=OPERATION, **_command(o, held),
            )  # fmt: skip


def emission_problems(o: _Owners) -> Problems:
    create = EmissionRuleRegistry(o.rules).create
    for held in o.bodies.of_kind("EmissionRule"):
        body, command = plain(held.body), _command(o, held)
        yield from _ask("owner:emission_rules", held, create, REALM, body, **command)


def profile_problems(o: _Owners) -> Problems:
    book = cast(Any, o.answers)
    create = SourceProfiles(o.answers, book, references=o.answers, clock=lambda: o.at).create
    for held in o.bodies.of_kind("SemanticMappingProfile"):
        body, command = plain(held.body), _command(o, held)
        yield from _ask("owner:source_profiles", held, create, REALM, body, **command)


def joinability_problems(o: _Owners) -> Problems:
    """Each proposal's own rules, then whether every source profile it rests on is reviewed."""
    check = "owner:joinability"

    def reviewed(ref: Mapping[str, Any], at: str) -> None:
        if not o.resolver.reviewed(REALM, ref, at):
            raise ProposalRefusal("invalid", f"profile_not_reviewed: {ref['id']}", at)

    for held in o.bodies.of_kind("JoinabilityProposal"):
        yield from _ask(check, held, o.joins.check, REALM, TENANT, held.body, o.at)
        for i, ref in enumerate(held.body["source_profile_refs"]):
            yield from _ask(check, held, reviewed, ref, f"/source_profile_refs/{i}")


def contract_problems(o: _Owners) -> Problems:
    """Each approved join against its proposal and its review, one contract to an approval."""
    record = JoinContracts(o.joins).record
    for held in o.bodies.of_kind("ApprovedJoinContract"):
        body, command = plain(held.body), _command(o, held)
        yield from _ask("owner:join_contracts", held, record, REALM, body, **command)


def mapping_problems(o: _Owners) -> Problems:
    """The mapping's own rules, then every emission rule the program declares."""
    check, book = "owner:mapping", cast(Any, o.answers)
    mappings = MappingProposals(o.resolver, o.joins, book, emissions=o.answers, clock=lambda: o.at)
    held, program = o.bodies.only("MappingProposal"), o.bodies.only("SemanticProgram")
    o.resolver.refused = []
    judged = list(_ask(check, held, mappings.check, REALM, TENANT, held.body, o.at))
    for pointer, name, refusal in o.resolver.refused:
        yield JourneyProblem(check, f"{held.pointer}{pointer}", f"{refusal.code}: {name}")
    yield from judged
    for i, ref in enumerate(program.body["emission_rule_refs"]):
        yield from _ask(
            check, program, mappings.program_emission, REALM, TENANT, ref, held.body,
            f"/emission_rule_refs/{i}",
        )  # fmt: skip


def policy_problems(o: _Owners) -> Problems:
    """The task policy over its budget; a policy that allows no model asks neither a processor
    authority nor a retrieval package, so none is given."""
    none = cast(Any, None)
    held = o.bodies.only("TaskPolicyVersion")
    create = JourneyConfigurations(o.answers, none, o.answers, none).create
    yield from _ask(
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


class _Asked[Answer]:
    """The owner's refusals of the manifest one after the other, each repaired in the copy before
    asking again, and its ``answer`` once nothing is refused."""

    def __init__(self, o: _Owners, held: HeldBody, manifest: dict[str, Any]) -> None:
        self._bodies, self._held, self._manifest = o.bodies, held, manifest
        self.answer: Answer | None = None

    def refusals(self, ask: Callable[[], Answer]) -> Problems:
        check, at = "owner:closure", self._held.pointer
        for _ in range(MAX_REPAIRS):
            try:
                self.answer = ask()
                return
            except ProgramRefusal as refusal:
                wrong = _repair(self._manifest, refusal, self._bodies)
                detail = refusal.code if wrong is None else f"{refusal.code}: {wrong}"
                yield JourneyProblem(check, at + (refusal.pointer or ""), detail)
                if wrong is None:
                    return
        yield JourneyProblem(check, at, f"refused {MAX_REPAIRS} times: not asked further")


def program_problems(o: _Owners) -> Problems:
    """The manifest, the walk from the program's own roots, the program they compile to and the
    compile record, each by the program owner's functions; then the same walk from every entry,
    so an entry the program does not reach states its body's citations as well."""
    held, program = o.bodies.only("DependencyManifest"), o.bodies.only("SemanticProgram")
    body = program.body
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
    yield from _compile_problems(o, program, request)
    manifest = plain(held.body)
    reader = _Reader(o.answers)

    def walk() -> Closure:
        index = ManifestIndex.of(manifest)
        roots = compile_roots(
            request, target, index.of_kind("EmissionRule"), index.of_kind("ApprovedJoinContract")
        )
        return walk_closure(roots, index, reader, limit=MAX_CLOSURE)

    def walk_every_entry() -> Closure:
        roots = [(f"/entries/{i}/ref", e["ref"]) for i, e in enumerate(manifest["entries"])]
        return walk_closure(roots, ManifestIndex.of(manifest), reader, limit=MAX_CLOSURE)

    yield from _Asked[None](o, held, manifest).refusals(lambda: check_manifest(manifest))
    reached = _Asked[Closure](o, held, manifest)
    yield from reached.refusals(walk)
    if reached.answer is not None:
        yield from _projection_problems(o, program, request, target, manifest, reached.answer)
        yield from _Asked[Closure](o, held, manifest).refusals(walk_every_entry)


def _projection_problems(
    o: _Owners,
    program: HeldBody,
    request: Mapping[str, Any],
    target: CompilerTarget,
    manifest: Mapping[str, Any],
    closure: Closure,
) -> Problems:
    check, mapping = "owner:program", o.bodies.only("MappingProposal").body

    def project() -> None:
        projected.append(project_program(
            request, mapping, target, ManifestIndex.of(manifest), closure,
            approved_joins(mapping, closure), deterministic=not closure_is_stochastic(closure),
        ))  # fmt: skip

    projected: list[Mapping[str, Any]] = []
    yield from _ask(check, program, project)
    for made in projected:
        yield from _differences(check, program, made)


def _compile_problems(o: _Owners, program: HeldBody, request: Mapping[str, Any]) -> Problems:
    held = o.bodies.only("CompileRecord")
    compiled_at = utc_instant(held.body["compiled_at"])
    made = compile_record_body(request, program.ref, compiled_at)
    yield from _differences("owner:compile_record", held, made)


def _differences(check: str, held: HeldBody, expected: Mapping[str, Any]) -> Problems:
    """Every member of ``held`` that is not what the owner makes of its inputs."""
    stated = {k: v for k, v in held.body.items() if k != "artifact"}
    names = [*expected, *(k for k in stated if k not in expected)]
    for name in names:
        if (
            name not in stated
            or name not in expected
            or typed_problems(plain(expected[name]), plain(stated[name]))
        ):
            yield JourneyProblem(
                check, f"{held.pointer}/{name}", "not what the owner makes of its inputs"
            )


LEGS: Final[tuple[tuple[str, Callable[[_Owners], Problems]], ...]] = (
    ("owner:semantic_rules", rule_problems),
    ("owner:emission_rules", emission_problems),
    ("owner:source_profiles", profile_problems),
    ("owner:joinability", joinability_problems),
    ("owner:join_contracts", contract_problems),
    ("owner:mapping", mapping_problems),
    ("owner:task_policy", policy_problems),
    ("owner:closure", program_problems),
)


def _run_leg(check: str, leg: Callable[[], Problems]) -> list[JourneyProblem]:
    """What the leg reports, up to a body it (or the owner it asks) cannot read: that is its last
    problem, whatever the owner raised, never an exception and never a pass."""
    found: list[JourneyProblem] = []
    try:
        for problem in leg():
            found.append(problem)
    except Exception as exc:  # an owner may refuse or fail outside the calls a leg expects
        found.append(JourneyProblem(check, "", f"unevaluable: {type(exc).__name__}: {exc}"))
    return found


def owner_problems(bodies: JourneyBodies) -> list[JourneyProblem]:
    """Every leg's refusals, in ``LEGS`` order; a body a leg cannot read is its problem."""
    owners: list[_Owners] = []

    def connect() -> Problems:
        owners.append(_Owners(bodies))
        yield from ()

    found = _run_leg("owner:instant", connect)
    for owner in owners:
        for check, leg in LEGS:
            found += _run_leg(check, partial(leg, owner))
    return found
