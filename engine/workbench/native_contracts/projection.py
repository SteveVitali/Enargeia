"""The C201-UI03 wire documents: stream contract, native schema and connector profile states,
history, and the authored documents of connector profiles and capability probe plans.

A record's E201 ``ResourceState`` names its exact head (``ref``: the record kind's schema URI, its
kind, opaque identifier, version and digest), its transport head (``etag``), its lifecycle, the
caller's exact scoped permission on each action with the exact head it acts on as its one
prerequisite, and links to its history and to what it binds.

A **stream contract**'s state says, for each capability it claims, whether that capability is
qualified now for this exact stream version, deployment and epoch (a ``qualified:<name>`` link)
or why not (the omission ``capability_<name>:<reason>``: documentation alone, an observation
only, an unbound schema or connector, an epoch mismatch, a policy that no longer permits, ...),
and whether its schema and connector are bound (``schema_unbound``/``connector_unbound``). Any
omission makes it ``partial``: a claim it carries is not usable as it reads. A **native schema**
is ``recorded`` as the source states it, its unresolved meaning (``declared_type`` null, no units,
a candidate key, ``unknown`` drift) shown as recorded, never filled in. A **connector profile** is
a ``draft`` whose claims are documentation only; a **probe plan** is ``planned`` and ``partial``
with the omission ``probe_not_executed`` (no probe executor exists, D-DISC03A-2).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Final

from engine.native_contracts import (
    CONNECTOR_KIND,
    NATIVE_SCHEMA_KIND,
    PROBE_KIND,
    STREAM_KIND,
    ContractEvent,
    ContractRecord,
    ContractRef,
    ContractVersion,
)
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

OWNER_ROLE: Final = "native contracts"
WITHHELD_OPERATION: Final = "withheld"
ACTIONS: Final = {
    STREAM_KIND: ("c201_ui03_5", "c201_ui03_6"),
    NATIVE_SCHEMA_KIND: ("c201_ui03_11",),
    CONNECTOR_KIND: ("c201_ui03_16",),
    PROBE_KIND: ("c201_ui03_17",),
}
READ_OF: Final = {
    STREAM_KIND: "c201_ui03_2",
    NATIVE_SCHEMA_KIND: "c201_ui03_8",
    CONNECTOR_KIND: "c201_ui03_13",
    PROBE_KIND: "e201_authoring_read",
}
HISTORY_OF: Final = {
    STREAM_KIND: "c201_ui03_3",
    NATIVE_SCHEMA_KIND: "c201_ui03_9",
    CONNECTOR_KIND: "c201_ui03_14",
}
LIFECYCLE: Final = {
    STREAM_KIND: "active",
    NATIVE_SCHEMA_KIND: "recorded",
    CONNECTOR_KIND: "draft",
    PROBE_KIND: "planned",
}


def wire(ref: ContractRef) -> Ref:
    return Ref(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel[:256], "operation_id": operation_id, "resource_id": resource_id[:256]}


def record_state(
    record: ContractRecord,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
    qualifications: Sequence[tuple[str, str | None]] = (),
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one record for the caller (module docstring)."""
    head = record.head
    blocked = "record_retired" if record.retired else None
    actions = [
        action(catalog, grant, op, blocked, OWNER_ROLE, [wire(head.ref)])
        for op in ACTIONS[record.kind]
    ]
    links = []
    if record.kind in HISTORY_OF:
        links.append(_link("history", HISTORY_OF[record.kind], record.record_id))
    else:
        links += [
            _link("version", "e201_authoring_read", f"{v.ref.id}@{v.ref.version}")
            for v in record.versions
        ]
    omissions: list[str] = []
    if record.kind == STREAM_KIND:
        for name, label in (("schema", "c201_ui03_8"), ("connector", "c201_ui03_13")):
            bound = head.bindings.get(name)
            if bound is None:
                omissions.append(f"{name}_unbound")
            else:
                links.append(_link(name, label, bound.id))
        for capability, refusal in qualifications:
            if refusal is None:
                links.append(_link(f"qualified:{capability}", "c201_ui03_2", record.record_id))
            else:
                omissions.append(f"capability_{capability}:{refusal}"[:256])
    elif record.kind == NATIVE_SCHEMA_KIND:
        links.append(_link("stream", "c201_ui03_2", str(head.document["stream_id"])))
    elif record.kind == PROBE_KIND:
        omissions.append("probe_not_executed")
        connector = head.bindings.get("connector")
        if connector is not None:
            links.append(_link("connector", "c201_ui03_13", connector.id))
    lifecycle = "retired" if record.retired else LIFECYCLE[record.kind]
    return {
        "ref": wire(head.ref).wire(),
        "etag": record.etag,
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": sorted(set(omissions)),
        "actions": actions,
        "links": links,
    }


def authored_document(
    version: ContractVersion, reader: GrantScope, key: DigestKey
) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one connector profile or probe plan version."""
    return {
        "kind": version.ref.kind,
        "artifact_ref": wire(version.ref).wire(),
        "body": version.body(),
        "created_at": wire_time(version.recorded_at),
        "author_id": actor_display(version.recorded_by, reader, key),
        "previous_ref": None if version.previous is None else wire(version.previous).wire(),
    }


def history(
    record: ContractRecord,
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order. The reader's own actions
    say ``you``; another principal is a tenant-scoped pseudonym under ``key``; an entry names
    its receipt operation only when the reader retains that receipt."""
    return [_entry(event, receipt, reader, key) for event in record.events]


def _entry(
    event: ContractEvent,
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> dict[str, Any]:
    return {
        "sequence": event.sequence,
        "at": wire_time(event.at),
        "actor_display": actor_display(event.actor_id, reader, key),
        "action": event.action,
        "before_ref": None if event.before is None else wire(event.before).wire(),
        "after_ref": None if event.after is None else wire(event.after).wire(),
        "operation_id": receipt(event.command_id) or WITHHELD_OPERATION,
        "evidence_refs": [dict(r) for r in event.basis],
        "outstanding_obligation_refs": [],
    }
