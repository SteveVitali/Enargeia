"""Shared builders of the task policy, model program, prompt and model observation tests.

``FixtureBudgets`` is a ``BudgetProfiles`` of synthetic C202 ``BudgetProfile`` bodies sealed with
the library's own ``seal`` (so their identity is the production ``logical-artifact/1``);
``FixtureReferences`` a ``CitedReferences`` of the exact refs each tenant may cite;
``FixtureProcessor`` a ``ProcessorAuthority`` (each added ref permits unless set otherwise;
``unknown`` raises an unavailable refusal). ``task_world`` composes them with the real
``KnowledgePackages`` of ``tests.support.semantic_knowledge`` (retrieval packages are cited by
exact ref) and one ``TaskConfigurations``. ``policy_body`` starts from the pinned C202 journey
``task-policy-1`` instance.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.synthetic import REALM as JOURNEY_REALM
from engine.synthetic.review_journey import load_journey
from engine.task_configuration import (
    BUDGET_KIND,
    E201_SCHEMA,
    POLICY_KIND,
    PROGRAM_KIND,
    PROMPT_KIND,
    ConfigurationRefusal,
    RecordState,
    TaskConfigurations,
    seal,
)
from engine.workbench.capability_catalog import catalog
from engine.workbench.task_configuration import COMMANDS, READS, TASK_CONFIGURATION_PURPOSE

from .semantic_knowledge import KnowledgeWorld, knowledge_world
from .source_catalog import CatalogProvider, grant

Doc = dict[str, Any]
REALM = "synthetic"
TENANT = "tenant-a"
OTHER = "tenant-b"
AUTHOR = "author"
T0 = datetime(2026, 1, 1, tzinfo=UTC)
FAR = "2030-01-01T00:00:00Z"


def unshared(value: Any) -> Any:
    """A plain copy sharing no container (frozen record views become dicts and lists)."""
    return json.loads(json.dumps(value, default=dict))


def artifact_ref(kind: str, identifier: str, version: str = "1") -> Doc:
    digest = hashlib.sha256(f"{kind}/{identifier}/{version}".encode()).hexdigest()
    return {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": "1",
        "digest": digest,
    }


def e201(ref: Mapping[str, Any]) -> Doc:
    return {"schema_uri": E201_SCHEMA} | {k: ref[k] for k in ("kind", "id", "version", "digest")}


INPUT_SCHEMA = artifact_ref("ArtifactDescriptor", "mapping-input-schema")
RESULT_SCHEMA = artifact_ref("ArtifactDescriptor", "mapping-result-schema")
CHANGE_POLICY = artifact_ref("ModelChangePolicy", "canary-then-downgrade")
POPULATION = artifact_ref("ArtifactDescriptor", "positive-sample-only")
PROCESSOR = artifact_ref("UseScope", "use-eval-processor")
TOOLS_ALL = (
    "read_packet_section",
    "lookup_definition",
    "compare_profiles",
    "profile_admitted_sample",
    "run_mapping_fixture",
    "compute_join_diagnostics",
    "submit_proposal",
)


class FixtureBudgets:
    def __init__(self) -> None:
        self.bodies: dict[tuple[str, str, str], Doc] = {}
        self.unknown = False
        self.count = 0

    def add(self, body: Mapping[str, Any], *, tenant: str = TENANT) -> Doc:
        self.count += 1
        sealed = seal(body, f"budget-{self.count}", "1", BUDGET_KIND)
        self.bodies[(tenant, sealed["artifact"]["id"], "1")] = sealed
        ref: Doc = copy.deepcopy(sealed["artifact"])
        return ref

    def put(self, ref: Mapping[str, Any], body: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        """Store ``body`` under ``ref`` as is (a body that does not match its ref)."""
        self.bodies[(tenant, str(ref["id"]), str(ref["version"]))] = unshared(body)

    def profile(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Any:
        if self.unknown:
            raise ConfigurationRefusal("unavailable", "budget_owner_unavailable")
        found = self.bodies.get((tenant_id, str(ref.get("id")), str(ref.get("version"))))
        return copy.deepcopy(found)


@dataclass
class FixtureReferences:
    admitted: set[tuple[str, str]] = field(default_factory=set)

    @staticmethod
    def _key(ref: Mapping[str, Any]) -> str:
        return "/".join(str(ref.get(k)) for k in ("kind", "id", "version", "digest"))

    def add(self, ref: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.admitted.add((tenant, self._key(ref)))

    def drop(self, ref: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.admitted.discard((tenant, self._key(ref)))

    def resolves(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> bool:
        return (tenant_id, self._key(ref)) in self.admitted


@dataclass
class FixtureProcessor:
    outcomes: dict[tuple[str, str], str] = field(default_factory=dict)
    unknown: bool = False

    def set(self, ref: Mapping[str, Any], outcome: str, *, tenant: str = TENANT) -> None:
        self.outcomes[(tenant, FixtureReferences._key(ref))] = outcome

    def judge(self, realm: str, tenant_id: str, program: Mapping[str, Any], now: datetime) -> str:
        if self.unknown:
            raise ConfigurationRefusal("unavailable", "policy_service_unavailable")
        key = FixtureReferences._key(program["processor_authority_ref"])
        return self.outcomes.get((tenant_id, key), "processor_unknown")


def budget_body(**changes: Any) -> Doc:
    body: Doc = {
        "artifact": artifact_ref(BUDGET_KIND, "client-proposed"),
        "wall_seconds": 60,
        "attempts": 2,
        "model_calls": 2,
        "tool_calls": 0,
        "input_tokens": 4000,
        "output_tokens": 1000,
        "evidence_bytes": 10000,
        "output_records": 10,
        "candidate_pairs": 10,
        "child_jobs": 0,
        "currency": "USD",
        "cash_minor_units": 0,
        "charge_bound_ref": None,
        "human_seconds": 0,
        "incident_reserved_seconds": 0,
        "review_queue_limit": 0,
        "expires_at": FAR,
    }
    return body | changes


def prompt_body(**changes: Any) -> Doc:
    body: Doc = {
        "name": "map a source field",
        "version": "draft-1",
        "instruction_text": "Propose a mapping for {field} citing the packet section.",
        "variable_names": ["field"],
        "input_schema_ref": e201(INPUT_SCHEMA),
        "output_schema_ref": e201(RESULT_SCHEMA),
        "prohibition_refs": [],
        "demonstration_refs": [],
        "expected_previous": None,
    }
    return body | changes


def program_body(prompt_ref: Mapping[str, Any], **changes: Any) -> Doc:
    body: Doc = {
        "artifact": artifact_ref(PROGRAM_KIND, "client-proposed"),
        "provider": "synthetic-provider",
        "model_id": "synthetic-model",
        "resolved_provider_version": None,
        "processor_authority_ref": copy.deepcopy(PROCESSOR),
        "prompt_artifact_ref": unshared(prompt_ref),
        "demonstration_refs": [],
        "retrieval_package_refs": [],
        "input_schema_ref": copy.deepcopy(INPUT_SCHEMA),
        "output_schema_ref": copy.deepcopy(RESULT_SCHEMA),
        "generation": {"temperature": 0, "max_output_tokens": 800, "seed": 7},
        "tool_schema_refs": [],
        "failure_behavior": "abstain",
        "provider_revision_state": "unknown",
        "provider_fingerprint": None,
        "config_artifact_immutable": True,
        "remote_behavior_immutable_claim": False,
        "revision_observed_at": None,
        "change_policy_ref": copy.deepcopy(CHANGE_POLICY),
    }
    return body | changes


def pinned_policy() -> Doc:
    """The pinned C202 journey ``task-policy-1`` instance (a deterministic policy)."""
    journey = load_journey(realm=JOURNEY_REALM)
    value: Doc = journey.value("/artifacts/33/instance")
    return value


def policy_body(
    budget_ref: Mapping[str, Any], programs: Sequence[Mapping[str, Any]] = (), **changes: Any
) -> Doc:
    body = pinned_policy()
    body["artifact"] = artifact_ref(POLICY_KIND, "client-proposed")
    body["budget_ref"] = unshared(budget_ref)
    body["input_schema_ref"] = copy.deepcopy(INPUT_SCHEMA)
    body["result_schema_ref"] = copy.deepcopy(RESULT_SCHEMA)
    body["scope"]["population_ref"] = copy.deepcopy(POPULATION)
    body["expiry"] = FAR
    body["allowed_model_program_refs"] = [unshared(p) for p in programs]
    if programs:
        body["method"] = "fixed_model"
    return body | changes


@dataclass
class TaskWorld:
    configurations: TaskConfigurations
    budgets: FixtureBudgets
    references: FixtureReferences
    processor: FixtureProcessor
    knowledge: KnowledgeWorld
    clock: datetime
    commands: int = 0
    tenant: str = TENANT

    def tick(self) -> datetime:
        self.clock += timedelta(seconds=1)
        return self.clock

    def command(self) -> str:
        self.commands += 1
        return f"cmd-{self.commands}"

    def admit_for(self, tenant: str) -> None:
        for ref in (INPUT_SCHEMA, RESULT_SCHEMA, CHANGE_POLICY, POPULATION):
            self.references.add(ref, tenant=tenant)
        self.processor.set(PROCESSOR, "permit", tenant=tenant)

    def create(
        self, kind: str, body: Mapping[str, Any], *, tenant: str = TENANT, actor: str = AUTHOR
    ) -> RecordState:
        return self.configurations.create(
            REALM,
            kind,
            unshared(body),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            operation_id="fixture",
            now=self.tick(),
        )

    def revise(
        self,
        state: RecordState,
        body: Mapping[str, Any],
        *,
        tenant: str = TENANT,
        actor: str = AUTHOR,
    ) -> RecordState:
        return self.configurations.revise(
            REALM,
            state.kind,
            state.record_id,
            unshared(body),
            expected=None if state.kind == PROMPT_KIND else unshared(state.head.ref),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            operation_id="fixture",
            now=self.tick(),
        )

    def prompt(self, **changes: Any) -> RecordState:
        return self.create(PROMPT_KIND, prompt_body(**changes))

    def program(self, **changes: Any) -> RecordState:
        prompt = self.prompt()
        return self.create(PROGRAM_KIND, program_body(prompt.head.ref, **changes))

    def budget(self, **changes: Any) -> Doc:
        return self.budgets.add(budget_body(**changes), tenant=self.tenant)

    def observation(self, program: RecordState, **changes: Any) -> Doc:
        body: Doc = {
            "model_program_ref": unshared(program.head.ref),
            "provider_response_id": "resp-1",
            "returned_model_id": "synthetic-model",
            "reported_revision": None,
            "reported_fingerprint": None,
            # Observed now: never before the version was recorded (observed_before_version).
            "observed_at": self.clock.isoformat().replace("+00:00", "Z"),
            "output_digest": "c" * 64,
        }
        return body | changes

    def receipt(self, program: RecordState, **changes: Any) -> Any:
        return self.configurations.record_receipt(
            REALM,
            self.observation(program, **changes),
            tenant_id=TENANT,
            actor="executor",
            command_id=self.command(),
            operation_id="sem_c06_4",
            now=self.tick(),
        )


def task_world(now: datetime | None = None) -> TaskWorld:
    start = now or T0
    knowledge = knowledge_world(start)
    budgets, references, processor = FixtureBudgets(), FixtureReferences(), FixtureProcessor()
    configurations = TaskConfigurations(budgets, processor, references, knowledge.packages)
    world = TaskWorld(configurations, budgets, references, processor, knowledge, start)
    for tenant in (TENANT, OTHER):
        world.admit_for(tenant)
    return world


def task_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the task configuration purpose's own operations and permissions (any
    other purpose is the catalog provider's grant)."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == TASK_CONFIGURATION_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class TaskConfigurationProvider(CatalogProvider):
    """The fixture provider of the configuration route tests: the catalog provider with the task
    configuration purpose's own operations and permissions and the owner's item heads."""

    configuration_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = task_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.configuration_owner is None:
            return None
        return self.configuration_owner.target_head(operation_id, path_parameters, scope)
