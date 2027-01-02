"""Fixtures of the ARCH-C17/C18 route tests (ADR-221).

``QualificationProvider`` is the injected ``CommandProvider``: the catalog provider's root, control
generation and epoch, with every ARCH-C17/C18 operation and the protocol's own operations granted
under the ``operations qualification`` purpose (``permissions`` narrows what a principal holds).
``FixtureCases`` records case results by case ID; ``FixtureSources`` answers metrics, metric
history, costs and audit entries, and can be told to lose its answer or raise.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from engine.security import SecurityContext
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import Ref
from engine.workbench.qualification import (
    COMMANDS,
    QUALIFICATION_PURPOSE,
    READS,
    MetricEvent,
    MetricRecord,
)
from engine.workbench.registration import GrantScope

from .source_catalog import PROTOCOL_OPERATIONS, CatalogProvider, grant

OPERATIONS = PROTOCOL_OPERATIONS | frozenset(READS) | frozenset(COMMANDS)
PERMISSIONS = frozenset(catalog().operation(op).permission for op in OPERATIONS)


@dataclass
class QualificationProvider(CatalogProvider):
    holds: dict[str, frozenset[str]] = field(default_factory=dict)  # principal -> permissions

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        operations = OPERATIONS if purpose == QUALIFICATION_PURPOSE else PROTOCOL_OPERATIONS
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch, operations=operations, permissions=PERMISSIONS,
        )  # fmt: skip
        held = self.holds.get(context.principal_id, scope.permissions)
        return replace(scope, permissions=held - self.removed)


@dataclass
class FixtureCases:
    results: dict[str, tuple[str, tuple[Ref, ...]]] = field(default_factory=dict)
    raising: bool = False

    def result(self, grant: GrantScope, case_ref: Ref) -> tuple[str, tuple[Ref, ...]] | None:
        if self.raising:
            raise TimeoutError
        return self.results.get(case_ref.id)


def metric_observation(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "metric": "api_availability", "window_start": "2026-12-28T11:00:00Z",
        "window_end": "2026-12-28T12:00:00Z", "eligible": 20, "success": 19, "failed": 1,
        "unknown": 0, "excluded_invalid": 0, "p50": 0.2, "p95": None, "unit": "seconds",
        "clock_basis": "gateway", "scope": "fixture", "status": "synthetic",
    }  # fmt: skip
    return body | changes


def cost_readout(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "basis": "scenario", "period_start": "2026-12-01T00:00:00Z",
        "period_end": "2026-12-28T00:00:00Z", "root_refs": [], "lines": [],
        "known_subtotals": [], "unpriced_categories": ["compute"], "whole_cost_known": False,
        "correct_useful_count": None, "cost_per_correct_useful": None,
        "allocation_policy_ref": Ref("urn:enargeia:test:1", "AllocationPolicy", "p1").wire(),
    }  # fmt: skip
    return body | changes


def audit_entry(actor_id: str, **changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "audit-1", "at": "2026-12-28T12:00:00Z", "actor_id": actor_id,
        "realm": "synthetic", "operation_id": "arch_c17_4", "target_refs": [],
        "effect_key": None, "result_code": "accepted", "evidence_refs": [],
        "redaction_codes": [],
    }  # fmt: skip
    return body | changes


@dataclass
class FixtureSources:
    metric_records: list[MetricRecord] = field(default_factory=list)
    events: dict[str, tuple[MetricEvent, ...]] = field(default_factory=dict)
    cost_items: list[dict[str, Any]] = field(default_factory=list)
    audit_items: list[dict[str, Any]] = field(default_factory=list)
    lose: set[str] = field(default_factory=set)  # answers None
    raising: set[str] = field(default_factory=set)  # raises TimeoutError

    def _answer(self, name: str, value: Any) -> Any:
        if name in self.raising:
            raise TimeoutError
        return None if name in self.lose else value

    def metrics(self, grant: GrantScope) -> tuple[MetricRecord, ...] | None:
        result: tuple[MetricRecord, ...] | None = self._answer(
            "metrics", tuple(self.metric_records)
        )
        return result

    def metric_history(self, grant: GrantScope, metric_id: str) -> tuple[MetricEvent, ...] | None:
        result: tuple[MetricEvent, ...] | None = self._answer(
            "metric_history", self.events.get(metric_id, ())
        )
        return result

    def costs(self, grant: GrantScope) -> tuple[dict[str, Any], ...] | None:
        result: tuple[dict[str, Any], ...] | None = self._answer("costs", tuple(self.cost_items))
        return result

    def audit(self, grant: GrantScope) -> tuple[dict[str, Any], ...] | None:
        result: tuple[dict[str, Any], ...] | None = self._answer("audit", tuple(self.audit_items))
        return result


__all__ = [
    "OPERATIONS",
    "PERMISSIONS",
    "FixtureCases",
    "FixtureSources",
    "QualificationProvider",
    "audit_entry",
    "cost_readout",
    "metric_observation",
]
