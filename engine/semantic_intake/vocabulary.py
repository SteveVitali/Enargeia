"""Schema identities and the closed values of semantic packet intake (C201 ``SemanticPacket``,
``ConsumerReceipt``, ``EvidenceNeed``; C202 ``SemanticEvidenceView``; 07 §3.1).

C201 is the native intake candidate contract (``urn:enargeia:phase2:c201:candidate:1``), C202 the
semantic engine contract (``urn:enargeia:design:phase2:C202:contracts:1``). See ADR-175.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"
C202_SCHEMA: Final = "urn:enargeia:design:phase2:C202:contracts:1"

PACKET_DEFINITION: Final = "SemanticPacket"
RECEIPT_DEFINITION: Final = "ConsumerReceipt"
NEED_DEFINITION: Final = "EvidenceNeed"
VIEW_DEFINITION: Final = "SemanticEvidenceView"
# The E201 ``Ref.schema_uri`` of each record this owner reads or writes.
PACKET_SCHEMA_URI: Final = f"{C201_SCHEMA}#/$defs/{PACKET_DEFINITION}"
RECEIPT_SCHEMA_URI: Final = f"{C201_SCHEMA}#/$defs/{RECEIPT_DEFINITION}"
NEED_SCHEMA_URI: Final = f"{C201_SCHEMA}#/$defs/{NEED_DEFINITION}"
VIEW_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{VIEW_DEFINITION}"

# The two kind-constrained views of the one closed C201 packet (07 §3.1).
SOURCE_UNDERSTANDING: Final = "source_understanding"
NATIVE_BATCH_READY: Final = "native_batch_ready"
PACKET_KINDS: Final = (SOURCE_UNDERSTANDING, NATIVE_BATCH_READY)
# The F1 act whose current evaluation a packet's ``admission`` must be, per packet kind: a
# metadata-only packet is read under ``access_document``, an accepted native batch was admitted
# under ``store`` (extract, store and derive each have their own evaluation; 07 §6.2).
ACT_OF: Final = MappingProxyType(
    {SOURCE_UNDERSTANDING: "access_document", NATIVE_BATCH_READY: "store"}
)
# The envelope ``schema_version`` values this consumer supports (07 §3.1: an unsupported
# schema is rejected, never read as empty).
SUPPORTED_ENVELOPE_VERSIONS: Final = ("1",)
# The C201 ``UseEvaluationRef.evidence_locator`` of an F1 evaluation (``f1-use-evaluation:<id>``,
# the form every C201 producer writes).
EVALUATION_LOCATOR_PREFIX: Final = "f1-use-evaluation:"
# The C201 ``Ref.kind`` of a recorded acquisition stream contract version (the native contract
# registry's ``STREAM_KIND``; a test pins the two equal).
STREAM_REF_KIND: Final = "acquisition_stream"
# The C201 ``ConsumerReceipt.status`` values.
RECEIPT_STATUSES: Final = ("accepted", "rejected", "blocked", "duplicate")

# The E201 ``EvidenceAssembleRequest.requested_sections`` values, in their closed order.
SECTIONS: Final = (
    "metadata",
    "native_schema",
    "codebook",
    "sample",
    "coverage",
    "extraction",
    "contrary",
    "admission",
)
# The C201 ``EvidenceNeed.proposed_act`` a requested section that the parent packet cannot
# supply proposes to its admission owner.
NEED_ACT_OF: Final = MappingProxyType(
    {
        "metadata": "metadata_check",
        "codebook": "codebook_lookup",
        "sample": "bounded_sample",
        "extraction": "document_region_extraction",
    }
)
# The most selectors one evidence need proposes (a finite, scoped proposal); more are recorded
# as an exclusion of the view, never dropped silently.
MAX_SELECTORS: Final = 64

# The consumer's own identities: the receipts' ``consumer_id`` and the owner a view's assembly
# hands an accepted packet to.
CONSUMER_ID: Final = "C202.semantic_intake"
VIEW_OWNER_ID: Final = "C202.semantic_evidence_view"
ADMISSION_OWNER_ID: Final = "C201.admission"
RECORD_SCHEMA_VERSION: Final = "1"
VIEW_SCHEMA_VERSION: Final = "1"
# The C201 ``Ref.kind`` of the records this owner names.
RECEIPT_KIND: Final = RECEIPT_DEFINITION
NEED_KIND: Final = NEED_DEFINITION
# This owner's own budget proposal record (ADR-175 §5): no contract defines it, so it has no
# schema URI and is never rendered as an E201 ``Ref`` (ADR-176 §8, D-SEM01A-5).
BUDGET_KIND: Final = "EvidenceBudgetProposal"
VIEW_KIND: Final = VIEW_DEFINITION
# The locator native acceptance gives an accepted batch (``native-batch:<id>``).
BATCH_LOCATOR_PREFIX: Final = "native-batch:"
BATCH_OWNER: Final = "C201.NativeAcceptedBatchV2"
EVALUATION_OWNER: Final = "F1.UseEvaluation"
# A derived view names no relation or consequence class it has not assessed.
UNASSESSED: Final = "unassessed"
