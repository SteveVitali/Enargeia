"""Builders of the compiler and IR registry tests.

``programs_world`` extends ``proposals_world`` (the landed owners over the pinned review journey)
with this ticket's owners: the journey's two ``EmissionRule`` bodies recorded through
``EmissionRuleRegistry`` (their refs replace the journey's in the rewrite table, and the mapping
proposal owner is rebuilt over that registry: the ``EmissionRules`` seam), the journey's
``operators-1`` registry recorded by the one rule owner, a ``DependencyManifests`` registry, the
fixture ``CompilerTargets`` (the journey's ``program-compiler_ref`` naming its runtime, transform
library, input and output schemas and the journey's ``fixture-budget`` body (expiring at ``FAR``)
sealed under the production ``logical-artifact/1`` identity by the sole task-configuration owner's
``seal``, the identity its ``budget`` read verifies), a ``TaskConfigurations`` over
``FixtureBudgets`` holding that budget for both tenants (plus
``FixtureReferences``/``FixtureProcessor`` admitting the task-configuration fixtures' schemas and
processor) and ``SemanticPrograms`` over a ``Compiler`` of them. ``model_program`` records a prompt
and model program version in that owner. ``draft`` declares every recorded emission rule by
default. ``compiled`` drafts, pins and compiles a proposal in one
step; every leaf the closure reaches is pinned in the rule owner's ``FixtureArtifacts``
(``pin_leaves``).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from engine.semantic_programs import (
    Compiled,
    Compiler,
    CompilerTarget,
    DependencyManifests,
    EmissionRuleRegistry,
    Recorded,
    SemanticPrograms,
    body_refs,
)
from engine.semantic_proposals import (
    JOIN_KIND,
    MAPPING_KIND,
    JoinContracts,
    JoinReviewTarget,
    MappingProposals,
    MappingReviewTarget,
    RecordState,
)
from engine.semantic_rules import REGISTRY_KIND
from engine.semantic_rules import Recorded as RuleRecord
from engine.task_configuration import (
    BUDGET_KIND,
    PROGRAM_KIND,
    PROMPT_KIND,
    TaskConfigurations,
)
from engine.task_configuration import RecordState as ConfigurationState
from engine.task_configuration import seal as configuration_seal

from .interpreter import (
    IDENTITY_PIPELINE,
    KEY_EPOCH_REF,
    KEY_NAMESPACE_REF,
    MODEL_OPERATORS,
    MODEL_REFS,
    PURE_OPERATORS,
    entry,
    interpreter_registry_body,
)
from .semantic_knowledge import AUTHOR, OTHER, REALM, TENANT
from .semantic_proposals import (
    EMISSION_INDEXES,
    ProposalsWorld,
    _rewrite,
    proposals_world,
    unshared,
)
from .semantic_rules import journey_instance, registry_body
from .source_catalog import CatalogProvider
from .task_configuration import (
    CHANGE_POLICY,
    FAR,
    INPUT_SCHEMA,
    PROCESSOR,
    RESULT_SCHEMA,
    FixtureBudgets,
    FixtureProcessor,
    FixtureReferences,
    program_body,
    prompt_body,
)

Doc = dict[str, Any]
PROGRAM_INDEX, COMPILE_INDEX, MANIFEST_INDEX = 53, 54, 52
BUDGET_INDEX = 30


def journey_program() -> Doc:
    return journey_instance(PROGRAM_INDEX)


def compiler_ref() -> Doc:
    ref: Doc = journey_program()["compiler_ref"]
    return ref


def target_of(
    program: Mapping[str, Any], budget: Mapping[str, Any] | None = None
) -> CompilerTarget:
    return CompilerTarget(
        copy.deepcopy(program["runtime_ref"]),
        copy.deepcopy(program["transform_library_ref"]),
        copy.deepcopy(program["input_schema_ref"]),
        copy.deepcopy(program["output_schema_ref"]),
        copy.deepcopy(dict(budget) if budget is not None else program["budget_profile_ref"]),
    )


def sealed_budget() -> Doc:
    """The journey's ``fixture-budget`` body under the production identity (module docstring)."""
    body = journey_instance(BUDGET_INDEX) | {"expires_at": FAR}  # unexpired at every test clock
    sealed: Doc = configuration_seal(body, "fixture-budget", "1", BUDGET_KIND)
    return sealed


@dataclass
class FixtureTargets:
    """The fixture ``CompilerTargets``: the pinned configuration of each compiler identity."""

    targets: dict[tuple[str, str], CompilerTarget] = field(default_factory=dict)
    unknown: bool = False

    def add(self, ref: Mapping[str, Any], target: CompilerTarget, *, tenant: str = TENANT) -> None:
        self.targets[(tenant, _key(ref))] = target

    def target(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> CompilerTarget | None:
        if self.unknown:
            from engine.semantic_programs import ProgramRefusal

            raise ProgramRefusal("unavailable", "compiler_authority_unknown")
        return self.targets.get((tenant_id, _key(ref)))


def _key(ref: Mapping[str, Any]) -> str:
    return "|".join(str(ref.get(n)) for n in ("kind", "id", "version", "digest", "schema_version"))


@dataclass
class ProgramsWorld:
    base: ProposalsWorld
    emissions: EmissionRuleRegistry
    manifests: DependencyManifests
    targets: FixtureTargets
    compiler: Compiler
    programs: SemanticPrograms
    registry: RuleRecord
    emission_refs: dict[str, Doc]
    configurations: TaskConfigurations
    budgets: FixtureBudgets
    task_references: FixtureReferences
    processor: FixtureProcessor
    budget_ref: Doc
    tenant: str = TENANT
    commands: int = 0

    @property
    def mappings(self) -> MappingProposals:
        return self.base.mappings

    @property
    def contracts(self) -> JoinContracts:
        return self.base.contracts

    def command(self) -> str:
        self.commands += 1
        return f"program-cmd-{self.commands}"

    def model_program(self, *, tenant: str | None = None, **changes: Any) -> ConfigurationState:
        """A prompt and a model program version recorded in the sole task-configuration owner
        (its processor permitted and its schemas admitted for ``tenant``)."""
        who = tenant or self.tenant
        prompt = self.configurations.create(
            REALM, PROMPT_KIND, prompt_body(), tenant_id=who, actor=AUTHOR,
            command_id=self.command(), operation_id="fixture", now=self.now(),
        )  # fmt: skip
        return self.configurations.create(
            REALM, PROGRAM_KIND, program_body(prompt.head.ref, **changes), tenant_id=who,
            actor=AUTHOR, command_id=self.command(), operation_id="fixture", now=self.now(),
        )  # fmt: skip

    def now(self) -> datetime:
        return self.base.tick()

    # --- proposals ------------------------------------------------------------------------

    def proposed_mapping(self, body: Any = None, *, tenant: str | None = None) -> RecordState:
        state = self.base.create_mapping(body, tenant=tenant)
        return self.base.propose(state, tenant=tenant)

    def approved_join(self) -> tuple[RecordState, RecordState]:
        """A recorded joinability proposal of the journey, its independent approval and the
        approved join contract over it."""
        join = self.base.create_join()
        decision = self.base.review(join)
        review = decision.document["artifact"]
        # the decision's own citations are leaves of a compile that binds the contract
        owned = ("SemanticReviewDecision", JOIN_KIND, MAPPING_KIND)
        pin_leaves(self.base, [r for _, r in body_refs(decision.body()) if r["kind"] not in owned])
        contract = self.contracts.record(
            REALM, self.base.contract_body(join, review), tenant_id=self.tenant,
            actor="contract-writer", command_id=self.command(), now=self.now(),
        )  # fmt: skip
        return join, contract

    def joined(self) -> tuple[RecordState, RecordState, Compiled]:
        """A proposed mapping over an approved join, compiled with the contract pinned."""
        join, contract = self.approved_join()
        mapping = self.proposed_mapping(self.base.mapping_body(join))
        compiled = self.compiled(mapping, contracts=[contract.head.ref])
        return mapping, contract, compiled

    # --- manifests ------------------------------------------------------------------------

    def request(self, mapping: RecordState, manifest: Mapping[str, Any]) -> Doc:
        return {
            "proposal_ref": dict(mapping.head.ref),
            "compiler_ref": compiler_ref(),
            "operator_registry_ref": dict(self.registry.ref),
            "dependency_manifest_ref": dict(manifest),
        }

    def draft(
        self,
        mapping: RecordState,
        *,
        tenant: str | None = None,
        emissions: Sequence[Mapping[str, Any]] | None = None,
        contracts: Sequence[Mapping[str, Any]] = (),
        models: Sequence[Mapping[str, Any]] = (),
    ) -> Doc:
        """The drafted manifest of ``mapping``; it declares every recorded emission rule unless
        ``emissions`` names them, as the journey ``program-1`` declares both of its rules
        (ADR-206 §2)."""
        if emissions is None:
            emissions = list(self.emission_refs.values())
        return self.compiler.draft_manifest(
            REALM,
            tenant or self.tenant,
            proposal_ref=mapping.head.ref,
            compiler_ref=compiler_ref(),
            operator_registry_ref=self.registry.ref,
            now=self.now(),
            emission_rule_refs=emissions,
            contract_refs=contracts,
            model_program_refs=models,
        )

    def pin(self, body: Any, *, tenant: str | None = None) -> Recorded:
        return self.manifests.pin(
            REALM, unshared(body), tenant_id=tenant or self.tenant, actor=AUTHOR,
            command_id=self.command(), now=self.now(),
        )  # fmt: skip

    def compile(self, request: Any, *, tenant: str | None = None) -> Compiled:
        return self.programs.compile(
            REALM, unshared(request), tenant_id=tenant or self.tenant, actor=AUTHOR,
            command_id=self.command(), now=self.now(),
        )  # fmt: skip

    def compiled(self, mapping: RecordState | None = None, **draft: Any) -> Compiled:
        mapping = mapping or self.proposed_mapping()
        manifest = self.pin(self.draft(mapping, **draft))
        return self.compile(self.request(mapping, manifest.ref))


def pin_leaves(world: ProposalsWorld, refs: Sequence[Mapping[str, Any]]) -> None:
    for tenant in (world.tenant, OTHER):
        for ref in refs:
            world.artifacts.pin(tenant, ref)


def _leaves(world: ProposalsWorld) -> list[Doc]:
    """Every journey-cited ref the world's owners do not record (descriptors, captures,
    bindings): the leaves a compile reaches, pinned as the dependency seam's artifacts."""
    found: list[Doc] = []
    bodies = [world.mapping_body(), world.join_body()] + [
        _rewrite(journey_instance(i), world.table) for i in EMISSION_INDEXES
    ]
    program = journey_program()
    found.extend(
        program[n] for n in ("compiler_ref", "runtime_ref", "transform_library_ref",
                             "input_schema_ref", "output_schema_ref", "budget_profile_ref")
    )  # fmt: skip
    for view in world.views.values():
        found.append(dict(view))
    for state in world.profiles.values():
        bodies.append(state.head.document())
    for body in bodies:
        found.extend(ref for _, ref in body_refs(body))
    owned = {"SemanticMappingProfile", "SemanticEvidenceView", "SemanticRule", "TransformRule",
             "OperatorRegistryVersion", "EmissionRule", MAPPING_KIND, JOIN_KIND,
             "ApprovedJoinContract", "OntologyVersion"}  # fmt: skip
    return [ref for ref in found if ref["kind"] not in owned]


def programs_world(
    now: datetime | None = None,
    *,
    tenant: str = TENANT,
    clock: Any = None,
    full_registry: bool = False,
) -> ProgramsWorld:
    """The world of the module docstring; ``full_registry`` records the interpreter tests'
    registry (``operators-1`` plus every pure, transform and model operator) instead."""
    base = proposals_world(now, tenant=tenant, clock=clock)
    rules = base.resolver.rules
    emissions = EmissionRuleRegistry(rules)
    emission_refs: dict[str, Doc] = {}
    for index in EMISSION_INDEXES:
        body = _rewrite(journey_instance(index), base.table)
        recorded = emissions.create(
            REALM, unshared(body), tenant_id=tenant, actor="emission-author",
            command_id=f"emission-{index}", now=base.tick(),
        )  # fmt: skip
        emission_refs[body["artifact"]["id"]] = dict(recorded.ref)
    base.table.update(emission_refs)
    review_clock = clock or (lambda: base.knowledge.clock + timedelta(seconds=1))
    base.mappings = MappingProposals(
        base.resolver, base.joins, base.book, emissions=emissions, clock=review_clock
    )
    base.targets = base.knowledge.targets.with_target(
        MAPPING_KIND, MappingReviewTarget(base.mappings)
    ).with_target(JOIN_KIND, JoinReviewTarget(base.joins))
    base.emissions = emissions  # type: ignore[assignment]
    if full_registry:
        for who in (tenant, OTHER):
            for op in (*PURE_OPERATORS, *MODEL_OPERATORS):
                for member in ("contract_ref", "implementation_ref"):
                    base.artifacts.pin(who, entry(op)[member])
            for ref in (IDENTITY_PIPELINE, KEY_NAMESPACE_REF, KEY_EPOCH_REF, *MODEL_REFS.values()):
                base.artifacts.pin(who, ref)
    chosen = interpreter_registry_body() if full_registry else registry_body()
    registry = rules.create(
        REALM, REGISTRY_KIND, chosen, tenant_id=tenant, actor="registry-author",
        command_id="registry-1", operation_id="fixture", now=base.tick(),
    )  # fmt: skip
    pin_leaves(base, _leaves(base))
    budgets, task_references, processor = FixtureBudgets(), FixtureReferences(), FixtureProcessor()
    budget = sealed_budget()
    budget_ref: Doc = copy.deepcopy(budget["artifact"])
    targets = FixtureTargets()
    for who in (tenant, OTHER):
        budgets.put(budget_ref, budget, tenant=who)
        for ref in (INPUT_SCHEMA, RESULT_SCHEMA, CHANGE_POLICY):
            task_references.add(ref, tenant=who)
        processor.set(PROCESSOR, "permit", tenant=who)
        targets.add(compiler_ref(), target_of(journey_program(), budget_ref), tenant=who)
    configurations = TaskConfigurations(
        budgets, processor, task_references, base.knowledge.packages, clock=lambda: base.tick()
    )
    manifests = DependencyManifests()
    compiler = Compiler(
        base.mappings, base.contracts, emissions, manifests, targets, configurations
    )
    programs = SemanticPrograms(compiler, clock=lambda: base.tick())
    return ProgramsWorld(
        base, emissions, manifests, targets, compiler, programs, registry, emission_refs,
        configurations, budgets, task_references, processor, budget_ref, tenant,
    )  # fmt: skip


def programs_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the semantic programs purpose's own operations and permissions."""
    from dataclasses import replace

    from engine.workbench.capability_catalog import catalog
    from engine.workbench.semantic_programs import COMMANDS, READS, SEMANTIC_PROGRAMS_PURPOSE

    from .source_catalog import grant

    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_PROGRAMS_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class ProgramsProvider(CatalogProvider):
    """The fixture provider of the program route tests: the catalog provider with the programs
    purpose's operations and permissions and the owner's compile target heads."""

    programs_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        from dataclasses import replace

        if self.unknown:
            return None
        scope = programs_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.programs_owner is None:
            return None
        return self.programs_owner.target_head(operation_id, path_parameters, scope)
