"""Semantic packet intake: the C202 consumer of closed C201 packets, selective receipts, evidence
views and evidence needs (C201 §§3, 6; 07 §3.1; C201-UI14, SEM-C01).

The first semantic consumer of native intake: a ``source_understanding`` (metadata-only) or
``native_batch_ready`` packet is consumed only as the closed C201 ``SemanticPacket`` it is, under
its recorded current use, into a ``ConsumerReceipt`` that never claims semantic activation; a
task-scoped C202 ``SemanticEvidenceView`` selects exactly the parts it consumed (its selection
receipt) and proposes ``EvidenceNeed`` records for what is missing, which never fetch.

* ``vocabulary``: schema identities, packet kinds, the act per kind, sections and need acts;
* ``records``: the refusal type, recorded values and the three seams (``References``,
  ``NativeBatches``, ``EvidenceInbox``);
* ``documents``: closed decoding and the receipt, need and view builders and their refs;
* ``intake``: ``SemanticIntake`` (delivery, redelivery, reads, current use, the admission's
  binding to the packet's sources and the stored batch);
* ``evidence``: ``EvidenceViews`` (assembly, validation, needs).

A library (layer ``semantic_intake -> admission, use_policy, schemas, codec``): no HTTP, no
Django, no grant, no database write, no network; in process (D-SEM01A-1). It never imports an
acquisition, discovery or egress owner: an evidence need is a proposal only (AC2). See ADR-175
and ADR-176.
"""

from .documents import artifact_ref, decode_packet, packet_ref, problems, view_digest
from .evidence import EvidenceViews, ViewState
from .intake import Consumption, PacketState, SemanticIntake, versioned_refs
from .records import (
    AssembleRequest,
    Event,
    EvidenceInbox,
    IntakeRefusal,
    NativeBatches,
    Receipt,
    References,
    RefusalKind,
    Validation,
)
from .vocabulary import (
    ACT_OF,
    BATCH_LOCATOR_PREFIX,
    BUDGET_KIND,
    CONSUMER_ID,
    NATIVE_BATCH_READY,
    NEED_KIND,
    NEED_SCHEMA_URI,
    PACKET_KINDS,
    PACKET_SCHEMA_URI,
    RECEIPT_KIND,
    RECEIPT_SCHEMA_URI,
    SECTIONS,
    SOURCE_UNDERSTANDING,
    STREAM_REF_KIND,
    VIEW_KIND,
    VIEW_SCHEMA_URI,
)

__all__ = [
    "ACT_OF",
    "BATCH_LOCATOR_PREFIX",
    "BUDGET_KIND",
    "CONSUMER_ID",
    "NATIVE_BATCH_READY",
    "NEED_KIND",
    "NEED_SCHEMA_URI",
    "PACKET_KINDS",
    "PACKET_SCHEMA_URI",
    "RECEIPT_KIND",
    "RECEIPT_SCHEMA_URI",
    "SECTIONS",
    "SOURCE_UNDERSTANDING",
    "STREAM_REF_KIND",
    "VIEW_KIND",
    "VIEW_SCHEMA_URI",
    "AssembleRequest",
    "Consumption",
    "Event",
    "EvidenceInbox",
    "EvidenceViews",
    "IntakeRefusal",
    "NativeBatches",
    "PacketState",
    "Receipt",
    "References",
    "RefusalKind",
    "SemanticIntake",
    "Validation",
    "ViewState",
    "artifact_ref",
    "decode_packet",
    "packet_ref",
    "problems",
    "versioned_refs",
    "view_digest",
]
