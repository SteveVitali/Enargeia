"""What ``engine_p2.assertion_index`` can hold of one accepted proposal (canonical §11.3; ADR-285
§5, ADR-286 §§4-5). The exact proposal is the authority. A value or extent the index cannot hold
exactly is stated ``native_only`` or ``unavailable`` with its reason: never coerced, and never left
out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.semantic_rules import plain

from .records import Connection, require, storable_id

VERSION: Final = "assertion-index/1"
DECIMAL_DIGITS: Final = 1000  # beyond this the decimal index cannot hold the value
VALUE_COLUMNS: Final = ("object_id", "object_type", "object_type_version", "text_value",
                        "decimal_value", "boolean_value", "concept_id", "concept_version",
                        "unit_id", "currency_code", "quantity_scope")  # fmt: skip
_LITERALS: Final[Mapping[str, str]] = {"text": "text_value", "decimal": "decimal_value",
                                       "boolean": "boolean_value"}  # fmt: skip


@dataclass(frozen=True, slots=True)
class Predicate:
    """The registered revision an assertion names."""

    value_kind: str
    unit_rule: str
    unit_dimension: str | None
    temporal_role: str


@dataclass(frozen=True, slots=True)
class Projection:
    status: str
    value_state: str
    reason: str | None = None
    columns: Mapping[str, Any] = field(default_factory=dict)


def _not_held(state: str, reason: str) -> Projection:
    status = "unavailable" if state == "unavailable" else "native_only"
    return Projection(status, state, reason)


def stated(body: Mapping[str, Any]) -> Projection:
    """The most the index can hold of ``body``, by the body alone. A later reading is compared
    with it (``envelopes``)."""
    value, target = body["value"], body["object"]
    if target is not None:
        kind = target["type"]
        return Projection("lossless", "present", None, {
            "object_id": target["id"], "object_type": kind["id"],
            "object_type_version": kind["version"],
        })  # fmt: skip
    if value["kind"] == "inherited_native":
        return _native(value["value"])
    if value["kind"] == "geometry":
        return _not_held("present", "geometry: exact body only")
    return _literal(value["literal"])


def project(conn: Connection, body: Mapping[str, Any], predicate: Predicate) -> Projection:
    """The index's value columns for ``body`` under its registered predicate. A native value keeps
    its source's own kind, which no contract relates to a predicate's, so it is not compared."""
    value = body["value"]
    if body["object"] is not None:
        require(predicate.value_kind == "object", "value_kind_differs", "invalid", "/object")
    elif value["kind"] != "inherited_native":
        kind = value["literal"]["kind"] if value["kind"] == "literal" else value["kind"]
        require(predicate.value_kind == kind, "value_kind_differs", "invalid", "/value")
    found = stated(body)
    reason = None if found.status != "lossless" else _unregistered(conn, found.columns, predicate)
    return found if reason is None else _not_held("present", reason)


def _native(value: Mapping[str, Any]) -> Projection:
    reason = f"{value['kind']}: exact body only"
    if value["kind"] == "NativeValue":
        cell = value["cell"]
        return _not_held(cell["state"], cell["reason"] or reason)
    if value["kind"] == "QuantityValue" and value["decimal_value"] is None:
        return _not_held("unknown", f"{reason}; the quantity states no amount")
    return _not_held("present", reason)


def _literal(literal: Mapping[str, Any]) -> Projection:
    kind = literal["kind"]
    if kind == "concept":
        return Projection("lossless", "present", None, {
            "concept_id": literal["id"], "concept_version": literal["version"],
        })  # fmt: skip
    if kind not in _LITERALS:
        return _not_held("present", f"{kind}: exact body only")
    value = literal["value"]
    columns = {_LITERALS[kind]: value}
    if kind == "text" and value == "":
        return Projection("lossless", "empty_string", None, columns)
    if kind == "decimal":
        scope = literal["quantity_scope"]
        if len(value) > DECIMAL_DIGITS:
            return _not_held("present", "the decimal is longer than the index holds")
        if value.startswith("-") and not value.strip("-0."):
            return _not_held("present", "the index holds no negative zero")
        if scope is not None and not storable_id(scope):
            return _not_held("present", "the quantity scope is longer than the index holds")
        columns |= {"unit_id": literal["unit"], "currency_code": literal["currency"],
                    "quantity_scope": scope}  # fmt: skip
    return Projection("lossless", "present", None, columns)


def _unregistered(conn: Connection, columns: Mapping[str, Any], predicate: Predicate) -> str | None:
    """Why the registry does not let the index hold ``columns``, or ``None``."""
    if "concept_id" in columns:
        found = conn.execute(
            b"SELECT 1 FROM engine_p2.concept_revision WHERE concept_id = %s AND version = %s",
            (columns["concept_id"], columns["concept_version"]),
        ).fetchone()
        return "the concept revision is not registered" if found is None else None
    if "decimal_value" not in columns:
        return None
    unit = columns["unit_id"]
    needed = {"explicit_unit": unit, "explicit_currency": columns["currency_code"],
              "source_quantity_scope": columns["quantity_scope"], "none": ""}  # fmt: skip
    if needed[predicate.unit_rule] is None:
        return f"the predicate needs {predicate.unit_rule} and the value states none"
    if unit is not None:
        row = conn.execute(
            b"SELECT dimension FROM engine_p2.unit_definition WHERE unit_id = %s", (unit,)
        ).fetchone()
        if row is None:
            return "the unit is not registered"
        if predicate.unit_dimension not in (None, row[0]):
            return "the unit is of another dimension"
    return None


def extent_reason(extent: Mapping[str, Any]) -> str:
    """Why ``extent_columns`` is ``None``."""
    if "known" in (extent["lower_state"], extent["upper_state"]):
        return "a known valid extent is not read into the index"
    return "the index does not hold a valid extent stated this way"


def extent_columns(extent: Mapping[str, Any]) -> dict[str, Any] | None:
    """``engine_p2.temporal_extent``'s columns for an extent that knows neither bound, or ``None``:
    no rule reads a known bound's literal into a typed one (D-RES01B-4)."""
    known = "known" in (extent["lower_state"], extent["upper_state"])
    if known or extent["shape"] == "point" or extent["bounds"] == "closed_point":
        return None
    if extent["shape"] == "unknown" and extent["uncertainty_reason"] is None:
        return None
    members = ("shape", "lower_state", "upper_state", "bounds", "uncertainty_reason")
    return {m: plain(extent)[m] for m in members} | {"domain": "unknown", "precision": "unknown"}
