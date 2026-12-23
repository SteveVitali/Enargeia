"""The F2 and C201 documents of acquisition runs, built from recorded state only.

Each builder returns a plain JSON document of exactly its contract's members (F2 ``RunPlan``,
``PartitionPlan``, ``FetchAttempt``, ``EvidenceObject``, ``TemporalAvailability`` and their
``Counter``, ``Clock``, ``Budget``, ``Frame`` and ``PolicyBinding``; C201 ``Checkpoint``,
``Envelope``, ``EvidenceRef``, ``BudgetDimension`` and ``Digest``). Nothing here interprets a
source value: a count the run did not measure is ``null`` with its owned ``Unknown``, never zero;
a known zero is a measurement (F2 semantic invariants). Opaque source cursors and validators
never appear: a checkpoint names them by a digest reference (C201 §7.2: possibly sensitive).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from engine.security import LIMITS

from .vocabulary import PRODUCER

F1_SCHEMA_CONTRACT: Final = "1.0.0"
COUNTER_UNITS: Final = {
    "requests": "requests",
    "wire_bytes": "bytes",
    "decoded_bytes": "bytes",
    "retained_bytes": "bytes",
    "rows": "rows",
    "pages": "pages",
}


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def text_digest(text: str) -> str:
    return sha256_hex(text.encode("utf-8", "surrogatepass"))


def unknown(reason: str, owner: str, blocks: Sequence[str], readout: str) -> dict[str, Any]:
    return {"reason": reason, "owner": owner, "blocks": list(blocks), "readout": readout}


def counter(value: int | None, unit: str, basis: str, why: str = "not measured") -> dict[str, Any]:
    """An F2 ``Counter``: a measured value, or ``null`` with its owned ``Unknown``."""
    if value is None:
        return {
            "value": None,
            "unit": unit,
            "basis": basis,
            "unknown": unknown(why, PRODUCER, ["completeness"], "run state"),
        }
    return {"value": value, "unit": unit, "basis": basis, "unknown": None}


def clock(moment: datetime | None, role: str, why: str = "not observed") -> dict[str, Any]:
    """An F2 ``Clock`` of one recorded instant (``None``: unknown, with its reason)."""
    if moment is None:
        return {
            "native_value": None,
            "lower": None,
            "upper": None,
            "precision": "unknown",
            "timezone": None,
            "role": role,
            "evidence_refs": [],
            "unknown_reason": why,
        }
    text = wire_time(moment)
    return {
        "native_value": text,
        "lower": text,
        "upper": text,
        "precision": "instant",
        "timezone": "UTC",
        "role": role,
        "evidence_refs": [],
        "unknown_reason": None,
    }


def duration(seconds: float) -> dict[str, Any]:
    """An F2 ``DurationMeasurement`` measured by the collector's monotonic clock."""
    return {
        "value": max(0.0, round(seconds, 6)),
        "unit": "seconds",
        "source_decimal_representation": None,
        "precision": "microsecond",
        "basis": "collector monotonic clock",
        "unknown": None,
    }


def evidence_ref(kind: str, identifier: str, locator: str | None = None) -> dict[str, Any]:
    """A C201 ``EvidenceRef``."""
    return {"kind": kind, "id": identifier[:512], "locator_id": locator}


def digest(hex_value: str, subject: str) -> dict[str, Any]:
    """A C201 ``Digest``."""
    return {"algorithm": "sha256", "hex": hex_value, "subject": subject}


def version_ref(document: Mapping[str, Any]) -> dict[str, Any]:
    """The F2 ``VersionRef`` of a C201 ``Ref`` document."""
    return {"id": str(document["id"]), "version": str(document["version"])}


def policy_binding(
    evaluation: Mapping[str, Any], retention: Mapping[str, Any], evaluation_sha256: str
) -> dict[str, Any]:
    """An F2 ``PolicyBinding`` embedding the exact F1 ``UseEvaluation`` the one evaluator
    produced for this act (``gate_act`` is its request scope's act; the epoch at the gate is
    its own epoch; F2 ``f1_bridge``)."""
    record = dict(evaluation)
    return {
        "f1_schema_contract_version": F1_SCHEMA_CONTRACT,
        "f1_evaluation": record,
        "evaluation_evidence_locator": f"f1-use-evaluation:{record['id']}",
        "evaluation_evidence_sha256": evaluation_sha256,
        "retention_ref": version_ref(retention),
        "current_policy_epoch_at_gate": int(record["policy_epoch"]),
        "gate_act": str(record["request_scope"]["act"]),
    }


def budget(
    rows: int, wire_bytes: int, decoded_bytes: int, retained_bytes: int, seconds: int, retries: int
) -> dict[str, Any]:
    """An F2 ``Budget`` of one run or partition from the plan's effective limits. The field
    ceiling is not admitted by any owner yet, so it is ``null`` with its ``Unknown``: it blocks
    parsing (the parser owner's act), never this fetch."""
    return {
        "requests": None,
        "application_bytes": decoded_bytes,
        "retained_bytes": retained_bytes,
        "rows": rows,
        "seconds": seconds,
        "retry_attempts": retries,
        "rate_rule": "the one shared origin budget authority",
        "unknowns": [
            unknown(
                "request count is bounded per attempt, not per run",
                PRODUCER,
                ["completeness_claim"],
                "run partitions",
            ),
            unknown(
                "no admitted field-per-record ceiling",
                "parser owner",
                ["parse"],
                "parser sandbox admission",
            ),
        ],
        "decoded_bytes": max(decoded_bytes, 1),
        "max_cell_bytes": LIMITS.json_string_bytes,
        "max_fields_per_record": None,
        "max_nesting_depth": LIMITS.json_depth,
    }


def frame(
    frame_id: str, stream: Mapping[str, Any], partition_ids: Sequence[str], consistency: str
) -> dict[str, Any]:
    """The F2 ``Frame`` of a refresh run: the stream's whole declared universe at its epoch,
    every planned partition required, the denominator unknown (C201 §9: unknown stays
    unknown)."""
    return {
        "id": frame_id,
        "resource_epoch": str(stream["source_epoch"]),
        "universe_definition": str(stream["universe_statement"]),
        "semantic_population": "resource_defined",
        "selection": "the stream's full declared universe at its source epoch",
        "filter_expression": None,
        "requested_key_ref": None,
        "time_window": None,
        "ordering": [],
        "planned_partition_ids": list(partition_ids),
        "excluded_scope": [],
        "expected_rows": counter(None, "rows", "source declares no count"),
        "population_rows": counter(None, "rows", "source declares no count"),
        "snapshot_basis": consistency,
    }


def checkpoint(
    *,
    checkpoint_id: str,
    recorded_at: datetime,
    retention: Mapping[str, Any],
    inputs: Sequence[Mapping[str, Any]],
    run_id: str,
    partition_id: str,
    plan_digest: str,
    stream: Mapping[str, Any],
    consistency: str,
    validator_ref: Mapping[str, Any] | None,
    variant_hex: str | None,
    last_durable_unit: str | None,
    cursor_ref: Mapping[str, Any] | None,
    evidence_refs: Sequence[Mapping[str, Any]],
    counters: Mapping[str, int],
    limits: Mapping[str, int | None],
    budget_root_id: str,
    cancellation_generation: int,
    lease_fence: int,
) -> dict[str, Any]:
    """A C201 ``Checkpoint`` (§7.2): every binding a resume verifies, the last durable unit and
    the counters committed with it."""
    return {
        "envelope": {
            "id": checkpoint_id,
            "schema_version": "1",
            "recorded_at": wire_time(recorded_at),
            "producer_id": "acquisition-runs",
            "retention_ref": dict(retention),
            "input_refs": [dict(r) for r in inputs],
        },
        "run_id": run_id,
        "partition_id": partition_id,
        "plan_digest": digest(plan_digest, "manifest"),
        "stream_ref": dict(stream["ref"]),
        "source_epoch": str(stream["source_epoch"]),
        "connector_ref": dict(stream["connector_ref"]),
        "parser_ref": dict(stream["parser_ref"]),
        "projection_ref": dict(stream["projection_ref"]),
        "consistency": consistency,
        "validator_ref": None if validator_ref is None else dict(validator_ref),
        "variant_fingerprint": (
            None if variant_hex is None else digest(variant_hex, "safe_request_fingerprint")
        ),
        "last_durable_unit": last_durable_unit,
        "key_range_ref": None,
        "incomplete_tail_ref": None,
        "next_cursor_ref": None if cursor_ref is None else dict(cursor_ref),
        "durable_evidence_refs": [dict(r) for r in evidence_refs],
        "counters": [
            {
                "name": name,
                "limit": limits.get(name),
                "spent": counters.get(name, 0),
                "reserved": 0,
                "unit": unit,
                "currency": None,
                "unknown_expenditure": False,
            }
            for name, unit in COUNTER_UNITS.items()
        ],
        "budget_root_id": budget_root_id,
        "cancellation_generation": cancellation_generation,
        "lease_fence": lease_fence,
    }


def availability(
    earliest: datetime | None,
    latest: datetime | None,
    continuity: str,
    population: str,
    evidence_ids: Sequence[str],
    replay_level: str,
    limitations: Sequence[str],
) -> dict[str, Any]:
    """An F2 ``TemporalAvailability`` of retained evidence (``retained_replay``): discrete
    captures only, never a continuous history inferred between them."""
    missing = earliest is None
    return {
        "mode": "retained_replay",
        "earliest": clock(earliest, "first retained capture", "no retained capture"),
        "latest": clock(latest, "last retained capture", "no retained capture"),
        "continuity": continuity,
        "population_scope": population,
        "basis": "retained evidence objects of this run",
        "evidence_refs": list(evidence_ids),
        "replay_level": replay_level,
        "unknown": (
            unknown("no retained capture", PRODUCER, ["replay"], "evidence availability")
            if missing
            else None
        ),
        "limitations": list(limitations),
    }
