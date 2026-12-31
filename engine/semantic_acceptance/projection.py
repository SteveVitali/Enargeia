"""What ``engine_p2.assertion_index`` can hold of one accepted proposal (canonical §11.3; ADR-285
§5). The exact proposal is the authority. A value or extent the index cannot hold exactly is
stated ``native_only`` or ``unavailable`` with its reason: never coerced, and never left out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.semantic_rules import plain

from .records import Connection, require, storable_id

VERSION: Final = "assertion-index/1"
DECIMAL_DIGITS: Final = 1000  # beyond this the decimal index cannot hold the value
EXTENT_REASON: Final = "a known valid extent is not read into the index"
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


def project(conn: Connection, body: Mapping[str, Any], predicate: Predicate) -> Projection:
    """The index's value columns for ``body``."""
    value, target = body["value"], body["object"]
    if target is not None:
        require(predicate.value_kind == "object", "value_kind_differs", "invalid", "/object")
        kind = target["type"]
        return Projection("lossless", "present", None, {
            "object_id": target["id"], "object_type": kind["id"],
            "object_type_version": kind["version"],
        })  # fmt: skip
    if value["kind"] == "inherited_native":
        return _native(value["value"])
    if value["kind"] == "geometry":
        require(predicate.value_kind == "geometry", "value_kind_differs", "invalid", "/value")
        return _not_held("present", "geometry: exact body only")
    literal = value["literal"]
    require(literal["kind"] == predicate.value_kind, "value_kind_differs", "invalid", "/value")
    return _literal(conn, literal, predicate)


def _native(value: Mapping[str, Any]) -> Projection:
    reason = f"{value['kind']}: exact body only"
    if value["kind"] == "NativeValue":
        cell = value["cell"]
        return _not_held(cell["state"], cell["reason"] or reason)
    if value["kind"] == "QuantityValue" and value["decimal_value"] is None:
        return _not_held("unknown", f"{reason}; the quantity states no amount")
    return _not_held("present", reason)


def _literal(conn: Connection, literal: Mapping[str, Any], predicate: Predicate) -> Projection:
    kind = literal["kind"]
    if kind == "concept":
        found = conn.execute(
            b"SELECT 1 FROM engine_p2.concept_revision WHERE concept_id = %s AND version = %s",
            (literal["id"], literal["version"]),
        ).fetchone()
        if found is None:
            return _not_held("present", "the concept revision is not registered")
        return Projection("lossless", "present", None, {
            "concept_id": literal["id"], "concept_version": literal["version"],
        })  # fmt: skip
    if kind not in _LITERALS:
        return _not_held("present", f"{kind}: exact body only")
    columns = {_LITERALS[kind]: literal["value"]}
    if kind == "text" and literal["value"] == "":
        return Projection("lossless", "empty_string", None, columns)
    if kind == "decimal":
        missing = _quantity(conn, literal, predicate)
        if missing is not None:
            return _not_held("present", missing)
        columns |= {"unit_id": literal["unit"], "currency_code": literal["currency"],
                    "quantity_scope": literal["quantity_scope"]}  # fmt: skip
    return Projection("lossless", "present", None, columns)


def _quantity(conn: Connection, literal: Mapping[str, Any], predicate: Predicate) -> str | None:
    """Why the index cannot hold this decimal, or ``None``."""
    if len(literal["value"]) > DECIMAL_DIGITS:
        return "the decimal is longer than the index holds"
    unit, scope = literal["unit"], literal["quantity_scope"]
    if scope is not None and not storable_id(scope):
        return "the quantity scope is longer than the index holds"
    stated = {"explicit_unit": unit, "explicit_currency": literal["currency"],
              "source_quantity_scope": scope, "none": ""}  # fmt: skip
    if stated[predicate.unit_rule] is None:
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
