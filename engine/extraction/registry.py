"""The in-process registry of document observations, extraction runs, page and segment
observations, source locators and extraction reviews (C201 §§3, 8; R3; C201-UI12).

``DocumentExtractions`` reads retained evidence only through its ``EvidenceSource`` (in production
``engine.acquisition.AcquisitionRuns``), by exact identity and digest, and asks its F6
``ArtifactRetention`` seam whether the evidence's bytes were erased, withdrawn or superseded: it
never fetches and keeps no second evidence store; only the extracted text representation of a run
and the run's own records are kept here. Evidence is *retained* only while its exact bytes are
still held, unaltered and not withheld under F6 (``_evidence_bytes``): every act, read and
resolution goes through that one test (ADR-159 §1). Every act on an extraction judges its
processor admission again with the one evaluator: the cited use review (``engine.admission``) must
permit the ``extract`` act now, for the tenant, name the exact extractor version as a processor and
cover every source resource the evidence was acquired under.

* ``observe_document`` records a C201 ``DocumentObservation`` of one retained evidence object
  (no page is invented: the declared count is the caller's evidence or ``null``).
* ``plan`` appends a ``planned`` C201 ``ExtractionRun`` (version 1): not started, no actual
  times or events, execution disabled; the representation digest the planner saw must be the
  evidence's actual one.
* ``execute`` hands one planned run's evidence to an ``Extractor`` outside the lock, only as the
  sandbox's strict parse or the bounded output of the extractor's sandboxed renderer (never the
  bytes), checks the whole report as a closed value (every member's type and encodability, R3
  honesty, page and segment bounds, evidence that resolves to the evidence object or an
  observation the report records, literals equal to their located spans, fields read only from
  their planned regions, page facts of the same bytes, actual-time order against the clock at
  recording), then, under the lock, judges the admission, the evidence and the deadline again
  and records the executed version (2) with its pages, segments, locators, observations and
  representation in one step, or nothing of the report: a dishonest report is recorded
  ``quarantined``, a raising extractor or a refused input ``failed`` with an unknown start, an
  admission withdrawn meanwhile ``restricted``. Nothing invents a time, a geometry or a box.
* ``review`` records an independent decision on the exact current version of a run.

Tenant-private (ADR-133 §5, ADR-139 §1): every record and command key keeps its tenant; another
tenant's record is absent. In process (D-DISC04-1). See ADR-158 and ADR-159.
"""

from __future__ import annotations

import hashlib
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.admission import CandidateAdmission, UseReview
from engine.codec import JsonValue
from engine.use_policy import GateFailure, evaluate_use

from .documents import (
    c201_ref,
    canonical_digest,
    envelope,
    evidence_ref,
    evidence_ref_problems,
    locator_problems,
    ref_problems,
    run_problems,
    score_problems,
    selector_problems,
    version_digest,
    wire_time,
)
from .geometry import Affine, GeometryError, observation_problems, region_within
from .locators import LocatorSources, Resolution, literal_matches, resolve
from .parsing import parse_evidence_json, render_evidence
from .records import (
    ArtifactRetention,
    Event,
    EvidenceSource,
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
from .vocabulary import (
    DOCUMENT_KIND,
    EXTRACTION_METHODS,
    PAGE_STATES,
    PARSING_METHODS,
    PRODUCER,
    REVIEW_DECISIONS,
    RUN_KIND,
    SEGMENT_KIND,
    SEGMENT_KINDS,
    TEXT_STATES,
)

OUTPUT_STATES: Final = frozenset({"completed", "partial", "failed", "quarantined", "restricted"})
FIELD_KIND: Final = "Selector"
# C201 ``Id``: a non-empty string of at most 512 characters.
MAX_ID: Final = 512
# Page states that are facts of the exact bytes, whatever the method: a page the same bytes were
# recorded missing or encrypted is never later ``present`` (ADR-159 §5).
BYTE_FACTS: Final = frozenset({"missing", "encrypted"})
# Runs whose page observations stand (a stopped run kept no page).
OBSERVING_STATES: Final = frozenset({"completed", "partial"})
# The text access of a run's extracted text: readable, withheld by policy, or gone with its
# evidence (ADR-159 §1).
TEXT_ACCESS: Final = ("permitted", "restricted", "unavailable")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ids(prefix: str) -> str:
    """An opaque identifier (never derived from a name, URL or content digest)."""
    return f"{prefix}-{uuid.uuid4().hex}"


@dataclass
class _Document:
    document_id: str
    realm: str
    tenant_id: str
    evidence_id: str
    evidence_sha256: str
    media_type: str
    document: dict[str, Any]
    digest: str
    events: list[Event] = field(default_factory=list)


@dataclass
class _Run:
    run_id: str
    realm: str
    tenant_id: str
    document_id: str
    admission_id: str
    extractor_identity: tuple[str, str, str]
    budget_root_id: str
    planned_by: str
    fields: dict[str, dict[str, Any]]
    versions: list[dict[str, Any]] = field(default_factory=list)
    digests: list[str] = field(default_factory=list)
    executed_by: str | None = None
    representation: str | None = None
    representation_sha256: str | None = None
    steps: dict[int, list[tuple[Any, ...]]] = field(default_factory=dict)
    pages: list[dict[str, Any]] = field(default_factory=list)
    segments: list[dict[str, Any]] = field(default_factory=list)
    field_segments: dict[str, list[str]] = field(default_factory=dict)
    observations: dict[str, str] = field(default_factory=dict)
    reviews: list[ReviewRecord] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)

    @property
    def extractor_id(self) -> str:
        return self.extractor_identity[0]


@dataclass
class _Staged:
    """Everything one execution records, built in locals and committed in one step."""

    document: dict[str, Any]
    representation: str | None = None
    representation_sha256: str | None = None
    steps: dict[int, list[tuple[Any, ...]]] = field(default_factory=dict)
    pages: list[dict[str, Any]] = field(default_factory=list)
    segments: list[dict[str, Any]] = field(default_factory=list)
    field_segments: dict[str, list[str]] = field(default_factory=dict)
    locators: dict[str, dict[str, Any]] = field(default_factory=dict)
    observations: dict[str, str] = field(default_factory=dict)


class _Unrecordable(Exception):
    """A report that passed the closed checks but cannot be recorded exactly (quarantined)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class DocumentView:
    document_id: str
    tenant_id: str
    evidence_id: str
    evidence_sha256: str
    document: Mapping[str, Any] = field(repr=False)
    digest: str
    events: tuple[Event, ...]

    @property
    def ref(self) -> tuple[str, str, str]:
        return (self.document_id, "1", self.digest)


@dataclass(frozen=True, slots=True)
class ExtractionView:
    run_id: str
    tenant_id: str
    document_id: str
    head: Mapping[str, Any] = field(repr=False)
    versions: tuple[Mapping[str, Any], ...] = field(repr=False)
    digest: str
    planned_by: str
    executed_by: str | None
    admission_id: str
    budget_root_id: str
    pages: tuple[Mapping[str, Any], ...] = field(repr=False)
    segments: tuple[Mapping[str, Any], ...] = field(repr=False)
    reviews: tuple[ReviewRecord, ...]
    events: tuple[Event, ...]
    observations: Mapping[str, str] = field(default_factory=dict, repr=False)
    extractor_identity: tuple[str, str, str] = ("", "", "")

    @property
    def version(self) -> str:
        return str(self.head["ref"]["version"])

    @property
    def ref(self) -> tuple[str, str, str]:
        return (self.run_id, self.version, self.digest)


@dataclass(frozen=True, slots=True)
class LocatorView:
    locator_id: str
    tenant_id: str
    document_id: str
    run_id: str | None
    locator: Mapping[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class FieldState:
    """A task-critical field of a run: its state, why, and the exact literals read for it
    (never coerced; ``001O`` stays ``001O``)."""

    field_id: str
    state: str
    reasons: tuple[str, ...]
    literals: tuple[str | None, ...]


def _thaw(value: Any) -> Any:
    """A fresh plain copy of ``value``: every container rebuilt, none shared between paths."""
    if isinstance(value, Mapping):
        return {k: _thaw(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_thaw(v) for v in value]
    return value


class DocumentExtractions:
    """The in-process registry of documents, extraction runs and locators (module docstring)."""

    def __init__(
        self, evidence: EvidenceSource, desk: CandidateAdmission, retention: ArtifactRetention
    ) -> None:
        self._source = evidence
        self._desk = desk
        self._retention = retention
        self._lock = threading.RLock()
        self._documents: dict[tuple[str, str], _Document] = {}
        self._runs: dict[tuple[str, str], _Run] = {}
        self._locators: dict[tuple[str, str], tuple[str, str | None, dict[str, Any]]] = {}
        # (realm, tenant, "<act>:<command id>"): a command key is the tenant's own.
        self._commands: dict[tuple[str, str, str], str] = {}

    @property
    def source(self) -> EvidenceSource:
        return self._source

    @property
    def desk(self) -> CandidateAdmission:
        return self._desk

    @property
    def retention(self) -> ArtifactRetention:
        return self._retention

    # --- documents --------------------------------------------------------------------------

    def observe_document(
        self,
        realm: str,
        evidence_id: str,
        *,
        tenant_id: str,
        retention_ref: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        declared_page_count: int | None = None,
        native_identity: Mapping[str, Any] | None = None,
    ) -> DocumentView:
        """Record a ``DocumentObservation`` of the tenant's retained evidence object: its media
        type, the declared page count only when evidenced (``None`` otherwise; the caller's
        word, ADR-159 §5), its observation interval (the capture), ``original`` retained bytes
        and an ``unknown`` page set until an extraction observes it. ``retention_ref`` is the
        C201 ``Ref`` of the retention the evidence was acquired under (its id and version must
        be the evidence's). The same command of the same tenant returns the same document."""
        with self._lock:
            key = (realm, tenant_id, f"document:{command_id}")
            known = self._commands.get(key)
            if known is not None:
                return self._document_view(self._documents[(realm, known)])
            evidence = self._source.evidence(realm, evidence_id, tenant_id=tenant_id)
            if evidence is None:
                raise ExtractionRefusal("absent", "evidence_absent")
            if self._withdrawn(evidence.evidence_id, tenant_id) is not None:
                raise ExtractionRefusal("unavailable", "evidence_not_retained")
            retained = self._source.retained_bytes(evidence)
            if retained is None:
                raise ExtractionRefusal("unavailable", "evidence_not_retained")
            recorded = evidence.document
            if _sha(retained) != evidence.sha256 or recorded["hash_value"] != evidence.sha256:
                raise ExtractionRefusal("conflict", "evidence_digest_differs")
            if ref_problems(dict(retention_ref)):
                raise ExtractionRefusal("invalid", "retention_ref_not_exact")
            kept = recorded["retention_ref"]
            if (kept["id"], kept["version"]) != (retention_ref["id"], retention_ref["version"]):
                raise ExtractionRefusal("invalid", "retention_ref_differs")
            if declared_page_count is not None and (
                type(declared_page_count) is not int or declared_page_count < 0
            ):
                raise ExtractionRefusal("invalid", "declared_page_count")
            document_id = _ids("document")
            source_ref = evidence_ref("evidence_object", evidence.evidence_id)
            captured = wire_time(evidence.captured_at)
            document: dict[str, Any] = {
                "envelope": envelope(document_id, now, retention_ref, [source_ref]),
                "evidence_ref": source_ref,
                "media_type": str(recorded["media_type"]),
                "native_document_identity": (
                    None if native_identity is None else _thaw(dict(native_identity))
                ),
                "parent_listing_refs": [],
                "parent_attachment_refs": [],
                "declared_page_count": declared_page_count,
                "observed_page_ids": [],
                "observation_start": captured,
                "observation_end": captured,
                "source_published_clock": None,
                "retained_class": "original",
                "page_set_verdict": {
                    "status": "unknown",
                    "scope_ref": c201_ref(
                        "PageSet", f"{document_id}/pages", "1", _sha(retained), "original_bytes"
                    ),
                    "numerator": None,
                    "denominator": declared_page_count,
                    "denominator_basis": "unknown" if declared_page_count is None else "exact",
                    "reason": "no extraction has observed the page set",
                    "evidence_refs": [source_ref],
                    "assessor_id": PRODUCER,
                },
            }
            digest = version_digest(DOCUMENT_KIND, document_id, "1", document)
            record = _Document(
                document_id,
                realm,
                tenant_id,
                evidence.evidence_id,
                evidence.sha256,
                str(recorded["media_type"]),
                _thaw(document),
                digest,
            )
            record.events.append(Event(1, now, actor, "observe", command_id, (digest,)))
            self._documents[(realm, document_id)] = record
            self._commands[key] = document_id
            return self._document_view(record)

    def document(self, realm: str, document_id: str, *, tenant_id: str) -> DocumentView | None:
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                return None
            return self._document_view(record)

    def retained(self, realm: str, document_id: str, *, tenant_id: str) -> bytes | None:
        """The document's exact retained evidence bytes (``None``: absent, no longer retained,
        withheld under F6, or no longer the bytes the document observed)."""
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                return None
            return self._evidence_bytes(record)

    def evidence_state(self, realm: str, document_id: str, *, tenant_id: str) -> tuple[bool, bool]:
        """``(retained, readable)`` of the evidence the document observed: its exact bytes are
        still retained (and not withheld under F6), and its access is available."""
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                raise ExtractionRefusal("absent", "document_absent")
            return self._evidence_bytes(record) is not None, self._available(record)

    def _withdrawn(self, evidence_id: str, tenant_id: str) -> str | None:
        return self._retention.artifact_withdrawal(evidence_artifact(evidence_id), tenant_id)

    def _evidence_bytes(self, record: _Document) -> bytes | None:
        """The one retention test (ADR-159 §1): the evidence object is present, not erased,
        withdrawn or superseded under F6, and its retained bytes are exactly the observed
        ones."""
        evidence = self._source.evidence(
            record.realm, record.evidence_id, tenant_id=record.tenant_id
        )
        if evidence is None or self._withdrawn(record.evidence_id, record.tenant_id) is not None:
            return None
        body = self._source.retained_bytes(evidence)
        if body is None or _sha(body) != record.evidence_sha256:
            return None
        return body

    def _available(self, record: _Document) -> bool:
        evidence = self._source.evidence(
            record.realm, record.evidence_id, tenant_id=record.tenant_id
        )
        return evidence is not None and evidence.document.get("availability") == "available"

    @staticmethod
    def _document_view(record: _Document) -> DocumentView:
        return DocumentView(
            record.document_id,
            record.tenant_id,
            record.evidence_id,
            record.evidence_sha256,
            _thaw(record.document),
            record.digest,
            tuple(record.events),
        )

    # --- processor admission ----------------------------------------------------------------

    def _admission(
        self,
        realm: str,
        review_id: str,
        tenant_id: str,
        extractor: tuple[str, str, str],
        record: _Document,
        now: datetime,
    ) -> UseReview:
        """The cited use review, judged now: it must permit ``extract`` for the tenant, name the
        exact extractor version as a processor and cover every resource the evidence was
        acquired under."""
        review = self._desk.review(realm, review_id)
        if review is None or review.tenant_id != tenant_id:
            raise ExtractionRefusal("invalid", "processor_admission_unknown")
        scope = review.scope
        if scope.get("act") != "extract":
            raise ExtractionRefusal("invalid", "processor_admission_not_extract")
        processors = {p.get("value") for p in scope.get("processors", [])}
        if processor_value(*extractor) not in processors:
            raise ExtractionRefusal("invalid", "extractor_not_admitted")
        evidence = self._source.evidence(realm, record.evidence_id, tenant_id=tenant_id)
        if evidence is None:
            raise ExtractionRefusal("unavailable", "evidence_absent")
        binding = evidence.document["policy_binding"]["f1_evaluation"]["request_scope"]
        acquired = {(r["id"], r["version"]) for r in binding["resource_versions"]}
        covered = {(r["id"], r["version"]) for r in scope.get("resource_versions", [])}
        if not acquired <= covered:
            raise ExtractionRefusal("invalid", "admission_not_covering_evidence")
        outcome = evaluate_use(review.request, self._desk.policy, self._desk.control, now)
        if isinstance(outcome, GateFailure):
            raise ExtractionRefusal("unavailable", "policy_service_unavailable")
        if outcome.result != "permit":
            raise ExtractionRefusal("forbidden", f"use_{outcome.result}")
        return review

    def text_access(self, realm: str, run_id: str, *, tenant_id: str, now: datetime) -> str:
        """Whether the run's extracted text (segment literals, page labels, its representation)
        may be read now (ADR-159 §1): ``"permitted"`` only while its evidence is still retained
        and unaltered (``_evidence_bytes``), its access available and its processor admission
        permits again; ``"unavailable"`` once the evidence is gone, altered or withheld under
        F6; ``"restricted"`` while its access or admission does not permit. ``ExtractionRefusal``
        ``unavailable`` when current authority is unknown."""
        with self._lock:
            run = self._owned_run(realm, run_id, tenant_id)
            record = self._documents[(realm, run.document_id)]
        if self._evidence_bytes(record) is None:
            return "unavailable"
        if not self._available(record):
            return "restricted"
        try:
            self._admission(realm, run.admission_id, tenant_id, run.extractor_identity, record, now)
        except ExtractionRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return "restricted"
        return "permitted"

    def text_permitted(self, realm: str, run_id: str, *, tenant_id: str, now: datetime) -> bool:
        """``text_access(...) == "permitted"``."""
        return self.text_access(realm, run_id, tenant_id=tenant_id, now=now) == "permitted"

    # --- planning ---------------------------------------------------------------------------

    def plan(
        self,
        realm: str,
        given: PlanInput,
        *,
        tenant_id: str,
        admission_id: str,
        budget_root_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> ExtractionView:
        """Append a ``planned`` extraction run of the exact current document version (module
        docstring); the same command of the same tenant returns the same run."""
        with self._lock:
            key = (realm, tenant_id, f"plan:{command_id}")
            known = self._commands.get(key)
            if known is not None:
                return self._view(self._runs[(realm, known)])
            identifier, version, digest = given.document
            record = self._documents.get((realm, identifier))
            if record is None or record.tenant_id != tenant_id:
                raise ExtractionRefusal("absent", "document_absent")
            if (version, digest) != ("1", record.digest):
                raise ExtractionRefusal("conflict", "document_not_current")
            body = self._evidence_bytes(record)
            if body is None:
                raise ExtractionRefusal("invalid", "evidence_not_retained")
            if given.expected_representation_digest != record.evidence_sha256:
                raise ExtractionRefusal("conflict", "representation_changed")
            if given.method not in EXTRACTION_METHODS:
                raise ExtractionRefusal("invalid", "method")
            for ref in (given.extractor, given.output_schema):
                if not _exact(ref):
                    raise ExtractionRefusal("invalid", "reference_not_exact")
            pages = given.page_indices
            if not pages or any(type(i) is not int or i < 1 for i in pages):
                raise ExtractionRefusal("invalid", "page_index_zero_based")
            if len(set(pages)) != len(pages):
                raise ExtractionRefusal("invalid", "page_indices_repeated")
            if len(pages) > given.max_pages:
                raise ExtractionRefusal("invalid", "page_indices_exceed_max_pages")
            declared = record.document["declared_page_count"]
            if declared is not None and max(pages) > declared:
                raise ExtractionRefusal("invalid", "page_index_beyond_declared_count")
            for selector in given.region_selectors:
                if selector_problems(selector):
                    raise ExtractionRefusal("invalid", "region_selector")
                if selector["kind"] not in ("document_region", "document_page_unlocated"):
                    raise ExtractionRefusal("invalid", "region_selector_not_a_page_region")
                if selector["page_index_1_based"] not in pages:
                    raise ExtractionRefusal("invalid", "region_outside_planned_pages")
            extractor = (
                str(given.extractor["id"]),
                str(given.extractor["version"]),
                str(given.extractor["digest"]),
            )
            self._admission(realm, admission_id, tenant_id, extractor, record, now)
            run_id = _ids("extraction")
            fields = {
                f"{run_id}-field-{n}": _thaw(dict(s))
                for n, s in enumerate(given.region_selectors, start=1)
            }
            retention = record.document["envelope"]["retention_ref"]
            source_ref = evidence_ref("evidence_object", record.evidence_id)
            required = [f"{run_id}-page-{i}" for i in pages]
            captured = record.document["observation_start"]
            document = {
                "envelope": envelope(run_id, now, retention, [source_ref]),
                "ref": None,
                "document_observation_id": record.document_id,
                "input_evidence_refs": [source_ref],
                "method": EXTRACTION_METHODS[given.method],
                "engine_ref": _contract_ref(given.extractor),
                "config_ref": _contract_ref(given.output_schema),
                "preprocessing_refs": [],
                "processor_admission": {
                    "contract_owner": "F1.UseEvaluation",
                    "id": admission_id,
                    "evidence_locator": f"f1-use-evaluation:{admission_id}",
                },
                "required_page_ids": required,
                "completed_page_ids": [],
                "failed_page_ids": [],
                "segment_refs": [],
                "assessment": _assessment(
                    run_id, required, None, "unknown", "unstarted", source_ref
                ),
                "scores": [],
                "critical_field_selector_refs": [
                    c201_ref(FIELD_KIND, f, "1", canonical_digest(s), "contract")
                    for f, s in fields.items()
                ],
                "budget": {
                    "root_id": budget_root_id,
                    "revision": "1",
                    "absolute_deadline": wire_time(now),
                    "dimensions": [_page_dimension(given.max_pages, 0)],
                    "owner_id": tenant_id,
                    "execution_enabled": False,
                },
                "observed_input_interval_start": captured,
                "observed_input_interval_end": record.document["observation_end"],
                "extraction_started_at": None,
                "extraction_finished_at": None,
                "status": "planned",
                "planned_at": wire_time(now),
                "scheduled_at": None,
                "start_state": "not_started",
                "start_reason": "planned; no worker has started it",
                "start_evidence_refs": [],
                "finish_evidence_refs": [],
            }
            run = _Run(
                run_id,
                realm,
                tenant_id,
                record.document_id,
                admission_id,
                extractor,
                budget_root_id,
                actor,
                fields,
            )
            versioned, run_digest = self._version(run, document)
            run.versions.append(versioned)
            run.digests.append(run_digest)
            run.events.append(Event(1, now, actor, "plan", command_id, (run_digest,)))
            self._runs[(realm, run_id)] = run
            self._commands[key] = run_id
            record.events.append(
                Event(len(record.events) + 1, now, actor, f"planned {run_id}", command_id)
            )
            return self._view(run)

    @staticmethod
    def _version(run: _Run, document: dict[str, Any]) -> tuple[dict[str, Any], str]:
        """The next recorded version of ``run`` (its own ``ref`` and digest) without changing
        the run; ``ExtractionRefusal`` when the registry would record a dishonest run."""
        version = str(len(run.versions) + 1)
        document["ref"] = None
        digest = version_digest(RUN_KIND, run.run_id, version, document)
        document["ref"] = c201_ref(RUN_KIND, run.run_id, version, digest, "extraction")
        problems = run_problems(document)
        if problems:  # the registry never records a dishonest run of its own
            raise ExtractionRefusal("invalid", f"run_record:{problems[0]}")
        return _thaw(document), digest

    # --- execution --------------------------------------------------------------------------

    def execute(
        self,
        realm: str,
        run_id: str,
        extractor: Extractor,
        *,
        tenant_id: str,
        budget_root_id: str,
        deadline: datetime,
        actor: str,
        command_id: str,
        now: datetime,
        clock: Callable[[], datetime] | None = None,
    ) -> ExtractionView:
        """Execute one planned run (module docstring). ``ExtractionRefusal`` before any change
        when the run is not planned, the root is not the plan's, the deadline passed, the
        extractor is not the planned version, the evidence is no longer retained or the
        processor admission does not permit now. ``clock`` reads the time at recording (after
        the extractor returned); without one, ``now`` is that time. A reported time later than
        the recording instant is quarantined; a deadline passed by then fails the run."""
        with self._lock:
            run = self._owned_run(realm, run_id, tenant_id)
            if run.versions[-1]["status"] != "planned":
                raise ExtractionRefusal("conflict", "run_not_planned")
            if budget_root_id != run.budget_root_id:
                raise ExtractionRefusal("invalid", "budget_root_differs")
            if deadline <= now:
                raise ExtractionRefusal("invalid", "deadline_passed")
            try:
                identity = tuple(extractor.identity)
            except Exception:  # an extractor that cannot say what it is executes nothing
                raise ExtractionRefusal("invalid", "extractor_identity") from None
            if identity != run.extractor_identity:
                raise ExtractionRefusal("invalid", "extractor_not_planned")
            record = self._documents[(realm, run.document_id)]
            body = self._evidence_bytes(record)
            if body is None:
                raise ExtractionRefusal("unavailable", "evidence_not_retained")
            self._admission(realm, run.admission_id, tenant_id, run.extractor_identity, record, now)
            planned = _thaw(run.versions[-1])
            fields = _thaw(run.fields)
            given_document = _thaw(record.document)
        # Outside the lock: the sandboxed input, the extractor, the closed report check and the
        # one JSON parse the report's pointers need.
        parsed: JsonValue | None = None
        stop: str | None = None
        given: ExtractionInput | None = None
        try:
            if planned["method"] in PARSING_METHODS:
                parsed = parse_evidence_json(body, record.media_type)
                given = ExtractionInput(planned, given_document, record.media_type, fields, parsed)
            else:
                renderer = extractor.renderer
                if renderer is None:  # an unadmitted format never reaches the extractor
                    parsed = parse_evidence_json(body, record.media_type)
                    given = ExtractionInput(
                        planned, given_document, record.media_type, fields, parsed
                    )
                else:
                    rendered = render_evidence(renderer, body)
                    given = ExtractionInput(
                        planned, given_document, record.media_type, fields, rendered=rendered
                    )
        except ExtractionRefusal as refusal:
            stop = refusal.code
        except Exception:  # an extractor whose renderer cannot be read is a failed run
            stop = "extractor_failed"
        output: ExtractionOutput | None = None
        if stop is None and given is not None:
            try:
                output = extractor.extract(given)
            except Exception:  # an extractor fault is a failed run, never a guessed outcome
                stop = "extractor_failed"
        problems: list[str] = []
        pointer_parse: tuple[JsonValue | None, str | None] = (parsed, None)
        if output is not None:
            try:
                problems = _report_problems(output, planned, fields, record.evidence_id)
            except Exception:  # a value the closed check cannot read is a refused report
                problems = ["report_unreadable"]
            if not problems and parsed is None and _has_pointer(output):
                try:
                    pointer_parse = (parse_evidence_json(body, record.media_type), None)
                except ExtractionRefusal as refusal:
                    pointer_parse = (None, refusal.code)
        with self._lock:
            if len(run.versions) != 1:
                raise ExtractionRefusal("conflict", "run_not_planned")
            recorded = now if clock is None else max(now, clock())
            status: str | None = None
            reason = stop or ""
            if output is None:
                status = "failed"
            elif problems:
                status, reason = "quarantined", f"output_refused:{problems[0]}"
            elif recorded > deadline:
                status, reason = "failed", "deadline_passed"
            elif _times_after(output, recorded):
                status, reason = "quarantined", "output_refused:time_in_future"
            elif self._evidence_bytes(record) != body:
                status, reason = "failed", "evidence_not_retained"
            else:
                try:
                    self._admission(
                        realm, run.admission_id, tenant_id, run.extractor_identity, record,
                        recorded,
                    )  # fmt: skip
                except ExtractionRefusal as refusal:
                    if refusal.kind == "unavailable":
                        raise
                    status, reason = "restricted", f"admission_withdrawn:{refusal.code}"
            staged: _Staged | None = None
            if status is None and output is not None:
                try:
                    staged = self._stage(
                        run, record, planned, output, body, pointer_parse, deadline, recorded
                    )
                    versioned, digest = self._version(run, staged.document)
                except _Unrecordable as refused:
                    status, reason = "quarantined", f"output_refused:{refused.code}"
                except Exception:  # never a half-built record: refused whole
                    status, reason = "quarantined", "output_refused:report_unrecordable"
            if staged is None or status is not None:
                document = self._stopped(
                    run, planned, status or "failed", reason, deadline, recorded
                )
                versioned, digest = self._version(run, document)
                staged = None
            # The one step: nothing above changed the run or the locator index.
            run.versions.append(versioned)
            run.digests.append(digest)
            if staged is not None:
                run.representation = staged.representation
                run.representation_sha256 = staged.representation_sha256
                run.steps = staged.steps
                run.pages = staged.pages
                run.segments = staged.segments
                run.field_segments = staged.field_segments
                run.observations = staged.observations
                for locator_id, locator in staged.locators.items():
                    self._locators[(realm, locator_id)] = (record.document_id, run.run_id, locator)
            run.executed_by = actor
            run.events.append(
                Event(
                    len(run.events) + 1,
                    recorded,
                    actor,
                    f"execute {versioned['status']}",
                    command_id,
                    (digest,),
                )
            )
            return self._view(run)

    def _stopped(
        self,
        run: _Run,
        planned: Mapping[str, Any],
        status: str,
        reason: str,
        deadline: datetime,
        now: datetime,
    ) -> dict[str, Any]:
        document: dict[str, Any] = _thaw(dict(planned))
        source = document["input_evidence_refs"][0]
        required = list(document["required_page_ids"])
        reason = reason or "stopped"
        document.update(
            {
                "envelope": envelope(
                    run.run_id,
                    now,
                    document["envelope"]["retention_ref"],
                    document["envelope"]["input_refs"],
                ),
                "status": status,
                "start_state": "unknown",
                "start_reason": reason,
                "failed_page_ids": required,
                "assessment": _assessment(run.run_id, required, 0, "unusable", reason, source),
                "budget": document["budget"]
                | {"absolute_deadline": wire_time(deadline), "execution_enabled": True},
            }
        )
        return document

    def _byte_facts(self, record: _Document, run_id: str) -> dict[int, str]:
        """The page states other runs recorded for the same exact bytes (ADR-159 §5)."""
        facts: dict[int, str] = {}
        for other in self._runs.values():
            if (
                other.realm != record.realm
                or other.tenant_id != record.tenant_id
                or self._documents[(other.realm, other.document_id)].evidence_sha256
                != record.evidence_sha256
                or other.run_id == run_id
                or other.versions[-1]["status"] not in OBSERVING_STATES
            ):
                continue
            for page in other.pages:
                facts.setdefault(int(page["page_index_1_based"]), str(page["state"]))
        return facts

    def _sources(
        self,
        record: _Document,
        body: bytes | None,
        *,
        present: bool = True,
        representation: str | None,
        representation_sha256: str | None,
        page: Mapping[str, Any] | None,
        chain: Sequence[Sequence[Any]],
        parse_json: Callable[[bytes, str | None], JsonValue] | None,
    ) -> LocatorSources:
        return LocatorSources(
            evidence_sha256=record.evidence_sha256 if present else None,
            retained=body,
            evidence_available=self._available(record),
            media_type=record.media_type,
            representation=representation,
            representation_sha256=representation_sha256,
            page_state=None if page is None else page["state"],
            page_geometry=None if page is None else page["geometry"],
            chain=chain,
            parse_json=parse_json,
        )

    def _stage(
        self,
        run: _Run,
        record: _Document,
        planned: Mapping[str, Any],
        output: ExtractionOutput,
        body: bytes,
        pointer_parse: tuple[JsonValue | None, str | None],
        deadline: datetime,
        now: datetime,
    ) -> _Staged:
        """Every record of one checked report, in locals (``_Unrecordable`` for a report that
        contradicts recorded facts or its own located spans)."""
        facts = self._byte_facts(record, run.run_id)
        for page in output.pages:
            fact = facts.get(page.index)
            if fact is not None and (
                (fact in BYTE_FACTS and page.state != fact)
                or (fact == "present" and page.state in BYTE_FACTS)
            ):
                raise _Unrecordable("page_contradicts_recorded_bytes")
        document: dict[str, Any] = _thaw(dict(planned))
        retention = document["envelope"]["retention_ref"]
        source = document["input_evidence_refs"][0]
        parent = dict(planned["ref"])
        representation = output.representation
        staged = _Staged(
            document,
            representation=representation,
            representation_sha256=(
                None if representation is None else _sha(representation.encode("utf-8"))
            ),
            observations=dict(output.observations),
        )
        page_ids: dict[int, str] = {}
        for page in output.pages:
            page_id = f"{run.run_id}-page-{page.index}"
            page_ids[page.index] = page_id
            staged.pages.append(
                _thaw(
                    {
                        "envelope": envelope(page_id, now, retention, [source]),
                        "document_observation_id": record.document_id,
                        "page_index_1_based": page.index,
                        "publisher_page_label": page.label,
                        "geometry": dict(page.geometry),
                        "state": page.state,
                        "extraction_refs": [parent],
                    }
                )
            )
            if page.state != "present" or page.geometry.get("state") != "known":
                locator_id = f"{run.run_id}-page-{page.index}-locator"
                staged.locators[locator_id] = _unlocated(
                    record, locator_id, page.index, dict(page.geometry), retention, now
                )
        steps: list[dict[str, Any]] = []
        for step in output.steps:
            staged.steps.setdefault(step.page_index, []).append(tuple(step.original_to_processed))
            steps.append(
                c201_ref(
                    "PreprocessingStep",
                    step.step_id,
                    "1",
                    canonical_digest(
                        [step.operation, step.page_index, list(step.original_to_processed)]
                    ),
                    "contract",
                )
            )
        parsed, parse_failure = pointer_parse

        def parse_json(_body: bytes, _media: str | None) -> JsonValue:
            if parse_failure is not None:
                raise ExtractionRefusal("invalid", parse_failure)
            return parsed  # the one sandboxed parse of these exact bytes

        segment_ids = {s.key: f"{run.run_id}-segment-{n}" for n, s in enumerate(output.segments, 1)}
        segment_refs: list[dict[str, Any]] = []
        pages = {p["page_index_1_based"]: p for p in staged.pages}
        for segment in output.segments:
            sources = self._sources(
                record,
                body,
                representation=staged.representation,
                representation_sha256=staged.representation_sha256,
                page=pages.get(segment.page_index),
                chain=tuple(staged.steps.get(segment.page_index, ())),
                parse_json=parse_json,
            )
            if (
                segment.text is not None
                and literal_matches(segment.selector, segment.text, sources) is False
            ):
                raise _Unrecordable("segment_literal_differs")
            if segment.field_id is not None:
                planned_region = run.fields[segment.field_id]
                selector = segment.selector
                if (
                    selector.get("kind") != "document_region"
                    or planned_region.get("kind") != "document_region"
                    or selector.get("page_index_1_based") != planned_region["page_index_1_based"]
                    or not region_within(selector["geometry"], planned_region["geometry"])
                ):
                    raise _Unrecordable("field_segment_outside_planned_region")
            segment_refs.append(
                self._segment(
                    staged, run, record, segment, sources, page_ids, segment_ids, parent,
                    retention, now,
                )
            )  # fmt: skip
        present = sorted(
            i for i, s in {p.index: p.state for p in output.pages}.items() if s == "present"
        )
        required = list(document["required_page_ids"])
        completed = [page_ids[i] for i in present]
        failed = [p for p in required if p not in completed]
        status = output.status
        if status == "completed" and failed:
            status = "partial"  # a run that did not extract every required page is not complete
        segments_by_id = {s["envelope"]["id"]: s for s in staged.segments}
        abstaining = [
            f
            for f in _field_states(run.fields, segments_by_id, staged.field_segments, (), "2")
            if f.state == "abstain"
        ]
        verdict = (
            "unusable"
            if not completed
            else "partial_pages"
            if failed
            else "partial_fields"
            if abstaining
            else "complete_for_declared_pages"
        )
        reason = output.reason or (
            f"{len(abstaining)} critical field(s) abstain" if abstaining else "extracted"
        )
        document.update(
            {
                "envelope": envelope(
                    run.run_id, now, retention, document["envelope"]["input_refs"]
                ),
                "preprocessing_refs": steps,
                "completed_page_ids": completed,
                "failed_page_ids": failed,
                "segment_refs": segment_refs,
                "assessment": _assessment(
                    run.run_id, required, len(completed), verdict, reason, source
                ),
                "scores": [_thaw(dict(s)) for s in output.scores],
                "budget": document["budget"]
                | {
                    "absolute_deadline": wire_time(deadline),
                    "execution_enabled": True,
                    "dimensions": [_page_dimension(_page_limit(planned), len(output.pages))],
                },
                "extraction_started_at": (
                    None if output.started_at is None else wire_time(output.started_at)
                ),
                "extraction_finished_at": (
                    None if output.finished_at is None else wire_time(output.finished_at)
                ),
                "status": status,
                "start_state": "started" if output.started_at is not None else "unknown",
                "start_reason": None
                if output.started_at is not None
                else (output.reason or "the worker reported no start"),
                "start_evidence_refs": [
                    evidence_ref("source_observation", e) for e in output.start_evidence
                ],
                "finish_evidence_refs": [
                    evidence_ref("source_observation", e) for e in output.finish_evidence
                ],
            }
        )
        for recorded_page in staged.pages:  # every recorded document is encodable by the codec
            canonical_digest(recorded_page)
        for locator in staged.locators.values():
            canonical_digest(locator)
        return staged

    def _segment(
        self,
        staged: _Staged,
        run: _Run,
        record: _Document,
        segment: SegmentOutput,
        sources: LocatorSources,
        page_ids: Mapping[int, str],
        segment_ids: Mapping[str, str],
        parent: Mapping[str, Any],
        retention: Mapping[str, Any],
        now: datetime,
    ) -> dict[str, Any]:
        segment_id = segment_ids[segment.key]
        selector: dict[str, Any] = _thaw(dict(segment.selector))
        kind = selector["kind"]
        if kind == "text_range":
            subject = {
                "algorithm": "sha256",
                "hex": staged.representation_sha256,
                "subject": "extraction",
            }
            evidence_class = "segments"
        else:
            subject = {
                "algorithm": "sha256",
                "hex": record.evidence_sha256,
                "subject": "original_bytes",
            }
            evidence_class = "original"
        source = evidence_ref("evidence_object", record.evidence_id)
        locator: dict[str, Any] = {
            "envelope": envelope(f"{segment_id}-locator", now, retention, [source]),
            "evidence_ref": source,
            "evidence_class": evidence_class,
            "hash_subject": subject,
            "extraction_ref": dict(parent) if kind in ("text_range", "document_region") else None,
            "selector": selector,
            "quote_ref": None,
            "resolution": "exact",
        }
        locator["resolution"] = resolve(locator, sources).status
        document: dict[str, Any] = {
            "envelope": envelope(segment_id, now, retention, [source]),
            "ref": None,
            "page_id": page_ids[segment.page_index],
            "extraction_ref": dict(parent),
            "kind": segment.kind,
            "locator": locator,
            "text": segment.text,
            "text_state": segment.text_state,
            "language": segment.language,
            "script": segment.script,
            "reading_order_predecessor_ids": [segment_ids[k] for k in segment.predecessors],
            "table_header_ids": [segment_ids[k] for k in segment.table_headers],
            "scores": [_thaw(dict(s)) for s in segment.scores],
        }
        digest = version_digest(SEGMENT_KIND, segment_id, "1", document)
        document["ref"] = c201_ref(SEGMENT_KIND, segment_id, "1", digest, "extraction")
        staged.segments.append(_thaw(document))
        if segment.field_id is not None:
            staged.field_segments.setdefault(segment.field_id, []).append(segment_id)
        staged.locators[f"{segment_id}-locator"] = _thaw(locator)
        return dict(document["ref"])

    # --- locators ---------------------------------------------------------------------------

    def locator(self, realm: str, locator_id: str, *, tenant_id: str) -> LocatorView | None:
        with self._lock:
            found = self._locators.get((realm, locator_id))
            if found is None:
                return None
            document_id, run_id, locator = found
            record = self._documents[(realm, document_id)]
            if record.tenant_id != tenant_id:
                return None
            return LocatorView(locator_id, tenant_id, document_id, run_id, _thaw(locator))

    def resolve(self, realm: str, locator_id: str, *, tenant_id: str) -> Resolution:
        """The current resolution of one of the tenant's locators (``locators.resolve``). The
        registry's state is read under the lock; the evidence is re-read and any JSON pointer
        parsed in the sandbox outside it, so no tenant's parse holds another's reads."""
        with self._lock:
            found = self._locators.get((realm, locator_id))
            if found is None:
                raise ExtractionRefusal("absent", "locator_absent")
            document_id, run_id, locator = found
            record = self._documents[(realm, document_id)]
            if record.tenant_id != tenant_id:
                raise ExtractionRefusal("absent", "locator_absent")
            run = None if run_id is None else self._runs[(realm, run_id)]
            index = locator["selector"].get("page_index_1_based")
            page = None
            chain: tuple[tuple[Any, ...], ...] = ()
            representation = representation_sha256 = None
            if run is not None:
                representation = run.representation
                representation_sha256 = run.representation_sha256
                if index is not None:
                    page = next((p for p in run.pages if p["page_index_1_based"] == index), None)
                    chain = tuple(run.steps.get(index, ()))
            snapshot = _thaw(locator)
        present = (
            self._source.evidence(record.realm, record.evidence_id, tenant_id=record.tenant_id)
            is not None
        )
        sources = self._sources(
            record,
            self._evidence_bytes(record),
            present=present,
            representation=representation,
            representation_sha256=representation_sha256,
            page=page,
            chain=chain,
            parse_json=parse_evidence_json,
        )
        return resolve(snapshot, sources)

    # --- reviews and critical fields --------------------------------------------------------

    def review(
        self,
        realm: str,
        run_ref: tuple[str, str, str],
        decision: str,
        *,
        tenant_id: str,
        rubric: Mapping[str, Any],
        readouts: Sequence[Mapping[str, Any]],
        impact: Mapping[str, Any],
        obligations: Sequence[Mapping[str, Any]],
        reviewer: str,
        command_id: str,
        now: datetime,
    ) -> ReviewRecord:
        """Record an independent review of the exact current version of a run (E201
        ``x-command-protocols/review``): refused for a changed artifact (not the current
        version and digest), a planned run (nothing to review), self review (the planner or
        executor), unavailable evidence (the document's bytes no longer retained), a processor
        admission that no longer permits, a missing rubric and an unsupported approval (no
        readout). A review grants no source use and never changes an extracted literal. The
        same command of the same tenant returns the same review."""
        with self._lock:
            key = (realm, tenant_id, f"review:{command_id}")
            known = self._commands.get(key)
            if known is not None:
                run = self._runs[(realm, known)]
                return next(r for r in run.reviews if r.command_id == command_id)
            run = self._owned_run(realm, run_ref[0], tenant_id)
            if decision not in REVIEW_DECISIONS:
                raise ExtractionRefusal("invalid", "decision")
            if (run_ref[1], run_ref[2]) != (str(len(run.versions)), run.digests[-1]):
                raise ExtractionRefusal("conflict", "candidate_not_current")
            if run.versions[-1]["status"] == "planned":
                raise ExtractionRefusal("invalid", "candidate_not_executed")
            if reviewer in (run.planned_by, run.executed_by):
                raise ExtractionRefusal("forbidden", "self_review")
            if any(r.reviewer == reviewer and r.run_version == run_ref[1] for r in run.reviews):
                raise ExtractionRefusal("conflict", "reviewer_already_decided")
            record = self._documents[(realm, run.document_id)]
            if self._evidence_bytes(record) is None:
                raise ExtractionRefusal("invalid", "evidence_unavailable")
            if not _exact(rubric):
                raise ExtractionRefusal("invalid", "rubric_missing")
            if not _exact(impact) or not all(_exact(r) for r in (*readouts, *obligations)):
                raise ExtractionRefusal("invalid", "reference_not_exact")
            if decision == "approve" and not readouts:
                raise ExtractionRefusal("invalid", "approval_unsupported")
            self._admission(realm, run.admission_id, tenant_id, run.extractor_identity, record, now)
            entry = ReviewRecord(
                _ids("extraction-review"),
                run.run_id,
                run_ref[1],
                decision,
                reviewer,
                _thaw(dict(rubric)),
                tuple(_thaw(dict(r)) for r in readouts),
                _thaw(dict(impact)),
                tuple(_thaw(dict(o)) for o in obligations),
                now,
                command_id,
            )
            run.reviews.append(entry)
            run.events.append(
                Event(len(run.events) + 1, now, reviewer, f"review {decision}", command_id)
            )
            self._commands[key] = run.run_id
            return entry

    def field_states(self, realm: str, run_id: str, *, tenant_id: str) -> tuple[FieldState, ...]:
        with self._lock:
            run = self._owned_run(realm, run_id, tenant_id)
            segments = {s["envelope"]["id"]: s for s in run.segments}
            return _field_states(
                run.fields, segments, run.field_segments, run.reviews, str(len(run.versions))
            )

    # --- reads ------------------------------------------------------------------------------

    def run(self, realm: str, run_id: str, *, tenant_id: str) -> ExtractionView | None:
        with self._lock:
            found = self._runs.get((realm, run_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return self._view(found)

    def observation(
        self, realm: str, run_id: str, observation_id: str, *, tenant_id: str
    ) -> str | None:
        """What one observation a run's report cited and recorded is (``None``: not one of the
        tenant's run's recorded observations). Every ``source_observation`` an executed run's
        evidence references name resolves here (ADR-159 §5)."""
        with self._lock:
            found = self._runs.get((realm, run_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return found.observations.get(observation_id)

    def runs_of(
        self, realm: str, document_id: str, *, tenant_id: str
    ) -> tuple[ExtractionView, ...]:
        """The tenant's extraction runs of one document, in planning order."""
        with self._lock:
            return tuple(
                self._view(r)
                for (rl, _), r in self._runs.items()
                if rl == realm and r.document_id == document_id and r.tenant_id == tenant_id
            )

    def _owned_run(self, realm: str, run_id: str, tenant_id: str) -> _Run:
        run = self._runs.get((realm, run_id))
        if run is None or run.tenant_id != tenant_id:
            raise ExtractionRefusal("absent", "extraction_absent")
        return run

    @staticmethod
    def _view(run: _Run) -> ExtractionView:
        return ExtractionView(
            run.run_id,
            run.tenant_id,
            run.document_id,
            _thaw(run.versions[-1]),
            tuple(_thaw(v) for v in run.versions),
            run.digests[-1],
            run.planned_by,
            run.executed_by,
            run.admission_id,
            run.budget_root_id,
            tuple(_thaw(p) for p in run.pages),
            tuple(_thaw(s) for s in run.segments),
            tuple(run.reviews),
            tuple(run.events),
            dict(run.observations),
            run.extractor_identity,
        )


def _field_states(
    fields: Mapping[str, Mapping[str, Any]],
    segments: Mapping[str, Mapping[str, Any]],
    field_segments: Mapping[str, Sequence[str]],
    reviews: Sequence[ReviewRecord],
    current: str,
) -> tuple[FieldState, ...]:
    """Each planned critical field (REQ-P2-DISC-0009): ``usable`` only when every segment read
    for it is ``present`` with a calibrated, usable recognition score and a usable field
    validation; otherwise ``abstain`` with why. The run-level reading of a review (D-DISC04-4,
    ADR-159 §7): the latest non-abstain decision of any independent reviewer on the current
    version decides every abstaining field that was read; a field never extracted stays
    ``abstain`` (``field_not_extracted``) whatever a review says."""
    decided = [r for r in reviews if r.run_version == current and r.decision != "abstain"]
    states: list[FieldState] = []
    for field_id in fields:
        read = [segments[s] for s in field_segments.get(field_id, [])]
        reasons: list[str] = []
        if not read:
            reasons.append("field_not_extracted")
        for segment in read:
            if segment["text_state"] != "present":
                reasons.append(f"text_{segment['text_state']}")
            scores = {s["dimension"]: s for s in segment["scores"]}
            recognition = scores.get("recognition")
            if recognition is None or recognition["verdict"] != "usable":
                reasons.append("recognition_not_usable")
            elif recognition["calibration_status"] != "calibrated_for_stratum":
                reasons.append("recognition_uncalibrated")
            validation = scores.get("field_validation")
            if validation is None or validation["verdict"] != "usable":
                reasons.append("field_validation_not_usable")
        literals = tuple(s["text"] for s in read)
        state = "usable" if not reasons else "abstain"
        if state == "abstain" and decided and read:
            state = {
                "approve": "reviewed",
                "reject": "rejected",
                "request_changes": "changes_requested",
            }[decided[-1].decision]
        states.append(FieldState(field_id, state, tuple(dict.fromkeys(reasons)), literals))
    return tuple(states)


def _unlocated(
    record: _Document,
    locator_id: str,
    index: int,
    geometry: dict[str, Any],
    retention: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """A truthful locator of a page without known geometry: it names the page and why it
    cannot be placed, and is never ``exact`` (R3)."""
    source = evidence_ref("evidence_object", record.evidence_id)
    locator = {
        "envelope": envelope(locator_id, now, retention, [source]),
        "evidence_ref": source,
        "evidence_class": "original",
        "hash_subject": None,
        "extraction_ref": None,
        "selector": {
            "kind": "document_page_unlocated",
            "page_index_1_based": index,
            "geometry": geometry,
        },
        "quote_ref": None,
        "resolution": "unavailable",
    }
    if locator_problems(locator):  # pragma: no cover - guarded by construction
        raise _Unrecordable("locator_record")
    thawed: dict[str, Any] = _thaw(locator)
    return thawed


# --- the closed report check -----------------------------------------------------------------


def _id(value: object) -> bool:
    """A C201 ``Id``: exactly a non-empty string of at most 512 characters."""
    return type(value) is str and 0 < len(value) <= MAX_ID


def _text(value: object) -> bool:
    return type(value) is str and len(value) > 0


def _optional_text(value: object) -> bool:
    return value is None or _text(value)


def _encodable(value: object) -> bool:
    """Whether the one codec can encode ``value`` (no lone surrogate, no float it cannot
    write, only JSON members)."""
    try:
        canonical_digest(value)
    except Exception:  # the codec's refusal of a value is a refused report
        return False
    return True


def _has_pointer(output: ExtractionOutput) -> bool:
    return any(dict(s.selector).get("kind") == "json_pointer" for s in output.segments)


def _times_after(output: ExtractionOutput, recorded: datetime) -> bool:
    return any(
        moment is not None and moment > recorded
        for moment in (output.started_at, output.finished_at)
    )


def _report_problems(
    output: ExtractionOutput,
    planned: Mapping[str, Any],
    fields: Mapping[str, Mapping[str, Any]],
    evidence_id: str,
) -> list[str]:
    """Why the report cannot be recorded, checked as one closed value before anything is
    recorded (ADR-159 §2): every member's exact type, every value the codec can encode, R3
    honesty, the planned pages and their budget, evidence that resolves to the evidence object
    or an observation the report records, and actual-time order against the plan. Empty: the
    report may be staged."""
    if type(output) is not ExtractionOutput:
        return ["report_type"]
    problems: list[str] = []
    if output.status not in OUTPUT_STATES:
        problems.append("status")
    if not _optional_text(output.reason):
        problems.append("reason")
    if output.representation is not None and type(output.representation) is not str:
        problems.append("representation")
    observations = output.observations
    if not isinstance(observations, Mapping) or not all(
        _id(k) and _text(v) for k, v in observations.items()
    ):
        return [*problems, "observations"]
    for name, moment, evidence in (
        ("start", output.started_at, output.start_evidence),
        ("finish", output.finished_at, output.finish_evidence),
    ):
        if moment is not None and (not isinstance(moment, datetime) or moment.tzinfo is None):
            problems.append(f"{name}_time_naive")
        if not isinstance(evidence, tuple) or not all(_id(e) for e in evidence):
            problems.append(f"{name}_evidence_shape")
            continue
        if moment is None and evidence:
            problems.append(f"{name}_evidence_without_time")
        if moment is not None and not evidence:
            problems.append(f"{name}_without_evidence")
        if any(e not in observations for e in evidence):
            problems.append(f"{name}_evidence_unrecorded")
    for collection, kind in (
        (output.pages, PageOutput),
        (output.segments, SegmentOutput),
        (output.steps, PreprocessingStep),
        (output.scores, Mapping),
    ):
        if not isinstance(collection, tuple) or not all(isinstance(i, kind) for i in collection):
            problems.append("report_member_type")
    if problems:
        return problems
    candidate = {
        "status": output.status,
        "start_state": "started" if output.started_at is not None else "unknown",
        "extraction_started_at": None
        if output.started_at is None
        else wire_time(output.started_at),
        "extraction_finished_at": (
            None if output.finished_at is None else wire_time(output.finished_at)
        ),
        "start_reason": None if output.started_at is not None else (output.reason or "unknown"),
        "start_evidence_refs": list(output.start_evidence),
        "finish_evidence_refs": list(output.finish_evidence),
        "planned_at": planned["planned_at"],
    }
    problems += run_problems(candidate)
    indices = {int(p.rpartition("-")[2]) for p in planned["required_page_ids"]}
    seen: dict[int, str] = {}
    for page in output.pages:
        problems += _page_problems(page, indices, seen, observations, evidence_id)
    if len(output.pages) > _page_limit(planned):
        problems.append("page_budget_exceeded")
    keys = {s.key for s in output.segments}
    if len(keys) != len(output.segments):
        problems.append("segment_keys_repeated")
    for segment in output.segments:
        problems += _segment_problems(segment, seen, keys, fields, output)
    for step in output.steps:
        if not (_id(step.step_id) and _text(step.operation) and type(step.page_index) is int):
            problems.append("preprocessing_step_shape")
            continue
        try:
            Affine.of(step.original_to_processed)
        except GeometryError:
            problems.append("preprocessing_transform")
        if seen.get(step.page_index) != "present":
            problems.append("preprocessing_on_unobserved_page")
    if len({s.step_id for s in output.steps}) != len(output.steps):
        problems.append("preprocessing_ids_repeated")
    for score in output.scores:
        problems += score_problems(dict(score))
    if not problems and not _encodable(_report_value(output)):
        problems.append("report_not_encodable")
    return problems


def _page_problems(
    page: PageOutput,
    indices: set[int],
    seen: dict[int, str],
    observations: Mapping[str, str],
    evidence_id: str,
) -> list[str]:
    if type(page.index) is not int or page.index not in indices or page.index in seen:
        return ["page_not_planned"]
    if page.state not in PAGE_STATES:
        return ["page_state"]
    seen[page.index] = page.state
    problems: list[str] = []
    if not _optional_text(page.label):
        problems.append("page_label")
    if not isinstance(page.geometry, Mapping):
        return [*problems, "geometry_observation_shape"]
    geometry = dict(page.geometry)
    found = observation_problems(geometry, page.state)
    problems += found
    if found:
        return problems
    refs = geometry["evidence_refs"]
    if any(evidence_ref_problems(r) for r in refs):
        problems.append("geometry_evidence_shape")
    elif not all(_resolves(r, observations, evidence_id) for r in refs):
        problems.append("geometry_evidence_unresolved")
    return problems


def _resolves(ref: Mapping[str, Any], observations: Mapping[str, str], evidence_id: str) -> bool:
    """An evidence reference names the evidence object itself or an observation the report
    records (stored with the run: ``DocumentExtractions.observation``)."""
    if ref["kind"] == "evidence_object":
        return bool(ref["id"] == evidence_id)
    return ref["kind"] == "source_observation" and ref["id"] in observations


def _segment_problems(
    segment: SegmentOutput,
    pages: Mapping[int, str],
    keys: set[str],
    fields: Mapping[str, Mapping[str, Any]],
    output: ExtractionOutput,
) -> list[str]:
    if not _text(segment.key) or type(segment.page_index) is not int:
        return ["segment_shape"]
    problems: list[str] = []
    if pages.get(segment.page_index) != "present":
        problems.append("segment_on_unobserved_page")
    if segment.kind not in SEGMENT_KINDS or segment.text_state not in TEXT_STATES:
        problems.append("segment_kind")
    if not (segment.text is None or type(segment.text) is str):
        problems.append("segment_text")
    if (segment.text_state == "present") != (type(segment.text) is str):
        problems.append("segment_text_state")
    if not (_optional_text(segment.language) and _optional_text(segment.script)):
        problems.append("segment_language_or_script")
    if not isinstance(segment.selector, Mapping):
        return [*problems, "selector_kind"]
    selector = dict(segment.selector)
    found = selector_problems(selector)
    problems += found
    kind = selector.get("kind")
    if kind not in ("document_region", "text_range", "byte_range", "json_pointer"):
        problems.append("segment_selector_kind")
    if kind == "document_region" and selector.get("page_index_1_based") != segment.page_index:
        problems.append("segment_region_page_differs")
    if kind == "text_range" and output.representation is None:
        problems.append("text_range_without_representation")
    for related in (segment.predecessors, segment.table_headers):
        if not isinstance(related, tuple) or any(k not in keys for k in related):
            problems.append("segment_relation_unknown")
    if segment.field_id is not None and segment.field_id not in fields:
        problems.append("segment_field_unknown")
    if not isinstance(segment.scores, tuple):
        problems.append("score_shape")
    else:
        for score in segment.scores:
            problems += score_problems(dict(score) if isinstance(score, Mapping) else score)
    return problems


def _report_value(output: ExtractionOutput) -> dict[str, Any]:
    """Every value of a report that is recorded, as plain JSON for the codec's check."""
    return {
        "reason": output.reason,
        "representation": output.representation,
        "observations": dict(output.observations),
        "start": list(output.start_evidence),
        "finish": list(output.finish_evidence),
        "pages": [[p.index, p.label, p.state, _thaw(dict(p.geometry))] for p in output.pages],
        "segments": [
            [
                s.key,
                s.page_index,
                s.kind,
                _thaw(dict(s.selector)),
                s.text,
                s.text_state,
                s.language,
                s.script,
                list(s.predecessors),
                list(s.table_headers),
                [_thaw(dict(x)) for x in s.scores],
                s.field_id,
            ]
            for s in output.segments
        ],
        "steps": [
            [s.step_id, s.operation, s.page_index, list(s.original_to_processed)]
            for s in output.steps
        ],
        "scores": [_thaw(dict(s)) for s in output.scores],
    }


def _exact(ref: Mapping[str, Any]) -> bool:
    """An exact versioned E201 ``Ref`` with a real digest: a non-empty id and version and 64
    lowercase hexadecimal digits (an all-zero digest is a placeholder)."""
    digest = ref.get("digest")
    return (
        _text(ref.get("id"))
        and _text(ref.get("version"))
        and type(digest) is str
        and len(digest) == 64
        and all(ch in "0123456789abcdef" for ch in digest)
        and digest != "0" * 64
    )


def _contract_ref(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The C201 ``Ref`` of an exact E201 ``Ref`` (its digest is the referenced contract's)."""
    return c201_ref(
        str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"]), "contract"
    )


def _page_dimension(limit: int, spent: int) -> dict[str, Any]:
    return {
        "name": "pages",
        "limit": limit,
        "spent": spent,
        "reserved": 0,
        "unit": "pages",
        "currency": None,
        "unknown_expenditure": False,
    }


def _page_limit(planned: Mapping[str, Any]) -> int:
    return int(next(d["limit"] for d in planned["budget"]["dimensions"] if d["name"] == "pages"))


def _assessment(
    run_id: str,
    required: Sequence[str],
    numerator: int | None,
    status: str,
    reason: str,
    source: Mapping[str, Any],
) -> dict[str, Any]:
    """The C201 ``ExtractionVerdict`` of a run over its required pages (exact denominator)."""
    return {
        "status": status,
        "scope_ref": c201_ref(
            "ExtractionScope", f"{run_id}/scope", "1", canonical_digest(list(required)), "manifest"
        ),
        "numerator": numerator,
        "denominator": len(required),
        "denominator_basis": "exact",
        "reason": reason,
        "evidence_refs": [dict(source)],
        "assessor_id": PRODUCER,
    }


__all__ = [
    "TEXT_ACCESS",
    "DocumentExtractions",
    "DocumentView",
    "ExtractionView",
    "FieldState",
    "LocatorView",
]
