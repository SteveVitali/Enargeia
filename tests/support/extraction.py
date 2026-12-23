"""Shared builders of the extraction tests: retained evidence from a real acquisition run, the
document extraction registry over it, a scripted extractor and the R3 ten-page document.

Everything here is an engineered stand-in. Evidence is acquired by ``engine.acquisition`` from a
scripted exchange behind SEC01's fixture doubles (no source is contacted); the extractor is a
script returning what an admitted processor would report (no OCR or model service exists, so an
OCR result is a fixture input), and its renderer is a stand-in entry point run in the parser
sandbox (``tests.support.sandbox_entrypoints:render_document``); F6 retention is the fixture
``FixtureRetention``; nothing here is source, runtime, human or production evidence.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.acquisition import PageReading
from engine.extraction import (
    DocumentExtractions,
    DocumentView,
    ExtractionInput,
    ExtractionOutput,
    ExtractionView,
    PageOutput,
    PlanInput,
    PreprocessingStep,
    SegmentOutput,
    evidence_artifact,
    processor_value,
)

from .acquisition import AcquisitionWorld, acquisition_world, ok
from .native_contracts import REALM
from .source_catalog import CatalogProvider

Doc = dict[str, Any]
EXTRACTOR = "fixture-ocr"
RENDERER = "tests.support.sandbox_entrypoints:render_document"
PAGE_PATH = "/api/permits?offset=0"
PDF = b"%PDF-1.7\n% synthetic ten-page scan, not a real document\n" + bytes(range(32, 127))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def e201_ref(kind: str, identifier: str, version: str = "1", label: str | None = None) -> Doc:
    digest = sha((label or f"{kind}/{identifier}/{version}").encode())
    return {
        "schema_uri": f"urn:enargeia:phase2:E201:contracts:1#/$defs/{kind}",
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": digest,
    }


def c201_ref(kind: str, identifier: str, subject: str = "contract") -> Doc:
    return {
        "kind": kind,
        "id": identifier,
        "version": "1",
        "digest": {"algorithm": "sha256", "hex": sha(identifier.encode()), "subject": subject},
    }


def known(evidence: str, width: int = 1000, height: int = 1400, **changes: Any) -> Doc:
    """A known page geometry rendered at twice the original size (its transform halves)."""
    value = {
        "coordinate_unit": "pixel",
        "origin": "top_left",
        "axis_order": "x_y",
        "bbox": [0, 0, width * 2, height * 2],
        "original_width": width,
        "original_height": height,
        "transform_to_original": [0.5, 0, 0, 0.5, 0, 0],
    } | changes
    return {
        "state": "known",
        "value": value,
        "reason": None,
        "evidence_refs": [{"kind": "source_observation", "id": evidence, "locator_id": None}],
    }


def unobserved(state: str, reason: str, evidence: str) -> Doc:
    return {
        "state": state,
        "value": None,
        "reason": reason,
        "evidence_refs": [{"kind": "source_observation", "id": evidence, "locator_id": None}],
    }


EXTRACTOR_REF = e201_ref("ExtractorContract", EXTRACTOR)
EXTRACTOR_IDENTITY = (EXTRACTOR, "1", str(EXTRACTOR_REF["digest"]))
# The F1 processor value admitting exactly that extractor version (ADR-159 §7).
EXTRACTOR_VALUE = processor_value(*EXTRACTOR_IDENTITY)


# A crop of the rendered page 9 by (100, 50): original-to-processed is a translation.
CROP = (1, 0, 0, 1, -100, -50)
# A region in the cropped space maps back by the inverse crop, then the page's halving.
REGION_TO_ORIGINAL = [0.5, 0, 0, 0.5, 50, 25]


def region(index: int = 9, bbox: Sequence[Any] = (100, 100, 300, 150), **changes: Any) -> Doc:
    geometry = {
        "coordinate_unit": "pixel",
        "origin": "top_left",
        "axis_order": "x_y",
        "bbox": list(bbox),
        "original_width": 1000,
        "original_height": 1400,
        "transform_to_original": REGION_TO_ORIGINAL,
    } | changes
    return {"kind": "document_region", "page_index_1_based": index, "geometry": geometry}


def score(dimension: str, verdict: str, calibration: str = "uncalibrated", **changes: Any) -> Doc:
    return {
        "dimension": dimension,
        "engine_score": 0.41,
        "score_scale": "engine 0..1 (not a probability)",
        "calibration_ref": None,
        "calibration_status": calibration,
        "verdict": verdict,
        "reason": f"{dimension} {verdict}",
    } | changes


def text_range(start: int, end: int, normalization: str = "unicode-none") -> Doc:
    return {
        "kind": "text_range",
        "start_inclusive": start,
        "end_exclusive": end,
        "unit": "unicode_code_point",
        "normalization_ref": c201_ref("Normalization", normalization),
    }


@dataclass
class ScriptedExtractor:
    """An extractor that returns its scripted output (or raises), recording what it was
    given: the stand-in for an admitted processor's adapter, with the admitted identity and a
    stand-in sandboxed renderer (``renderer=None``: it takes only an admitted strict parse)."""

    output: ExtractionOutput | None = None
    error: Exception | None = None
    given: list[ExtractionInput] = field(default_factory=list)
    identity: tuple[str, str, str] = EXTRACTOR_IDENTITY
    renderer: str | None = RENDERER

    def extract(self, given: ExtractionInput) -> ExtractionOutput:
        self.given.append(given)
        if self.error is not None:
            raise self.error
        assert self.output is not None
        return self.output


class DocumentPages:
    """The page reader of a single-object document stream: one representation, no rows."""

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading:
        return PageReading(0, None, None, False)


@dataclass
class Withheld:
    """An evidence source over the acquisition runs whose named evidence objects are no longer
    retained (``withdrawn``) or no longer available to read (``restricted``)."""

    runs: Any
    withdrawn: set[str] = field(default_factory=set)
    restricted: set[str] = field(default_factory=set)
    altered: set[str] = field(default_factory=set)  # retained, but no longer the same bytes
    widened: set[str] = field(default_factory=set)  # acquired under one more resource

    def evidence(self, realm: str, evidence_id: str, *, tenant_id: str) -> Any:
        found = self.runs.evidence(realm, evidence_id, tenant_id=tenant_id)
        if found is not None and evidence_id in self.restricted:
            document = dict(found.document) | {"availability": "restricted"}
            return replace(found, document=document)
        if found is not None and evidence_id in self.widened:
            document = json.loads(json.dumps(dict(found.document)))
            scope = document["policy_binding"]["f1_evaluation"]["request_scope"]
            scope["resource_versions"].append({"id": "R9", "version": "1"})
            return replace(found, document=document)
        return found

    def retained_bytes(self, evidence: Any) -> bytes | None:
        if evidence.evidence_id in self.withdrawn:
            return None
        body: bytes | None = self.runs.retained_bytes(evidence)
        if body is not None and evidence.evidence_id in self.altered:
            return body + b"!"
        return body


@dataclass
class FixtureRetention:
    """The F6 retention seam of the tests: the evidence objects F6 erased, withdrawn or
    superseded (``states``: evidence id → state), as every tenant sees them."""

    states: dict[str, str] = field(default_factory=dict)
    asked: list[tuple[tuple[str, ...], str | None]] = field(default_factory=list)

    def artifact_withdrawal(
        self, artifact: tuple[str, ...], tenant_id: str | None = None
    ) -> str | None:
        self.asked.append((artifact, tenant_id))
        for evidence_id, state in self.states.items():
            if evidence_artifact(evidence_id) == artifact:
                return state
        return None


@dataclass
class ExtractionWorld:
    acquisition: AcquisitionWorld
    source: Withheld
    extractions: DocumentExtractions
    retention: FixtureRetention = field(default_factory=FixtureRetention)

    @property
    def now(self) -> datetime:
        return self.acquisition.now

    @property
    def tenant(self) -> str:
        return self.acquisition.tenant

    @property
    def review(self) -> str:
        review = self.acquisition.contracts.extraction_review
        assert review is not None
        return review

    def tick(self, seconds: int = 1) -> datetime:
        return self.acquisition.tick(seconds)

    def acquire(self, body: bytes, media: str = "application/pdf") -> str:
        """One evidence object of ``body`` retained by a real acquisition run (its id)."""
        world = self.acquisition
        world.exchange.script[PAGE_PATH] = [ok(body, media=media, etag=f'"{sha(body)[:8]}"')]
        before = {e.evidence_id for e in world.runs.evidence_list(REALM, tenant_id=world.tenant)}
        run = world.plan(trigger=f"manual:{sha(body)[:12]}-{world.tick()}")
        world.step(run.run_id)
        after = world.runs.evidence_list(REALM, tenant_id=world.tenant)
        (new,) = [e.evidence_id for e in after if e.evidence_id not in before]
        return new

    def observe(self, evidence_id: str, pages: int | None = 10) -> DocumentView:
        return self.extractions.observe_document(
            REALM,
            evidence_id,
            tenant_id=self.tenant,
            retention_ref=self.acquisition.stream.body()["retention_ref"],
            actor="collector",
            command_id=f"observe-{evidence_id}-{self.tick()}",
            now=self.now,
            declared_page_count=pages,
        )

    def plan_input(self, observed: DocumentView, **changes: Any) -> PlanInput:
        document = observed
        values: dict[str, Any] = {
            "document": document.ref,
            "page_indices": (7, 8, 9),
            "region_selectors": (region(),),
            "extractor": EXTRACTOR_REF,
            "output_schema": e201_ref("ExtractionOutputSchema", "segments-v1"),
            "method": "ocr",
            "expected_representation_digest": document.evidence_sha256,
            "max_pages": 3,
        }
        return PlanInput(**(values | changes))

    def plan(
        self, observed: DocumentView, actor: str = "planner", **changes: Any
    ) -> ExtractionView:
        return self.extractions.plan(
            REALM,
            self.plan_input(observed, **changes),
            tenant_id=self.tenant,
            admission_id=self.review,
            budget_root_id="root-1",
            actor=actor,
            command_id=f"plan-{self.tick()}",
            now=self.now,
        )

    def execute(
        self, run: ExtractionView, extractor: Any, actor: str = "worker", **changes: Any
    ) -> ExtractionView:
        self.tick(20)  # the worker reports after its run finished
        values: dict[str, Any] = {
            "tenant_id": self.tenant,
            "budget_root_id": "root-1",
            "deadline": self.now + timedelta(hours=1),
            "actor": actor,
            "command_id": f"execute-{self.tick()}",
            "now": self.now,
        }
        return self.extractions.execute(REALM, run.run_id, extractor, **(values | changes))

    def field_of(self, run: ExtractionView) -> str:
        return f"{run.run_id}-field-1"


def ten_page_output(
    world: ExtractionWorld, run: ExtractionView, **changes: Any
) -> ExtractionOutput:
    """R3's document: page 7 missing from the admitted representation, page 8 encrypted, page 9
    scanned; on page 9 the OCR read the key ``001O`` with a low, uncalibrated score, and the
    text representation holds that line."""
    planned = datetime.fromisoformat(run.head["planned_at"].replace("Z", "+00:00"))
    started = planned + timedelta(seconds=5)
    finished = planned + timedelta(seconds=15)
    pages = (
        PageOutput(7, None, "missing",
                   unobserved("not_observed", "page7 missing from admitted document representation",
                              "page-set-manifest")),
        PageOutput(8, None, "encrypted",
                   unobserved("unknown",
                              "encrypted page cannot be decoded; dimensions not observed",
                              "decode-failure-8")),
        PageOutput(9, "9", "present", known("page-render-9")),
    )  # fmt: skip
    key = SegmentOutput(
        "key",
        9,
        "line",
        region(),
        "001O",
        "present",
        language="und",
        scores=(score("recognition", "uncertain"), score("field_validation", "uncertain")),
        field_id=f"{run.run_id}-field-1",
    )
    line = SegmentOutput("line", 9, "line", text_range(0, 4), "001O", "present",
                         predecessors=("key",))  # fmt: skip
    values: dict[str, Any] = {
        "status": "completed",
        "started_at": started,
        "start_evidence": ("worker-start",),
        "finished_at": finished,
        "finish_evidence": ("worker-finish",),
        "pages": pages,
        "segments": (key, line),
        "representation": "001O",
        "steps": (PreprocessingStep("crop-9", "crop", 9, CROP),),
        "observations": {
            "worker-start": "worker claimed the run",
            "worker-finish": "worker reported its outcome",
            "page-set-manifest": "page tree lists ten pages; page 7 absent",
            "decode-failure-8": "page 8 is encrypted",
            "page-render-9": "page 9 rendered at 2x",
        },
        "reason": None,
    }
    return ExtractionOutput(**(values | changes))


def extraction_world(
    now: datetime,
    *,
    tenant: str | None = None,
    registry: type[DocumentExtractions] = DocumentExtractions,
) -> ExtractionWorld:
    """A qualified-stream acquisition world whose stream may be extracted by ``fixture-ocr``,
    with document streams read as single representations, and the registry over its runs."""
    kwargs: dict[str, Any] = {"extract_processors": (EXTRACTOR_VALUE,)}
    if tenant is not None:
        kwargs["tenant"] = tenant
    acquisition = acquisition_world(now, **kwargs)
    acquisition.runs.reader = DocumentPages()
    source = Withheld(acquisition.runs)
    retention = FixtureRetention()
    extractions = registry(source, acquisition.contracts.desk, retention)
    return ExtractionWorld(acquisition, source, extractions, retention)


def json_body(value: Mapping[str, Any]) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode()


class LosingExtractions(DocumentExtractions):
    """The registry whose next plan happens and then loses its answer (a lost acknowledgement
    after the effect: the shared protocol records the outcome unknown)."""

    lose_next: bool = False

    def plan(self, *args: Any, **kwargs: Any) -> ExtractionView:
        planned = super().plan(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the extraction registry's answer was lost after its effect")
        return planned


def extraction_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    from engine.workbench.capability_catalog import catalog
    from engine.workbench.extraction import COMMANDS, EXTRACTION_PURPOSE, READS

    from .source_catalog import grant

    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == EXTRACTION_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class ExtractionProvider(CatalogProvider):
    """The fixture provider of the extraction route tests: the catalog provider with the
    extraction purpose's own operations and permissions."""

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = extraction_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)
