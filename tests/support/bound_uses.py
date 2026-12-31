"""The two bound current-use cases of D201 (``/current_use_bindings/derive`` and ``/store``) as a
real policy registry can hold them.

The fixture cites one decision for both acts and states neither the native fields nor the lineage
nor the purpose class of the request. A registry decision names one act, so there are two here, and
the unstated facts are this fixture's own."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from engine.semantic_acceptance import PolicyUseGate, RecordedUse
from engine.use_policy import Evaluation, RecordVersion, UseRequest, UseScope, evaluate_use

from .canonical_commits import EPOCH, TENANT, _d201
from .use_policy import (
    APPOINTMENTS,
    LIFECYCLE_PATH,
    Available,
    decision_json,
    field_policy_json,
    new_registry,
    ref,
    resource_json,
    transition_json,
    value_input,
)

Doc = dict[str, Any]
SET_UP: Final = datetime(2026, 11, 12, 11, 45, tzinfo=UTC)
JUDGED: Final = datetime(2026, 11, 12, 12, 20, tzinfo=UTC)
ACTS: Final = ("derive", "store")
FIELD: Final = "status"


def bound_case(act: str, until: str | None = None) -> Doc:
    """The published case, or the same one for a use that ends at ``until``."""
    found = copy.deepcopy(dict(_d201()["current_use_bindings"][act]))
    if until is not None:
        evaluation = found["f1_evaluation"]
        evaluation["valid_until"] = evaluation["request_scope"]["valid_until"] = until
    return found


@dataclass
class BoundUses:
    """A policy registry that permits exactly the two bound cases, and the evaluations recorded
    against it. ``tenant``: whose they are. ``until``: their end, if not the published one (a test
    at a database's own clock)."""

    tenant: str = TENANT
    until: str | None = None
    registry: Any = field(default_factory=lambda: new_registry(APPOINTMENTS))
    control: Any = field(default_factory=Available)
    held: dict[str, RecordedUse] = field(default_factory=dict)

    def __post_init__(self) -> None:
        scope = bound_case("store", self.until)["f1_evaluation"]["request_scope"]
        resources = [RecordVersion(r["id"], r["version"]) for r in scope["resource_versions"]]
        for resource in resources:
            self.registry.record_resource(resource_json(resource.id), actor="agent", now=SET_UP)
        ((policy),) = scope["field_policy_versions"]
        self.registry.record_field_policy(
            field_policy_json(policy["id"], resources, [FIELD]), actor="assessor", now=SET_UP
        )
        for act in ACTS:
            self.decide(act)
        for resource in resources:
            for frm, to, actor, role, reviewer in LIFECYCLE_PATH:
                self.registry.record_transition(
                    transition_json(resource, frm, to, actor, role, SET_UP,
                                    decisions=[ref(f"decision-{a}") for a in ACTS]),
                    now=SET_UP, reviewer=reviewer,
                )  # fmt: skip

    def decide(self, act: str, **changes: Any) -> None:
        now = changes.pop("now", SET_UP)
        scope = bound_case(act, self.until)["f1_evaluation"]["request_scope"]
        value = decision_json(f"decision-{act}", scope, assessed_at=now,
                              review_by=datetime.fromisoformat(scope["valid_until"]),
                              **changes)  # fmt: skip
        self.registry.record_decision(value, actor="assessor", purpose_class="general", now=now)

    def request(self, act: str, **changes: Any) -> UseRequest:
        scope = bound_case(act, self.until)["f1_evaluation"]["request_scope"]
        inputs = tuple(
            value_input(RecordVersion(r["id"], r["version"]), [FIELD])
            for r in scope["resource_versions"]
        )
        given: Doc = {"scope": UseScope.from_json(scope), "purpose_class": "general",
                      "inputs": inputs, "lineage_complete": True,
                      "tenant_id": self.tenant}  # fmt: skip
        return UseRequest(**(given | changes))

    def record(self, act: str, now: datetime = JUDGED, **changes: Any) -> Doc:
        """The bound case quoting an evaluation recorded at ``now``."""
        request = self.request(act, **changes)
        evaluation = evaluate_use(request, self.registry, self.control, now)
        assert isinstance(evaluation, Evaluation), evaluation
        self.held[evaluation.id] = RecordedUse(evaluation, request)
        binding = bound_case(act, self.until)
        binding["f1_evaluation"] = evaluation.to_json()
        binding["current_policy_epoch_at_gate"] = evaluation.epoch
        return binding

    def recorded(self, tenant_id: str, evaluation_id: str) -> RecordedUse | None:
        return self.held.get(evaluation_id) if tenant_id == self.tenant else None

    def gate(self) -> PolicyUseGate:
        return PolicyUseGate(self.registry, self.control, self)


__all__ = ["ACTS", "EPOCH", "JUDGED", "SET_UP", "BoundUses", "bound_case"]
