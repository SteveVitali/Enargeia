"""What the index tables can hold of one accepted proposal (canonical §11.3; ADR-285 §5, ADR-286
§§4-5, ADR-316). The exact proposal is the authority. A value or extent no index table holds exactly
is stated ``native_only`` or ``unavailable`` with its reason: never coerced, and never left out.

This module alone decides it, for the act that writes a row, for every reading of one and for a
rebuild. ``stated`` decides by the body alone, under the projection version the row names;
``project`` also asks the registry.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.semantic_rules import plain

from .records import Connection, require, storable_id

FIRST_VERSION: Final = "assertion-index/1"  # its rows have no receipt (ADR-316 §3)
VERSION: Final = "assertion-index/2"
VERSIONS: Final = (FIRST_VERSION, VERSION)
SOURCE_LINK: Final = "source_link"  # the predicate value kind
LINK_TABLE: Final = "source_link_index"
IDENTIFIER_TABLE: Final = "identifier_value"
EXTENT_TABLE: Final = "temporal_extent"
# Where a value has its own row: the assertion_index column naming it, and the row's ID prefix.
POINTERS: Final[Mapping[str, tuple[str, str]]] = {
    IDENTIFIER_TABLE: ("identifier_id", "identifier-value"),
    EXTENT_TABLE: ("temporal_value", "temporal-value"),
}
# One entry of identifier_lookup, a btree, is at most 2,704 octets: the five columns' texts
# together stay well under it.
IDENTIFIER_OCTETS: Final = 2000
GEOMETRY_REASON: Final = (
    "geometry: no registered rule turns the stated coordinates and precision into the index's"
)
DECIMAL_DIGITS: Final = 1000  # beyond this the decimal index cannot hold the value
VALUE_COLUMNS: Final = ("object_id", "object_type", "object_type_version", "text_value",
                        "decimal_value", "boolean_value", "concept_id", "concept_version",
                        "unit_id", "currency_code", "quantity_scope", "temporal_value",
                        "identifier_id", "geometry_id")  # fmt: skip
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
    """``columns``: what ``assertion_index`` holds. ``table`` and ``held``: the table that holds
    the value in a row of its own, and that row without its identity."""

    status: str
    value_state: str
    reason: str | None = None
    columns: Mapping[str, Any] = field(default_factory=dict)
    table: str | None = None
    held: Mapping[str, Any] = field(default_factory=dict)


def _not_held(state: str, reason: str) -> Projection:
    status = "unavailable" if state == "unavailable" else "native_only"
    return Projection(status, state, reason)


def stated(
    body: Mapping[str, Any], value_kind: str | None = None, version: str = VERSION
) -> Projection:
    """The most the index can hold of ``body`` under a predicate of ``value_kind``, by the body
    alone. A later reading is compared with it (``index_rows``)."""
    value, target = body["value"], body["object"]
    if target is not None:
        kind = target["type"]
        return Projection("lossless", "present", None, {
            "object_id": target["id"], "object_type": kind["id"],
            "object_type_version": kind["version"],
        })  # fmt: skip
    if value["kind"] == "inherited_native":
        native = value["value"]
        if value_kind == SOURCE_LINK and version != FIRST_VERSION and links_record(native):
            # assertion_index has no column for it, and calls no row without one lossless
            return Projection("native_only", "present", f"held in {LINK_TABLE}", {}, LINK_TABLE,
                              {"target_record_id": native["target"]["id"]})  # fmt: skip
        return _native(native)
    if value["kind"] == "geometry":
        if version == FIRST_VERSION:
            return _not_held("present", "geometry: exact body only")
        return _not_held("present", GEOMETRY_REASON)
    literal = value["literal"]
    if literal["kind"] in _OWN_ROWS and version != FIRST_VERSION:
        return _OWN_ROWS[literal["kind"]](literal)
    return _literal(literal)


def links_record(native: Mapping[str, Any]) -> bool:
    """The one branch ``source_link_index`` is for: a native link to a source record (08 §4.3)."""
    return bool(native["kind"] == "EntityLinkValue" and native["target"]["kind"] == "source_record")


def project(conn: Connection, body: Mapping[str, Any], predicate: Predicate) -> Projection:
    """What the index holds of ``body`` under its registered predicate. A native value keeps its
    source's own kind, which no contract relates to a predicate's, so it is not compared. Only a
    ``source_link`` predicate takes one branch, and "an unsupported target representation rejects
    the effect" (08 §4.3): it is never made an entity."""
    value = body["value"]
    if body["object"] is not None:
        require(predicate.value_kind == "object", "value_kind_differs", "invalid", "/object")
    elif value["kind"] != "inherited_native":
        kind = value["literal"]["kind"] if value["kind"] == "literal" else value["kind"]
        require(predicate.value_kind == kind, "value_kind_differs", "invalid", "/value")
    elif predicate.value_kind == SOURCE_LINK:
        require(links_record(value["value"]), "source_link_target_unsupported", "invalid",
                "/value/value/target")  # fmt: skip
    found = stated(body, predicate.value_kind)
    reason = None if found.status != "lossless" else _unregistered(conn, found.columns, predicate)
    return found if reason is None else _not_held("present", reason)


def without_extent(found: Projection, extent: Mapping[str, Any]) -> Projection:
    """``found`` of a body whose valid extent the index does not hold: a value is never held
    without the time it is said for."""
    reasons = (None if found.table == LINK_TABLE else found.reason, extent_reason(extent))
    status = "native_only" if found.status == "lossless" else found.status
    return Projection(status, found.value_state, "; ".join(r for r in reasons if r))


def _native(value: Mapping[str, Any]) -> Projection:
    reason = f"{value['kind']}: exact body only"
    if value["kind"] == "NativeValue":
        cell = value["cell"]
        return _not_held(cell["state"], cell["reason"] or reason)
    if value["kind"] == "QuantityValue" and value["decimal_value"] is None:
        return _not_held("unknown", f"{reason}; the quantity states no amount")
    return _not_held("present", reason)


def _identifier(literal: Mapping[str, Any]) -> Projection:
    """Every member of a scoped identifier, or nothing of it."""
    row = {m: literal[m] for m in ("literal", "issuer", "namespace", "program", "epoch")}
    if row["issuer"] is None or row["namespace"] is None:
        return _not_held("present", "the identifier states no issuer or no namespace")
    texts = [text for text in row.values() if text is not None]
    if sum(len(text.encode("utf-8", "replace")) for text in texts) > IDENTIFIER_OCTETS or not all(
        storable_id(row[m]) for m in ("issuer", "namespace", "program", "epoch")
        if row[m] is not None
    ):  # fmt: skip
        return _not_held("present", "the identifier is longer than the index holds")
    return Projection("lossless", "present", None, {}, IDENTIFIER_TABLE, row)


def _temporal(literal: Mapping[str, Any]) -> Projection:
    """A temporal value that states neither end (``extent_columns``)."""
    extent = literal["value"]
    row = extent_columns(extent)
    if row is None:
        return _not_held("present", f"the temporal value: {extent_reason(extent)}")
    return Projection("lossless", "present", None, {}, EXTENT_TABLE, row)


_OWN_ROWS: Final[Mapping[str, Callable[[Mapping[str, Any]], Projection]]] = {
    "identifier": _identifier, "temporal": _temporal,
}  # fmt: skip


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
    """``engine_p2.temporal_extent``'s columns for an extent that states neither end, or ``None``:
    no rule reads an end's literal into a typed one (D-RES01B-4). An end that is stated under the
    state ``unknown`` breaks D201 rule 5, and the row would lose it."""
    known = "known" in (extent["lower_state"], extent["upper_state"])
    if extent["lower"] is not None or extent["upper"] is not None:
        return None
    if known or extent["shape"] == "point" or extent["bounds"] == "closed_point":
        return None
    if extent["shape"] == "unknown" and extent["uncertainty_reason"] is None:
        return None
    members = ("shape", "lower_state", "upper_state", "bounds", "uncertainty_reason")
    return {m: plain(extent)[m] for m in members} | {"domain": "unknown", "precision": "unknown"}
