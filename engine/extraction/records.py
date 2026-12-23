"""Extraction inputs, recorded values, the seams of the extractor and the one refusal type.

``ExtractionRefusal`` carries a kind (``absent``, ``conflict``, ``forbidden``, ``invalid``,
``stale``, ``unavailable``) and a stable code; the workbench maps the kind to its HTTP status
and never sends caller data back. The extractor seam (``Extractor``) receives only the exact
retained evidence bytes of one document and the planned run; what it returns
(``ExtractionOutput``) is checked before anything is recorded (``DocumentExtractions.execute``):
an extractor proposes observations, it never writes them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class ExtractionError(Exception):
    """The base of every extraction error."""


class ExtractionRefusal(ExtractionError):
    """A refused extraction act; nothing was changed (``kind: code``)."""

    def __init__(self, kind: RefusalKind, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code


@dataclass(frozen=True, slots=True)
class PlanInput:
    """A closed E201 ``ExtractionPlanRequest`` as decoded: the exact document version, the
    one-based pages, the region selectors (closed C201 ``Selector`` documents), the extractor
    and output-schema references (E201 ``Ref`` documents), the E201 method, the representation
    digest the planner saw and the page bound."""

    document: tuple[str, str, str]  # (id, version, digest)
    page_indices: tuple[int, ...]
    region_selectors: tuple[Mapping[str, Any], ...] = field(repr=False)
    extractor: Mapping[str, Any] = field(repr=False)
    output_schema: Mapping[str, Any] = field(repr=False)
    method: str
    expected_representation_digest: str
    max_pages: int


@dataclass(frozen=True, slots=True)
class PageOutput:
    """One page an extractor observed: its one-based index, the publisher's label (``None``: not
    printed), its state and its C201 ``GeometryObservation`` (unknown or unobserved geometry is
    ``null`` with a reason, never a placeholder)."""

    index: int
    label: str | None
    state: str
    geometry: Mapping[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class SegmentOutput:
    """One segment an extractor found: an output-local key, its page, kind, C201 ``Selector``
    (a region, text range, byte range or JSON pointer into the exact representation), the
    exact extracted text (``None`` unless ``present``), its text state, language and script,
    reading-order predecessors and table headers (output-local keys), its scores (C201
    ``ExtractionScore`` documents) and the critical field it reads (a planned field's
    identifier, or ``None``)."""

    key: str
    page_index: int
    kind: str
    selector: Mapping[str, Any] = field(repr=False)
    text: str | None = field(repr=False)
    text_state: str
    language: str | None = None
    script: str | None = None
    predecessors: tuple[str, ...] = ()
    table_headers: tuple[str, ...] = ()
    scores: tuple[Mapping[str, Any], ...] = ()
    field_id: str | None = None


@dataclass(frozen=True, slots=True)
class PreprocessingStep:
    """One recorded preprocessing step of a page (crop, deskew, rotation, resolution): its
    identifier, operation, page and exact original-to-processed transform (six numbers)."""

    step_id: str
    operation: str
    page_index: int
    original_to_processed: tuple[Any, ...]


@dataclass(frozen=True, slots=True)
class ExtractionOutput:
    """What an extractor reports for one run: its actual start and finish (``None``: not
    observed) with the worker events that evidence them, the outcome (``completed``,
    ``partial``, ``failed``, ``quarantined`` or ``restricted``), the observed pages and
    segments, the extracted text representation text ranges count into (``None``: none), the
    run-level scores, the preprocessing chain, the observation records it cites as evidence
    (identifier and what it is) and the reason of a stop."""

    status: str
    started_at: datetime | None
    start_evidence: tuple[str, ...]
    finished_at: datetime | None
    finish_evidence: tuple[str, ...]
    pages: tuple[PageOutput, ...] = ()
    segments: tuple[SegmentOutput, ...] = ()
    representation: str | None = field(default=None, repr=False)
    scores: tuple[Mapping[str, Any], ...] = ()
    steps: tuple[PreprocessingStep, ...] = ()
    observations: Mapping[str, str] = field(default_factory=dict)
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class ExtractionInput:
    """What an extractor is given: the planned run document, the document observation, the
    exact retained evidence bytes and their media type, and the planned critical fields
    (identifier → region selector)."""

    run: Mapping[str, Any] = field(repr=False)
    document: Mapping[str, Any] = field(repr=False)
    body: bytes = field(repr=False)
    media_type: str
    fields: Mapping[str, Mapping[str, Any]] = field(repr=False)


class Extractor(Protocol):
    """A document extractor (an admitted processor's adapter; fixtures in tests). It reads only
    the bytes it is given and reports what it observed; any exception is a failed run with an
    unknown start, never an invented time."""

    def extract(self, given: ExtractionInput) -> ExtractionOutput: ...


class EvidenceView(Protocol):
    """An acquisition evidence object as the evidence source returns it."""

    @property
    def evidence_id(self) -> str: ...
    @property
    def run_id(self) -> str: ...
    @property
    def tenant_id(self) -> str: ...
    @property
    def document(self) -> Mapping[str, Any]: ...
    @property
    def sha256(self) -> str: ...
    @property
    def captured_at(self) -> datetime: ...


class EvidenceSource(Protocol):
    """Where retained evidence is read by exact identity (``engine.acquisition.AcquisitionRuns``
    in production): the tenant's evidence object and its retained bytes (``None``: no longer
    retained). Nothing is fetched."""

    def evidence(self, realm: str, evidence_id: str, *, tenant_id: str) -> Any: ...
    def retained_bytes(self, evidence: Any) -> bytes | None: ...


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    """One recorded independent extraction review of an exact run version."""

    review_id: str
    run_id: str
    run_version: str
    decision: str
    reviewer: str
    rubric: Mapping[str, Any] = field(repr=False)
    readouts: tuple[Mapping[str, Any], ...] = field(repr=False)
    impact: Mapping[str, Any] = field(repr=False)
    obligations: tuple[Mapping[str, Any], ...] = field(repr=False)
    recorded_at: datetime
    command_id: str


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry of a document, run or locator."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    command_id: str
    after: Sequence[str] = ()
