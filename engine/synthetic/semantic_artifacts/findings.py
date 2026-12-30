"""What the journey's own semantic bodies leave open or contradict, pinned exactly.

Nothing here is a check's expected value: each entry is a refusal or a gap the checks find in the
unchanged committed bodies, recorded for its owner (ADR-276, D-DATA00J1-3). A build carries
exactly these in ``source_conflicts``; another one, or one of these that no longer holds, is a
problem.

``SOURCE_CONFLICTS`` are bodies an existing owner refuses, or that contradict another body:

* the mapping cites its ontology as an ``ArtifactDescriptor``; the proposal owner takes only an
  ``OntologyVersion`` of the one registry. The C202 journey does the same;
* the closure manifest calls the budget, the operator registry, the preservation rule and the
  source document ``ArtifactDescriptor``, and five of its entries do not name everything their
  body cites;
* three of the four source profiles have no review decision, and all three approved joins rest
  on one of them. The C202 journey's one join rests on an unreviewed profile as well;
* lists made for one join although the program approves three: the promotion's approvals, and the
  dependencies of a replay that says it is complete;
* values of the C202 journey, which are not this program's: the selector the mapping leaves
  unmapped (the emission batch leaves none), the evidence of the mapping's extent (its rule names
  the source document), the replay's assertions, the activation's effect key and fingerprint.

``UNRESOLVED_IN_SOURCE`` are what the bodies name and nothing this factory holds gives a body to.
The first four belong to the native starting state (``engine.synthetic.native_starting_state``);
the place each owned descriptor gives is no member of the file it names; the key authorities, the
authoring task and the outbox have no body in any journey member. None is manufactured.
"""

from __future__ import annotations

from typing import Final

from engine.synthetic.execution_journey import JourneyProblem

from .source import ARTIFACT_ROWS


def _instance(index: int, rest: str) -> str:
    return f"/artifacts/{index}/instance{rest}"


def _at(check: str, index: int, rest: str, detail: str) -> JourneyProblem:
    return JourneyProblem(check, _instance(index, rest), detail)


_MAPPING_ROW, _CLOSURE_ROW, _REPLAY_ROW, _PROMOTION_ROW, _ACTIVATION_ROW = 49, 51, 56, 57, 58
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
    _at("owner:mapping", _MAPPING_ROW, "/ontology_refs/0", "ontology_ref_wrong_kind: nyc-ontology"),
    *(
        _at("owner:closure", _CLOSURE_ROW, f"/entries/{i}/schema_def",
            f"manifest_schema_def_mismatch: {name} as ArtifactDescriptor")
        for i, name in _MISNAMED
    ),
    *(
        _at("owner:closure", _CLOSURE_ROW, f"/entries/{i}/requires",
            f"manifest_requires_incomplete: view-{kind} without D203-packet, D203-receipt")
        for i, kind in _VIEWS
    ),
    _at("owner:closure", _CLOSURE_ROW, "/entries/6/requires",
        f"manifest_requires_incomplete: operators-1 without {_OPERATOR_REFS}"),
    _at("producer:statements", _MAPPING_ROW, "/unmapped_selectors",
        "not the emission batch's: physical_operating_state"),
    _at("relation:join_rules", _MAPPING_ROW, "/meaning_applicability/evidence_refs",
        "not the valid-extent rule's: synthetic-codebook"),
    _at("closure:members", _CLOSURE_ROW, "/entries/33/schema_def",
        "ArtifactDescriptor, not its kind publisher_documentation"),
    _at("chain:replay", _REPLAY_ROW, "/affected_dependency_refs",
        "impact_incomplete: without join-BBL, without join-BUSINESS"),
    _at("chain:replay", _REPLAY_ROW, "/affected_assertion_ids",
        "names no assertion of this program: expected-status, expected-relation"),
    _at("chain:promotion", _PROMOTION_ROW, "/required_approval_refs",
        "approvals_not_exact: without review-BBL, without review-BUSINESS"),
    _at("chain:effect", _ACTIVATION_ROW, "/effect_key", "the effect key of another activation"),
    _at("chain:effect", _ACTIVATION_ROW, "/effect_fingerprint",
        "the effect fingerprint of another activation"),
)  # fmt: skip

_REFERENCE, _NAME, _STATEMENT = "unresolved:reference", "unresolved:name", "unresolved:statement"
_NO_PLACE: Final = "D203-fixtures.json#/x_execution_journey"
UNRESOLVED_IN_SOURCE: Final = (
    _at(_REFERENCE, 13, "/evidence/0/capture_ref", "publisher_documentation D203-source-document"),
    _at(_REFERENCE, 13, "/parent_packet_ref", "native_batch_ready D203-packet"),
    _at(_REFERENCE, 13, "/consumer_receipt_ref", "ConsumerReceipt D203-receipt"),
    _at(_REFERENCE, _REPLAY_ROW, "/input_batch_refs/0", "C201.NativeAcceptedBatchV2 D203-batch"),
    *(
        _at("unresolved:place", index, "/schema_location", _NO_PLACE)
        for index, (_, kind) in enumerate(ARTIFACT_ROWS)
        if kind == "ArtifactDescriptor"
    ),
    _at(_STATEMENT, 31, "/key_pairs/0/namespace", "D203:BIN of synthetic-publisher"),
    _at(_STATEMENT, 39, "/key_pairs/0/namespace", "D203:BBL of synthetic-publisher"),
    _at(_STATEMENT, 47, "/key_pairs/0/namespace", "D203:BUSINESS of synthetic-publisher"),
    _at(_NAME, _MAPPING_ROW, "/author_task_id", "author-from-native-packet-1"),
    _at(_NAME, _ACTIVATION_ROW, "/outbox_ref", "fixture-semantic-outbox"),
)
PINNED_FINDINGS: Final = SOURCE_CONFLICTS + UNRESOLVED_IN_SOURCE
