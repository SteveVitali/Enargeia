"""Builders and deterministic doubles for bounded semantic task execution (SEM03B).

No model, provider, paid service or network exists here: ``ScriptedGateway`` answers from a
script, ``FixtureProcedures`` is a deterministic procedure, ``FixtureJobs`` stands in for the
kernel bridge (``KernelTasks`` is exercised against PostgreSQL in
``tests/engine/semantic_tasks/test_attempt_jobs_pg.py``). ``draft_oracle()`` is the one schema
validator over the one registry extended with the definitions these records use that are not
production selections (C202 ``TaskInvocation``/``TaskResult``, O207 ``DraftProductionV1``/
``InputUse``, E201 ``VersionedRef``), as ADR-178 §2 did.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import cache
from typing import Any

from engine.schemas import C202, SchemaDocument, SchemaValidator, Selection, schema_registry
from engine.semantic_intake import PacketState
from engine.semantic_tasks import (
    AttemptAdmission,
    AttemptContext,
    GatewayFailure,
    IntakePackets,
    ModelRequest,
    ModelResponse,
    SemanticTasks,
    TaskRefusal,
    TaskState,
    ToolCall,
)
from engine.semantic_tasks.documents import receipt_artifact
from engine.synthetic import REALM as JOURNEY_REALM
from engine.synthetic.review_journey import load_journey
from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, PROMPT_KIND, RecordState
from engine.workbench.capability_catalog import catalog
from engine.workbench.semantic_tasks import COMMANDS, READS, SEMANTIC_TASKS_PURPOSE

from .paths import REPO_ROOT
from .semantic_intake import IntakeWorld, intake_world
from .source_catalog import CatalogProvider, grant
from .task_configuration import (
    FAR,
    REALM,
    RESULT_SCHEMA,
    TENANT,
    TaskWorld,
    artifact_ref,
    budget_body,
    policy_body,
    program_body,
    prompt_body,
    task_world,
    unshared,
)

Doc = dict[str, Any]
O207 = "urn:enargeia:phase2:O207:contracts:1"
O207_PATH = "docs/design/engine-phase2/O207-contracts.json"
E201 = "urn:enargeia:phase2:E201:contracts:1"
E201_PATH = "docs/design/engine-phase2/E201-contracts.json"
PACKAGE = artifact_ref("KnowledgePackage", "synthetic-package")
AUTHORITY = artifact_ref("CurrentAuthority", "synthetic-current-authority")
TOOL_SCHEMA = artifact_ref("ArtifactDescriptor", "read-packet-section-tool")
ROOT = "budget-root-1"


# --- the oracle ----------------------------------------------------------------------------


def _sha(path: str) -> str:
    return hashlib.sha256((REPO_ROOT / path).read_bytes()).hexdigest()


@cache
def oracle_o207_bytes() -> bytes:
    """The committed O207 bytes with each absolute C202 ``$ref`` written as the equivalent
    file-relative one (``C202-contracts.json#...``, the same directory): through the absolute URI
    the validator would resolve the C202 bodies' own file-relative C201 references against a URN
    base, which no offline registry resolves. Nothing else changes (asserted)."""
    raw = (REPO_ROOT / O207_PATH).read_bytes()
    prefix = f'"{C202.uri}#'
    rewritten = raw.replace(prefix.encode(), b'"C202-contracts.json#')
    assert json.loads(rewritten) != json.loads(raw) and rewritten.count(
        b"C202-contracts.json#"
    ) == (raw.count(prefix.encode()))
    return rewritten


@cache
def draft_oracle() -> SchemaValidator:
    oracle_bytes = oracle_o207_bytes()
    o207 = SchemaDocument(O207_PATH, O207, "1", hashlib.sha256(oracle_bytes).hexdigest())
    e201 = SchemaDocument(E201_PATH, E201, "1", _sha(E201_PATH))
    registry = schema_registry().extend(
        "SEMANTIC-TASK-TEST-ORACLE",
        [
            Selection(C202, "/$defs/TaskInvocation"),
            Selection(C202, "/$defs/TaskResult"),
            Selection(e201, "/$defs/VersionedRef"),
            Selection(o207, "/$defs/InputUse"),
            Selection(o207, "/$defs/DraftProductionV1"),
            Selection(o207, "/$defs/DraftProductionV1Ref"),
        ],
        sources={O207_PATH: oracle_bytes},
    )
    return SchemaValidator(registry)


def c202_valid(instance: Any, definition: str) -> bool:
    result = draft_oracle().validate(
        unshared(instance), C202.uri, f"/$defs/{definition}", version=C202.version,
        digest=C202.sha256,
    )  # fmt: skip
    return bool(result.valid)


def o207_valid(instance: Any, definition: str = "DraftProductionV1") -> bool:
    result = draft_oracle().validate(
        unshared(instance), O207, f"/$defs/{definition}", version="1",
        digest=hashlib.sha256(oracle_o207_bytes()).hexdigest(),
    )  # fmt: skip
    return bool(result.valid)


# --- doubles -------------------------------------------------------------------------------


@dataclass
class FixtureJobs:
    """The kernel bridge's stand-in: records every admission; ``refuse`` refuses it (nothing
    admitted); ``lose`` admits it and then loses the answer (an unknown outcome); ``root`` is
    every root's read-only state (``roots`` counts the questions); ``kernel_state`` is the state the
    kernel recorded for every job a worker claimed (``succeeded`` unless a test says otherwise) and
    ``unclaimed_state`` the state of a job no worker claimed yet (``ready``; a worker claims it in
    ``SemanticTaskWorld.run``); ``closed`` is the kernel's reason every root admits no new attempt
    (``None``: open)."""

    admissions: list[AttemptAdmission] = field(default_factory=list)
    refuse: TaskRefusal | None = None
    lose: bool = False
    root: str | None = "admitted"
    roots: int = 0
    # The state the kernel recorded for every claimed job (``succeeded``: its finish committed).
    kernel_state: str | None = "succeeded"
    # The state of a job no worker has claimed (``ready``: still queued at the kernel).
    unclaimed_state: str | None = "ready"
    claimed: set[str] = field(default_factory=set)
    closed: str | None = None

    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        self.roots += 1
        return self.root

    def job_state(self, realm: str, tenant_id: str, job_id: str) -> str | None:
        return self.kernel_state if job_id in self.claimed else self.unclaimed_state

    def root_closed(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        return self.closed

    def register(self, admission: AttemptAdmission) -> str:
        if self.refuse is not None:
            raise self.refuse
        self.admissions.append(admission)
        job_id = f"job-{admission.task_id}-{admission.ordinal}"
        if self.lose:
            self.lose = False
            raise RuntimeError("admission answer lost")
        return job_id


def response(output: Any = None, **changes: Any) -> ModelResponse:
    values: Doc = {
        "provider_response_id": "resp-1",
        "returned_model_id": "synthetic-model",
        "reported_revision": None,
        "reported_fingerprint": None,
        "input_tokens": 100,
        "output_tokens": 50,
        "charge": 0,
        "output": output,
        "raw": b"synthetic",
    }
    return ModelResponse(**(values | changes))


@dataclass
class ScriptedGateway:
    """A deterministic model gateway: each call takes the next scripted answer (a
    ``ModelResponse`` or a ``GatewayFailure`` to raise). ``charge_bound`` is ``max_charge``."""

    script: list[ModelResponse | GatewayFailure] = field(default_factory=list)
    charge_bound: int | None = 0
    requests: list[ModelRequest] = field(default_factory=list)
    priced: int = 0

    def max_charge(self, program: Mapping[str, Any]) -> int | None:
        self.priced += 1
        return self.charge_bound

    def call(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        answer = self.script.pop(0)
        if isinstance(answer, GatewayFailure):
            raise answer
        return answer


@dataclass
class FixtureProcedures:
    """A deterministic procedure: reads ``reads`` through the broker, then returns ``output``."""

    output: Any
    reads: Sequence[ToolCall] = ()
    seen: list[Any] = field(default_factory=list)

    def run(self, task_kind: str, read: Callable[[ToolCall], Any], tools: Sequence[str]) -> Any:
        for call in self.reads:
            self.seen.append(read(call))
        return copy.deepcopy(self.output)


@dataclass
class FixtureTools:
    answers: dict[str, Any] = field(default_factory=dict)
    calls: list[tuple[str, Mapping[str, str]]] = field(default_factory=list)

    def invoke(
        self, realm: str, tenant_id: str, tool: str, arguments: Mapping[str, str]
    ) -> Mapping[str, Any] | None:
        self.calls.append((tool, dict(arguments)))
        found: Mapping[str, Any] | None = self.answers.get(tool)
        return found


@dataclass
class CountingPackets:
    """``IntakePackets`` that counts reads (AC1: no packet read before method selection)."""

    inner: IntakePackets
    reads: int = 0

    def packet(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> Any:
        self.reads += 1
        return self.inner.packet(realm, tenant_id, ref, now)


# --- documents -----------------------------------------------------------------------------


def journey(pointer: str) -> Doc:
    value: Doc = load_journey(realm=JOURNEY_REALM).value(pointer)
    return value


def c202_ref(ref: Mapping[str, Any]) -> Doc:
    """The C202 ``ArtifactRef`` of an exact C201 ``Ref`` (its digest's hex)."""
    return {"id": ref["id"], "version": ref["version"], "kind": ref["kind"],
            "schema_version": "1", "digest": ref["digest"]["hex"]}  # fmt: skip


def unverified_evidence(locator: str = "locator-1") -> Doc:
    """An ``EvidenceRef`` that cites nothing the packet holds (it never counts as support)."""
    return {
        "capture_ref": artifact_ref("Capture", "capture-1"),
        "representation_ref": artifact_ref("Representation", "representation-1"),
        "locator": locator,
        "coordinate_system": "json_pointer",
        "extraction_version": "1",
        "evidence_class": "publisher_documentation",
        "uncertainties": [],
        "current_use_ref": artifact_ref("UseEvaluation", "use-1"),
    }


def mapping_draft(
    scope: Mapping[str, Any] | None = None, evidence: Mapping[str, Any] | None = None
) -> Doc:
    """The journey's mapping proposal: with ``scope``, it and each of its edges are in that scope;
    with ``evidence``, each edge's support is exactly that ``EvidenceRef`` and it has no contrary
    (the journey's own edge evidence is not a task packet's: ADR-244 §2)."""
    body = journey("/artifacts/25/instance")
    body["artifact"] = artifact_ref("MappingProposal", "client-proposed")
    if scope is not None:
        body["scope"] = unshared(scope)
        for edge in body["edges"]:
            edge["scope"] = unshared(scope)
    if evidence is not None:
        for edge in body["edges"]:
            edge["support"], edge["contrary"] = [unshared(evidence)], []
    return body


def profile_draft(world: SemanticTaskWorld) -> Doc:
    """The journey's mapping profile for ``world``'s task: its exact packet and scope, each claim
    in the task's scope and supported only by the packet's own evidence."""
    body: Doc = journey("/artifacts/3/instance") | {
        "packet_ref": world.packet_ref,
        "scope": world.scope,
    }
    for claim in body["claims"]:
        claim["scope"] = world.scope
        claim["support"], claim["contrary"] = [world.evidence()], []
    return body


def envelope(world: SemanticTaskWorld, status: str = "proposed", **changes: Any) -> Doc:
    """A method's output for ``world``'s task: a mapping draft (and each of its edges) in the
    task's scope, the draft and its edges supported by one ``EvidenceRef`` that resolves against
    the task's exact packet and receipt."""
    body: Doc = {
        "status": status,
        "profile_outputs": [],
        "mapping_outputs": (
            [mapping_draft(world.scope, world.evidence())] if status == "proposed" else []
        ),
        "join_outputs": [],
        "support": [world.evidence()] if status == "proposed" else [],
        "contrary": [],
        "checkable_rationale": "the packet's catalog ref names the permit status field",
        "unresolveds": [],
    }
    return body | changes


def attempt_context(
    world: SemanticTaskWorld,
    program: Mapping[str, Any] | None,
    prompt: Mapping[str, Any] | None,
    *,
    method: str = "fixed_model",
    tools: tuple[str, ...] = ("read_packet_section",),
    reservation: Mapping[str, int],
    cash: int = 0,
    deadline: datetime | None = None,
) -> AttemptContext:
    """An ``AttemptContext`` of ``world``'s exact packet and receipt for the broker tests (the
    registry builds the real one in ``run_attempt``)."""
    view = world.packets.inner.packet(REALM, world.tenant, world.packet_ref, world.configs.clock)
    assert not isinstance(view, str), view
    return AttemptContext(
        REALM, world.tenant, "task-1", 1, method, "execute_reviewed_mapping", tools, view.packet,
        world.packet_ref, program, prompt, dict(reservation), cash,
        deadline or world.configs.clock + timedelta(hours=1), world.scope, view.receipt,
        receipt_artifact(view.receipt),
    )  # fmt: skip


# --- the world -----------------------------------------------------------------------------


@dataclass
class SemanticTaskWorld:
    configs: TaskWorld
    intake: IntakeWorld
    jobs: FixtureJobs
    packets: CountingPackets
    gateway: ScriptedGateway
    procedures: FixtureProcedures
    tools: FixtureTools
    tasks: SemanticTasks
    packet: PacketState
    budget_ref: Doc
    tenant: str = TENANT
    commands: int = 0

    def tick(self) -> datetime:
        now = self.configs.tick()
        self.intake.clock = now
        return now

    def command(self) -> str:
        self.commands += 1
        return f"task-cmd-{self.commands}"

    @property
    def scope(self) -> Doc:
        """The scope of the world's policies (``policy_body``)."""
        scope: Doc = policy_body(self.budget_ref)["scope"]
        return scope

    def evidence(self, locator: str = "locator-1", **changes: Any) -> Doc:
        """An ``EvidenceRef`` citing only what the task's exact packet and its accepted consumer
        receipt hold: the packet's first catalog ref, its projection, one of its locators and the
        receipt (``evidence_class`` is the server's to derive)."""
        view = self.packets.inner.packet(REALM, self.tenant, self.packet_ref, self.configs.clock)
        assert not isinstance(view, str), view
        packet = view.packet
        body: Doc = {
            "capture_ref": c202_ref(packet["catalog_refs"][0]),
            "representation_ref": c202_ref(packet["projection_ref"]),
            "locator": locator,
            "coordinate_system": "json_pointer",
            "extraction_version": "1",
            "evidence_class": "model_hypothesis",
            "uncertainties": [],
            "current_use_ref": receipt_artifact(view.receipt),
        }
        return body | changes

    @property
    def packet_ref(self) -> Doc:
        ref = self.packet.ref
        return {
            "id": ref["id"],
            "version": ref["version"],
            "kind": ref["kind"],
            "schema_version": "1",
            "digest": ref["digest"]["hex"],
        }

    def policy(
        self,
        *,
        method: str = "deterministic",
        tools: Sequence[str] = ("read_packet_section",),
        programs: Sequence[Mapping[str, Any]] = (),
        budget: Mapping[str, Any] | None = None,
        **changes: Any,
    ) -> RecordState:
        body = policy_body(budget or self.budget_ref, programs, **changes)
        body["method"] = method
        body["allowed_tools"] = list(tools)
        return self.configs.create(POLICY_KIND, body, tenant=self.tenant)

    def program(self, **changes: Any) -> RecordState:
        prompt = self.configs.create(PROMPT_KIND, prompt_body(), tenant=self.tenant)
        body = program_body(prompt.head.ref, **changes)
        return self.configs.create(PROGRAM_KIND, body, tenant=self.tenant)

    def model_policy(
        self,
        *,
        method: str = "fixed_model",
        budget: Mapping[str, Any] | None = None,
        **changes: Any,
    ) -> tuple[RecordState, RecordState]:
        program = self.program(tool_schema_refs=[copy.deepcopy(TOOL_SCHEMA)])
        budget = budget or self.configs.budgets.add(budget_body(tool_calls=4), tenant=self.tenant)
        policy = self.policy(method=method, programs=[program.head.ref], budget=budget, **changes)
        return policy, program

    def invocation(self, policy: RecordState, **changes: Any) -> Doc:
        head = policy.head.document()
        body: Doc = {
            "task_id": "client-chosen",
            "scope": unshared(head["scope"]),
            "task_policy_ref": unshared(policy.head.ref),
            "packet_ref": self.packet_ref,
            "package_ref": copy.deepcopy(PACKAGE),
            "result_schema_ref": copy.deepcopy(RESULT_SCHEMA),
            "model_program_ref": (
                unshared(head["allowed_model_program_refs"][0])
                if head["allowed_model_program_refs"]
                else None
            ),
            "allowed_tool_operations": list(head["allowed_tools"]),
            "current_authority_ref": copy.deepcopy(AUTHORITY),
            "budget_root_id": ROOT,
            "budget_profile_ref": unshared(head["budget_ref"]),
            "deadline": "2029-01-01T00:00:00Z",
            "cancellation_generation": 7,
            "effect_fingerprint": "0" * 64,
            "output_sink": head["output_sink"],
            "canonical_write_authority": False,
        }
        return body | changes

    def invoke(self, body: Mapping[str, Any], *, command_id: str | None = None,
               tenant: str | None = None) -> TaskState:  # fmt: skip
        return self.tasks.invoke(
            REALM, unshared(body), tenant_id=tenant or self.tenant, actor="author",
            command_id=command_id or self.command(), operation_id="sem_c06_4", now=self.tick(),
        )  # fmt: skip

    def run(self, task: TaskState, ordinal: int | None = None) -> Any:
        attempt = task.attempts[-1] if ordinal is None else task.attempts[ordinal - 1]
        assert attempt.job_id is not None
        self.jobs.claimed.add(attempt.job_id)  # a worker claims the job, then runs the attempt
        return self.tasks.run_attempt(
            REALM, task.tenant_id, task.task_id, attempt.job_id, clock=self.tick
        )

    def current(self, task: TaskState) -> TaskState:
        found = self.tasks.task(REALM, task.task_id, tenant_id=task.tenant_id)
        assert found is not None
        return found

    def cancel(self, task: TaskState) -> TaskState:
        return self.tasks.cancel(
            REALM, task.task_id, tenant_id=task.tenant_id, actor="author",
            expected=unshared(task.ref), operation_id="sem_c06_6", now=self.tick(),
        )  # fmt: skip

    def retry(self, task: TaskState) -> TaskState:
        return self.tasks.retry(
            REALM, task.task_id, tenant_id=task.tenant_id, actor="author",
            expected=unshared(task.ref), operation_id="sem_c13_5", now=self.tick(),
        )  # fmt: skip


def semantic_task_world(
    *,
    output: Any = None,
    reads: Sequence[ToolCall] | None = None,
    tenant: str = TENANT,
    start: datetime | None = None,
    **budget: Any,
) -> SemanticTaskWorld:
    """A task world and an intake world on one clock with one accepted packet of ``TENANT``,
    the package and current-authority refs resolvable and a deterministic budget profile (no
    model dimension; ``budget`` overrides members). ``model_policy`` records its own profile."""
    configs = task_world(start)
    configs.tenant = tenant
    configs.admit_for(tenant)
    intake = intake_world(configs.clock, tenant=tenant)
    packet = intake.deliver(intake.packet())
    for ref in (PACKAGE, AUTHORITY, TOOL_SCHEMA):
        configs.references.add(ref, tenant=tenant)
    zero_model = {"model_calls": 0, "input_tokens": 0, "output_tokens": 0, "tool_calls": 4}
    budget_ref = configs.budgets.add(budget_body(**(zero_model | budget)), tenant=tenant)
    jobs, gateway, tools = FixtureJobs(), ScriptedGateway(), FixtureTools()
    procedures = FixtureProcedures(
        output,
        [ToolCall("read_packet_section", {"section": "catalog_refs"})] if reads is None else reads,
    )
    packets = CountingPackets(IntakePackets(intake.intake))
    tasks = SemanticTasks(configs.configurations, packets, jobs, gateway=gateway,
                          procedures=procedures, tools=tools)  # fmt: skip
    world = SemanticTaskWorld(configs, intake, jobs, packets, gateway, procedures, tools, tasks,
                              packet, budget_ref, tenant)  # fmt: skip
    world.tick()
    if output is None:
        procedures.output = envelope(world)
    return world


# --- the route provider ----------------------------------------------------------------------


def semantic_task_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the semantic tasks purpose's own operations and permissions (any other
    purpose is the catalog provider's grant)."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_TASKS_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class SemanticTasksProvider(CatalogProvider):
    """The fixture provider of the task route tests: the catalog provider with the semantic tasks
    purpose's own operations and permissions and the owner's task heads."""

    tasks_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = semantic_task_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.tasks_owner is None:
            return None
        return self.tasks_owner.target_head(operation_id, path_parameters, scope)


__all__ = ["FAR", "ROOT", "timedelta"]
