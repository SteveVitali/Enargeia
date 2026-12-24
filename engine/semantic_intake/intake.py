"""``SemanticIntake``: the C202 consumer of closed C201 packets, its receipts, evidence views and
evidence needs (07 §3.1; in process, D-SEM01A-1).

Consumption (``packet_received --consume--> accepted|rejected|blocked|duplicate``, guards
``C201_closed_packet_supported``, ``exact_parent_fingerprint``, ``current_allowed_purpose``,
``no_semantic_activation_claim``):

1. Only a closed C201 ``SemanticPacket`` is consumed (``decode_packet``; anything else is refused
   and nothing is recorded).
2. One effect key and one packet ID name one packet: the same packet again is a ``duplicate``
   receipt naming the first; any other packet under either is a conflict, never recorded.
3. A ``source_understanding`` packet is metadata-only: it names no native batch (``rejected``
   ``metadata_packet_names_batch``). A ``native_batch_ready`` packet names an accepted batch,
   resolved by its exact ID in the caller's tenant through native acceptance's stored batch
   inspection (``NativeBatches``), under its ``native-batch:<id>`` locator, for the packet's own
   stream and coverage; its body is never interpreted here.
4. ``admission`` is a recorded admission-desk use review of the caller's tenant whose act is the
   packet kind's (``ACT_OF``) and whose purpose is the packet's ``allowed_evidence_purpose``;
   its exact request is judged again now by the one evaluator (unknown control: refused, nothing
   recorded; a non-permit: ``blocked``).
5. Every versioned ref the packet names is verified by the ``References`` resolver (a placeholder
   all-zero digest never resolves); incompatible native continuity is ``blocked``.
6. An accepted receipt names exactly the resolved refs and the imported evaluation and batch;
   ``semantic_activation_claim`` is always false and nothing here maps, resolves or activates
   meaning.

Evidence views and needs are ``evidence.EvidenceViews``'s; reads re-judge current use at every
read (``use_state``).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from engine.admission import CandidateAdmission
from engine.use_policy import GateFailure, evaluate_use

from .documents import (
    ZERO_HEX,
    decode_packet,
    packet_ref,
    plain,
    receipt_document,
    receipt_ref,
    scoped_id,
)
from .records import Event, IntakeRefusal, NativeBatches, Receipt, References
from .vocabulary import (
    ACT_OF,
    BATCH_LOCATOR_PREFIX,
    NATIVE_BATCH_READY,
    SOURCE_UNDERSTANDING,
    VIEW_OWNER_ID,
)

# The versioned C201 refs of a packet the resolver must verify, by RFC 6901 pointer.
_SINGLE_REFS = ("/envelope/retention_ref", "/stream_ref", "/schema_ref", "/projection_ref",
                "/coverage_ref")  # fmt: skip
_LISTED_REFS = ("/catalog_refs", "/extraction_refs")


def versioned_refs(packet: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """Every versioned C201 ``Ref`` of ``packet`` with its pointer, in a fixed order."""
    found: list[tuple[str, Mapping[str, Any]]] = []
    for pointer in _SINGLE_REFS:
        value: Any = packet
        for part in pointer.strip("/").split("/"):
            value = value[part]
        found.append((pointer, value))
    for pointer in _LISTED_REFS:
        found += [(f"{pointer}/{i}", r) for i, r in enumerate(packet[pointer.strip("/")])]
    return found


@dataclass(frozen=True, slots=True)
class PacketState:
    """One recorded packet as the tenant sees it now (copies; history in order)."""

    packet_id: str
    kind: str
    ref: Mapping[str, Any] = field(repr=False)
    receipts: tuple[Receipt, ...] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False)
    _document: Mapping[str, Any] = field(repr=False)

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body

    @property
    def intake_receipts(self) -> tuple[Receipt, ...]:
        return tuple(r for r in self.receipts if r.purpose == "intake")

    @property
    def status(self) -> str:
        """The latest intake receipt's status (``duplicate`` reads as what it duplicates)."""
        for receipt in reversed(self.intake_receipts):
            if receipt.status != "duplicate":
                return receipt.status
        return "accepted"  # unreachable: the first receipt is never a duplicate


@dataclass
class _Packet:
    realm: str
    tenant_id: str
    document: dict[str, Any]
    ref: dict[str, Any]
    receipts: list[Receipt] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)

    def state(self) -> PacketState:
        return PacketState(
            str(self.document["envelope"]["id"]), str(self.document["kind"]), plain(self.ref),
            tuple(self.receipts), tuple(self.events), plain(self.document),
        )  # fmt: skip

    def event(self, at: datetime, actor: str, action: str, after: Mapping[str, Any] | None,
              *evidence: Mapping[str, Any]) -> None:  # fmt: skip
        before = plain(self.receipts[-2].ref) if len(self.receipts) > 1 else None
        self.events.append(Event(len(self.events) + 1, at, actor, action, before,
                                 plain(after) if after is not None else None,
                                 tuple(plain(e) for e in evidence)))  # fmt: skip


@dataclass(frozen=True, slots=True)
class Consumption:
    """What one consumption decided: the status, the reason and, when accepted, the exact
    consumed refs and imports."""

    status: Literal["accepted", "rejected", "blocked"]
    reason: str
    consumed_refs: tuple[Mapping[str, Any], ...] = ()
    consumed_imports: tuple[Mapping[str, Any], ...] = ()


class SemanticIntake:
    """The semantic intake (module docstring). ``desk`` is the one admission desk (its recorded
    use reviews, policy registry and current-control witness); ``references`` the checked ref
    resolver; ``batches`` native acceptance's stored batch inspection."""

    def __init__(
        self,
        desk: CandidateAdmission,
        references: References,
        batches: NativeBatches,
    ) -> None:
        self.desk = desk
        self.references = references
        self.batches = batches
        self._lock = threading.RLock()
        self._packets: dict[tuple[str, str, str], _Packet] = {}
        self._effects: dict[tuple[str, str, str], str] = {}

    # --- current use ---------------------------------------------------------------------

    def use_state(
        self, realm: str, tenant_id: str, packet: Mapping[str, Any], now: datetime
    ) -> str:
        """``permit`` when the packet's admission is a recorded use review of ``tenant_id`` for
        the packet kind's act and the packet's purpose, and its exact request is permitted now;
        else the reason (``admission_unknown``, ``admission_act_mismatch``,
        ``purpose_mismatch``, ``use_<result>``). Unknown control is refused (unavailable)."""
        review = self.desk.review(realm, str(packet["admission"]["id"]))
        if review is None or review.tenant_id != tenant_id:
            return "admission_unknown"
        if review.scope.get("act") != ACT_OF[str(packet["kind"])]:
            return "admission_act_mismatch"
        if review.scope.get("purpose") != packet["allowed_evidence_purpose"]:
            return "purpose_mismatch"
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise IntakeRefusal("unavailable", "policy_service_unavailable")
        return "permit" if outcome.result == "permit" else f"use_{outcome.result}"

    def unresolved(self, realm: str, tenant_id: str, packet: Mapping[str, Any]) -> list[str]:
        """The pointers of the packet's versioned refs the resolver does not verify now."""
        found = []
        for pointer, ref in versioned_refs(packet):
            if ref["digest"]["hex"] == ZERO_HEX:
                found.append(f"ref_placeholder:{pointer}")
            elif self.references.schema_version(realm, tenant_id, ref) is None:
                found.append(f"ref_unresolved:{pointer}")
        return found

    def resolved(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str:
        version = self.references.schema_version(realm, tenant_id, ref)
        if version is None:
            raise IntakeRefusal("stale", f"ref_not_current:{ref['kind']}/{ref['id']}")
        return version

    # --- consumption ---------------------------------------------------------------------

    def _consume(
        self, realm: str, tenant_id: str, packet: Mapping[str, Any], now: datetime
    ) -> Consumption:
        kind = packet["kind"]
        batch = packet["accepted_batch"]
        if kind == SOURCE_UNDERSTANDING and batch is not None:
            return Consumption("rejected", "metadata_packet_names_batch")
        use = self.use_state(realm, tenant_id, packet, now)
        if use in ("admission_act_mismatch", "purpose_mismatch"):
            return Consumption("rejected", use)
        if use != "permit":
            return Consumption("blocked", use)
        imports: list[Mapping[str, Any]] = [packet["admission"]]
        if kind == NATIVE_BATCH_READY:
            batch_id = str(batch["id"])
            if batch["evidence_locator"] != BATCH_LOCATOR_PREFIX + batch_id:
                return Consumption("rejected", "batch_locator_mismatch")
            found = self.batches.inspect(tenant_id, batch_id)
            if found is None:
                return Consumption("blocked", "batch_unresolved")
            stored = found["batch"]
            if stored["id"] != batch_id:
                return Consumption("rejected", "batch_identity_mismatch")
            stream = packet["stream_ref"]
            if stored["contract_ref"] != {"id": stream["id"], "version": stream["version"]}:
                return Consumption("rejected", "batch_stream_mismatch")
            if stored["coverage_ref"] != packet["coverage_ref"]["id"]:
                return Consumption("rejected", "batch_coverage_mismatch")
            imports.append(batch)
        if packet["native_continuity"]["state"] == "incompatible":
            return Consumption("blocked", "continuity_incompatible")
        missing = self.unresolved(realm, tenant_id, packet)
        if missing:
            return Consumption("blocked", missing[0])
        refs = tuple(ref for _, ref in versioned_refs(packet))
        return Consumption("accepted", "accepted_for_semantic_authoring_only", refs, tuple(imports))

    def _receipt(self, entry: _Packet, status: str, reason: str, consumption: Consumption | None,
                 actor: str, command_id: str, now: datetime) -> Receipt:  # fmt: skip
        identifier = scoped_id("receipt", entry.realm, entry.tenant_id, entry.ref["id"], command_id,
                               str(len(entry.receipts)))  # fmt: skip
        accepted = consumption is not None and consumption.status == "accepted"
        document = receipt_document(
            identifier, entry.document, status, reason, now,
            consumed_refs=consumption.consumed_refs if accepted and consumption else (),
            consumed_imports=consumption.consumed_imports if accepted and consumption else (),
            next_owner_id=VIEW_OWNER_ID if accepted else None,
        )  # fmt: skip
        return Receipt(identifier, "intake", status, document, receipt_ref(document), now, actor,
                       command_id)  # fmt: skip

    def deliver(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> PacketState:
        """Consume one delivered packet (module docstring); returns the recorded packet with its
        new receipt last. Refused before any change: not a closed packet (``invalid``), another
        packet under its effect key or ID (``conflict``), unknown control (``unavailable``)."""
        packet = decode_packet(raw)
        packet_id, effect = str(packet["envelope"]["id"]), str(packet["effect_key"])
        with self._lock:
            entry = self._packets.get((realm, tenant_id, packet_id))
            known = self._effects.get((realm, tenant_id, effect))
            if entry is not None or known is not None:
                if entry is None or known != packet_id or entry.document != packet:
                    raise IntakeRefusal("conflict", "packet_identity_reused")
                return self._duplicate(entry, actor, command_id, now)
            entry = _Packet(realm, tenant_id, packet, packet_ref(packet))
            consumption = self._consume(realm, tenant_id, packet, now)
            receipt = self._receipt(entry, consumption.status, consumption.reason, consumption,
                                    actor, command_id, now)  # fmt: skip
            self._packets[realm, tenant_id, packet_id] = entry
            self._effects[realm, tenant_id, effect] = packet_id
            entry.receipts.append(receipt)
            entry.event(now, actor, f"delivered:{receipt.status}", receipt.ref, entry.ref)
            return entry.state()

    def _duplicate(self, entry: _Packet, actor: str, command_id: str, now: datetime) -> PacketState:
        first = entry.receipts[0]
        receipt = self._receipt(entry, "duplicate", f"duplicate_of:{first.receipt_id}", None,
                                actor, command_id, now)  # fmt: skip
        entry.receipts.append(receipt)
        entry.event(now, actor, "delivered:duplicate", receipt.ref, first.ref)
        return entry.state()

    def redeliver(
        self, realm: str, packet_id: str, *, tenant_id: str, actor: str, command_id: str,
        now: datetime,
    ) -> PacketState:  # fmt: skip
        """Consume a recorded packet again: an accepted packet gets a ``duplicate`` receipt; a
        blocked one has every guard judged again now (a new receipt either way); a rejected one
        is final (``conflict`` ``packet_rejected``: a corrected packet is a new packet)."""
        with self._lock:
            entry = self._entry(realm, tenant_id, packet_id)
            state = entry.state()
            if state.status == "accepted":
                return self._duplicate(entry, actor, command_id, now)
            if state.status == "rejected":
                raise IntakeRefusal("conflict", "packet_rejected")
            consumption = self._consume(realm, tenant_id, entry.document, now)
            receipt = self._receipt(entry, consumption.status, consumption.reason, consumption,
                                    actor, command_id, now)  # fmt: skip
            entry.receipts.append(receipt)
            entry.event(now, actor, f"redelivered:{receipt.status}", receipt.ref, entry.ref)
            return entry.state()

    # --- reads ---------------------------------------------------------------------------

    def _entry(self, realm: str, tenant_id: str, packet_id: str) -> _Packet:
        entry = self._packets.get((realm, tenant_id, packet_id))
        if entry is None:
            raise IntakeRefusal("absent", "packet_absent")
        return entry

    def packet(self, realm: str, packet_id: str, *, tenant_id: str) -> PacketState | None:
        with self._lock:
            entry = self._packets.get((realm, tenant_id, packet_id))
            return None if entry is None else entry.state()

    def packets(self, realm: str, *, tenant_id: str) -> tuple[PacketState, ...]:
        """The tenant's packets in packet-ID order."""
        with self._lock:
            return tuple(
                e.state() for k, e in sorted(self._packets.items()) if k[:2] == (realm, tenant_id)
            )

    def record_selection(self, realm: str, tenant_id: str, packet_id: str, receipt: Receipt,
                         view_ref: Mapping[str, Any]) -> None:  # fmt: skip
        """Append one ``selection`` receipt (the exact parts an evidence view consumed) to the
        packet's history; called by ``EvidenceViews`` under its own checks only."""
        with self._lock:
            entry = self._entry(realm, tenant_id, packet_id)
            entry.receipts.append(receipt)
            entry.event(receipt.at, receipt.actor_id, "selected", receipt.ref, view_ref)


__all__ = ["Consumption", "PacketState", "SemanticIntake", "versioned_refs"]
