"""The closed IR compiler: one current mapping proposal and one pinned manifest into one
interpreted C202 ``SemanticProgram`` (``interpreted_ir_v1``, the sole executed format).

``Compiler.prepare`` judges, in order (each refusal is typed and records nothing):

1. the E201 ``CompileRequest``: exactly its four exact C202 ``ArtifactRef`` members;
2. the manifest: a pinned ``DependencyManifest`` of the tenant named exactly;
3. the proposal: the tenant's ``MappingProposal`` version named exactly, still its head, in a
   compilable lifecycle (``proposed`` or ``reviewed``) and current now by exactly the checks its
   review makes (the mapping proposal owner's ``current_use``: profile, view, ontology, targets,
   every rule and every edge's emission rule with its narrowing, native-value and role checks,
   every expression and seam citation); a use the owner withholds is ``forbidden`` (403), never
   ``stale`` (ADR-204 §1);
4. the operator registry version: recorded by the one rule owner, named exactly, current;
5. the compiler identity: its pinned ``CompilerTarget`` (runtime, transform library, input and
   output schemas, budget profile), never a client value;
6. the exact transitive closure (``walk_closure``) from the proposal, registry, compiler and its
   targets and every approved join contract the manifest pins: each reached reference an exact
   manifest entry, each readable body read and judged current by its own owner (mapping and
   joinability proposals, join contracts, rules, transforms and registries, emission rules, profiles
   and evidence views, review decisions the one review-decision book holds exactly, and task
   policies, model programs and budget profiles through the sole task-configuration owner), each
   leaf a pinned artifact of the rule owner's ``PinnedArtifacts`` seam (or an active ontology
   version, or a citation of a task-configuration body its owner has just judged); a manifest
   ``EmissionRule`` no edge cites and a ``ModelProgramVersion`` the closure never reaches are
   ignored: never read, bound or declared, and never deciding determinism (ADR-204 §3), and the
   compiler's budget profile must have been read (``budget_profile_unread``); one
   ``CurrentnessWalk`` serves every rule judgment of a compile (linear in the closure);
7. the joins: every approved join contract the manifest pins approves one of the proposal's
   joinability proposals, and every one of them has an approved contract (join, grain, scope);
8. the IR: every edge's source expression and condition rules, and every emitting rule an edge
   cites, bound by the one interpreter over the exact registry version (closed types, total
   resolution, bounded operations, no hidden code);
9. determinism: the program is deterministic exactly when no model program and no model
   operator is anywhere in the closure.

The program is a projection of the proposal (its profile, ontology refs and edges verbatim) plus the
compiler's pinned targets, the emission rules its edges cite, the approved joins and the model
programs the closure reaches, in manifest order. Preservation of native values and the refusal of
unsupported narrowing are the proposal owner's checks (step 3) and the interpreter's at run time;
nothing here weakens them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, NoReturn

from engine.codec import escape
from engine.interpreter import (
    Interpreter,
    PinnedInputs,
    RecordedRules,
    RuntimeRefusal,
    StepBudget,
)
from engine.semantic_proposals import JoinContracts, MappingProposals, ProposalRefusal
from engine.semantic_rules import (
    MODEL_OPERATORS,
    CurrentnessWalk,
    RuleRefusal,
    decode_c202,
    plain,
    require_plain,
    same,
)
from engine.task_configuration import ConfigurationRefusal, TaskConfigurations

from .closure import (
    Closure,
    Key,
    ManifestIndex,
    cited_refs,
    draft_closure,
    exact_key,
    walk_closure,
)
from .emissions import EmissionRuleRegistry
from .manifests import DependencyManifests
from .records import CompilerTarget, CompilerTargets, ProgramRefusal, Recorded, RefusalKind
from .vocabulary import (
    BUDGET_KIND,
    COMPILABLE,
    COMPILE_REQUEST_MEMBERS,
    COMPILE_STEPS,
    CONFIGURATION_KINDS,
    CONTRACT_KIND,
    EMISSION_KIND,
    EXECUTION_MODE,
    JOIN_KIND,
    MAPPING_KIND,
    MODEL_PROGRAM_KIND,
    ONTOLOGY_VERSION_KIND,
    PROFILE_KIND,
    REGISTRY_KIND,
    REVIEW_KIND,
    RULE_KINDS,
    VIEW_KIND,
)

_EMITTING = {
    "emit_assertion": ("subject_expression", "value_expression"),
    "emit_native_relation": ("subject_expression", "target_expression"),
}


def _from_proposal(refusal: ProposalRefusal, pointer: str | None = None) -> NoReturn:
    """A proposal-owner refusal met while judging a dependency: unknown authority stays
    ``unavailable`` and a use the owner withholds stays ``forbidden`` (its reads answer 403: the
    compile never serves or rests on withheld content, ADR-204 §1); anything else means the
    dependency is not current (``stale``)."""
    kind: RefusalKind = refusal.kind if refusal.kind in ("unavailable", "forbidden") else "stale"
    raise ProgramRefusal(kind, refusal.code, pointer or refusal.pointer) from None


def _from_rule(refusal: RuleRefusal, pointer: str | None = None) -> NoReturn:
    kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "stale"
    raise ProgramRefusal(kind, refusal.code, pointer or refusal.pointer) from None


def decode_request(raw: Any) -> dict[str, dict[str, Any]]:
    """The E201 ``CompileRequest`` validated before anything is read (``invalid
    compile_request_shape`` at the first failing location): one closed object of exactly its four
    members (E201 is not a registered schema document, so its closed member set is checked here),
    each validated by the one validator against the C202 ``ArtifactRef`` definition E201 cites
    (``decode_c202``: plain JSON, ``minLength`` 1, the 64-hex digest; ADR-204 §6)."""
    try:
        require_plain(raw)
    except RuleRefusal as refusal:
        raise ProgramRefusal("invalid", "compile_request_shape", refusal.pointer or "/") from None
    if type(raw) is not dict:
        raise ProgramRefusal("invalid", "compile_request_shape", "/")
    members = list(raw)
    for name in members:
        if name not in COMPILE_REQUEST_MEMBERS:
            raise ProgramRefusal("invalid", "compile_request_shape", f"/{escape(str(name))}")
    for name in COMPILE_REQUEST_MEMBERS:
        if name not in raw:
            raise ProgramRefusal("invalid", "compile_request_shape", "/")
        try:
            decode_c202(raw[name], "ArtifactRef", "compile_request_shape")
        except RuleRefusal as refusal:
            at = "" if refusal.pointer in (None, "/") else str(refusal.pointer)
            raise ProgramRefusal("invalid", "compile_request_shape", f"/{name}{at}") from None
    return {name: plain(raw[name]) for name in COMPILE_REQUEST_MEMBERS}


def has_model_node(value: Any) -> bool:
    """Whether any expression node in ``value`` is a model operator (iterative)."""
    stack = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, Mapping):
            if node.get("op") in MODEL_OPERATORS:
                return True
            stack.extend(node.values())
        elif isinstance(node, (list, tuple)):
            stack.extend(node)
    return False


def approved_joins(proposal: Mapping[str, Any], closure: Closure) -> list[dict[str, Any]]:
    """The approved contracts the closure holds (manifest order), each approving one of the
    proposal's joinability proposals, every one of which is approved (module docstring, 7)."""
    wanted = {exact_key(r) for r in proposal["joinability_proposal_refs"]}
    approved: set[tuple[str, str, str, str, str]] = set()
    contracts = closure.kinds(CONTRACT_KIND)
    for ref in contracts:
        key = exact_key(closure.bodies[exact_key(ref)]["proposal_ref"])
        if key not in wanted:
            raise ProgramRefusal("invalid", "join_not_of_proposal", "/dependency_manifest_ref")
        approved.add(key)
    if wanted - approved:
        raise ProgramRefusal("invalid", "join_unapproved", "/proposal_ref")
    return [plain(r) for r in contracts]


def edge_emissions(proposal: Mapping[str, Any], index: ManifestIndex) -> list[dict[str, Any]]:
    """The emission rules the proposal's edges cite, in manifest order (each passed the mapping
    owner's narrowing, native-value and role checks for its edge, step 3)."""
    cited = {exact_key(edge["emission_rule_ref"]) for edge in proposal["edges"]}
    return [r for r in index.of_kind(EMISSION_KIND) if exact_key(r) in cited]


def project_program(
    request: Mapping[str, Mapping[str, Any]],
    proposal: Mapping[str, Any],
    target: CompilerTarget,
    index: ManifestIndex,
    closure: Closure,
    joins: Sequence[Mapping[str, Any]],
    *,
    deterministic: bool,
) -> dict[str, Any]:
    """The program a judged compile records (its ``artifact`` is sealed by the registry): the
    proposal's profile, ontology refs and edges verbatim, the compiler's pinned targets, the
    emission rules its edges cite, the model programs the closure reaches and the approved joins,
    in manifest order."""
    program = {
        "source_profile_ref": proposal["profile_ref"],
        "mapping_proposal_ref": request["proposal_ref"],
        "ontology_refs": proposal["ontology_refs"],
        "compiler_ref": request["compiler_ref"],
        "runtime_ref": target.runtime_ref,
        "transform_library_ref": target.transform_library_ref,
        "input_schema_ref": target.input_schema_ref,
        "output_schema_ref": target.output_schema_ref,
        "mapping_edges": proposal["edges"],
        "deterministic": deterministic,
        "model_program_refs": [r for r in index.of_kind(MODEL_PROGRAM_KIND) if closure.holds(r)],
        "budget_profile_ref": target.budget_profile_ref,
        "emission_rule_refs": edge_emissions(proposal, index),
        "execution_mode": EXECUTION_MODE,
        "dependency_manifest_ref": request["dependency_manifest_ref"],
        "approved_join_refs": list(joins),
        "operator_registry_ref": request["operator_registry_ref"],
    }
    body: dict[str, Any] = plain(program)
    return body


def compile_roots(
    request: Mapping[str, Mapping[str, Any]],
    target: CompilerTarget,
    contracts: Sequence[Mapping[str, Any]],
) -> list[tuple[str, Mapping[str, Any]]]:
    """Where a compile's closure starts: the proposal (its edges reach their emission rules),
    the registry, the compiler and its targets, then the approved join contracts the manifest
    pins. A model program enters only as something the closure cites (ADR-204 §3)."""
    pinned = "/dependency_manifest_ref"
    return [
        ("/proposal_ref", request["proposal_ref"]),
        ("/operator_registry_ref", request["operator_registry_ref"]),
        ("/compiler_ref", request["compiler_ref"]),
        *(("/compiler_ref", ref) for _, ref in target.refs()),
        *((pinned, ref) for ref in contracts),
    ]


def closure_is_stochastic(closure: Closure) -> bool:
    """Whether the closure holds a model program or a model node in any expression-bearing body
    (a registry version only describes its operators: it uses none)."""
    if closure.kinds(MODEL_PROGRAM_KIND):
        return True
    return any(has_model_node(b) for k, b in closure.bodies.items() if k[0] != REGISTRY_KIND)


@dataclass(frozen=True, slots=True)
class Prepared:
    """A judged compile: the unsealed program body, the closure it rests on and its inputs."""

    program: Mapping[str, Any] = field(repr=False)
    closure: Closure = field(repr=False)
    request: Mapping[str, Mapping[str, Any]] = field(repr=False)
    manifest: Recorded = field(repr=False)


def _from_configuration(refusal: ConfigurationRefusal, pointer: str) -> NoReturn:
    kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "stale"
    raise ProgramRefusal(kind, refusal.code, pointer) from None


class _OwnerReader:
    """The compiler's ``ClosureReader``: every body through its own landed owner, every rule
    judgment through the compile's one ``CurrentnessWalk``."""

    def __init__(
        self, compiler: Compiler, realm: str, tenant_id: str, now: datetime, walk: CurrentnessWalk
    ) -> None:
        self._c, self._realm, self._tenant, self._now = compiler, realm, tenant_id, now
        self._walk = walk
        # Citations of a task-configuration body its owner judged when the body was read.
        self._owner_judged: set[Key] = set()

    def body(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any] | None:
        c, realm, tenant = self._c, self._realm, self._tenant
        kind = ref["kind"]
        try:
            if kind == MAPPING_KIND:
                version = c.mappings.resolve(realm, ref, tenant_id=tenant)
                return None if version is None else version.document()
            if kind == JOIN_KIND:
                join = c.mappings.joins.resolve(realm, ref, tenant_id=tenant)
                if join is None:
                    return self._unresolved(pointer)
                document = join.document()
                c.mappings.joins.current_use(realm, tenant, document, self._now)
                return document
            if kind == CONTRACT_KIND:
                state = c.contracts.contract(realm, str(ref["id"]), tenant_id=tenant)
                if state is None or not same(state.head.ref, ref):
                    return self._unresolved(pointer)
                c.contracts.current_use(realm, tenant, state, self._now)
                return state.head.document()
            if kind == PROFILE_KIND:
                return c.mappings.resolver.profile(realm, tenant, ref, pointer).document()
            if kind == VIEW_KIND:
                found = c.mappings.resolver.view(realm, tenant, ref, self._now, pointer)
                return dict(found[0])
        except ProposalRefusal as refusal:
            _from_proposal(refusal, pointer)
        if kind in RULE_KINDS:
            return c.rule_body(realm, tenant, ref, pointer, self._walk)
        if kind == EMISSION_KIND:
            emission = c.emissions.resolve(realm, ref, tenant_id=tenant)
            if emission is None:
                return self._unresolved(pointer)
            document = emission.document()
            c.emissions.check(realm, tenant, document, walk=self._walk)
            return document
        if kind in CONFIGURATION_KINDS:
            return self._configuration(ref, pointer)
        if kind == REVIEW_KIND:  # the one review-decision book's exact decision, its body read
            book = c.mappings.book.decisions(realm, tenant)
            decisions = [r.body() for r in book if same(r.document["artifact"], ref)]
            if not decisions:
                return self._unresolved(pointer)
            return decisions[0]
        return None

    def _configuration(self, ref: Mapping[str, Any], pointer: str) -> dict[str, Any]:
        """A task policy, model program or budget profile read exactly through the sole
        task-configuration owner and judged current there now (ADR-204 §2): a budget profile
        decoded, exact and unexpired; a model program available (no revalidation, stale
        dependency or processor permission not current); a task policy version with no
        omission. Its citations are judged by that owner, so they need no pin."""
        owner, realm, tenant, now = self._c.configurations, self._realm, self._tenant, self._now
        kind = str(ref["kind"])
        try:
            if kind == BUDGET_KIND:
                document = owner.budget(realm, tenant, ref, now)
            else:
                found = owner.resolve(realm, kind, ref, tenant_id=tenant)
                if found is None:
                    self._unresolved(pointer)
                state, version = found
                if kind == MODEL_PROGRAM_KIND:
                    available, _ = owner.availability(realm, state, now, version)
                    if available == "unknown":
                        raise ProgramRefusal("unavailable", "current_authority_unknown", pointer)
                    if available != "available":
                        raise ProgramRefusal("stale", "dependency_not_current", pointer)
                else:  # a task policy version as recorded: judged as if it were the head
                    upto = [v.version for v in state.versions].index(version.version) + 1
                    if owner.policy_omissions(
                        realm, replace(state, versions=state.versions[:upto]), now
                    ):
                        raise ProgramRefusal("stale", "dependency_not_current", pointer)
                document = version.document()
        except ConfigurationRefusal as refusal:
            _from_configuration(refusal, pointer)
        self._owner_judged.update(exact_key(r) for _, r in cited_refs(document))
        return document

    @staticmethod
    def _unresolved(pointer: str) -> NoReturn:
        raise ProgramRefusal("stale", "dependency_unresolved", pointer)

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        c = self._c
        if ref["kind"] == MAPPING_KIND:  # a mapping the owner no longer holds exactly
            self._unresolved(pointer)
        if exact_key(ref) in self._owner_judged:  # judged by the task-configuration owner
            return
        if ref["kind"] == ONTOLOGY_VERSION_KIND:
            if not c.mappings.resolver.active_ontology(self._realm, ref):
                raise ProgramRefusal("stale", "dependency_not_current", pointer)
            return
        try:
            standing = c.rules.artifacts.standing(self._realm, self._tenant, "dependency", ref)
        except RuleRefusal as refusal:
            _from_rule(refusal, pointer)
        if standing == "absent":
            raise ProgramRefusal("stale", "dependency_unpinned", pointer)


class Compiler:
    """The compile judgment over the landed owners (module docstring)."""

    def __init__(
        self,
        mappings: MappingProposals,
        contracts: JoinContracts,
        emissions: EmissionRuleRegistry,
        manifests: DependencyManifests,
        targets: CompilerTargets,
        configurations: TaskConfigurations,
    ) -> None:
        self.mappings = mappings
        self.rules = mappings.resolver.rules
        self.contracts = contracts
        self.emissions = emissions
        self.manifests = manifests
        self.targets = targets
        self.configurations = configurations

    def rule_body(
        self,
        realm: str,
        tenant_id: str,
        ref: Mapping[str, Any],
        pointer: str,
        walk: CurrentnessWalk,
    ) -> dict[str, Any]:
        """A rule, transform or registry version named exactly and current now (judged through
        the compile's one ``walk``)."""
        found = self.rules.resolve(realm, ref, tenant_id=tenant_id)
        if found is None:
            raise ProgramRefusal("stale", "dependency_unresolved", pointer)
        try:
            judged = walk.currentness(found)
        except RuleRefusal as refusal:
            _from_rule(refusal, pointer)
        if judged.unknown:
            raise ProgramRefusal("unavailable", "current_authority_unknown", pointer)
        if judged.omissions or judged.disabled:
            raise ProgramRefusal("stale", "dependency_not_current", pointer)
        return found.document()

    def _manifest(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Recorded:
        found = self.manifests.resolve(realm, ref, tenant_id=tenant_id)
        if found is not None:
            return found
        if self.manifests.record(realm, str(ref["id"]), tenant_id=tenant_id) is not None:
            raise ProgramRefusal("stale", "manifest_not_exact", "/dependency_manifest_ref")
        raise ProgramRefusal("absent", "manifest_absent", "/dependency_manifest_ref")

    def _proposal(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> dict[str, Any]:
        at = "/proposal_ref"
        if ref["kind"] != MAPPING_KIND:
            raise ProgramRefusal("invalid", "proposal_wrong_kind", at)
        state = self.mappings.proposal(realm, str(ref["id"]), tenant_id=tenant_id)
        if state is None:
            raise ProgramRefusal("absent", "proposal_absent", at)
        if self.mappings.resolve(realm, ref, tenant_id=tenant_id) is None:
            raise ProgramRefusal("stale", "proposal_not_exact", at)
        if not same(state.head.ref, ref):
            raise ProgramRefusal("stale", "proposal_superseded", at)
        if state.lifecycle not in COMPILABLE:
            raise ProgramRefusal("conflict", "proposal_not_compilable", at)
        try:
            self.mappings.current_use(realm, tenant_id, state, now)
        except ProposalRefusal as refusal:
            _from_proposal(refusal, at)
        return state.head.document()

    def _target(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> CompilerTarget:
        target = self.targets.target(realm, tenant_id, ref)
        if target is None:
            raise ProgramRefusal("absent", "compiler_unknown", "/compiler_ref")
        return target

    def prepare(self, realm: str, tenant_id: str, raw: Any, now: datetime) -> Prepared:
        """Judge one compile (module docstring); the unsealed program it would record."""
        request = decode_request(raw)
        manifest = self._manifest(realm, tenant_id, request["dependency_manifest_ref"])
        proposal = self._proposal(realm, tenant_id, request["proposal_ref"], now)
        registry_ref = request["operator_registry_ref"]
        if registry_ref["kind"] != REGISTRY_KIND:
            raise ProgramRefusal("invalid", "registry_wrong_kind", "/operator_registry_ref")
        # One currentness walk for every rule judgment of this compile (a fresh one per
        # compile: a raise ends the compile, so a spent walk is never asked again).
        walk = self.rules.currentness_walk(realm, tenant_id=tenant_id)
        self.rule_body(realm, tenant_id, registry_ref, "/operator_registry_ref", walk)
        target = self._target(realm, tenant_id, request["compiler_ref"])
        index = ManifestIndex.of(manifest.document())
        roots = compile_roots(request, target, index.of_kind(CONTRACT_KIND))
        reader = _OwnerReader(self, realm, tenant_id, now, walk)
        closure = walk_closure(roots, index, reader, limit=COMPILE_STEPS)
        if exact_key(target.budget_profile_ref) not in closure.bodies:
            # ``bounded_ops`` rests on the budget profile its owner read (ADR-204 §2)
            raise ProgramRefusal("invalid", "budget_profile_unread", "/compiler_ref")
        joins = approved_joins(proposal, closure)
        emissions = edge_emissions(proposal, index)
        operators = self._bind(realm, tenant_id, registry_ref, proposal, closure, emissions, walk)
        stochastic = bool(operators & set(MODEL_OPERATORS)) or closure_is_stochastic(closure)
        program = project_program(
            request, proposal, target, index, closure, joins, deterministic=not stochastic
        )
        return Prepared(plain(program), closure, request, manifest)

    def draft_manifest(
        self,
        realm: str,
        tenant_id: str,
        *,
        proposal_ref: Mapping[str, Any],
        compiler_ref: Mapping[str, Any],
        operator_registry_ref: Mapping[str, Any],
        now: datetime,
        emission_rule_refs: Sequence[Mapping[str, Any]] = (),
        contract_refs: Sequence[Mapping[str, Any]] = (),
        model_program_refs: Sequence[Mapping[str, Any]] = (),
    ) -> dict[str, Any]:
        """A ``DependencyManifest`` draft of the closure a compile of ``proposal_ref`` would
        rest on now (``draft_closure`` over the same owners); pin it with
        ``DependencyManifests.pin``. The edges' own emission rules and every model program the
        closure cites are reached through the proposal; ``contract_refs`` adds the approved join
        contracts. ``emission_rule_refs``/``model_program_refs`` add further roots to the draft
        only: a compile ignores an emission rule no edge cites and a model program the closure
        never reaches (never read, bound or declared; ADR-204 §3)."""
        request = {
            "proposal_ref": plain(proposal_ref),
            "compiler_ref": plain(compiler_ref),
            "operator_registry_ref": plain(operator_registry_ref),
            "dependency_manifest_ref": plain(proposal_ref),  # not read by ``compile_roots``
        }
        target = self._target(realm, tenant_id, request["compiler_ref"])
        pinned = "/dependency_manifest_ref"
        roots = [
            *compile_roots(request, target, [plain(r) for r in contract_refs]),
            *((pinned, plain(r)) for r in emission_rule_refs),
            *((pinned, plain(r)) for r in model_program_refs),
        ]
        walk = self.rules.currentness_walk(realm, tenant_id=tenant_id)
        reader = _OwnerReader(self, realm, tenant_id, now, walk)
        return {
            "artifact": {"id": "draft", "version": "1", "kind": "DependencyManifest",
                         "schema_version": "1", "digest": "0" * 64},
            "entries": draft_closure(roots, reader, limit=COMPILE_STEPS),
            "resolution": "exact_digest_only_no_latest_or_network",
            "closure_complete": True,
            "cycles_allowed": False,
        }  # fmt: skip

    def _bind(
        self,
        realm: str,
        tenant_id: str,
        registry_ref: Mapping[str, Any],
        proposal: Mapping[str, Any],
        closure: Closure,
        emissions: Sequence[Mapping[str, Any]],
        walk: CurrentnessWalk,
    ) -> frozenset[str]:
        """Bind every edge's IR and the expressions of every emission rule an edge cites over
        the exact registry (step 8), every read judged through the compile's one ``walk``; the
        operators every binding uses."""
        interpreter = Interpreter(
            RecordedRules(self.rules, realm, tenant_id, walk=walk),
            plain(registry_ref),
            PinnedInputs(),
            StepBudget(COMPILE_STEPS, 0),
        )
        used: set[str] = set()
        try:
            for i, edge in enumerate(proposal["edges"]):
                at = f"/edges/{i}"
                source = interpreter.bind(edge["source_expression"], f"{at}/source_expression")
                used |= source.operators
                for j, ref in enumerate(edge["condition_rule_refs"]):
                    bound = interpreter.bind_condition(plain(ref), f"{at}/condition_rule_refs/{j}")
                    used |= bound.operators
            for ref in emissions:
                action = closure.bodies[exact_key(ref)]["action"]
                for member in _EMITTING.get(action["op"], ()):
                    used |= interpreter.bind(plain(action[member]), f"/action/{member}").operators
        except RuntimeRefusal as refusal:
            kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "invalid"
            raise ProgramRefusal(kind, refusal.code, "/proposal_ref") from None
        return frozenset(used)
