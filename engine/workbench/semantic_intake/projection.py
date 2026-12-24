"""The C201-UI14 and SEM-C01 wire documents: a packet's and an evidence view's E201
``ResourceState``, their E201 refs and their immutable history.

A **packet**'s state names its exact C201 packet (E201 ``Ref``: the packet's ID, schema version
and fingerprint hex), its latest intake receipt's status as lifecycle (``accepted``,
``blocked``, ``rejected``), the redelivery action (blocked once rejected) and links to its
receipts and history. An **evidence view**'s state names the view's exact C202 artifact, its
lifecycle (``assembled`` until validated, then ``valid`` or ``blocked``), every recorded
exclusion and blocking reason as omissions, the validation action and links to its parent packet
and selection receipt. History is immutable, in order; another principal is a tenant-scoped
pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from engine.security import DigestKey
from engine.semantic_intake import (
    NEED_KIND,
    NEED_SCHEMA_URI,
    PACKET_KINDS,
    PACKET_SCHEMA_URI,
    RECEIPT_KIND,
    RECEIPT_SCHEMA_URI,
    VIEW_KIND,
    VIEW_SCHEMA_URI,
    Event,
    PacketState,
    ViewState,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

REDELIVER = "c201_ui14_5"
ASSEMBLE = "sem_c01_5"
VALIDATE = "sem_c01_6"
PACKET_KIND = "SemanticPacket"
# The schema of every record kind this owner renders as an E201 ``Ref``: exactly the contracts'
# own definitions. Any other kind (the owner's budget proposal included) has no schema URI and is
# never rendered (ADR-176 §8).
_SCHEMA_OF = {
    PACKET_KIND: PACKET_SCHEMA_URI,
    RECEIPT_KIND: RECEIPT_SCHEMA_URI,
    NEED_KIND: NEED_SCHEMA_URI,
    VIEW_KIND: VIEW_SCHEMA_URI,
}
# The operation that made each history action (by its prefix). A delivery has no E201 operation:
# it is the producer's delivery caller's (D-SEM01A-7), named by the consumer's delivery
# capability until that caller supplies its own.
_OPERATION_OF = {
    "delivered": REDELIVER,
    "redelivered": REDELIVER,
    "selected": ASSEMBLE,
    "assembled": ASSEMBLE,
    "validated": VALIDATE,
}


def packet_ref(state: PacketState) -> Ref:
    return Ref(PACKET_SCHEMA_URI, PACKET_KIND, state.packet_id, str(state.ref["version"]),
               str(state.ref["digest"]["hex"]))  # fmt: skip


def view_ref(state: ViewState) -> Ref:
    return Ref(VIEW_SCHEMA_URI, VIEW_KIND, state.view_id, str(state.ref["version"]),
               str(state.ref["digest"]))  # fmt: skip


def e201_ref(raw: Mapping[str, Any] | None) -> Ref | None:
    """The E201 ``Ref`` of a recorded C201 ``Ref`` or C202 ``ArtifactRef`` (packet kinds name the
    one ``SemanticPacket`` schema); ``None`` stays ``None``."""
    return None if raw is None else record_ref(raw)


def record_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded ref of a known kind; any other kind is refused (503: no
    schema URI is ever invented for it)."""
    kind = PACKET_KIND if raw.get("kind") in PACKET_KINDS else str(raw.get("kind"))
    digest = raw.get("digest")
    hexed = digest.get("hex") if isinstance(digest, Mapping) else digest
    schema = _SCHEMA_OF.get(kind)
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, kind, str(raw["id"]), str(raw["version"]), str(hexed))


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def packet_etag(state: PacketState) -> str:
    return f'"{state.ref["digest"]["hex"][:32]}-{len(state.receipts)}"'


def view_etag(state: ViewState) -> str:
    return f'"{str(state.ref["digest"])[:32]}-{len(state.validations)}"'


def packet_state(
    state: PacketState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    ref = packet_ref(state)
    blocked = "packet_rejected" if state.status == "rejected" else None
    latest = state.intake_receipts[-1]
    omissions = (
        [] if state.status == "accepted" else [f"{state.status}:{latest.document['reason']}"]
    )
    return {
        "ref": ref.wire(),
        "etag": packet_etag(state),
        "lifecycle": state.status,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": omissions,
        "actions": [action(operations, grant, REDELIVER, blocked, "semantic intake operator")],
        "links": [
            _link("receipts", "c201_ui14_4", state.packet_id),
            _link("history", "c201_ui14_3", state.packet_id),
        ],
    }


def view_state(
    state: ViewState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    ref = view_ref(state)
    document = state.document()
    reasons = list(state.validations[-1].reasons) if state.validations else []
    return {
        "ref": ref.wire(),
        "etag": view_etag(state),
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [*document["excluded_scope_reasons"], *(f"blocked:{r}" for r in reasons)],
        "actions": [action(operations, grant, VALIDATE, None, "semantic evidence reviewer")],
        "links": [
            _link("parent_packet", "c201_ui14_2", state.packet_id),
            _link("history", "sem_c01_3", state.view_id),
        ],
    }


def history(events: Sequence[Event], reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order, each naming the operation
    that made it (``_OPERATION_OF``)."""
    entries = []
    for event in events:
        before, after = e201_ref(event.before), e201_ref(event.after)
        cited = [e201_ref(e) for e in event.evidence if "id" in e]
        entries.append({
            "sequence": event.sequence,
            "at": wire_time(event.at),
            "actor_display": actor_display(event.actor_id, reader, key),
            "action": event.action,
            "before_ref": None if before is None else before.wire(),
            "after_ref": None if after is None else after.wire(),
            "operation_id": _OPERATION_OF[event.action.split(":", 1)[0]],
            "evidence_refs": [r.wire() for r in cited if r is not None],
            "outstanding_obligation_refs": [],
        })  # fmt: skip
    return entries
