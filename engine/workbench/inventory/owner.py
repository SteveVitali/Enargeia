"""The ARCH-C01 owner: the operational capability inventory and the storage components' state,
history and health.

``read_inventory`` serves the five ARCH-C01 reads after the shared current-scope check (identity,
current-control witness, provider, grant scope for the inventory purpose and the exact
operation permission):

* ``arch_c01_4`` (``GET /v1/engine/capabilities``): one E201 ``CapabilityDescriptor`` per adopted
  capability the caller may use. Each operation's permission is decided under the caller's
  current grant for that operation's own purpose (the purpose its owner declares; the inventory
  grant only for an operation no owner declares a purpose for), so a grant under one purpose never
  shows another purpose's operations; a purpose whose grant is unknown omits its operations and
  marks the page partial (``purpose_grant_unknown``). Each permitted operation's availability is
  ``available`` only when its owner is installed in this runtime (else
  ``unsupported``/``handler_unavailable``), and the capability's ``feature_state`` is computed
  over the permitted operations only (their installation alone; an unpermitted operation's
  installation is never disclosed): ``supported`` (every one installed), ``disabled`` (some) or
  ``future_unimplemented`` (none). Nothing is inferred from the design catalog alone; the
  registration bootstrap (``/workbench/registration``) stays the designed list.
* ``arch_c01_1``/``2``/``3``/``5``: the D201 storage ``Component`` inventory, one component's
  state and document, its history and its latest G5 ``MetricObservation``, from the connected
  ``ComponentSource`` (the storage and release owners). Every component document is validated
  against the registered D201 ``Component`` schema by the one schema validator before it is
  served; a health observation must be the closed G5 shape (finite measures only). A history
  entry names its actor by the tenant-scoped pseudonym (``resources.actor_display``), never the
  source's principal ID. A missing source is a typed 503
  (``components_unavailable``); an invalid or unanswered one is unknown current state (503),
  never a placeholder.

Django-free: the view adapter is ``engine.workbench.views.inventory``.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.codec import D201_CONTRACTS_SHA256, D201_SCHEMA_ID
from engine.schemas import InstanceError, schema_validator
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, CommandService, Ref, schema_digest
from ..registration import GrantScope
from ..resources import (
    E201,
    actor_display,
    digest_of,
    history_page,
    page,
    permitted,
    query_parameters,
    wire_time,
)

INVENTORY_PURPOSE: Final = "operations inventory"
READS: Final = ("arch_c01_1", "arch_c01_2", "arch_c01_3", "arch_c01_4", "arch_c01_5")
OWNER_ROLE: Final = "operations inventory"
COMPONENT_SCHEMA: Final = "urn:enargeia:phase2:D201:contracts:1"
_DEPENDENCY_ERRORS: Final = (TimeoutError, ConnectionError)
# G5 P01_contract /design_schema/$defs/MetricObservation (closed; the G5 contract is not in the
# schema registry, D-OPS01-5).
_METRIC_MEMBERS: Final = frozenset(
    {"metric", "window_start", "window_end", "eligible", "success", "failed", "unknown",
     "excluded_invalid", "p50", "p95", "unit", "clock_basis", "scope", "status"}
)  # fmt: skip
_METRIC_STATUS: Final = ("measured", "synthetic", "unknown")
GRANT_UNKNOWN: Final = "purpose_grant_unknown"
# Whether the caller may use an operation under its own purpose's current grant (``None``: that
# grant is unknown now).
Permits = Callable[[str], bool | None]


@dataclass(frozen=True, slots=True)
class ComponentRecord:
    """One storage component as its owner reports it."""

    document: Mapping[str, Any] = field(repr=False)
    lifecycle: str
    observed_at: datetime
    evidence_refs: tuple[Ref, ...] = ()


@dataclass(frozen=True, slots=True)
class ComponentEvent:
    at: datetime
    actor_id: str
    action: str
    evidence_refs: tuple[Ref, ...]


class ComponentSource(Protocol):
    """The storage and release owners' component state; ``None`` or a timeout is unknown."""

    def components(self, grant: GrantScope) -> tuple[ComponentRecord, ...] | None: ...

    def history(
        self, grant: GrantScope, component_id: str
    ) -> tuple[ComponentEvent, ...] | None: ...

    def health(self, grant: GrantScope, component_id: str) -> Mapping[str, Any] | None: ...


def _ask[T](lookup: Callable[..., T | None], *args: object) -> T:
    try:
        answer = lookup(*args)
    except _DEPENDENCY_ERRORS:
        raise CommandRefusal("current_authority_unknown", 503, "component_dependency") from None
    if answer is None:
        raise CommandRefusal("current_authority_unknown", 503, "component_unanswered")
    return answer


def _component(record: ComponentRecord) -> dict[str, Any]:
    document = dict(record.document)
    try:
        result = schema_validator().validate(
            document, COMPONENT_SCHEMA, "/$defs/Component", version="1",
            digest=D201_CONTRACTS_SHA256,
        )  # fmt: skip
    except InstanceError:
        raise CommandRefusal("current_authority_unknown", 503, "component_document") from None
    if not result.valid:
        raise CommandRefusal("current_authority_unknown", 503, "component_document")
    return document


def _count(value: object) -> bool:
    return type(value) is int and value >= 0


def metric_observation(value: object, guard: str = "health_document") -> dict[str, Any]:
    """The closed G5 ``MetricObservation``: exact members, types and status (else unknown
    current state, 503 under ``guard``). Shared with the ARCH-C18 metrics reads."""
    if type(value) is not dict:
        raise CommandRefusal("current_authority_unknown", 503, guard)
    texts = ("metric", "window_start", "window_end", "unit", "clock_basis", "scope")
    counts = ("eligible", "success", "failed", "unknown", "excluded_invalid")
    if (
        set(value) != _METRIC_MEMBERS
        or value.get("status") not in _METRIC_STATUS
        or not all(type(value[k]) is str and value[k] for k in texts)
        or not all(_count(value[k]) for k in counts)
        or not all(
            value[k] is None
            or (type(value[k]) in (int, float) and math.isfinite(value[k]) and value[k] >= 0)
            for k in ("p50", "p95")
        )
    ):
        raise CommandRefusal("current_authority_unknown", 503, guard)
    return dict(value)


def component_ref(component_id: str) -> Ref:
    return Ref(D201_SCHEMA_ID, "Component", component_id)


class CapabilityInventory:
    """The ARCH-C01 reads over the catalog, the runtime's installation and a component source."""

    def __init__(
        self,
        catalog: Catalog,
        installed: Callable[[str], bool],
        components: ComponentSource | None,
        purpose_of: Callable[[str], str | None] = lambda operation_id: None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.catalog = catalog
        self.installed = installed
        self.components = components
        self.purpose_of = purpose_of
        self.pseudonyms = pseudonyms or DigestKey.generate()

    # --- arch_c01_4 -------------------------------------------------------------------------

    def descriptors(
        self, grant: GrantScope, permits: Permits | None = None
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Every capability the caller may use, in catalog order, with its live availability,
        and the page omissions. ``permits`` decides an operation under its own purpose's grant
        (default: ``grant`` alone)."""
        decide = permits or (lambda op: permitted(self.catalog, grant, op))
        out = []
        unknown = False
        for row in self.catalog.manifest()["capabilities"]:
            ops = []
            for op in row["operation_ids"]:
                allowed = decide(op)
                unknown = unknown or allowed is None
                if allowed is True:
                    ops.append(op)
            if not ops:
                continue
            installed = [op for op in ops if self.installed(op)]
            if len(installed) == len(ops):
                feature = "supported"
            else:
                feature = "disabled" if installed else "future_unimplemented"
            digest = schema_digest(row)
            out.append(
                {
                    "capability_id": row["id"],
                    "schema_digest": digest,
                    "operations": [self._availability(op) for op in ops],
                    "ui_route": row["ui_route"],
                    "producer_contract_ref": Ref(
                        E201, "CapabilityDescriptor", row["id"], self.catalog.version, digest
                    ).wire(),
                    "current_policy_epoch": grant.policy_epoch,
                    "feature_state": feature,
                }
            )
        return out, [GRANT_UNKNOWN] if unknown else []

    def _availability(self, operation_id: str) -> dict[str, Any]:
        available = self.installed(operation_id)
        http = self.catalog.operation(operation_id).http()["operation"]
        return {
            "operation_id": operation_id,
            "state": "available" if available else "unsupported",
            "reason_code": None if available else "handler_unavailable",
            "prerequisite_refs": [],
            "owner_role": self.catalog.operation(operation_id).handler,
            "precondition_operation_id": (
                "e201_precondition_read" if "x-precondition" in http else None
            ),
        }

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
        permits: Permits | None = None,
    ) -> dict[str, Any]:
        """One of the five reads for ``grant`` (already checked for ``operation_id``);
        ``permits`` decides each operation of the capability read under its own purpose."""
        if operation_id == "arch_c01_4":
            cursor, limit, only = query_parameters(query)
            descriptors, omissions = self.descriptors(grant, permits)
            rows = [d for d in descriptors if only is None or d["capability_id"] == only]
            names = [str(d["capability_id"]) for d in rows]
            if cursor is not None and cursor not in names:
                raise CommandRefusal("invalid_request", 400, "cursor_parameter")
            start = 0 if cursor is None else names.index(cursor) + 1
            listed = rows[start : start + limit]
            after = names[start + limit - 1] if start + limit < len(rows) else None
            return page(listed, after, omissions, grant, "CapabilityPage")
        if self.components is None:
            raise CommandRefusal("dependency_unavailable", 503, "components_unavailable")
        source = self.components
        records = {str(r.document.get("component_id")): r for r in _ask(source.components, grant)}
        if operation_id == "arch_c01_1":
            cursor, limit, only = query_parameters(query)
            ids = sorted(i for i in records if (only is None or i == only)
                         and (cursor is None or i > cursor))  # fmt: skip
            shown = ids[:limit]
            more = shown[-1] if len(ids) > limit else None
            items = [_component(records[i]) for i in shown]
            return page(items, more, [], grant, "ComponentPage")
        record = records.get(identifier)
        if record is None:
            raise CommandRefusal("absent", 404, "component_absent")
        state = self._state(record, grant, now)
        if operation_id == "arch_c01_2":
            return {"state": state, "document": _component(record)}
        if operation_id == "arch_c01_5":
            return {
                "state": state,
                "document": metric_observation(_ask(source.health, grant, identifier)),
            }
        cursor, limit, only = query_parameters(query)
        entries = [
            {
                "sequence": index,
                "at": wire_time(event.at),
                "actor_display": actor_display(event.actor_id, grant, self.pseudonyms),
                "action": event.action,
                "before_ref": None,
                "after_ref": component_ref(identifier).wire(),
                "operation_id": event.action,
                "evidence_refs": [r.wire() for r in event.evidence_refs],
                "outstanding_obligation_refs": [],
            }
            for index, event in enumerate(_ask(source.history, grant, identifier))
        ]
        return history_page(entries, cursor, limit, only, grant, "ComponentHistory")

    def _state(self, record: ComponentRecord, grant: GrantScope, now: datetime) -> dict[str, Any]:
        document = _component(record)
        return {
            "ref": component_ref(str(document["component_id"])).wire(),
            "etag": digest_of({"document": document, "lifecycle": record.lifecycle})[:32],
            "lifecycle": record.lifecycle,
            "observed_at": wire_time(record.observed_at),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": [],
            "actions": [],
            "links": [
                {
                    "rel": "history",
                    "operation_id": "arch_c01_3",
                    "resource_id": str(document["component_id"]),
                },
                {
                    "rel": "health",
                    "operation_id": "arch_c01_5",
                    "resource_id": str(document["component_id"]),
                },
            ],
        }


def read_inventory(
    service: CommandService,
    inventory: CapabilityInventory | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one ARCH-C01 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, INVENTORY_PURPOSE, operation_id, now)
    if inventory is None:
        raise CommandRefusal("dependency_unavailable", 503, "inventory_unavailable")
    catalog = inventory.catalog

    def permits(op: str) -> bool | None:
        purpose = inventory.purpose_of(op)
        if purpose is None or purpose == INVENTORY_PURPOSE:
            return permitted(catalog, grant, op)
        try:
            service.scope_for(context, purpose, op, now)
        except CommandRefusal as refusal:
            if refusal.status in (403, 404):
                return False  # no current grant of that purpose permits it
            if refusal.status == 503:
                return None  # that purpose's grant is unknown now: omitted, page partial
            raise
        return True

    return inventory.read(operation_id, grant, identifier, query, now, permits)
