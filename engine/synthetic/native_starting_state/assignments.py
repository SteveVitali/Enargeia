"""The registered schema of each starting-state body and the pinned reference oracles.

``SCHEMA_ASSIGNMENTS`` follows the journey's own original recipe
(``docs/design/engine-phase2/D203-execution-check.py``, ``r1_checks``), which validates each
native observation as a C201 ``NativeObservationV2``, the accepted batch as a C201
``NativeAcceptedBatchV2``, the parent packet as a C201 ``NativeBatchReady``, the receipt as a C201
``ConsumerReceipt``, each binding as a C202 ``NativeSubjectBinding`` and each handle as a D201
``SourceRecordHandleV2``. ``NativeBatchReady`` is not a registered selection: it is
``allOf [SemanticPacket, kind = native_batch_ready]``, so the packet is validated against the
registered C201 ``SemanticPacket`` and its kind is decided by the packet intake owner's closed
decoder (``owners``). The other six owned members declare no schema in the recipe
(``UNASSIGNED``, each with the reason).

``UNRESOLVED_IN_SOURCE`` names the evidence references the journey itself makes without a body
in its ``/source_registry``; no body is manufactured for them. ``OTHER_PRODUCER_OBSERVATIONS``
names the observations that locators cite and that live in ``/correction`` (the execution oracle
adapter's member): their integrated check belongs to that adapter.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from engine.schemas import C201, C202, D201, SchemaDocument


@dataclass(frozen=True, slots=True)
class SchemaAssignment:
    """The registered definition a body (or, with ``each``, every item of it) must satisfy."""

    selector: str
    each: bool
    document: SchemaDocument
    definition: str

    @property
    def fragment(self) -> str:
        return f"/$defs/{self.definition}"


SCHEMA_ASSIGNMENTS: Final = (
    SchemaAssignment("/native_observations", True, C201, "NativeObservationV2"),
    SchemaAssignment("/accepted_batch", False, C201, "NativeAcceptedBatchV2"),
    SchemaAssignment("/native_handles", True, D201, "SourceRecordHandleV2"),
    SchemaAssignment("/bindings", True, C202, "NativeSubjectBinding"),
    SchemaAssignment("/parent_packet", False, C201, "SemanticPacket"),
    SchemaAssignment("/consumer_receipt_boundary", False, C201, "ConsumerReceipt"),
)
UNASSIGNED: Final = {
    "/evidence_class": "a documentary string; the recipe declares no schema",
    "/codec": "a documentary string naming the declared fixture codec",
    "/source_document": "a publisher-documentation identity checked by its digest",
    "/source_registry": "invented captured bodies, checked by the digests that cite them",
    "/policy_authority": "a fixture-only authority, checked against its registry body",
    "/locators": "evidence locators, checked by their captures and observations",
}
PACKET_KIND: Final = "native_batch_ready"

UNRESOLVED_IN_SOURCE: Final = frozenset(
    {
        ("/parent_packet/native_continuity/evidence_refs/0", "permit-codebook-capture"),
        ("/parent_packet/native_continuity/evidence_refs/1", "permit-row-capture"),
    }
)
OTHER_PRODUCER_OBSERVATIONS: Final = frozenset({"obs-F-A-corrected", "obs-F-A-SPLIT-corrected"})
