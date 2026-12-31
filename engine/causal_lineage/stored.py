"""The accepted rows behind the dependency graph, on PostgreSQL.

Every row is the tenant's by the kernel's one rule (``visible_group``). An assertion that was
closed is still there: history rests on its parents too. A group is listed whatever it holds: its
lineage manifest states what its artifacts rest on, and support is attached by a group of its own.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.canonical_commits import (
    merge,
    read_group,
    stored_frontier,
    validate_vector,
    visible_group,
)
from engine.codec import CodecError, SubjectError, VersionRef, encode, owner_digest
from engine.reconciliation import Attached, Unread, support_at
from engine.semantic_acceptance import (
    ASSERTION,
    AcceptedAssertion,
    AssertionIdentity,
    accepted_lineage,
    as_stored,
    read_accepted,
)

from .records import (
    Accepted,
    Connection,
    Cut,
    Doc,
    Edge,
    Group,
    Listed,
    Node,
    ScopeHeld,
    refuse,
)

_FROM: Final = (
    " FROM engine_p2.assertion_version v JOIN engine_p2.commit_group_member n"
    " ON n.scope_id = v.scope_id AND n.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = n.group_id"
)
_BY: Final = (
    "(%(cut)s::jsonb IS NULL"
    " OR n.knowledge_sequence <= (%(cut)s::jsonb->>n.scope_id)::bigint)"
)  # fmt: skip
_MINE: Final = " WHERE" + visible_group("%(tenant)s") + " AND " + _BY
_COMMITS: Final = (
    " FROM engine_p2.commit_group_member n JOIN engine_p2.commit_group g"
    " ON g.group_id = n.group_id WHERE" + visible_group("%(tenant)s")
)
_SCOPES: Final = (
    "SELECT n.scope_id, sum((SELECT count(*) FROM engine_p2.assertion_version v"
    " WHERE v.scope_id = n.scope_id AND v.known_from = n.knowledge_sequence)), count(*),"
    " max(n.knowledge_sequence)" + _COMMITS + " AND " + _BY + " GROUP BY n.scope_id"
).encode()
_ELSEWHERE: Final = (
    "SELECT DISTINCT n.scope_id" + _COMMITS + " AND NOT n.scope_id = ANY(%(scopes)s)"
).encode()


def _of_group(what: str, order: str) -> str:
    """``what`` of each assertion of ``g``, in one order."""
    return (
        f"ARRAY(SELECT {what}::text FROM engine_p2.commit_group_member n"
        " JOIN engine_p2.assertion_version v ON v.scope_id = n.scope_id"
        f" AND v.known_from = n.knowledge_sequence WHERE n.group_id = g.group_id ORDER BY {order})"
    )


_BY_NAME: Final = 'v.assertion_id COLLATE "C", v.version COLLATE "C"'
# Everything that reading the group takes: the bodies of its assertions, of its change as each
# member keeps it, of what it accepted, of its lineage manifest, and of the support attached to its
# assertions. The database adds the octets up, so nothing of a group too large is sent.
_OCTETS: Final = (
    "(SELECT coalesce(sum(octet_length(b.body::text)), 0) FROM ("
    "SELECT v.proposal_body AS body FROM engine_p2.commit_group_member n"
    " JOIN engine_p2.assertion_version v ON v.scope_id = n.scope_id"
    " AND v.known_from = n.knowledge_sequence WHERE n.group_id = g.group_id"
    " UNION ALL SELECT c.proposal_body FROM engine_p2.change_set c WHERE c.group_id = g.group_id"
    " UNION ALL SELECT a.body FROM engine_p2.commit_group_member n"
    " JOIN engine_p2.accepted_artifact t ON t.scope_id = n.scope_id"
    " AND t.knowledge_sequence = n.knowledge_sequence"
    " JOIN engine_p2.artifact_version a ON a.scope_id = t.scope_id AND a.kind = t.kind"
    " AND a.artifact_id = t.artifact_id AND a.version = t.version"
    " WHERE n.group_id = g.group_id"
    " UNION ALL SELECT a.body FROM engine_p2.artifact_version a WHERE"
    " (a.kind, a.artifact_id, a.version) IN (SELECT c.proposal_body#>>'{effect,lineage_manifest,"
    "kind}', c.proposal_body#>>'{effect,lineage_manifest,id}',"
    " c.proposal_body#>>'{effect,lineage_manifest,version}' FROM engine_p2.change_set c"
    " WHERE c.group_id = g.group_id)"
    " UNION ALL SELECT a.body FROM engine_p2.commit_group_member n"
    " JOIN engine_p2.assertion_version v ON v.scope_id = n.scope_id"
    " AND v.known_from = n.knowledge_sequence JOIN engine_p2.support_attachment s"
    " ON s.assertion_id = v.assertion_id AND s.assertion_version = v.version"
    " JOIN engine_p2.artifact_version a ON a.scope_id = s.scope_id AND a.kind = s.kind"
    " AND a.artifact_id = s.attachment_id AND a.version = s.version"
    " WHERE n.group_id = g.group_id) b)"
)
_GROUPS: Final = (
    "SELECT g.group_id,"
    " ARRAY(SELECT n.scope_id::text FROM engine_p2.commit_group_member n"
    ' WHERE n.group_id = g.group_id ORDER BY n.scope_id COLLATE "C"),'
    " ARRAY(SELECT n.knowledge_sequence FROM engine_p2.commit_group_member n"
    ' WHERE n.group_id = g.group_id ORDER BY n.scope_id COLLATE "C"), '
    + ", ".join(_of_group(f"v.{c}", _BY_NAME) for c in ("assertion_id", "version", "scope_id"))
    + ", " + _OCTETS + " FROM engine_p2.commit_group g WHERE" + visible_group("%(tenant)s")
    + " AND EXISTS (SELECT 1 FROM engine_p2.commit_group_member n WHERE n.group_id = g.group_id"
    " AND " + _BY + ')'
    ' ORDER BY g.accepted_at, g.group_id COLLATE "C" LIMIT %(most)s'
).encode()  # fmt: skip
_ROW: Final = (
    "SELECT v.assertion_id, v.version, v.scope_id, v.known_from, g.group_id,"
    " v.proposal_body->'current_policy_binding', c.known_to,"
    " c.cause, g.accepted_at, e.accepted_at" + _FROM + " LEFT JOIN engine_p2.assertion_closure c"
    " ON c.assertion_id = v.assertion_id AND c.version = v.version"
    " LEFT JOIN engine_p2.commit_group_member m ON m.scope_id = v.scope_id"
    " AND m.knowledge_sequence = c.known_to LEFT JOIN engine_p2.commit_group e"
    " ON e.group_id = m.group_id" + _MINE
)
_IN_ORDER: Final = (
    ' ORDER BY g.accepted_at, g.group_id COLLATE "C", v.assertion_id COLLATE "C",'
    ' v.version COLLATE "C" LIMIT %(most)s'
)
_LATEST: Final = (
    _ROW + " AND (%(only)s::text IS NULL OR %(only)s IN"
    " (v.assertion_id, v.source_record_id, v.entity_id, v.predicate_id, g.group_id))"
    ' ORDER BY g.accepted_at DESC, g.group_id COLLATE "C", v.assertion_id COLLATE "C",'
    ' v.version COLLATE "C" LIMIT %(most)s'
).encode()
_NAMED: Final = (
    _ROW + " AND (v.assertion_id, v.version) IN"
    " (SELECT * FROM unnest(%(ids)s::text[], %(versions)s::text[]))" + _IN_ORDER
).encode()
_EDGES: Final = (
    "SELECT v.assertion_id, v.version, d.parent_kind, d.parent_id, d.parent_version, d.role,"
    " d.dependency_kind, d.field_selector" + _FROM + " JOIN engine_p2.assertion_dependency d"
    " ON d.assertion_id = v.assertion_id AND d.version = v.version" + _MINE + " LIMIT %(most)s"
).encode()
_ARTIFACT: Final = (
    b"SELECT a.body, a.digest, a.digest_subject FROM engine_p2.artifact_version a"
    b" WHERE a.kind = %s AND a.artifact_id = %s AND a.version = %s AND a.scope_id = ANY(%s)"
)
# The kernel names a receipt in its own way, so a receipt is looked up and never taken apart.
_RECEIVED: Final = (
    "SELECT g.group_id FROM engine_p2.commit_group g WHERE" + visible_group("%s")
    + " AND g.receipt_kind = %s AND g.receipt_id = %s AND g.receipt_version = %s"
).encode()  # fmt: skip
_ARTIFACTS: Final = (
    b"SELECT t.kind, t.artifact_id, t.version FROM engine_p2.commit_group_member n"
    b" JOIN engine_p2.accepted_artifact t ON t.scope_id = n.scope_id"
    b" AND t.knowledge_sequence = n.knowledge_sequence WHERE n.group_id = %s"
)
_LOGICAL: Final = "logical-artifact/1"


class LineageRecords(Protocol):
    """What the graph and its readers need of the store."""

    def scopes(self, conn: Connection, tenant_id: str, cut: Cut | None) -> Mapping[str, ScopeHeld]:
        """What each scope has of the tenant's accepted groups by the cut, whatever they hold."""
        ...

    def elsewhere(self, conn: Connection, tenant_id: str, scopes: Iterable[str]) -> set[str]:
        """The other scopes in which the tenant has an accepted group."""
        ...

    def listed(self, conn: Connection, tenant_id: str, cut: Cut, most: int) -> Sequence[Listed]:
        """The accepted groups by the cut, in the order of their acceptance, each one whole."""
        ...

    def latest(
        self, conn: Connection, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Accepted]:
        """The latest first; ``only``: of this assertion, subject, predicate or group."""
        ...

    def named(
        self, conn: Connection, tenant_id: str, identities: Iterable[AssertionIdentity],
        cut: Cut | None = None,
    ) -> Sequence[Accepted]: ...  # fmt: skip

    def group(self, conn: Connection, tenant_id: str, group_id: str) -> Group:
        """The tenant's group, complete; refused otherwise."""
        ...

    def received(self, conn: Connection, tenant_id: str, receipt: VersionRef) -> str | None:
        """The ID of the tenant's group with a receipt of this name; the digest is not compared."""
        ...

    def artifact(self, conn: Connection, node: Node, scopes: Iterable[str]) -> Doc | None:
        """The stored body of an artifact, exactly as its digest names it."""
        ...

    def attached(
        self, conn: Connection, tenant_id: str, assertions: Sequence[AcceptedAssertion], cut: Cut,
        most: int,
    ) -> Sequence[Attached | Unread]: ...  # fmt: skip

    def index(self, conn: Connection, tenant_id: str, cut: Cut, most: int) -> Sequence[Edge]: ...

    def coherent(self, conn: Connection, cut: Cut) -> bool | None: ...

    def frontier(self, conn: Connection, tenant_id: str, group_id: str) -> Cut | None:
        """The knowledge that the group's commits stand on, themselves included."""
        ...


@dataclass(frozen=True, slots=True)
class StoredLineage:
    """``LineageRecords`` over the accepted rows and the readers of their owners."""

    def scopes(self, conn: Connection, tenant_id: str, cut: Cut | None) -> Mapping[str, ScopeHeld]:
        rows = conn.execute(_SCOPES, {"tenant": tenant_id, "cut": _json(cut)}).fetchall()
        return {str(scope): ScopeHeld(*map(int, held)) for scope, *held in rows}

    def elsewhere(self, conn: Connection, tenant_id: str, scopes: Iterable[str]) -> set[str]:
        values = {"tenant": tenant_id, "scopes": sorted(scopes)}
        return {str(scope) for (scope,) in conn.execute(_ELSEWHERE, values).fetchall()}

    def listed(self, conn: Connection, tenant_id: str, cut: Cut, most: int) -> Sequence[Listed]:
        values = {"tenant": tenant_id, "cut": _json(cut), "most": most}
        return [
            Listed(
                str(group), dict(zip(scopes, map(int, commits), strict=True)),
                tuple(((ASSERTION, name, version), scope)
                      for name, version, scope in zip(names, versions, of, strict=True)),
                int(octets),
            )
            for group, scopes, commits, names, versions, of, octets
            in conn.execute(_GROUPS, values).fetchall()
        ]  # fmt: skip

    def latest(
        self, conn: Connection, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Accepted]:
        return _rows(conn, _LATEST, tenant=tenant_id, cut=None, only=only, most=most)

    def named(
        self, conn: Connection, tenant_id: str, identities: Iterable[AssertionIdentity],
        cut: Cut | None = None,
    ) -> Sequence[Accepted]:  # fmt: skip
        asked = list(dict.fromkeys(identities))
        if not asked:
            return []
        return _rows(
            conn, _NAMED, tenant=tenant_id, cut=_json(cut), most=len(asked),
            ids=[i.assertion_id for i in asked], versions=[i.version for i in asked],
        )  # fmt: skip

    def group(self, conn: Connection, tenant_id: str, group_id: str) -> Group:
        found = read_accepted(conn, tenant_id, group_id)
        lineage = accepted_lineage(conn, tenant_id, group_id)
        view = read_group(conn, tenant_id, group_id)
        if found is None or view is None or lineage is None:
            raise refuse("lineage_unavailable", "unavailable", group_id)
        named, edges = lineage
        rows = conn.execute(_ARTIFACTS, (group_id,)).fetchall()  # of a group that is the tenant's
        artifacts = frozenset(as_stored((str(k), str(i), str(v))) for k, i, v in rows)
        manifest = named.kind, named.id, named.version
        return Group(found, edges, view.receipt_ref, manifest, artifacts)

    def received(self, conn: Connection, tenant_id: str, receipt: VersionRef) -> str | None:
        values = (tenant_id, receipt.kind, receipt.id, receipt.version)
        row = conn.execute(_RECEIVED, values).fetchone()
        return None if row is None else str(row[0])

    def artifact(self, conn: Connection, node: Node, scopes: Iterable[str]) -> Doc | None:
        row = conn.execute(_ARTIFACT, (*node, sorted(scopes))).fetchone()
        if row is None or not isinstance(row[0], dict):
            return None
        body, digest, profile = row
        try:
            exact = profile != _LOGICAL or owner_digest(_LOGICAL, body).hex == digest
        except (CodecError, SubjectError):
            exact = False
        return body if exact else None

    def attached(
        self, conn: Connection, tenant_id: str, assertions: Sequence[AcceptedAssertion], cut: Cut,
        most: int,
    ) -> Sequence[Attached | Unread]:  # fmt: skip
        return support_at(conn, tenant_id, assertions, cut, most)

    def index(self, conn: Connection, tenant_id: str, cut: Cut, most: int) -> Sequence[Edge]:
        rows = conn.execute(_EDGES, {"tenant": tenant_id, "cut": _json(cut), "most": most})
        return [Edge((ASSERTION, r[0], r[1]), as_stored((r[2], r[3], r[4])), r[5], r[6], r[7])
                for r in rows.fetchall()]  # fmt: skip

    def coherent(self, conn: Connection, cut: Cut) -> bool | None:
        result = validate_vector(conn, sorted(cut.items())).result
        return None if result == "unavailable" else result == "coherent"

    def frontier(self, conn: Connection, tenant_id: str, group_id: str) -> Cut | None:
        view = read_group(conn, tenant_id, group_id)
        if view is None:
            return None
        found = [stored_frontier(conn, member) for member in view.members]
        kept = [f for f in found if f is not None]
        if len(kept) != len(found):
            raise refuse("knowledge_vector_unavailable", "unavailable", group_id)
        return merge(dict(view.members), *kept)


def _json(cut: Cut | None) -> str | None:
    return None if cut is None else encode(dict(cut)).decode()


def _rows(conn: Connection, query: bytes, **values: Any) -> list[Accepted]:
    return [
        Accepted(
            AssertionIdentity(str(r[0]), str(r[1])), str(r[2]), int(r[3]), str(r[4]), r[5],
            None if r[6] is None else int(r[6]), r[7], _instant(r[8]),
            None if r[6] is None else _instant(r[9]),
        )
        for r in conn.execute(query, values).fetchall()
    ]  # fmt: skip


def _instant(value: Any) -> datetime:
    if not isinstance(value, datetime):
        raise refuse("accepted_time_unknown", "unavailable")
    return value


__all__ = ["LineageRecords", "StoredLineage"]
