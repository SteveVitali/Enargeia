"""The in-process registry of document observations, extraction runs, page and segment
observations, source locators and extraction reviews (C201 §§3, 8; R3; C201-UI12).

``DocumentExtractions`` reads retained evidence only through its ``EvidenceSource`` (in production
``engine.acquisition.AcquisitionRuns``), by exact identity and digest: it never fetches and keeps
no second evidence store; only the extracted text representation of a run and the run's own
records are kept here. Every act on an extraction judges its processor admission again with the
one evaluator: the cited use review (``engine.admission``) must permit the ``extract`` act now,
for the tenant, name the extractor as a processor and cover every source resource the evidence
was acquired under.

* ``observe_document`` records a C201 ``DocumentObservation`` of one retained evidence object
  (no page is invented: the declared count is the caller's evidence or ``null``).
* ``plan`` appends a ``planned`` C201 ``ExtractionRun`` (version 1): not started, no actual
  times or events, execution disabled; the representation digest the planner saw must be the
  evidence's actual one.
* ``execute`` runs one planned run through an ``Extractor`` outside the lock, checks everything
  it reports (R3 honesty, page and segment bounds, evidence that resolves, actual-time order)
  and records the executed version (2) with its pages, segments, locators and representation in
  one step; a dishonest report is recorded ``quarantined`` with nothing of it kept, a raising
  extractor ``failed`` with an unknown start, a refused format ``failed`` before the extractor
  is called. Nothing invents a time, a geometry or a box.
* ``review`` records an independent decision on the exact current version of a run.

Tenant-private (ADR-133 §5, ADR-139 §1): every record keeps its tenant, another tenant's record
is absent. In process (D-DISC04-1). See ADR-158.
"""

from __future__ import annotations

import hashlib
import threading
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.admission import CandidateAdmission, UseReview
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
from .geometry import Affine, GeometryError, observation_problems
from .locators import LocatorSources, Resolution, resolve
from .parsing import parse_evidence_json
from .records import (
    Event,
    EvidenceSource,
    ExtractionInput,
    ExtractionOutput,
    ExtractionRefusal,
    Extractor,
    PlanInput,
    ReviewRecord,
    SegmentOutput,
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
    extractor_id: str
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
    reviews: list[ReviewRecord] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)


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

    def __init__(self, evidence: EvidenceSource, desk: CandidateAdmission) -> None:
        self._source = evidence
        self._desk = desk
        self._lock = threading.RLock()
        self._documents: dict[tuple[str, str], _Document] = {}
        self._runs: dict[tuple[str, str], _Run] = {}
        self._locators: dict[tuple[str, str], tuple[str, str | None, dict[str, Any]]] = {}
        self._commands: dict[tuple[str, str], str] = {}

    @property
    def source(self) -> EvidenceSource:
        return self._source

    @property
    def desk(self) -> CandidateAdmission:
        return self._desk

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
        type, the declared page count only when evidenced (``None`` otherwise), its observation
        interval (the capture), ``original`` retained bytes and an ``unknown`` page set until an
        extraction observes it. ``retention_ref`` is the C201 ``Ref`` of the retention the
        evidence was acquired under (its id and version must be the evidence's). The same
        command returns the same document."""
        with self._lock:
            known = self._commands.get((realm, f"document:{command_id}"))
            if known is not None:
                return self._document_view(self._documents[(realm, known)])
            evidence = self._source.evidence(realm, evidence_id, tenant_id=tenant_id)
            if evidence is None:
                raise ExtractionRefusal("absent", "evidence_absent")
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
            self._commands[(realm, f"document:{command_id}")] = document_id
            return self._document_view(record)

    def document(self, realm: str, document_id: str, *, tenant_id: str) -> DocumentView | None:
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                return None
            return self._document_view(record)

    def retained(self, realm: str, document_id: str, *, tenant_id: str) -> bytes | None:
        """The document's exact retained evidence bytes (``None``: absent or no longer retained,
        or no longer the bytes the document observed)."""
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                return None
            return self._evidence_bytes(record)

    def evidence_state(self, realm: str, document_id: str, *, tenant_id: str) -> tuple[bool, bool]:
        """``(retained, readable)`` of the evidence the document observed: its exact bytes are
        still retained, and its access is available."""
        with self._lock:
            record = self._documents.get((realm, document_id))
            if record is None or record.tenant_id != tenant_id:
                raise ExtractionRefusal("absent", "document_absent")
            return self._evidence_bytes(record) is not None, self._available(record)

    def _evidence_bytes(self, record: _Document) -> bytes | None:
        evidence = self._source.evidence(
            record.realm, record.evidence_id, tenant_id=record.tenant_id
        )
        if evidence is None:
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
        extractor_id: str,
        record: _Document,
        now: datetime,
    ) -> UseReview:
        """The cited use review, judged now: it must permit ``extract`` for the tenant, name the
        extractor as a processor and cover every resource the evidence was acquired under."""
        review = self._desk.review(realm, review_id)
        if review is None or review.tenant_id != tenant_id:
            raise ExtractionRefusal("invalid", "processor_admission_unknown")
        scope = review.scope
        if scope.get("act") != "extract":
            raise ExtractionRefusal("invalid", "processor_admission_not_extract")
        processors = {p.get("value") for p in scope.get("processors", [])}
        if extractor_id not in processors:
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

    def text_permitted(self, realm: str, run_id: str, *, tenant_id: str, now: datetime) -> bool:
        """Whether the run's extracted text may be read now (its processor admission permits
        again); ``ExtractionRefusal`` ``unavailable`` when current authority is unknown."""
        with self._lock:
            run = self._owned_run(realm, run_id, tenant_id)
            record = self._documents[(realm, run.document_id)]
        try:
            self._admission(realm, run.admission_id, tenant_id, run.extractor_id, record, now)
        except ExtractionRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return False
        return True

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
        docstring); the same command returns the same run."""
        with self._lock:
            known = self._commands.get((realm, f"plan:{command_id}"))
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
            pages = given.page_indices
            if not pages or any(i < 1 for i in pages):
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
            extractor_id = str(given.extractor["id"])
            self._admission(realm, admission_id, tenant_id, extractor_id, record, now)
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
                extractor_id,
                budget_root_id,
                actor,
                fields,
            )
            self._append(run, document)
            run.events.append(Event(1, now, actor, "plan", command_id, (run.digests[-1],)))
            self._runs[(realm, run_id)] = run
            self._commands[(realm, f"plan:{command_id}")] = run_id
            record.events.append(
                Event(len(record.events) + 1, now, actor, f"planned {run_id}", command_id)
            )
            return self._view(run)

    def _append(self, run: _Run, document: dict[str, Any]) -> None:
        version = str(len(run.versions) + 1)
        document["ref"] = None
        digest = version_digest(RUN_KIND, run.run_id, version, document)
        document["ref"] = c201_ref(RUN_KIND, run.run_id, version, digest, "extraction")
        problems = run_problems(document)
        if problems:  # the registry never records a dishonest run of its own
            raise ExtractionRefusal("invalid", f"run_record:{problems[0]}")
        run.versions.append(_thaw(document))
        run.digests.append(digest)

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
    ) -> ExtractionView:
        """Execute one planned run (module docstring). ``ExtractionRefusal`` before any change
        when the run is not planned, the root is not the plan's, the deadline passed, the
        evidence is no longer retained or the processor admission does not permit now."""
        with self._lock:
            run = self._owned_run(realm, run_id, tenant_id)
            if run.versions[-1]["status"] != "planned":
                raise ExtractionRefusal("conflict", "run_not_planned")
            if budget_root_id != run.budget_root_id:
                raise ExtractionRefusal("invalid", "budget_root_differs")
            if deadline <= now:
                raise ExtractionRefusal("invalid", "deadline_passed")
            record = self._documents[(realm, run.document_id)]
            body = self._evidence_bytes(record)
            if body is None:
                raise ExtractionRefusal("unavailable", "evidence_not_retained")
            self._admission(realm, run.admission_id, tenant_id, run.extractor_id, record, now)
            planned = _thaw(run.versions[-1])
            given = ExtractionInput(
                planned, _thaw(record.document), body, record.media_type, _thaw(run.fields)
            )
        output: ExtractionOutput | None = None
        stop: str | None = None
        if planned["method"] in PARSING_METHODS:
            try:
                parse_evidence_json(body, record.media_type)
            except ExtractionRefusal as refusal:
                stop = refusal.code
        if stop is None:
            try:
                output = extractor.extract(given)
            except Exception:  # an extractor fault is a failed run, never a guessed outcome
                stop = "extractor_failed"
        with self._lock:
            if len(run.versions) != 1:
                raise ExtractionRefusal("conflict", "run_not_planned")
            problems = [] if output is None else self._output_problems(run, record, output, now)
            if output is None or problems:
                status = "failed" if output is None else "quarantined"
                reason = stop or f"output_refused:{problems[0]}"
                document = self._stopped(run, planned, status, reason, deadline, now)
            else:
                document = self._executed(run, record, planned, output, deadline, now)
            self._append(run, document)
            run.executed_by = actor
            run.events.append(
                Event(
                    len(run.events) + 1,
                    now,
                    actor,
                    f"execute {document['status']}",
                    command_id,
                    (run.digests[-1],),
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

    def _output_problems(
        self, run: _Run, record: _Document, output: ExtractionOutput, now: datetime
    ) -> list[str]:
        planned = run.versions[0]
        indices = {int(p.rpartition("-")[2]) for p in planned["required_page_ids"]}
        events = dict(output.observations)
        problems: list[str] = []
        if output.status not in OUTPUT_STATES:
            problems.append("status")
        if any(not (isinstance(k, str) and k) for k in events):
            problems.append("observation_ids")
        for name, moment, evidence in (
            ("start", output.started_at, output.start_evidence),
            ("finish", output.finished_at, output.finish_evidence),
        ):
            if moment is not None and moment.tzinfo is None:
                problems.append(f"{name}_time_naive")
            if moment is None and evidence:
                problems.append(f"{name}_evidence_without_time")
            if moment is not None and not evidence:
                problems.append(f"{name}_without_evidence")
            if any(e not in events for e in evidence):
                problems.append(f"{name}_evidence_unrecorded")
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
        for moment in (output.started_at, output.finished_at):
            if moment is not None and moment > now:
                problems.append("time_in_future")
        resolvable = {record.evidence_id, *events}
        seen: dict[int, str] = {}
        for page in output.pages:
            if type(page.index) is not int or page.index not in indices or page.index in seen:
                problems.append("page_not_planned")
                continue
            if page.state not in PAGE_STATES:
                problems.append("page_state")
                continue
            seen[page.index] = page.state
            if page.label is not None and not (isinstance(page.label, str) and page.label):
                problems.append("page_label")
            geometry = dict(page.geometry)
            problems += observation_problems(geometry, page.state)
            refs = geometry.get("evidence_refs") or []
            if any(evidence_ref_problems(r) for r in refs):
                problems.append("geometry_evidence_shape")
            elif any(r["id"] not in resolvable for r in refs):
                problems.append("geometry_evidence_unresolved")
        if len(output.pages) > _page_limit(planned):
            problems.append("page_budget_exceeded")
        keys = {s.key for s in output.segments}
        if len(keys) != len(output.segments):
            problems.append("segment_keys_repeated")
        for segment in output.segments:
            problems += self._segment_problems(segment, seen, keys, run, output)
        for step in output.steps:
            try:
                Affine.of(step.original_to_processed)
            except GeometryError:
                problems.append("preprocessing_transform")
            if seen.get(step.page_index) != "present":
                problems.append("preprocessing_on_unobserved_page")
        if len({s.step_id for s in output.steps}) != len(output.steps):
            problems.append("preprocessing_ids_repeated")
        if output.representation is not None and type(output.representation) is not str:
            problems.append("representation")
        for score in output.scores:
            problems += score_problems(dict(score))
        return problems

    @staticmethod
    def _segment_problems(
        segment: SegmentOutput,
        pages: Mapping[int, str],
        keys: set[str],
        run: _Run,
        output: ExtractionOutput,
    ) -> list[str]:
        problems: list[str] = []
        if pages.get(segment.page_index) != "present":
            problems.append("segment_on_unobserved_page")
        if segment.kind not in SEGMENT_KINDS or segment.text_state not in TEXT_STATES:
            problems.append("segment_kind")
        selector = dict(segment.selector)
        problems += selector_problems(selector)
        kind = selector.get("kind")
        if kind not in ("document_region", "text_range", "byte_range", "json_pointer"):
            problems.append("segment_selector_kind")
        if kind == "document_region" and selector.get("page_index_1_based") != segment.page_index:
            problems.append("segment_region_page_differs")
        if kind == "text_range" and output.representation is None:
            problems.append("text_range_without_representation")
        if (segment.text_state == "present") != (type(segment.text) is str):
            problems.append("segment_text_state")
        if any(k not in keys for k in (*segment.predecessors, *segment.table_headers)):
            problems.append("segment_relation_unknown")
        if segment.field_id is not None and segment.field_id not in run.fields:
            problems.append("segment_field_unknown")
        for score in segment.scores:
            problems += score_problems(dict(score))
        return problems

    def _executed(
        self,
        run: _Run,
        record: _Document,
        planned: Mapping[str, Any],
        output: ExtractionOutput,
        deadline: datetime,
        now: datetime,
    ) -> dict[str, Any]:
        document: dict[str, Any] = _thaw(dict(planned))
        retention = document["envelope"]["retention_ref"]
        source = document["input_evidence_refs"][0]
        parent = dict(planned["ref"])
        run.representation = output.representation
        run.representation_sha256 = (
            None
            if output.representation is None
            else _sha(output.representation.encode("utf-8", "surrogatepass"))
        )
        page_ids: dict[int, str] = {}
        for page in output.pages:
            page_id = f"{run.run_id}-page-{page.index}"
            page_ids[page.index] = page_id
            run.pages.append(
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
                self._unlocated(run, record, page.index, dict(page.geometry), retention, now)
        steps: list[dict[str, Any]] = []
        for step in output.steps:
            run.steps.setdefault(step.page_index, []).append(tuple(step.original_to_processed))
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
        segment_ids = {s.key: f"{run.run_id}-segment-{n}" for n, s in enumerate(output.segments, 1)}
        segment_refs: list[dict[str, Any]] = []
        for segment in output.segments:
            segment_refs.append(
                self._segment(run, record, segment, page_ids, segment_ids, parent, retention, now)
            )
        present = sorted(
            i for i, s in {p.index: p.state for p in output.pages}.items() if s == "present"
        )
        required = list(document["required_page_ids"])
        completed = [page_ids[i] for i in present]
        failed = [p for p in required if p not in completed]
        status = output.status
        if status == "completed" and failed:
            status = "partial"  # a run that did not extract every required page is not complete
        abstaining = [f for f in self._field_states(run) if f.state == "abstain"]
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
        return document

    def _segment(
        self,
        run: _Run,
        record: _Document,
        segment: SegmentOutput,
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
                "hex": run.representation_sha256,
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
        locator["resolution"] = self._resolve_locked(run, record, locator).status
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
        run.segments.append(_thaw(document))
        if segment.field_id is not None:
            run.field_segments.setdefault(segment.field_id, []).append(segment_id)
        self._locators[(run.realm, f"{segment_id}-locator")] = (
            record.document_id,
            run.run_id,
            _thaw(locator),
        )
        return dict(document["ref"])

    def _unlocated(
        self,
        run: _Run,
        record: _Document,
        index: int,
        geometry: dict[str, Any],
        retention: Mapping[str, Any],
        now: datetime,
    ) -> None:
        """A truthful locator of a page without known geometry: it names the page and why it
        cannot be placed, and is never ``exact`` (R3)."""
        locator_id = f"{run.run_id}-page-{index}-locator"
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
            raise ExtractionRefusal("invalid", "locator_record")
        self._locators[(run.realm, locator_id)] = (record.document_id, run.run_id, _thaw(locator))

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
        """The current resolution of one of the tenant's locators (``locators.resolve``)."""
        with self._lock:
            found = self._locators.get((realm, locator_id))
            if found is None:
                raise ExtractionRefusal("absent", "locator_absent")
            document_id, run_id, locator = found
            record = self._documents[(realm, document_id)]
            if record.tenant_id != tenant_id:
                raise ExtractionRefusal("absent", "locator_absent")
            run = None if run_id is None else self._runs[(realm, run_id)]
            return self._resolve_locked(run, record, locator)

    def _resolve_locked(
        self, run: _Run | None, record: _Document, locator: Mapping[str, Any]
    ) -> Resolution:
        selector = locator["selector"]
        index = selector.get("page_index_1_based")
        page = None
        if run is not None and index is not None:
            page = next((p for p in run.pages if p["page_index_1_based"] == index), None)
        evidence = self._source.evidence(
            record.realm, record.evidence_id, tenant_id=record.tenant_id
        )
        sources = LocatorSources(
            evidence_sha256=None if evidence is None else record.evidence_sha256,
            retained=self._evidence_bytes(record),
            evidence_available=self._available(record),
            media_type=record.media_type,
            representation=None if run is None else run.representation,
            representation_sha256=None if run is None else run.representation_sha256,
            page_state=None if page is None else page["state"],
            page_geometry=None if page is None else page["geometry"],
            chain=() if run is None or index is None else tuple(run.steps.get(index, ())),
            parse_json=parse_evidence_json,
        )
        return resolve(locator, sources)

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
        version), a planned run (nothing to review), self review (the planner or executor),
        unavailable evidence (the document's bytes no longer retained), a missing rubric and an
        unsupported approval (no readout). A review grants no source use and never changes an
        extracted literal. The same command returns the same review."""
        with self._lock:
            known = self._commands.get((realm, f"review:{command_id}"))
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
            self._commands[(realm, f"review:{command_id}")] = run.run_id
            return entry

    def field_states(self, realm: str, run_id: str, *, tenant_id: str) -> tuple[FieldState, ...]:
        with self._lock:
            return self._field_states(self._owned_run(realm, run_id, tenant_id))

    def _field_states(self, run: _Run) -> tuple[FieldState, ...]:
        """Each planned critical field (REQ-P2-DISC-0009): ``usable`` only when every segment
        read for it is ``present`` with a calibrated, usable recognition score and a usable
        field validation; otherwise ``abstain`` with why, unless the latest independent review
        of the current version decided it (``reviewed``, ``rejected``, ``changes_requested``)."""
        segments = {s["envelope"]["id"]: s for s in run.segments}
        current = str(len(run.versions))
        decided = [r for r in run.reviews if r.run_version == current and r.decision != "abstain"]
        states: list[FieldState] = []
        for field_id in run.fields:
            read = [segments[s] for s in run.field_segments.get(field_id, [])]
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
            if state == "abstain" and decided:
                state = {
                    "approve": "reviewed",
                    "reject": "rejected",
                    "request_changes": "changes_requested",
                }[decided[-1].decision]
            states.append(FieldState(field_id, state, tuple(dict.fromkeys(reasons)), literals))
        return tuple(states)

    # --- reads ------------------------------------------------------------------------------

    def run(self, realm: str, run_id: str, *, tenant_id: str) -> ExtractionView | None:
        with self._lock:
            found = self._runs.get((realm, run_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return self._view(found)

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
        )


def _exact(ref: Mapping[str, Any]) -> bool:
    """An exact versioned E201 ``Ref`` with a real digest (an all-zero digest is a
    placeholder)."""
    digest = ref.get("digest")
    return (
        isinstance(ref.get("version"), str)
        and isinstance(digest, str)
        and len(digest) == 64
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
    "DocumentExtractions",
    "DocumentView",
    "ExtractionView",
    "FieldState",
    "LocatorView",
]
