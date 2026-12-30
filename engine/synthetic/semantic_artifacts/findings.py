"""What the journey's own semantic bodies leave open or contradict, pinned exactly.

Nothing here is a check's expected value: each entry is a refusal or a gap the checks find in the
unchanged committed bodies, recorded for its owner (ADR-276, D-DATA00J1-3). A build carries
exactly these in ``source_conflicts``; another one, or one of these that no longer holds, is a
problem.

``SOURCE_CONFLICTS`` are bodies an existing owner refuses, or that contradict another body:

* the mapping cites its ontology as an ``ArtifactDescriptor``; the proposal owner takes only an
  ``OntologyVersion`` of the one registry;
* the closure manifest calls the budget, the operator registry and the preservation rule
  ``ArtifactDescriptor``, and five of its entries do not name everything their body cites;
* three of the four source profiles have no review decision, and all three approved joins rest
  on one of them;
* the promotion's approvals name the profile review and the first join's review only, though the
  program approves three joins;
* the activation's effect key and fingerprint are those of the C202 journey's activation of
  another program.

``UNRESOLVED_IN_SOURCE`` are what the bodies name and nothing this factory holds gives a body to.
The first four belong to the native starting state (``engine.synthetic.native_starting_state``);
the key authorities and the names have no body in any journey member. None is manufactured.
"""

from __future__ import annotations

from typing import Any, Final

from engine.synthetic.execution_journey import JourneyProblem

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


def _instance(index: int, rest: str) -> str:
    return f"/artifacts/{index}/instance{rest}"


def _at(check: str, index: int, rest: str, detail: str) -> JourneyProblem:
    return JourneyProblem(check, _instance(index, rest), detail)


_CLOSURE, _PROMOTION, _ACTIVATION = 51, 57, 58
_UNREVIEWED: Final = (
    (29, 1, "NYCFootprintRecord"),
    (37, 0, "NYCFootprintRecord"),
    (37, 1, "NYCPLUTOContext"),
    (45, 0, "NYCDCWPPermission"),
    (45, 1, "NYCFootprintRecord"),
)
_MISNAMED: Final = ((0, "fixture-budget"), (6, "operators-1"), (7, "preserve-native"))
_VIEWS: Final = (
    (34, "NYCDOBPermitOccurrence"),
    (36, "NYCFootprintRecord"),
    (38, "NYCPLUTOContext"),
    (40, "NYCDCWPPermission"),
)
_OPERATOR_REFS: Final = (
    "contract-read, implementation-read, IR-input, ValueResult, contract-preserve_native, "
    "implementation-preserve_native, contract-eq, implementation-eq, contract-emit_assertion, "
    "implementation-emit_assertion, contract-emit_native_relation, "
    "implementation-emit_native_relation"
)
SOURCE_CONFLICTS: Final = (
    *(
        _at("owner:joinability", index, f"/source_profile_refs/{i}",
            f"profile_not_reviewed: profile-{kind}")
        for index, i, kind in _UNREVIEWED
    ),
    _at("owner:mapping", 49, "/ontology_refs/0", "ontology_ref_wrong_kind: nyc-ontology"),
    *(
        _at("owner:closure", _CLOSURE, f"/entries/{i}/schema_def",
            f"manifest_schema_def_mismatch: {name} as ArtifactDescriptor")
        for i, name in _MISNAMED
    ),
    *(
        _at("owner:closure", _CLOSURE, f"/entries/{i}/requires",
            f"manifest_requires_incomplete: view-{kind} without D203-packet, D203-receipt")
        for i, kind in _VIEWS
    ),
    _at("owner:closure", _CLOSURE, "/entries/6/requires",
        f"manifest_requires_incomplete: operators-1 without {_OPERATOR_REFS}"),
    _at("chain:promotion", _PROMOTION, "/required_approval_refs",
        "approvals_not_exact: without review-BBL, without review-BUSINESS"),
    _at("chain:effect", _ACTIVATION, "/effect_key", "the effect key of another activation"),
    _at("chain:effect", _ACTIVATION, "/effect_fingerprint",
        "the effect fingerprint of another activation"),
)  # fmt: skip

_REFERENCE, _NAME, _STATEMENT = "unresolved:reference", "unresolved:name", "unresolved:statement"
UNRESOLVED_IN_SOURCE: Final = (
    _at(_REFERENCE, 13, "/evidence/0/capture_ref", "publisher_documentation D203-source-document"),
    _at(_REFERENCE, 13, "/parent_packet_ref", "native_batch_ready D203-packet"),
    _at(_REFERENCE, 13, "/consumer_receipt_ref", "ConsumerReceipt D203-receipt"),
    _at(_REFERENCE, 56, "/input_batch_refs/0", "C201.NativeAcceptedBatchV2 D203-batch"),
    _at(_STATEMENT, 31, "/key_pairs/0/namespace", "D203:BIN of synthetic-publisher"),
    _at(_STATEMENT, 39, "/key_pairs/0/namespace", "D203:BBL of synthetic-publisher"),
    _at(_STATEMENT, 47, "/key_pairs/0/namespace", "D203:BUSINESS of synthetic-publisher"),
    _at(_NAME, 49, "/meaning_applicability/evidence_refs/0", "synthetic-codebook"),
    _at(_NAME, 49, "/author_task_id", "author-from-native-packet-1"),
    _at(_NAME, 56, "/affected_assertion_ids/0", "expected-status"),
    _at(_NAME, 56, "/affected_assertion_ids/1", "expected-relation"),
    _at(_NAME, _ACTIVATION, "/outbox_ref", "fixture-semantic-outbox"),
)
PINNED_FINDINGS: Final = SOURCE_CONFLICTS + UNRESOLVED_IN_SOURCE
