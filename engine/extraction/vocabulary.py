"""Extraction vocabulary: record kinds, the C201 schema URIs and the closed enums of documents,
pages, segments, extraction runs, scores and source locators (C201 §8; R3).

Every value is the C201 discovery and acquisition contract's own
(``urn:enargeia:phase2:c201:candidate:1``); nothing here widens an enum. The E201 plan methods
map onto the C201 run methods one to one (``EXTRACTION_METHODS``).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"

DOCUMENT_KIND: Final = "DocumentObservation"
PAGE_KIND: Final = "PageObservation"
SEGMENT_KIND: Final = "Segment"
RUN_KIND: Final = "ExtractionRun"
LOCATOR_KIND: Final = "SourceLocator"
REVIEW_KIND: Final = "ExtractionReview"

SCHEMA_OF: Final = MappingProxyType(
    {
        DOCUMENT_KIND: f"{C201_SCHEMA}#/$defs/DocumentObservation",
        PAGE_KIND: f"{C201_SCHEMA}#/$defs/PageObservation",
        SEGMENT_KIND: f"{C201_SCHEMA}#/$defs/Segment",
        RUN_KIND: f"{C201_SCHEMA}#/$defs/ExtractionRun",
        LOCATOR_KIND: f"{C201_SCHEMA}#/$defs/SourceLocator",
        REVIEW_KIND: f"{E201_SCHEMA}#/$defs/ReviewInput",
    }
)

# C201 enums, exactly.
RETAINED_CLASSES: Final = (
    "original",
    "projection",
    "segments_only",
    "aggregate_only",
    "unavailable",
    "restricted",
)
PAGE_STATES: Final = ("present", "missing", "encrypted", "malformed", "unsupported", "restricted")
GEOMETRY_STATES: Final = ("known", "unknown", "not_observed")
COORDINATE_UNITS: Final = ("pixel", "point", "normalized")
ORIGINS: Final = ("top_left", "bottom_left")
SEGMENT_KINDS: Final = ("block", "table", "cell", "line", "token", "image_region")
TEXT_STATES: Final = (
    "present",
    "blank",
    "illegible",
    "ambiguous",
    "source_omitted",
    "policy_omitted",
    "unavailable",
)
RUN_METHODS: Final = (
    "native_text",
    "deterministic_layout",
    "local_ocr",
    "model_assisted",
    "human_review",
)
RUN_STATES: Final = (
    "planned",
    "running",
    "partial",
    "completed",
    "quarantined",
    "failed",
    "cancelled",
    "restricted",
)
START_STATES: Final = ("not_started", "started", "unknown")
SCORE_DIMENSIONS: Final = (
    "recognition",
    "layout",
    "reading_order",
    "table_association",
    "field_validation",
    "semantic_mapping",
)
CALIBRATION_STATES: Final = ("calibrated_for_stratum", "uncalibrated", "unavailable")
SCORE_VERDICTS: Final = ("usable", "uncertain", "failed", "not_assessed")
VERDICT_STATES: Final = (
    "complete_for_declared_pages",
    "partial_pages",
    "partial_fields",
    "unusable",
    "unknown",
    "not_applicable",
)
EVIDENCE_CLASSES: Final = ("original", "projection", "segments", "aggregate", "unavailable")
RESOLUTIONS: Final = ("exact", "ambiguous", "unavailable", "restricted")
SELECTOR_KINDS: Final = (
    "native_row",
    "json_pointer",
    "xml_path",
    "csv_cell",
    "html_dom",
    "document_region",
    "text_range",
    "byte_range",
    "document_page_unlocated",
)
DIGEST_SUBJECTS: Final = (
    "original_bytes",
    "selected_projection",
    "extraction",
    "manifest",
    "schema",
    "contract",
    "safe_request_fingerprint",
)
EVIDENCE_REF_KINDS: Final = (
    "policy_evidence",
    "metadata_observation",
    "source_observation",
    "evidence_object",
    "review_decision",
    "capability_observation",
)

# The E201 ``ExtractionPlanRequest.method`` and the C201 ``ExtractionRun.method`` it plans.
EXTRACTION_METHODS: Final = MappingProxyType(
    {
        "native_text": "native_text",
        "table_parse": "deterministic_layout",
        "ocr": "local_ocr",
        "manual_review": "human_review",
    }
)
# Methods that parse the evidence bytes themselves: their format is admitted first.
PARSING_METHODS: Final = frozenset({"native_text", "deterministic_layout"})

# E201 ``ReviewInput.decision`` and the critical-field state each leaves behind.
REVIEW_DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")
# The states of a task-critical field (REQ-P2-DISC-0009): usable only when its recognition is
# calibrated for the stratum and its field validation usable; otherwise it abstains until a
# supported independent review; a review never changes the literal.
FIELD_STATES: Final = ("usable", "abstain", "reviewed", "rejected", "changes_requested")

# The Unicode normalizations a ``text_range`` may be bound to, by the normalization contract's
# identifier (a ``Ref`` id); ``none`` is the extracted text exactly as recorded.
NORMALIZATIONS: Final = MappingProxyType(
    {"unicode-none": None, "unicode-nfc": "NFC", "unicode-nfd": "NFD"}
)

# The page formats the sandbox admits (strict JSON only; G3 section 6).
ADMITTED_FORMATS: Final = ("json",)

PRODUCER: Final = "document extraction"
