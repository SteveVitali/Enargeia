"""Builders of the baseline comparison and promotion proposal route tests.

``ComparisonRouteWorld`` is the evaluation route world (two signed-in tenants, study A's run world,
the shared precondition and command transport) with the method comparison owner over the same run
registry installed on the mounted runtime beside the run owner, its fixture arm methods and costs
(budget root ``BUDGET_ROOT``) and the ``method comparison`` purpose's own fixture grant.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.method_comparison import (
    COMMANDS,
    METHOD_COMPARISON_PURPOSE,
    READS,
    MethodComparisonOwner,
)
from engine.workbench.routes import METHOD_COMPARISON_ROUTES
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.evaluation_runs.support import (
    EvaluationRouteWorld,
    EvaluationRunsProvider,
    context_body,
)
from tests.support.evaluation_design import http_protocol
from tests.support.method_comparison import METHOD_OF, ComparisonWorld, cost_pair, over
from tests.support.source_catalog import BUDGET_ROOT, REALM, grant
from tests.support.task_configuration import unshared

COMPARISONS = "/v1/engine/baseline-comparisons"
PROPOSALS = "/v1/engine/promotion-proposals"
PROPOSE = "c201_ui18_4"


@dataclass
class ComparisonProvider(EvaluationRunsProvider):
    """The evaluation provider with the method comparison purpose's grant."""

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if purpose != METHOD_COMPARISON_PURPOSE or self.unknown:
            return super().current(context, realm, purpose, now)
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose
        )
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        return replace(
            scope, operations=operations, policy_epoch=self.epoch,
            permissions=(scope.permissions | permissions) - self.removed,
        )  # fmt: skip


class ComparisonRouteWorld:
    def __init__(
        self, mount: Any, client: Any, study: str | None = "A", protocol: Any = http_protocol
    ) -> None:
        self.runs = EvaluationRouteWorld(mount, client, study, protocol)
        self.mount = mount
        self.compared: ComparisonWorld = over(self.runs.world)
        for arm in METHOD_OF:
            self.compared.costs.answers[arm] = [cost_pair(arm, root=BUDGET_ROOT)]
        self.owner = MethodComparisonOwner(self.compared.comparisons, catalog())
        self.provider = ComparisonProvider(None, runs_owner=self.runs.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(mount.command_registry)
        mount.method_comparison = self.owner

    def reviewable_run(self) -> Any:
        """A completed run the signed caller authored nothing of, the caller its appointed
        reviewer (``EvaluationRouteWorld.lockable_run``)."""
        return self.runs.lockable_run()

    def comparison_id(self, run: Any) -> str:
        return self.compared.compared(run).comparison_id

    def propose(
        self, run: Any, index: int = 0, who: str = "author", key: str | None = None,
        if_match: str | None = None, raw: Any = None, root: str | None = None,
        reason: str | None = None, **changes: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one proposal sent exactly as a client sends it."""
        runs = self.runs
        runs.keys += 1
        moment = runs.world.design.tick()
        self.mount.now = lambda: moment
        session, signed = runs.sessions[who]
        if if_match is None:
            pre = session.precondition({
                "operation_id": PROPOSE, "path_parameters": [], "realm": REALM,
                "tenant_id": signed.tenant_id, "purpose": METHOD_COMPARISON_PURPOSE,
            })  # fmt: skip
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        context = context_body(signed.tenant_id)
        context["guard"]["scope"]["purpose"] = METHOD_COMPARISON_PURPOSE
        if root is not None:
            context["guard"]["budget_root_id"] = root
        if reason is not None:
            context["reason"] = reason
        body = self.compared.proposal_body(run, index, **changes) if raw is None else raw
        key = key or f"proposal-{runs.keys}"
        response = session.post(
            PROPOSALS, {"context": context, "input": unshared(body)},
            HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match,
        )  # fmt: skip
        return response, if_match, key

    def recorded(self, run: Any) -> tuple[Any, ...]:
        return self.compared.comparisons.proposals(
            REALM, self.comparison_id(run), tenant_id=self.runs.tenant
        )


ROUTES = METHOD_COMPARISON_ROUTES
WIRES = ("Wire_c201_ui18_2", "Wire_e201_comparison_inspect")


@cache
def wire_oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("METHOD-COMPARISON-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    result = wire_oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return [f"{i.instance_path}: {i.message}" for i in result.issues]
