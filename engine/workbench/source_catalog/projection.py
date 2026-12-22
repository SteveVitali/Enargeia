"""The C201-UI01/UI04 wire documents: catalog object and source group states and history.

A record's E201 ``ResourceState`` names its exact head (``ref``: the C201 schema of its record kind,
its kind, opaque identifier, version and digest), its transport head (``etag``), its lifecycle
(an object's readiness, or a group's ``frozen``/``retired``), the caller's exact scoped permission
on each action and why one is blocked, and, as links, what depends on it (objects naming it as a
parent, groups naming it as a member), an object's parents and a group's members with each
member's eligibility when the head was frozen. A group whose head has a member that is not
current is ``partial`` and says which members are omitted. Each resource action names, as its one
prerequisite, the exact head it acts on: a client echoes it, never computes it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey
from engine.source_catalog import GROUP_KIND, CatalogRef, Event, RecordState

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

OWNER_ROLE: Final = "source catalog"
WITHHELD_OPERATION: Final = "withheld"
OBJECT_ACTIONS: Final = ("c201_ui01_5", "c201_ui01_6")
GROUP_ACTIONS: Final = ("c201_ui04_5", "c201_ui04_6", "c201_ui04_7")


def wire(ref: CatalogRef) -> Ref:
    return Ref(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id[:256]}


def _read_of(kind: str) -> str:
    return "c201_ui04_2" if kind == GROUP_KIND else "c201_ui01_2"


def record_state(
    state: RecordState,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
    dependents: tuple[CatalogRef, ...],
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one catalog object or source group for the caller."""
    group = state.kind == GROUP_KIND
    head = state.head
    blocked = "record_retired" if state.retired else None
    operations = GROUP_ACTIONS if group else OBJECT_ACTIONS
    actions = [
        action(catalog, grant, op, blocked, OWNER_ROLE, [wire(head.ref)]) for op in operations
    ]
    history = "c201_ui04_3" if group else "c201_ui01_3"
    links = [_link("history", history, state.record_id)]
    links += [_link("dependent", _read_of(r.kind), r.id) for r in dependents]
    omissions: list[str] = []
    if group:
        lifecycle = "retired" if state.retired else "frozen"
        for member in head.members:
            links.append(_link(f"member_{member.state}", _read_of(member.ref.kind), member.ref.id))
            if member.state != "current":
                omissions.append(f"member_{member.state}")
    else:
        lifecycle = str(head.document["readiness"])
        links += [_link("parent", "c201_ui01_2", p["id"]) for p in head.document["parent_refs"]]
    return {
        "ref": wire(head.ref).wire(),
        "etag": state.etag,
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": sorted(set(omissions)),
        "actions": actions,
        "links": links,
    }


def history(
    state: RecordState,
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order. The reader's own actions
    say ``you``; another principal is a tenant-scoped pseudonym under ``key``; an entry names
    its receipt operation only when the reader retains that receipt."""
    return [_entry(event, receipt, reader, key) for event in state.events]


def _entry(
    event: Event, receipt: Callable[[str], str | None], reader: GrantScope, key: DigestKey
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
