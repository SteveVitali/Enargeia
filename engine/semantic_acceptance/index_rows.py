"""The index rows of one accepted assertion: written by the act that accepts it, compared with its
exact body at every reading, and written again by a rebuild (ADR-316).

Each row names its projection receipt: the digest over everything the projection said of the body
(``receipt_of``). The receipt is computed from the row whenever the row is read, so a value that was
changed beside an unchanged receipt is refused, and so is one changed together with it, because the
row is also compared with the body.
"""

from __future__ import annotations

from collections.abc import Mapping, Set
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, seal_artifact
from engine.codec import CodecError, owner_digest

from .projection import (
    EXTENT_TABLE,
    FIRST_VERSION,
    IDENTIFIER_TABLE,
    LINK_HELD,
    LINK_RANGE_REASON,
    LINK_TABLE,
    POINTERS,
    VALUE_COLUMNS,
    VERSION,
    VERSIONS,
    Predicate,
    Projection,
    extent_columns,
    link_kept_out,
    link_type_reason,
    project,
    stated,
    without_extent,
)
from .records import AssertionIdentity, Connection, refuse, require
from .registry_entries import ABSENT, RECORD, RegistryEntry

SEMANTIC_PROFILE: Final = "accepted-assertion-semantic/1"
ENVELOPE: Final = "AcceptedAssertionEnvelope"
RECEIPT_KIND: Final = "ProjectionReceipt"
SUPPORTED: Final = "supported"
UNRESOLVED: Final = "unresolved"  # contrary evidence is stated; nobody has decided it
# What a row of the first version holds where a receipt belongs (D-DATA02D-8).
NO_PROJECTION_RECEIPT: Final = f"unissued:{FIRST_VERSION}"
# What a query may ask of a held value without changing it (D201 query AST). ``missing`` is
# answered by the value state of every row, held or not.
_EQUAL: Final = ("eq", "ne", "in")
_ORDERED: Final = (*_EQUAL, "lt", "lte", "gt", "gte", "min", "max")
OPERATORS: Final[Mapping[str, tuple[str, ...]]] = {
    "object": (*_EQUAL, "traverse"), "text": _EQUAL, "boolean": _EQUAL, "concept": _EQUAL,
    "decimal": _ORDERED, "identifier": _EQUAL, "source_link": ("traverse",),
}  # fmt: skip

_MIRRORED: Final = ("scope_id", "known_from", "source_record_id", "predicate_id",
                    "predicate_version", "polarity", "origin", "activation_id",
                    "activation_version", "semantic_digest")  # fmt: skip
_LINKED: Final = ("scope_id", "known_from", "source_record_id", "subject_id", "subject_type",
                  "subject_type_version", "predicate_id", "predicate_version", "support_state",
                  "projection_receipt_ref", "semantic_digest")  # fmt: skip
_EXTENT: Final = ("shape", "domain", "precision", "lower_state", "upper_state", "bounds",
                  "uncertainty_reason", "timezone_basis", "native_literal")  # fmt: skip
_IDENTIFIER: Final = ("literal", "issuer", "namespace", "program", "epoch", "unknown_reason")
_LINK: Final = ("target_record_id", "target_type", "target_type_version")
# Every column a reading compares, by the name ``differs`` looks it up under. ``v``, ``i``, ``l``,
# ``x``, ``t`` and ``n`` are the tables of ``INDEX_JOINS``.
INDEX_COLUMNS: Final[Mapping[str, str]] = MappingProxyType({
    **{name: f"i.{name}" for name in ("projection_status", "value_state", "support_state",
                                      "conflict_group", "valid_extent_id", "value_kind",
                                      "unknown_reason", "projection_version",
                                      "projection_receipt_ref", *VALUE_COLUMNS)},
    "decimal_value": "i.decimal_value::text",
    **{f"extent_{name}": f"x.{name}" for name in _EXTENT},
    **{f"temporal_{name}": f"t.{name}" for name in _EXTENT},
    **{f"identifier_{name}": f"n.{name}" for name in _IDENTIFIER},
    **{name: f"l.{name}" for name in _LINK},
    "mirrored": " AND ".join(f"v.{n} IS NOT DISTINCT FROM i.{n}" for n in _MIRRORED)
    + " AND v.entity_id IS NOT DISTINCT FROM i.subject_id",
    "linked": "CASE WHEN l.assertion_id IS NOT NULL THEN "
    + " AND ".join(f"l.{n} IS NOT DISTINCT FROM i.{n}" for n in _LINKED) + " END",
})  # fmt: skip
INDEX_JOINS: Final = (
    " LEFT JOIN engine_p2.assertion_index i"
    " ON i.assertion_id = v.assertion_id AND i.version = v.version"
    " LEFT JOIN engine_p2.source_link_index l"
    " ON l.assertion_id = v.assertion_id AND l.version = v.version"
    " LEFT JOIN engine_p2.temporal_extent x ON x.extent_id = i.valid_extent_id"
    " LEFT JOIN engine_p2.temporal_extent t ON t.extent_id = i.temporal_value"
    " LEFT JOIN engine_p2.identifier_value n ON n.identifier_id = i.identifier_id"
)


@dataclass(frozen=True, slots=True)
class IndexedAssertion:
    """What the rows of one assertion share: where it was accepted, and under what lineage."""

    identity: AssertionIdentity
    scope_id: str
    known_from: int
    lineage_id: str


def semantic_digest(identity: AssertionIdentity, proposal: Mapping[str, Any]) -> str:
    """D201 ``accepted-assertion-semantic/1`` over exactly {assertion_id, version, proposal}."""
    subject: Any = {"contract_type": ENVELOPE, "assertion_id": identity.assertion_id,
                    "version": identity.version, "proposal": proposal}  # fmt: skip
    try:
        return owner_digest(SEMANTIC_PROFILE, subject).hex
    except CodecError as error:
        raise refuse("assertion_not_exact", "invalid", str(error)) from None


def support_state(body: Mapping[str, Any]) -> str:
    return UNRESOLVED if body["contrary"] else SUPPORTED


def extent_id_of(digest: str) -> str:
    """The valid extent of the assertion whose semantic digest is ``digest``."""
    return f"valid-extent:{digest}"


def operators_of(value_kind: str, found: Projection, *, extent_held: bool) -> tuple[str, ...]:
    """What may be asked of the row without changing what the body says."""
    asked = ["missing"]
    if found.status == "lossless" or found.table == LINK_TABLE:
        asked += OPERATORS.get(value_kind, ())
        if found.columns.get("quantity_scope") is not None:
            asked.append("sum_declared_quantity")  # a sum needs its declared scope
    if extent_held:
        asked.append("valid_time")
    return tuple(sorted(asked))


def receipt_of(
    digest: str, value_kind: str, found: Projection, extent: Mapping[str, Any] | None
) -> dict[str, Any]:
    """The sealed projection receipt: what the projection said of the assertion whose semantic
    digest is ``digest``, entire. It is computed, never stored: the row and the body give it."""
    return seal_artifact(
        {
            "projection_version": VERSION, "semantic_digest": digest, "value_kind": value_kind,
            "projection_status": found.status, "value_state": found.value_state,
            "reason": found.reason,
            "columns": {c: v for c, v in found.columns.items() if v is not None},
            "table": found.table, "held": dict(found.held), "not_held": list(found.omits),
            "valid_extent": None if extent is None else dict(extent),
            "operators": list(operators_of(value_kind, found, extent_held=extent is not None)),
        },
        RECEIPT_KIND, f"projection:{digest}",
    )  # fmt: skip


def receipt_ref(receipt: Mapping[str, Any]) -> str:
    """The receipt's name in ``projection_receipt_ref``: its version and its whole digest."""
    return f"projection-receipt:{VERSION}:{receipt['artifact']['digest']}"


# --- writing --------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Resolved:
    """What the registry makes of one body: ``found``, what the index is to hold of its value, and
    ``extent``, its valid extent (``None``: not held, and then no value is)."""

    predicate: Predicate
    subject_type: tuple[str, str]
    found: Projection
    extent: Mapping[str, Any] | None


def resolve_body(
    conn: Connection, body: Mapping[str, Any], *, accepted: bool = False,
    absent: Set[RegistryEntry] = frozenset(),
) -> Resolved:  # fmt: skip
    """``body`` against the registered predicate, types and targets it names. It writes nothing,
    and every refusal is made here, before a row is written. ``accepted`` and ``absent`` are
    ``project``'s: a link that an accepted body states is then kept out of the index, not
    refused."""
    predicate = body["predicate"]
    registered = _predicate(conn, predicate)
    subject_type = _subject_type(conn, body["subject"], predicate)
    if body["object"] is not None:
        kind = _entity_type(conn, body["object"], "object")
        _require_endpoint(conn, b"engine_p2.predicate_range", predicate, kind, "/object")
    found = project(conn, body, registered, accepted=accepted, absent=absent)
    if found.table == LINK_TABLE:
        found = _linked(conn, body, found, accepted=accepted, absent=absent)
    extent = extent_columns(body["valid_extent"])
    if extent is None:
        found = without_extent(found, body["valid_extent"])
    return Resolved(registered, subject_type, found, extent)


def _linked(
    conn: Connection, body: Mapping[str, Any], found: Projection, *, accepted: bool,
    absent: Set[RegistryEntry],
) -> Projection:  # fmt: skip
    """The link at its target's registered type, which must be in the predicate's range. One that
    states another type is kept out of the index, with that reason: neither type stands for the
    other."""
    target = found.held["target_record_id"]
    if RegistryEntry(RECORD, target) in absent:
        return link_kept_out(ABSENT[RECORD])
    try:
        kind = _record_type(conn, target, "source_link_target_unregistered")
        _require_endpoint(conn, b"engine_p2.predicate_range", body["predicate"], kind,
                          "/value/value/target")  # fmt: skip
    except CommitRefusal as refusal:
        if not accepted:
            raise
        missing = refusal.code == "source_link_target_unregistered"
        return link_kept_out(ABSENT[RECORD] if missing else LINK_RANGE_REASON)
    reason = link_type_reason(body["value"]["value"], kind[0])
    if reason is not None:
        return link_kept_out(reason)
    held = {**found.held, "target_type": kind[0], "target_type_version": kind[1]}
    return replace(found, held=held)


def write_rows(
    conn: Connection, at: IndexedAssertion, body: Mapping[str, Any], digest: str, resolved: Resolved
) -> None:
    """Write the index rows of one stored assertion version, whose semantic digest is ``digest``."""
    found, extent, registered = resolved.found, resolved.extent, resolved.predicate
    receipt = receipt_ref(receipt_of(digest, registered.value_kind, found, extent))
    subject, predicate, activation = body["subject"], body["predicate"], body["activation_ref"]
    is_source = subject["kind"] == "source_record"
    shared = {
        "assertion_id": at.identity.assertion_id, "version": at.identity.version,
        "scope_id": at.scope_id, "known_from": at.known_from,
        "source_record_id": subject["id"] if is_source else None,
        "subject_id": None if is_source else subject["id"],
        "subject_type": resolved.subject_type[0], "subject_type_version": resolved.subject_type[1],
        "predicate_id": predicate["id"], "predicate_version": predicate["version"],
        "support_state": support_state(body), "projection_receipt_ref": receipt,
        "semantic_digest": digest,
    }  # fmt: skip
    pointers: dict[str, Any] = {}
    if extent is not None:
        pointers["valid_extent_id"] = extent_id_of(digest)
        insert(conn, _TABLES[EXTENT_TABLE], {**extent, "extent_id": extent_id_of(digest)})
    if found.table is not None and found.table in POINTERS:
        column, prefix = POINTERS[found.table]
        key = pointers[column] = f"{prefix}:{digest}"
        name = "extent_id" if found.table == EXTENT_TABLE else column
        insert(conn, _TABLES[found.table], {**found.held, name: key})
    insert(conn, b"engine_p2.assertion_index", shared | dict(found.columns) | pointers | {
        "polarity": body["polarity"], "origin": body["origin"],
        "activation_id": activation["id"], "activation_version": activation["version"],
        "value_kind": registered.value_kind, "value_state": found.value_state,
        "temporal_role": registered.temporal_role, "projection_version": VERSION,
        "projection_status": found.status, "conflict_group": body["conflict_group"],
        "unknown_reason": found.reason, "lineage_ref": at.lineage_id,
    })  # fmt: skip
    if found.table == LINK_TABLE:
        insert(conn, _TABLES[LINK_TABLE], {**shared, **found.held})


_TABLES: Final[Mapping[str, bytes]] = {
    LINK_TABLE: b"engine_p2.source_link_index",
    IDENTIFIER_TABLE: b"engine_p2.identifier_value",
    EXTENT_TABLE: b"engine_p2.temporal_extent",
}


def erase_rows(conn: Connection, identity: AssertionIdentity, digest: str) -> None:
    """Take away the derived rows of one assertion version, before they are written again. The
    accepted version itself, its dependencies and its closure are not touched."""
    key = (identity.assertion_id, identity.version)
    conn.execute(
        b"DELETE FROM engine_p2.source_link_index WHERE assertion_id = %s AND version = %s", key
    )
    conn.execute(
        b"DELETE FROM engine_p2.assertion_index WHERE assertion_id = %s AND version = %s", key
    )
    conn.execute(
        b"DELETE FROM engine_p2.temporal_extent WHERE extent_id = ANY(%s)",
        ([extent_id_of(digest), f"{POINTERS[EXTENT_TABLE][1]}:{digest}"],),
    )
    conn.execute(
        b"DELETE FROM engine_p2.identifier_value WHERE identifier_id = %s",
        (f"{POINTERS[IDENTIFIER_TABLE][1]}:{digest}",),
    )


def insert(conn: Connection, table: bytes, row: Mapping[str, Any]) -> None:
    """Every column name is this package's own literal."""
    names = ", ".join(row).encode("ascii")
    marks = ", ".join(["%s"] * len(row)).encode("ascii")
    statement = b"INSERT INTO " + table + b" (" + names + b") VALUES (" + marks + b")"
    conn.execute(statement, tuple(row.values()))


# --- the registry ---------------------------------------------------------------------------
def _predicate(conn: Connection, ref: Mapping[str, Any]) -> Predicate:
    row = conn.execute(
        b"SELECT value_kind, unit_rule, unit_dimension, allowed_temporal_role"
        b" FROM engine_p2.predicate_revision WHERE predicate_id = %s AND version = %s",
        (ref["id"], ref["version"]),
    ).fetchone()
    if row is None:
        raise refuse("predicate_unregistered", "absent", f"{ref['id']} {ref['version']}")
    return Predicate(*row)


def _subject_type(
    conn: Connection, subject: Mapping[str, Any], predicate: Mapping[str, Any]
) -> tuple[str, str]:
    """The registered type the subject is stored under, which the predicate must accept."""
    if subject["kind"] == "source_record":
        kind = _record_type(conn, subject["id"], "subject_unregistered")
    else:
        kind = _entity_type(conn, subject, "subject")
    _require_endpoint(conn, b"engine_p2.predicate_domain", predicate, kind, "/subject")
    return kind


def _record_type(conn: Connection, record_id: str, code: str) -> tuple[str, str]:
    row = conn.execute(
        b"SELECT registered_type, type_version FROM engine_p2.source_subject"
        b" WHERE source_record_id = %s",
        (record_id,),
    ).fetchone()
    if row is None:
        raise refuse(code, "absent", str(record_id))
    return str(row[0]), str(row[1])


def _entity_type(conn: Connection, entity: Mapping[str, Any], role: str) -> tuple[str, str]:
    """The type of a registered entity, stated exactly as it is registered."""
    row = conn.execute(
        b"SELECT type_id, type_version, identity_scope FROM engine_p2.entity_anchor"
        b" WHERE entity_id = %s",
        (entity["id"],),
    ).fetchone()
    if row is None:
        raise refuse(f"{role}_unregistered", "absent", str(entity["id"]))
    stated_as = entity["type"]["id"], entity["type"]["version"], entity["identity_scope"]
    require(stated_as == tuple(row), f"{role}_type_differs", "invalid", str(entity["id"]))
    return str(row[0]), str(row[1])


def _require_endpoint(
    conn: Connection, table: bytes, predicate: Mapping[str, Any], kind: tuple[Any, ...],
    pointer: str,
) -> None:  # fmt: skip
    found = conn.execute(
        b"SELECT 1 FROM " + table + b" WHERE predicate_id = %s AND predicate_version = %s"
        b" AND type_id = %s AND type_version = %s",
        (predicate["id"], predicate["version"], *kind),
    ).fetchone()
    require(found is not None, "predicate_endpoint_differs", "invalid", pointer)


# --- reading --------------------------------------------------------------------------------
def indexed(row: Mapping[str, Any], body: Mapping[str, Any], digest: str) -> bool:
    """Whether what the index rows say of ``body`` is ``body``'s, under the version they name.
    That the registry kept a value out of the index (``native_only`` where the body alone would be
    lossless) is taken as stated, with its reason under the receipt."""
    version = row["projection_version"]
    if version not in VERSIONS or row["mirrored"] is not True:
        return False
    most, status = stated(body, row["value_kind"], version), row["projection_status"]
    extent = extent_columns(body["valid_extent"])
    # only the reason says that a link is in its index, so a link row that is gone is missed there
    linked = most.table == LINK_TABLE and row["unknown_reason"] == LINK_HELD
    found = _as_read(row, most, linked=linked)
    pointer = POINTERS.get(found.table or "")
    wanted = dict(found.columns) | ({pointer[0]: f"{pointer[1]}:{digest}"} if pointer else {})
    extent_id = None if extent is None else extent_id_of(digest)
    return (
        status in (most.status, "native_only")
        and ((status != "lossless" and not linked) or extent is not None)
        and row["value_state"] == most.value_state
        and all(row[c] == wanted.get(c) for c in VALUE_COLUMNS)
        and _same(row, "temporal_", _EXTENT, found.held if found.table == EXTENT_TABLE else {})
        and _same(row, "identifier_", _IDENTIFIER,
                  found.held if found.table == IDENTIFIER_TABLE else {})
        and row["linked"] is (True if linked else None)
        and _same(row, "", _LINK, found.held if linked else {})
        and row["support_state"] == support_state(body)
        and row["conflict_group"] == body["conflict_group"]
        and row["valid_extent_id"] == extent_id
        and _same(row, "extent_", _EXTENT, extent or {})
        and row["projection_receipt_ref"] == _receipt_named(row, digest, found, extent)
    )  # fmt: skip


def _as_read(row: Mapping[str, Any], most: Projection, *, linked: bool) -> Projection:
    """The projection the row claims to be: what the body states, where the row says it is held."""
    status, reason = row["projection_status"], row["unknown_reason"]
    if linked:  # the type is the body's own, or the registered one where the body states none
        held = {"target_type": row["target_type"],
                "target_type_version": row["target_type_version"]} | dict(most.held)  # fmt: skip
        return Projection(status, most.value_state, reason, {}, LINK_TABLE, held, most.omits)
    if status != "lossless":
        return Projection(status, most.value_state, reason)
    return Projection(status, most.value_state, reason, most.columns, most.table, most.held)


def _same(
    row: Mapping[str, Any], prefix: str, names: tuple[str, ...], held: Mapping[str, Any]
) -> bool:
    return all(row[f"{prefix}{name}"] == held.get(name) for name in names)


def _receipt_named(
    row: Mapping[str, Any], digest: str, found: Projection, extent: Mapping[str, Any] | None
) -> str:
    if row["projection_version"] == FIRST_VERSION:
        return NO_PROJECTION_RECEIPT
    return receipt_ref(receipt_of(digest, row["value_kind"], found, extent))


HELD: Final = "held"
NOT_PROJECTED: Final = "not_projected"


def index_row_state(row: Mapping[str, Any], body: Mapping[str, Any], digest: str) -> str:
    """How far the current projection covers one accepted body: ``held``, ``native_only`` or
    ``unavailable`` as its receipt says, or ``not_projected``: it has no row, a row of another
    version, or one that is not its own."""
    if row["projection_version"] != VERSION or not indexed(row, body, digest):
        return NOT_PROJECTED
    if row["projection_status"] == "lossless" or row["linked"] is True:
        return HELD
    return str(row["projection_status"])


def index_row_operators(row: Mapping[str, Any], body: Mapping[str, Any]) -> tuple[str, ...]:
    """The operators of a row ``index_row_state`` found to be the body's."""
    found = _as_read(row, stated(body, row["value_kind"]), linked=row["linked"] is True)
    held = row["valid_extent_id"] is not None
    return operators_of(row["value_kind"], found, extent_held=held)


def project_again(
    conn: Connection, at: IndexedAssertion, body: Mapping[str, Any],
    absent: Set[RegistryEntry] = frozenset(),
) -> str | None:  # fmt: skip
    """Write the index rows of one stored version anew, from its exact body. ``None``, or the code
    of what refused it: then its rows are as they were. The accepted version is not touched.
    ``absent``: entries that the registry is taken not to have (``registry_entries``)."""
    try:
        with conn.transaction():  # a savepoint: the caller holds the transaction
            digest = semantic_digest(at.identity, body)
            resolved = resolve_body(conn, body, accepted=True, absent=absent)
            erase_rows(conn, at.identity, digest)
            write_rows(conn, at, body, digest, resolved)
    except CommitRefusal as refusal:
        return refusal.code
    except (psycopg.IntegrityError, psycopg.DataError, psycopg.errors.RaiseException):
        return "index_row_refused"
    return None
