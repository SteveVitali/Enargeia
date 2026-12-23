"""C201 extraction documents: closed checks of the parts an extractor or a plan supplies and the
builders of the recorded ``DocumentObservation``, ``PageObservation``, ``Segment``,
``ExtractionRun`` and ``SourceLocator`` documents (C201 §8; R3).

The checks are the contract's structural rules plus the semantic ones R3 assigns to the
producer: a ``planned`` run has no actual start, finish or event evidence; ``running``,
``partial`` and ``completed`` runs started, with an actual start and its evidence; a completed
run has an actual finish and its evidence; a running one has none; an unstarted or unknown start
has a reason and no time; and actual times are ordered (planned, then started, then finished),
which JSON Schema cannot prove. A ``document_page_unlocated`` locator is never ``exact``. A
score's raw engine value keeps its own scale and calibration status: it is never a probability
of truth, and no two scores are combined into one number.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final, cast

from engine.codec import JsonValue, encode, owner_digest

from .geometry import GeometryError, geometry_problems, number, observation_problems
from .vocabulary import (
    CALIBRATION_STATES,
    DIGEST_SUBJECTS,
    EVIDENCE_REF_KINDS,
    PRODUCER,
    SCHEMA_OF,
    SCORE_DIMENSIONS,
    SCORE_VERDICTS,
)

ZERO_DIGEST: Final = "0" * 64
SELECTOR_MEMBERS: Final = {
    "native_row": ("namespace", "epoch", "native_key_literals", "field_selector"),
    "json_pointer": ("pointer",),
    "xml_path": ("namespace_qualified_path",),
    "csv_cell": ("logical_record_1_based", "column", "dialect_ref"),
    "html_dom": ("selector", "frame_path"),
    "document_region": ("page_index_1_based", "geometry"),
    "text_range": ("start_inclusive", "end_exclusive", "unit", "normalization_ref"),
    "byte_range": ("start_inclusive", "end_exclusive"),
    "document_page_unlocated": ("page_index_1_based", "geometry"),
}
SCORE_MEMBERS: Final = (
    "dimension",
    "engine_score",
    "score_scale",
    "calibration_ref",
    "calibration_status",
    "verdict",
    "reason",
)


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_time(text: object) -> datetime | None:
    """An RFC 3339 instant with its offset, or ``None``."""
    if type(text) is not str:
        return None
    try:
        moment = datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def _text(value: object) -> bool:
    return type(value) is str and len(value) > 0


def _index(value: object) -> bool:
    return type(value) is int and value >= 1


def ref_problems(value: object) -> list[str]:
    """Problems of a C201 ``Ref`` (``{kind, id, version, digest}``, a SHA-256 digest with its
    subject); an all-zero digest is a placeholder, never an exact reference."""
    if type(value) is not dict or set(value) != {"kind", "id", "version", "digest"}:
        return ["ref_shape"]
    digest = value["digest"]
    if not all(_text(value[name]) for name in ("kind", "id", "version")):
        return ["ref_shape"]
    if (
        type(digest) is not dict
        or set(digest) != {"algorithm", "hex", "subject"}
        or digest["algorithm"] != "sha256"
        or type(digest["hex"]) is not str
        or len(digest["hex"]) != 64
        or any(ch not in "0123456789abcdef" for ch in digest["hex"])
        or digest["subject"] not in DIGEST_SUBJECTS
    ):
        return ["ref_digest"]
    if digest["hex"] == ZERO_DIGEST:
        return ["ref_digest_placeholder"]
    return []


def selector_problems(value: object) -> list[str]:
    """The closed-shape problems of a C201 ``Selector`` (empty: it is one of the nine kinds)."""
    if type(value) is not dict or value.get("kind") not in SELECTOR_MEMBERS:
        return ["selector_kind"]
    kind = value["kind"]
    if set(value) != {"kind", *SELECTOR_MEMBERS[kind]}:
        return ["selector_members"]
    problems: list[str] = []
    if kind in ("document_region", "document_page_unlocated"):
        if not _index(value["page_index_1_based"]):
            problems.append("page_index")
        if kind == "document_region":
            problems += geometry_problems(value["geometry"])
        else:
            problems += observation_problems(value["geometry"])
    elif kind in ("text_range", "byte_range"):
        start, end = value["start_inclusive"], value["end_exclusive"]
        if type(start) is not int or type(end) is not int or start < 0 or end < 0:
            problems.append("range_bounds")
        elif start > end:
            problems.append("range_unordered")
        if kind == "text_range":
            if value["unit"] != "unicode_code_point":
                problems.append("range_unit")
            problems += ref_problems(value["normalization_ref"])
    elif kind == "json_pointer":
        if type(value["pointer"]) is not str:
            problems.append("pointer")
    elif kind == "csv_cell":
        if not _index(value["logical_record_1_based"]) or not _text(value["column"]):
            problems.append("csv_cell")
        problems += ref_problems(value["dialect_ref"])
    elif kind == "html_dom":
        frames = value["frame_path"]
        if not _text(value["selector"]) or not (
            isinstance(frames, list) and all(_text(f) for f in frames)
        ):
            problems.append("html_dom")
    elif kind == "xml_path":
        if not _text(value["namespace_qualified_path"]):
            problems.append("xml_path")
    else:
        literals = value["native_key_literals"]
        if not (_text(value["namespace"]) and _text(value["epoch"])) or not (
            isinstance(literals, list) and all(_text(item) for item in literals)
        ):
            problems.append("native_row")
        if value["field_selector"] is not None and not _text(value["field_selector"]):
            problems.append("native_row")
    return problems


def score_problems(value: object) -> list[str]:
    """The problems of a C201 ``ExtractionScore``: a raw engine value keeps its scale (a value
    without a scale is unreadable), and ``calibrated_for_stratum`` needs its calibration
    reference; an ``uncalibrated`` or ``unavailable`` score names none."""
    if type(value) is not dict or set(value) != set(SCORE_MEMBERS):
        return ["score_shape"]
    problems: list[str] = []
    if value["dimension"] not in SCORE_DIMENSIONS:
        problems.append("score_dimension")
    if value["calibration_status"] not in CALIBRATION_STATES:
        problems.append("calibration_status")
    if value["verdict"] not in SCORE_VERDICTS:
        problems.append("score_verdict")
    if not _text(value["reason"]):
        problems.append("score_reason")
    raw = value["engine_score"]
    if raw is not None:
        try:
            number(raw)
        except GeometryError:
            problems.append("engine_score")
        if not _text(value["score_scale"]):
            problems.append("score_scale_missing")
    elif value["score_scale"] is not None and not _text(value["score_scale"]):
        problems.append("score_scale")
    calibration = value["calibration_ref"]
    if value["calibration_status"] == "calibrated_for_stratum":
        if calibration is None:
            problems.append("calibration_ref_missing")
        else:
            problems += ref_problems(calibration)
    elif calibration is not None:
        problems.append("calibration_ref_without_calibration")
    return problems


def evidence_ref(kind: str, identifier: str, locator: str | None = None) -> dict[str, Any]:
    """A C201 ``EvidenceRef``."""
    if kind not in EVIDENCE_REF_KINDS:
        raise ValueError(kind)
    return {"kind": kind, "id": identifier, "locator_id": locator}


def evidence_ref_problems(value: object) -> list[str]:
    if (
        type(value) is not dict
        or set(value) != {"kind", "id", "locator_id"}
        or value["kind"] not in EVIDENCE_REF_KINDS
        or not _text(value["id"])
        or (value["locator_id"] is not None and not _text(value["locator_id"]))
    ):
        return ["evidence_ref_shape"]
    return []


def envelope(
    identifier: str, recorded_at: datetime, retention_ref: Mapping[str, Any], inputs: Sequence[Any]
) -> dict[str, Any]:
    """A C201 ``Envelope`` of this producer."""
    return {
        "id": identifier,
        "schema_version": "1",
        "recorded_at": wire_time(recorded_at),
        "producer_id": PRODUCER,
        "retention_ref": dict(retention_ref),
        "input_refs": list(inputs),
    }


def _plain(value: Any) -> Any:
    if type(value) is float:
        return Decimal(repr(value))
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def canonical_digest(value: Any) -> str:
    """The SHA-256 of ``value``'s canonical bytes under the sole codec (a float is the decimal
    it is written as)."""
    return hashlib.sha256(encode(_plain(value))).hexdigest()


def version_digest(kind: str, record_id: str, version: str, document: Mapping[str, Any]) -> str:
    """A recorded version's identity: the sole codec's ``logical-artifact/1`` digest of the owner
    record ``{artifact: {kind, id, version}, schema_uri, document}`` (the document without its
    own ``ref``, the member that carries the digest)."""
    record = {
        "artifact": {"kind": kind, "id": record_id, "version": version},
        "schema_uri": SCHEMA_OF[kind],
        "document": _plain({k: v for k, v in document.items() if k != "ref"}),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def c201_ref(kind: str, identifier: str, version: str, digest: str, subject: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": {"algorithm": "sha256", "hex": digest, "subject": subject},
    }


def run_problems(run: Mapping[str, Any]) -> list[str]:
    """The R3 start/finish rules of a C201 ``ExtractionRun`` and the actual-time order JSON
    Schema cannot prove (empty: honest)."""
    status, start = run.get("status"), run.get("start_state")
    started, finished = run.get("extraction_started_at"), run.get("extraction_finished_at")
    reason = run.get("start_reason")
    start_events = run.get("start_evidence_refs") or []
    finish_events = run.get("finish_evidence_refs") or []
    problems: list[str] = []
    if status == "planned" and (
        start != "not_started" or started is not None or finished is not None
    ):
        problems.append("planned_run_claims_execution")
    if status == "planned" and (start_events or finish_events or not _text(reason)):
        problems.append("planned_run_claims_execution")
    if start == "started":
        if started is None or not start_events:
            problems.append("start_without_evidence")
        if reason is not None:
            problems.append("started_with_reason")
    else:
        if started is not None:
            problems.append("start_time_invented")
        if not _text(reason):
            problems.append("start_reason_missing")
    if status in ("running", "partial", "completed") and start != "started":
        problems.append("run_not_started")
    if status == "completed" and (finished is None or not finish_events):
        problems.append("finish_without_evidence")
    if status == "running" and (finished is not None or finish_events):
        problems.append("running_claims_finish")
    planned = parse_time(run.get("planned_at"))
    begun, ended = parse_time(started), parse_time(finished)
    if (started is not None and begun is None) or (finished is not None and ended is None):
        problems.append("time_format")
    if begun is not None and planned is not None and begun < planned:
        problems.append("started_before_planned")
    if begun is not None and ended is not None and ended < begun:
        problems.append("finished_before_started")
    if ended is not None and begun is None:
        problems.append("finish_without_start")
    return problems


def locator_problems(locator: Mapping[str, Any]) -> list[str]:
    """A ``document_page_unlocated`` selector is never ``exact`` (it has no bbox)."""
    selector = locator.get("selector")
    if (
        isinstance(selector, Mapping)
        and selector.get("kind") == "document_page_unlocated"
        and locator.get("resolution") == "exact"
    ):
        return ["unlocated_page_exact"]
    return []
