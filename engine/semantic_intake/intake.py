"""``SemanticIntake``: the C202 consumer of closed C201 packets, its receipts, evidence views and
evidence needs (07 §3.1; in process, D-SEM01A-1).

Consumption (``packet_received --consume--> accepted|rejected|blocked|duplicate``, guards
``C201_closed_packet_supported``, ``exact_parent_fingerprint``, ``current_allowed_purpose``,
``no_semantic_activation_claim``):

1. Only a closed C201 ``SemanticPacket`` is consumed (``decode_packet``; anything else is refused
   and nothing is recorded).
2. One effect key and one packet ID name one packet: the same ID, effect key and fingerprint
   again is a ``duplicate`` receipt naming the first (07 §3.1: a producer retry may re-stamp its
   envelope); any other packet under either is a conflict, never recorded. A duplicate of an
   accepted packet is answered only while its use is current and its refs verified (no completed
   shortcut after a current denial: ``forbidden``/``stale``, nothing recorded). Every string of a
   packet is NUL-free (``invalid`` ``nul_character``). An envelope ``schema_version`` this
   consumer does not support is ``rejected`` (``envelope_schema_unsupported``).
3. A ``source_understanding`` packet is metadata-only: it names no native batch (``rejected``
   ``metadata_packet_names_batch``). A ``native_batch_ready`` packet names an accepted batch,
   resolved by its exact ID in the caller's tenant through native acceptance's stored batch
   inspection (``NativeBatches``), under its ``native-batch:<id>`` locator, for the packet's own
   acquisition stream version, coverage and source epoch, and stored under exactly the packet's
   admission: the batch's ``store`` binding names this batch and its acceptance decision, its F1
   evaluation is exactly the recorded review the packet names, at the batch's policy epoch, and
   its scope holds every observation's resource (``batch_binding``).
4. ``admission`` is a recorded admission-desk use review of the caller's tenant whose act is the
   packet kind's (``ACT_OF``), whose purpose is the packet's ``allowed_evidence_purpose``, whose
   locator is ``f1-use-evaluation:<id>`` and whose epoch is the packet's ``policy_epoch`` (a
   canonical decimal); its candidates cover every catalog object the packet names and every
   object its stream acquires from (``References.stream_sources``). Any mismatch is ``rejected``.
   Its exact request is judged again now by the one evaluator (unknown control: refused, nothing
   recorded; a non-permit: ``blocked``), so a hold on any of the packet's sources blocks it.
5. Every versioned ref the packet names is verified by the ``References`` resolver (a placeholder
   all-zero digest never resolves); incompatible native continuity is ``blocked``.
6. An accepted receipt names exactly the resolved refs and the imported evaluation and batch;
   ``semantic_activation_claim`` is always false and nothing here maps, resolves or activates
   meaning.

Evidence views and needs are ``evidence.EvidenceViews``'s; every act and read re-judges current
use (``use_state``; ADR-176).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from engine.admission import CandidateAdmission, UseReview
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
    EVALUATION_LOCATOR_PREFIX,
    NATIVE_BATCH_READY,
    SOURCE_UNDERSTANDING,
    STREAM_REF_KIND,
    SUPPORTED_ENVELOPE_VERSIONS,
    VIEW_OWNER_ID,
)

# The versioned C201 refs of a packet the resolver must verify, by RFC 6901 pointer.
_SINGLE_REFS = ("/envelope/retention_ref", "/stream_ref", "/schema_ref", "/projection_ref",
                "/coverage_ref")  # fmt: skip
_LISTED_REFS = ("/catalog_refs", "/extraction_refs")
# Admission mismatches no later state can clear (the review and the packet are immutable).
_REJECTING = ("admission_act_mismatch", "purpose_mismatch", "admission_locator_mismatch",
              "policy_epoch_unsupported", "policy_epoch_mismatch")  # fmt: skip
_NOT_COVERING = "admission_not_covering:"
_MAX_EPOCH_DIGITS = 20

Verdict = Literal["accepted", "rejected", "blocked"]


def rejects(reason: str) -> bool:
    """Whether a ``use_state`` reason is a permanent admission mismatch (``rejected``)."""
    return reason in _REJECTING or reason.startswith(_NOT_COVERING)


def _canonical_epoch(value: object) -> bool:
    """A canonical non-negative decimal epoch (F1 epochs are integers)."""
    return (
        isinstance(value, str) and 0 < len(value) <= _MAX_EPOCH_DIGITS and value.isascii()
        and value.isdigit() and (value == "0" or not value.startswith("0"))
    )  # fmt: skip


def _version_key(ref: Mapping[str, Any]) -> tuple[str, str]:
    return str(ref.get("id")), str(ref.get("version"))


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

    def latest_intake(self) -> Receipt | None:
        """The latest intake receipt (a selection receipt never moves the packet)."""
        return next((r for r in reversed(self.receipts) if r.purpose == "intake"), None)

    def event(self, at: datetime, actor: str, action: str, before: Mapping[str, Any] | None,
              after: Mapping[str, Any] | None, *evidence: Mapping[str, Any]) -> None:  # fmt: skip
        self.events.append(Event(len(self.events) + 1, at, actor, action,
                                 plain(before) if before is not None else None,
                                 plain(after) if after is not None else None,
                                 tuple(plain(e) for e in evidence)))  # fmt: skip


@dataclass(frozen=True, slots=True)
class Consumption:
    """What one consumption decided: the status, the reason and, when accepted, the exact
    consumed refs and imports."""

    status: Verdict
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
        """``permit`` when the packet's admission is a recorded use review of ``tenant_id`` that
        is exactly the packet's (``admission``) and its exact request is permitted now; else the
        reason (``admission_unknown``, ``admission_act_mismatch``, ``purpose_mismatch``,
        ``admission_locator_mismatch``, ``policy_epoch_unsupported``, ``policy_epoch_mismatch``,
        ``admission_not_covering:<pointer>``, ``ref_unresolved:/stream_ref``, ``use_<result>``).
        Unknown control is refused (unavailable)."""
        review, reason = self.admission(realm, tenant_id, packet)
        if review is None:
            return reason
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise IntakeRefusal("unavailable", "policy_service_unavailable")
        return "permit" if outcome.result == "permit" else f"use_{outcome.result}"

    def admission(
        self, realm: str, tenant_id: str, packet: Mapping[str, Any]
    ) -> tuple[UseReview | None, str]:
        """The recorded review the packet's ``admission`` names when it is exactly the packet's
        (module docstring, 4), else ``None`` and the reason."""
        admission = packet["admission"]
        review = self.desk.review(realm, str(admission["id"]))
        if review is None or review.tenant_id != tenant_id:
            return None, "admission_unknown"
        if review.scope.get("act") != ACT_OF[str(packet["kind"])]:
            return None, "admission_act_mismatch"
        if review.scope.get("purpose") != packet["allowed_evidence_purpose"]:
            return None, "purpose_mismatch"
        if admission["evidence_locator"] != EVALUATION_LOCATOR_PREFIX + str(admission["id"]):
            return None, "admission_locator_mismatch"
        if not _canonical_epoch(packet["policy_epoch"]):
            return None, "policy_epoch_unsupported"
        if packet["policy_epoch"] != str(review.evaluation.epoch):
            return None, "policy_epoch_mismatch"
        covered = set(review.candidates)
        for index, ref in enumerate(packet["catalog_refs"]):
            if ref["id"] not in covered:
                return None, f"{_NOT_COVERING}/catalog_refs/{index}"
        sources = self.references.stream_sources(realm, tenant_id, packet["stream_ref"])
        if sources is None:
            return None, "ref_unresolved:/stream_ref"
        if not set(sources) <= covered:
            return None, f"{_NOT_COVERING}/stream_ref"
        return review, "permit"

    def batch_binding(
        self, realm: str, tenant_id: str, packet: Mapping[str, Any]
    ) -> tuple[Verdict, str]:
        """``("accepted", "")`` when the packet's accepted batch is stored exactly for it (module
        docstring, 3), else the status and reason. A store that cannot answer is refused."""
        batch = packet["accepted_batch"]
        batch_id = str(batch["id"])
        if batch["evidence_locator"] != BATCH_LOCATOR_PREFIX + batch_id:
            return "rejected", "batch_locator_mismatch"
        found = self.batches.inspect(tenant_id, batch_id)
        if found is None:
            return "blocked", "batch_unresolved"
        stored = found["batch"]
        if stored.get("id") != batch_id:
            return "rejected", "batch_identity_mismatch"
        stream = packet["stream_ref"]
        if stream["kind"] != STREAM_REF_KIND or stored.get("contract_ref") != {
            "id": stream["id"], "version": stream["version"]
        }:  # fmt: skip
            return "rejected", "batch_stream_mismatch"
        if stored.get("coverage_ref") != packet["coverage_ref"]["id"]:
            return "rejected", "batch_coverage_mismatch"
        if stored.get("resource_epoch") != packet["native_continuity"]["source_epoch"]:
            return "rejected", "batch_epoch_mismatch"
        binding = found.get("store_binding")
        f2 = binding.get("policy_binding") if isinstance(binding, Mapping) else None
        f1 = f2.get("f1_evaluation") if isinstance(f2, Mapping) else None
        if (
            not isinstance(binding, Mapping) or not isinstance(f2, Mapping)
            or not isinstance(f1, Mapping) or binding.get("batch_id") != batch_id
            or binding.get("acceptance_decision_ref") != stored.get("acceptance_decision_ref")
        ):  # fmt: skip
            return "rejected", "batch_store_binding_differs"
        if f1.get("id") != packet["admission"]["id"]:
            return "rejected", "admission_not_batch_store_evaluation"
        review = self.desk.review(realm, str(f1["id"]))
        if review is None or plain(review.evaluation.to_json()) != plain(f1):
            return "rejected", "batch_store_evaluation_differs"
        epoch = f1.get("policy_epoch")
        if f2.get("current_policy_epoch_at_gate") != epoch or stored.get("policy_epoch") != epoch:
            return "rejected", "batch_policy_epoch_differs"
        scope = {_version_key(r) for r in f1["request_scope"]["resource_versions"]}
        for index, observation in enumerate(found.get("observations", ())):
            if _version_key(observation["resource_ref"]) not in scope:
                return "rejected", f"batch_resource_not_covered:/observations/{index}"
        return "accepted", ""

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

    @staticmethod
    def packet_refusal(packet: Mapping[str, Any]) -> str | None:
        """The packet's own permanent rejection, judged before any recorded or current state is
        read (module docstring, 2 and 3): ``envelope_schema_unsupported`` or
        ``metadata_packet_names_batch``; ``None`` when neither applies."""
        if packet["envelope"]["schema_version"] not in SUPPORTED_ENVELOPE_VERSIONS:
            return "envelope_schema_unsupported"
        if packet["kind"] == SOURCE_UNDERSTANDING and packet["accepted_batch"] is not None:
            return "metadata_packet_names_batch"
        return None

    def _consume(
        self, realm: str, tenant_id: str, packet: Mapping[str, Any], now: datetime
    ) -> Consumption:
        kind = packet["kind"]
        batch = packet["accepted_batch"]
        refusal = self.packet_refusal(packet)
        if refusal is not None:
            return Consumption("rejected", refusal)
        use = self.use_state(realm, tenant_id, packet, now)
        if rejects(use):
            return Consumption("rejected", use)
        if use != "permit":
            return Consumption("blocked", use)
        imports: list[Mapping[str, Any]] = [packet["admission"]]
        if kind == NATIVE_BATCH_READY:
            status, reason = self.batch_binding(realm, tenant_id, packet)
            if status != "accepted":
                return Consumption(status, reason)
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
                if (
                    entry is None or known != packet_id
                    or entry.document["fingerprint"] != packet["fingerprint"]
                ):  # fmt: skip
                    raise IntakeRefusal("conflict", "packet_identity_reused")
                return self._duplicate(entry, "delivered", actor, command_id, now)
            entry = _Packet(realm, tenant_id, packet, packet_ref(packet))
            consumption = self._consume(realm, tenant_id, packet, now)
            receipt = self._receipt(entry, consumption.status, consumption.reason, consumption,
                                    actor, command_id, now)  # fmt: skip
            self._packets[realm, tenant_id, packet_id] = entry
            self._effects[realm, tenant_id, effect] = packet_id
            entry.receipts.append(receipt)
            entry.event(now, actor, f"delivered:{receipt.status}", None, receipt.ref, entry.ref)
            return entry.state()

    def _duplicate(self, entry: _Packet, how: str, actor: str, command_id: str,
                   now: datetime) -> PacketState:  # fmt: skip
        """A ``duplicate`` receipt naming the first. Of an accepted packet only while its use is
        current and its refs verified: no completed shortcut after a current denial."""
        if entry.state().status == "accepted":
            use = self.use_state(entry.realm, entry.tenant_id, entry.document, now)
            if use != "permit":
                raise IntakeRefusal("forbidden", use)
            missing = self.unresolved(entry.realm, entry.tenant_id, entry.document)
            if missing:
                raise IntakeRefusal("stale", missing[0])
        first = entry.receipts[0]
        previous = entry.latest_intake()
        receipt = self._receipt(entry, "duplicate", f"duplicate_of:{first.receipt_id}", None,
                                actor, command_id, now)  # fmt: skip
        entry.receipts.append(receipt)
        entry.event(now, actor, f"{how}:duplicate", None if previous is None else previous.ref,
                    receipt.ref, first.ref)  # fmt: skip
        return entry.state()

    def redeliver(
        self, realm: str, packet_id: str, *, tenant_id: str, actor: str, command_id: str,
        now: datetime,
    ) -> PacketState:  # fmt: skip
        """Consume a recorded packet again: an accepted packet gets a ``duplicate`` receipt only
        while its use is current and its refs verified (else ``forbidden``/``stale``, nothing
        recorded); a blocked one has every guard judged again now (a new receipt either way); a
        rejected one is final (``conflict`` ``packet_rejected``: a corrected packet is a new
        packet)."""
        with self._lock:
            entry = self._entry(realm, tenant_id, packet_id)
            state = entry.state()
            if state.status == "accepted":
                return self._duplicate(entry, "redelivered", actor, command_id, now)
            if state.status == "rejected":
                raise IntakeRefusal("conflict", "packet_rejected")
            previous = entry.latest_intake()
            consumption = self._consume(realm, tenant_id, entry.document, now)
            receipt = self._receipt(entry, consumption.status, consumption.reason, consumption,
                                    actor, command_id, now)  # fmt: skip
            entry.receipts.append(receipt)
            entry.event(now, actor, f"redelivered:{receipt.status}",
                        None if previous is None else previous.ref, receipt.ref,
                        entry.ref)  # fmt: skip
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
            entry.event(receipt.at, receipt.actor_id, "selected", None, receipt.ref, view_ref)


__all__ = ["Consumption", "PacketState", "SemanticIntake", "rejects", "versioned_refs"]
