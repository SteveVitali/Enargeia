"""Builders of the SEM-C07 / E201-EVAL / C201-UI18 evaluation route tests.

``EvaluationRouteWorld`` signs in the owner account and a principal of another tenant, builds the
in-process run world of ``tests.support.evaluation_runs`` for the owner's tenant (real evaluation
design registry, study A's frozen frame and, by default, its protocol with every number exactly
a binary float (``http_protocol``: the shared transport serves no other, D-SEM03A-5), fixture
artifact, observation and job seams), installs the run owner's handlers on the mounted runtime's
command registry and connects the fixture ``EvaluationRunsProvider``. ``command`` runs one
command exactly as a client does: the precondition read, then the POST with its key and
If-Match. The mounted clock follows the design world's clock, so a run is admitted after the
protocol it cites was frozen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime
from functools import cache
from typing import Any

from engine.evaluation_design import E201, MILESTONE_KIND
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.evaluation_runs import (
    COMMANDS,
    EVALUATION_RUNS_PURPOSE,
    READS,
    EvaluationRunsOwner,
)
from engine.workbench.routes import EVALUATION_RUNS_ROUTES
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.evaluation_design import ext_ref, http_protocol, plain_ref
from tests.support.evaluation_runs import REVIEWER_ROLE, RunWorld, run_world
from tests.support.milestone import (
    TASK_KINDS,
    FixtureReferences,
    build_chains,
    o207_ref,
    protocol_body,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM, CatalogProvider, grant
from tests.support.task_configuration import unshared

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in EVALUATION_RUNS_ROUTES if method == "POST"}
EVALUATIONS = "/v1/engine/semantic/evaluations"
CHARTERS = "/v1/engine/semantic/evaluation-charters"
READOUTS = "/v1/engine/evaluation-readouts"
LOCK, INVALIDATE = "sem_c07_6", "sem_c07_7"


def evaluation_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the evaluation runs purpose's own operations and permissions."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == EVALUATION_RUNS_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class EvaluationRunsProvider(CatalogProvider):
    """The catalog provider with the evaluation purpose's grant and the owner's charter heads."""

    runs_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = evaluation_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.runs_owner is None:
            return None
        return self.runs_owner.target_head(operation_id, path_parameters, scope)


def context_body(tenant_id: str | None) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic evaluation fixture; no live authority, no model",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": EVALUATION_RUNS_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str, operation_id: str, identifier: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": EVALUATION_RUNS_PURPOSE,
    }


class EvaluationRouteWorld:
    def __init__(
        self, mount: Any, client: Any, study: str | None = "A", protocol: Any = http_protocol
    ) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.principal: str = signed.principal_id
        self.world: RunWorld = run_world(
            study, tenant=self.tenant, now=T0, realm=REALM, protocol=protocol
        )
        self.owner = EvaluationRunsOwner(self.world.runs, catalog())
        self.provider = EvaluationRunsProvider(None, runs_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.evaluation_runs = self.owner
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        moment = self.world.design.tick()
        self.mount.now = lambda: moment
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def charter_body(self, **changes: Any) -> dict[str, Any]:
        return self.world.charter_body(budget_root_id=BUDGET_ROOT, **changes)

    def charter(self) -> Any:
        """A charter authored in the library by the fixture author (never the signed caller)."""
        return self.world.charter(budget_root_id=BUDGET_ROOT)

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = self.world.design.tick()
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id), "input": unshared(body)}
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent

    def completed_run(self) -> Any:
        """A charter by the fixture author, a run admitted through the route by the signed
        caller, labels by the appointed labeler and the trusted production."""
        charter = self.charter()
        response, _, _, _ = self.command("sem_c07_4", self.world.run_body(charter))
        assert response.status_code == 202, response.content
        run_id = json.loads(response.content)["target_ref"]["id"]
        self.world.label_truth("u1", "supported")
        self.world.label_truth("u2", "contradicted")
        run = self.world.runs.run(REALM, run_id, tenant_id=self.tenant)
        assert run is not None
        return self.world.produce(run)

    def lockable_run(self) -> Any:
        """A completed run the signed caller authored nothing of (fixture author, evaluator,
        labeler and arm author), the caller appointed as its reviewer and its impact held."""
        self.world.label_truth("u1", "supported")
        self.world.label_truth("u2", "contradicted")
        run = self.world.produce(self.world.admit(self.charter(), root=BUDGET_ROOT))
        self.world.design.appoint(self.principal, REVIEWER_ROLE)
        self.world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
        return run

    def evaluation_id(self, run: Any, index: int = 0) -> str:
        return str(run.outcomes[index].binding.ref["id"])


def response_body(response: Any) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(response.content)
    return found


def error_codes(response: Any) -> set[tuple[str, str]]:
    return {(e["pointer"], e["code"]) for e in response_body(response)["field_errors"]}


def recorded_acts(w: EvaluationRouteWorld, run: Any) -> list[tuple[bool, bool]]:
    found = w.world.runs.run(REALM, run.run_id, tenant_id=w.tenant)
    assert found is not None
    return [(o.lock is not None, o.invalidation is not None) for o in found.outcomes]


def control_body(run: Any, **changes: Any) -> dict[str, Any]:
    target = plain_ref(run.outcomes[0].binding.ref)
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": []} | changes


def shown_action(state: dict[str, Any], operation_id: str) -> tuple[str, str | None]:
    found = next(a for a in state["actions"] if a["operation_id"] == operation_id)
    return found["state"], found["reason_code"]


class FixtureRoleChain:
    """A role chain that binds every phase and reports one duty pending."""

    def __init__(self) -> None:
        self.phases: list[str] = []

    def bind(self, phase: str, version: Any, inputs: Any, invocation: Any) -> tuple[str, ...]:
        self.phases.append(phase)
        return ("business_result_pending",)


def milestone_run(w: EvaluationRouteWorld, role: str = "draft") -> tuple[Any, dict[str, Any]]:
    """A completed run of ``role``'s charter bound to a milestone protocol, and its exact lock
    request."""
    design = w.world.design
    design.designs.references = FixtureReferences()
    kept = dict(design.refs)
    chains = build_chains(design)
    milestone = design.author(MILESTONE_KIND, protocol_body(chains))
    design.refs.clear()
    design.refs.update(kept)
    ref = plain_ref(milestone.head.ref)
    bound = {"milestone_protocol_ref": ref, "milestone_role": role}
    charter = w.world.charter(budget_root_id=BUDGET_ROOT, task_kind=TASK_KINDS[role], **bound)
    w.world.label_truth("u1", "supported")
    w.world.label_truth("u2", "contradicted")
    run = w.world.produce(w.world.admit(charter, root=BUDGET_ROOT, **bound))
    # The run's own served outcomes, exposed after it was admitted, never block its lock.
    frame = chains[role]["frame"]
    found = design.designs.record(REALM, str(frame["id"]), tenant_id=w.tenant)
    assert found is not None and found.frozen is not None
    design.designs.record_outcome_exposure(
        REALM, frame, [str(e["opportunity_id"]) for e in found.frozen["opportunities"]
                       if e["disposition"] == "included"],
        tenant_id=w.tenant, exposed_by={"id": run.run_id}, at=design.tick(),
    )  # fmt: skip
    design.appoint(w.principal, REVIEWER_ROLE)
    w.world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
    return run, {
        "study_lock": w.world.lock_body(run),
        "milestone_protocol_ref": ref,
        "milestone_readout_ref": w.world.evidence.hold(
            "milestone_readout", o207_ref("MilestoneReadoutV1", "milestone-readout-1")
        ),
        "study_role": role,
    }


WIRES = (
    "Wire_sem_c07_1", "Wire_sem_c07_2", "Wire_sem_c07_3", "Wire_sem_c07_8", "Wire_sem_c07_9",
    "Wire_sem_c07_10", "Wire_e201_eval_4", "Wire_e201_eval_5", "Wire_e201_eval_6",
    "Wire_c201_ui18_1",
)  # fmt: skip


@cache
def wire_oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("EVALUATION-RUNS-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    result = wire_oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return [f"{i.instance_path}: {i.message}" for i in result.issues]
