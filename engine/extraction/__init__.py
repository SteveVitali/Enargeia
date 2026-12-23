"""Document extraction and evidence locator resolution (C201 §§3, 8; R3; C201-UI12).

* ``vocabulary``: record kinds, the C201 schema URIs and the closed enums;
* ``geometry``: exact page geometry, affine transforms and their chains, R3 geometry honesty;
* ``documents``: closed checks of selectors, scores and references, R3 run rules, the builders;
* ``records``: inputs, the extractor and evidence seams, recorded values, the one refusal type;
* ``parsing``: the one sandboxed parse of retained evidence (format admission, the strict JSON
  parse in the parser sandbox, the bounded read-back);
* ``locators``: resolution of a C201 ``SourceLocator`` against exact retained evidence;
* ``registry``: ``DocumentExtractions``, documents, planned and executed runs, pages, segments,
  locators, reviews and critical-field states;
* ``page_reading``: ``JsonPageReader``, the sandboxed page reader of acquisition runs.

A library (layer ``extraction -> acquisition, admission, use_policy, parser_sandbox, codec``): no
HTTP, no Django, no database object of its own, no network. Evidence is read only from the
acquisition owner, by exact identity and digest, and is retained only while F6 has not erased,
withdrawn or superseded it (the ``ArtifactRetention`` seam); every parse and render of its bytes
runs in the parser sandbox, and an extractor is given only the sandbox's result. In process
(D-DISC04-1). See ADR-158 and ADR-159.
"""

from .documents import (
    locator_problems,
    ref_problems,
    run_problems,
    score_problems,
    selector_problems,
    version_digest,
)
from .geometry import Affine, GeometryError, chain_to_original, observation_problems
from .locators import LocatorSources, Resolution, literal_matches, located_span, resolve
from .page_reading import JsonPageReader, PageShape
from .parsing import parse_evidence_json, render_evidence, sandbox_limits
from .records import (
    EVIDENCE_OWNER,
    ArtifactRetention,
    EvidenceSource,
    ExtractionError,
    ExtractionInput,
    ExtractionOutput,
    ExtractionRefusal,
    Extractor,
    PageOutput,
    PlanInput,
    PreprocessingStep,
    ReviewRecord,
    SegmentOutput,
    evidence_artifact,
    processor_value,
)
from .registry import (
    TEXT_ACCESS,
    DocumentExtractions,
    DocumentView,
    ExtractionView,
    FieldState,
    LocatorView,
)
from .vocabulary import (
    C201_SCHEMA,
    DOCUMENT_KIND,
    EXTRACTION_METHODS,
    LOCATOR_KIND,
    PAGE_KIND,
    REVIEW_DECISIONS,
    RUN_KIND,
    SCHEMA_OF,
    SEGMENT_KIND,
)

__all__ = [
    "C201_SCHEMA",
    "DOCUMENT_KIND",
    "EVIDENCE_OWNER",
    "EXTRACTION_METHODS",
    "LOCATOR_KIND",
    "PAGE_KIND",
    "REVIEW_DECISIONS",
    "RUN_KIND",
    "SCHEMA_OF",
    "SEGMENT_KIND",
    "TEXT_ACCESS",
    "Affine",
    "ArtifactRetention",
    "DocumentExtractions",
    "DocumentView",
    "EvidenceSource",
    "ExtractionError",
    "ExtractionInput",
    "ExtractionOutput",
    "ExtractionRefusal",
    "ExtractionView",
    "Extractor",
    "FieldState",
    "GeometryError",
    "JsonPageReader",
    "LocatorSources",
    "LocatorView",
    "PageOutput",
    "PageShape",
    "PlanInput",
    "PreprocessingStep",
    "Resolution",
    "ReviewRecord",
    "SegmentOutput",
    "chain_to_original",
    "evidence_artifact",
    "literal_matches",
    "located_span",
    "locator_problems",
    "observation_problems",
    "parse_evidence_json",
    "processor_value",
    "ref_problems",
    "render_evidence",
    "resolve",
    "run_problems",
    "sandbox_limits",
    "score_problems",
    "selector_problems",
    "version_digest",
]
