"""Every accepted assertion at one knowledge vector with the index rows it has, on PostgreSQL.

The rows are the tenant's by the kernel's one rule (``visible_group``). Nothing is left out because
it has no index row: the query starts from the accepted versions. What one reading may take is
bounded before a body is sent, and a reading that would take more is refused whole.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, validate_vector, visible_group
from engine.codec import encode
from engine.semantic_acceptance import (
    INDEX_COLUMNS,
    INDEX_JOINS,
    NOT_PROJECTED,
    AssertionIdentity,
    IndexedAssertion,
    index_row_operators,
    index_row_state,
    semantic_digest,
)

Connection = psycopg.Connection[Any]
Doc = Mapping[str, Any]
Vector = tuple[tuple[str, int], ...]

_FROM: Final = (
    " FROM engine_p2.assertion_version v JOIN engine_p2.commit_group_member k"
    " ON k.scope_id = v.scope_id AND k.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = k.group_id"
)
_AT: Final = (
    " WHERE" + visible_group("%(tenant)s")
    + " AND v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint"
)  # fmt: skip
_HELD: Final = (
    "SELECT count(*), coalesce(sum(octet_length(v.proposal_body::text)), 0),"
    " count(DISTINCT g.group_id)" + _FROM + _AT
).encode()
_OWN: Final[Mapping[str, str]] = {
    "assertion_id": "v.assertion_id", "version": "v.version", "scope_id": "v.scope_id",
    "known_from": "v.known_from", "semantic_digest": "v.semantic_digest",
    "proposal_body": "v.proposal_body", "group_id": "g.group_id",
    # a version closed after the cut is open at it
    "known_to": "CASE WHEN c.known_to <= (%(cut)s::jsonb->>v.scope_id)::bigint"
                " THEN c.known_to END",
    "cause": "CASE WHEN c.known_to <= (%(cut)s::jsonb->>v.scope_id)::bigint THEN c.cause END",
    "lineage_id": "(SELECT min(s.proposal_body#>>'{effect,lineage_manifest,id}')"
                  " FROM engine_p2.change_set s WHERE s.group_id = g.group_id"
                  " AND s.scope_id = v.scope_id)",
}  # fmt: skip
_COLUMNS: Final = {**_OWN, **INDEX_COLUMNS}
_ROWS: Final = (
    "SELECT " + ", ".join(f"({c})" for c in _COLUMNS.values()) + _FROM + INDEX_JOINS
    + " LEFT JOIN engine_p2.assertion_closure c"
    " ON c.assertion_id = v.assertion_id AND c.version = v.version" + _AT
    + ' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"'
).encode()  # fmt: skip
_MINE: Final = (
    " FROM engine_p2.commit_group_member k JOIN engine_p2.commit_group g"
    " ON g.group_id = k.group_id WHERE" + visible_group("%(tenant)s")
)
_OWNED: Final = ("SELECT DISTINCT k.scope_id" + _MINE).encode()
# A commit's stored frontier is complete: every cut it stands on, in any scope, itself included.
_SCOPES: Final = (
    "WITH last AS (SELECT k.scope_id, max(k.knowledge_sequence) AS sequence" + _MINE
    + " GROUP BY k.scope_id) SELECT scope_id, max(sequence) FROM (SELECT scope_id, sequence"
    " FROM last UNION ALL SELECT r.required_scope_id, r.required_sequence FROM last JOIN"
    " engine_p2.commit_requirement r ON r.scope_id = last.scope_id"
    " AND r.knowledge_sequence = last.sequence) cuts"
    ' GROUP BY scope_id ORDER BY scope_id COLLATE "C"'
).encode()  # fmt: skip


@dataclass(frozen=True, slots=True)
class Bounds:
    """What one reading of the accepted assertions may take. ``scopes``: what E201 lets an
    inspection name."""

    assertions: int = 5_000
    groups: int = 1_000
    octets: int = 64 * 1024 * 1024
    scopes: int = 256
    predicates: int = 1_000


@dataclass(frozen=True, slots=True)
class Row:
    """One accepted assertion with what the index tables hold of it. ``state``: how far the
    current projection covers it (``index_row_state``)."""

    accepted: IndexedAssertion
    body: Doc = field(repr=False)
    digest: str
    group_id: str
    known_to: int | None
    cause: str | None
    state: str
    operators: tuple[str, ...]
    columns: Doc = field(repr=False)

    @property
    def predicate(self) -> tuple[str, str]:
        named = self.body["predicate"]
        return str(named["id"]), str(named["version"])


def latest_vector(conn: Connection, tenant_id: str) -> Vector:
    """The last commit of every scope in which the tenant has an accepted group, and whatever
    cut those commits stand on elsewhere: without it nobody may read at the vector."""
    rows = conn.execute(_SCOPES, {"tenant": tenant_id}).fetchall()
    return tuple((str(scope), int(last)) for scope, last in rows)


def require_vector(conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds) -> None:
    """Refuse a cut that nobody may read at (D201 ``KnowledgeVectorValidation``), and one that
    names no cut for a scope in which the tenant has accepted groups: its bodies would be left
    out and nothing would say so."""
    if not 0 < len(vector) <= bounds.scopes:
        raise CommitRefusal("vector_unbuildable", "invalid", f"{len(vector)} scopes")
    owned = {str(scope) for (scope,) in conn.execute(_OWNED, {"tenant": tenant_id}).fetchall()}
    if owned - {scope for scope, _ in vector}:
        raise CommitRefusal("vector_scope_missing", "invalid")
    result = validate_vector(conn, vector).result
    if result == "unavailable":
        raise CommitRefusal("knowledge_vector_unavailable", "unavailable")
    if result != "coherent":
        raise CommitRefusal("inconsistent_knowledge_vector", "invalid")


def require_bounded(conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds) -> int:
    """How many accepted assertions there are by the cut, once all may be read."""
    values = {"tenant": tenant_id, "cut": _json(vector)}
    row = conn.execute(_HELD, values).fetchone()
    count, octets, groups = (0, 0, 0) if row is None else map(int, row)
    if count > bounds.assertions or octets > bounds.octets or groups > bounds.groups:
        detail = f"{count} assertions, {groups} groups, {octets} octets"
        raise CommitRefusal("projection_exceeds_bound", "unavailable", detail)
    return count


def read_rows(conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds) -> tuple[Row, ...]:
    """Every accepted assertion by the cut, by ID. Refused: more than the bounds, and a version
    whose body is not the one its digest names."""
    count = require_bounded(conn, tenant_id, vector, bounds)
    values = {"tenant": tenant_id, "cut": _json(vector)}
    found = []
    for got in conn.execute(_ROWS, values).fetchall():
        found.append(_row(dict(zip(_COLUMNS, got, strict=True))))
    if len(found) != count:  # READ COMMITTED: something below a fixed cut was added or removed
        raise CommitRefusal("accepted_rows_moved", "unavailable")
    return tuple(found)


def _row(got: Doc) -> Row:
    identity = AssertionIdentity(str(got["assertion_id"]), str(got["version"]))
    body, digest = got["proposal_body"], str(got["semantic_digest"])
    if semantic_digest(identity, body) != digest:
        raise CommitRefusal("accepted_digest_differs", "unavailable", identity.assertion_id)
    if got["lineage_id"] is None:
        raise CommitRefusal("accepted_change_missing", "unavailable", identity.assertion_id)
    state = index_row_state(got, body, digest)
    missing = state == NOT_PROJECTED
    at = (str(got["scope_id"]), int(got["known_from"]), str(got["lineage_id"]))
    return Row(
        IndexedAssertion(identity, *at), body, digest, str(got["group_id"]),
        None if got["known_to"] is None else int(got["known_to"]), got["cause"], state,
        () if missing else index_row_operators(got, body), got,
    )  # fmt: skip


def groups_of(rows: Sequence[Row]) -> tuple[str, ...]:
    return tuple(sorted({row.group_id for row in rows}))


def _json(vector: Vector) -> str:
    return encode(dict(vector)).decode()


__all__ = [
    "Bounds",
    "Connection",
    "Doc",
    "Row",
    "Vector",
    "groups_of",
    "latest_vector",
    "read_rows",
    "require_vector",
]
