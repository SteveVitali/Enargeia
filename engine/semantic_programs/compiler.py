"""The closed IR compiler: one current mapping proposal and one pinned manifest into one
interpreted C202 ``SemanticProgram`` (``interpreted_ir_v1``, the sole executed format).

``Compiler.prepare`` judges, in order (each refusal is typed and records nothing):

1. the E201 ``CompileRequest``: exactly its four exact C202 ``ArtifactRef`` members;
2. the manifest: a pinned ``DependencyManifest`` of the tenant named exactly;
3. the proposal: the tenant's ``MappingProposal`` version named exactly, still its head, in a
   compilable lifecycle (``proposed`` or ``reviewed``) and current now by exactly the checks its
   review makes (the mapping proposal owner's ``current_use``: profile, view, ontology, targets,
   every rule and emission rule, every expression and seam citation);
4. the operator registry version: recorded by the one rule owner, named exactly, current;
5. the compiler identity: its pinned ``CompilerTarget`` (runtime, transform library, input and
   output schemas, budget profile), never a client value;
6. the exact transitive closure (``walk_closure``) from the proposal, registry, compiler and its
   targets and every emission rule, approved join contract and model program the manifest pins:
   each reached reference an exact manifest entry, each readable body read and judged current by
   its own owner (mapping and joinability proposals, join contracts, rules, transforms and
   registries, emission rules, profiles and evidence views), each leaf a pinned artifact of the
   rule owner's ``PinnedArtifacts`` seam (or an active ontology version, or a decision the one
   review-decision book holds exactly);
7. the joins: every approved join contract the manifest pins approves one of the proposal's
   joinability proposals, and every one of them has an approved contract (join, grain, scope);
8. the IR: every edge's source expression and condition rules, and every emitting rule's
   expressions, bound by the one interpreter over the exact registry version (closed types,
   total resolution, bounded operations, no hidden code);
9. determinism: the program is deterministic exactly when no model program and no model
   operator is anywhere in the closure.

The program is a projection of the proposal (its profile, ontology refs and edges verbatim) plus
the compiler's pinned targets and the closure's emission rules, approved joins and model programs
in manifest order. Preservation of native values and the refusal of unsupported narrowing are the
proposal owner's checks (step 3) and the interpreter's at run time; nothing here weakens them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, NoReturn

from engine.interpreter import (
    Interpreter,
    PinnedInputs,
    RecordedRules,
    RuntimeRefusal,
    StepBudget,
)
from engine.semantic_proposals import JoinContracts, MappingProposals, ProposalRefusal
from engine.semantic_rules import MODEL_OPERATORS, RuleRefusal, plain, same

from .closure import (
    Closure,
    ManifestIndex,
    draft_closure,
    exact_key,
    is_artifact_ref,
    walk_closure,
)
from .emissions import EmissionRuleRegistry
from .manifests import DependencyManifests
from .records import CompilerTarget, CompilerTargets, ProgramRefusal, Recorded, RefusalKind
from .vocabulary import (
    COMPILABLE,
    COMPILE_REQUEST_MEMBERS,
    COMPILE_STEPS,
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
    ``unavailable``; anything else means the dependency is not current (``stale``)."""
    kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "stale"
    raise ProgramRefusal(kind, refusal.code, pointer or refusal.pointer) from None


def _from_rule(refusal: RuleRefusal, pointer: str | None = None) -> NoReturn:
    kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "stale"
    raise ProgramRefusal(kind, refusal.code, pointer or refusal.pointer) from None


def decode_request(raw: Any) -> dict[str, dict[str, Any]]:
    """The E201 ``CompileRequest``: exactly its four members, each an exact C202 ``ArtifactRef``
    (``invalid compile_request_shape`` at the first failing member)."""
    if not isinstance(raw, Mapping) or set(raw) != set(COMPILE_REQUEST_MEMBERS):
        raise ProgramRefusal("invalid", "compile_request_shape", "/")
    for name in COMPILE_REQUEST_MEMBERS:
        if not is_artifact_ref(raw[name]):
            raise ProgramRefusal("invalid", "compile_request_shape", f"/{name}")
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


def project_program(
    request: Mapping[str, Mapping[str, Any]],
    proposal: Mapping[str, Any],
    target: CompilerTarget,
    index: ManifestIndex,
    joins: Sequence[Mapping[str, Any]],
    *,
    deterministic: bool,
) -> dict[str, Any]:
    """The program a judged compile records (its ``artifact`` is sealed by the registry): the
    proposal's profile, ontology refs and edges verbatim, the compiler's pinned targets, the
    manifest's emission rules and model programs and the approved joins, in manifest order."""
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
        "model_program_refs": index.of_kind(MODEL_PROGRAM_KIND),
        "budget_profile_ref": target.budget_profile_ref,
        "emission_rule_refs": index.of_kind(EMISSION_KIND),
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
    emissions: Sequence[Mapping[str, Any]],
    contracts: Sequence[Mapping[str, Any]],
    models: Sequence[Mapping[str, Any]],
) -> list[tuple[str, Mapping[str, Any]]]:
    """Where a compile's closure starts: the proposal, registry, compiler and its targets, then
    the emission rules, approved join contracts and model programs the program declares."""
    pinned = "/dependency_manifest_ref"
    return [
        ("/proposal_ref", request["proposal_ref"]),
        ("/operator_registry_ref", request["operator_registry_ref"]),
        ("/compiler_ref", request["compiler_ref"]),
        *(("/compiler_ref", ref) for _, ref in target.refs()),
        *((pinned, ref) for ref in emissions),
        *((pinned, ref) for ref in contracts),
        *((pinned, ref) for ref in models),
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


class _OwnerReader:
    """The compiler's ``ClosureReader``: every body through its own landed owner."""

    def __init__(self, compiler: Compiler, realm: str, tenant_id: str, now: datetime) -> None:
        self._c, self._realm, self._tenant, self._now = compiler, realm, tenant_id, now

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
            return c.rule_body(realm, tenant, ref, pointer)
        if kind == EMISSION_KIND:
            emission = c.emissions.resolve(realm, ref, tenant_id=tenant)
            if emission is None:
                return self._unresolved(pointer)
            document = emission.document()
            c.emissions.check(realm, tenant, document)
            return document
        return None

    @staticmethod
    def _unresolved(pointer: str) -> NoReturn:
        raise ProgramRefusal("stale", "dependency_unresolved", pointer)

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        c = self._c
        if ref["kind"] == MAPPING_KIND:  # a mapping the owner no longer holds exactly
            self._unresolved(pointer)
        if ref["kind"] == REVIEW_KIND:  # the one review-decision book holds it exactly
            book = c.mappings.book.decisions(self._realm, self._tenant)
            if not any(same(r.document["artifact"], ref) for r in book):
                self._unresolved(pointer)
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
    ) -> None:
        self.mappings = mappings
        self.rules = mappings.resolver.rules
        self.contracts = contracts
        self.emissions = emissions
        self.manifests = manifests
        self.targets = targets

    def rule_body(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], pointer: str
    ) -> dict[str, Any]:
        """A rule, transform or registry version named exactly and current now."""
        found = self.rules.resolve(realm, ref, tenant_id=tenant_id)
        if found is None:
            raise ProgramRefusal("stale", "dependency_unresolved", pointer)
        judged = self.rules.currentness(realm, found)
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
        self.rule_body(realm, tenant_id, registry_ref, "/operator_registry_ref")
        target = self._target(realm, tenant_id, request["compiler_ref"])
        index = ManifestIndex.of(manifest.document())
        roots = compile_roots(
            request,
            target,
            index.of_kind(EMISSION_KIND),
            index.of_kind(CONTRACT_KIND),
            index.of_kind(MODEL_PROGRAM_KIND),
        )
        reader = _OwnerReader(self, realm, tenant_id, now)
        closure = walk_closure(roots, index, reader, limit=COMPILE_STEPS)
        joins = approved_joins(proposal, closure)
        operators = self._bind(realm, tenant_id, registry_ref, proposal, closure)
        stochastic = bool(operators & set(MODEL_OPERATORS)) or closure_is_stochastic(closure)
        program = project_program(
            request, proposal, target, index, joins, deterministic=not stochastic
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
        ``DependencyManifests.pin``. The edges' own emission rules are reached through the
        proposal; ``emission_rule_refs``/``contract_refs``/``model_program_refs`` add the rest
        the program is to declare."""
        request = {
            "proposal_ref": plain(proposal_ref),
            "compiler_ref": plain(compiler_ref),
            "operator_registry_ref": plain(operator_registry_ref),
            "dependency_manifest_ref": plain(proposal_ref),  # not read by ``compile_roots``
        }
        target = self._target(realm, tenant_id, request["compiler_ref"])
        roots = compile_roots(
            request,
            target,
            [plain(r) for r in emission_rule_refs],
            [plain(r) for r in contract_refs],
            [plain(r) for r in model_program_refs],
        )
        reader = _OwnerReader(self, realm, tenant_id, now)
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
    ) -> frozenset[str]:
        """Bind every edge's IR and every emitting rule's expressions over the exact registry
        (step 8); the operators every binding uses."""
        interpreter = Interpreter(
            RecordedRules(self.rules, realm, tenant_id),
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
            for ref in closure.kinds(EMISSION_KIND):
                action = closure.bodies[exact_key(ref)]["action"]
                for member in _EMITTING.get(action["op"], ()):
                    used |= interpreter.bind(plain(action[member]), f"/action/{member}").operators
        except RuntimeRefusal as refusal:
            kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "invalid"
            raise ProgramRefusal(kind, refusal.code, "/proposal_ref") from None
        return frozenset(used)
