"""What the journey's other two producers state of what the semantic bodies say.

The native starting state and the execution oracle adapter own these members; this factory holds
none of them. The values are pinned here so a check can compare a semantic body with them, and
``test_other_producers.py`` compares every one with the committed members.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final

SOURCE_DOCUMENT: Final[dict[str, Any]] = {
    "id": "D203-source-document",
    "version": "1",
    "kind": "publisher_documentation",
    "schema_version": "1",
    "digest": "6012c5f5d836944ef50ffadfc5007fc25add2620c2a3445ba045a844f352ddc8",
}
PARENT_PACKET: Final[dict[str, Any]] = {
    "kind": "native_batch_ready",
    "id": "D203-packet",
    "version": "1",
    "digest": {
        "algorithm": "sha256",
        "hex": "253d1d4bf4299b5157730c1a159bde0d89ac17e5b508c4db5bc72b83693f15dd",
        "subject": "manifest",
    },
}
CONSUMER_RECEIPT: Final[dict[str, Any]] = {
    "kind": "ConsumerReceipt",
    "id": "D203-receipt",
    "version": "1",
    "digest": {
        "algorithm": "sha256",
        "hex": "eaf9bcfaad02393486ddf4d11497a83a3b89260a45a50651aa77e94997ba6db3",
        "subject": "manifest",
    },
}
ACCEPTED_BATCH: Final[dict[str, Any]] = {
    "contract_owner": "C201.NativeAcceptedBatchV2",
    "id": "D203-batch",
    "evidence_locator": "synthetic://D203-batch",
}
# The bodies another producer of the journey owns, cited here by exact identity.
OTHER_PRODUCER_REFS: Final = (SOURCE_DOCUMENT, PARENT_PACKET, CONSUMER_RECEIPT, ACCEPTED_BATCH)
# When the packet's consumer received it (``/consumer_receipt_boundary``): no review is earlier.
RECEIVED_AT: Final = "2026-11-12T12:03:00Z"
# The policy epoch of the accepted batch.
POLICY_EPOCH: Final = 3
# How many native handles each source type has.
POPULATIONS: Final[Mapping[str, int]] = MappingProxyType(
    {
        "NYCDOBPermitOccurrence": 2,
        "NYCFootprintRecord": 3,
        "NYCPLUTOContext": 2,
        "NYCDCWPPermission": 1,
    }
)
# The selectors the emission batch says the program left unmapped: none.
EMISSION_UNMAPPED: Final[tuple[str, ...]] = ()
# What the program's emission proposes, and what was accepted of it. The journey does not say by
# which of the two names an impact calls an assertion, so either whole list is this program's.
PROPOSED_EFFECTS: Final = tuple(f"nyc-effect-{i}" for i in range(8))
ACCEPTED_ASSERTIONS: Final = tuple(f"nyc-link-{i}" for i in range(8))
