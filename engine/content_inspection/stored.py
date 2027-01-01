"""The accepted rows behind a content inspection, on PostgreSQL.

A group is the tenant's by the kernel's one rule (``read_group``); no other query here is asked
before that one answered, except which group accepted an artifact, whose answer goes to it. The
bodies of assertions are never sent: the database gives their names and, once each, their uses.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from engine.canonical_commits import read_group
from engine.canonical_content import (
    MANIFEST_KIND,
    ContentInspection,
    ContentLimits,
    inspect_content,
)
from engine.codec import VersionRef
from engine.semantic_acceptance import ASSERTION

from .records import (
    ATTACHMENT,
    RECORDS_MAX,
    USES_MAX,
    Attached,
    Change,
    Connection,
    Node,
    Stored,
    Under,
    require,
)

_MANIFEST: Final = (
    b"SELECT DISTINCT manifest_scope, manifest_kind, manifest_id, manifest_version,"
    b" manifest_knowledge_sequence FROM engine_p2.change_set WHERE group_id = %s"
)
# The ``derive`` uses that each member of the group was accepted under; NULL: it states none.
_CHANGE_USES: Final = (
    b"SELECT DISTINCT m.scope_id, u.use FROM engine_p2.commit_group_member m"
    b" LEFT JOIN engine_p2.change_set c ON c.group_id = m.group_id AND c.scope_id = m.scope_id"
    b" LEFT JOIN LATERAL jsonb_path_query(c.proposal_body, '$.attempt.participants[*]"
    b' ? (@.scope_id == $scope).current_policy_bindings[*] ? (@.gate_act == "derive")\','
    b" jsonb_build_object('scope', c.scope_id)) AS u (use) ON true"
    b" WHERE m.group_id = %s LIMIT %s"
)
_OF_GROUP: Final = (
    b" FROM engine_p2.commit_group_member m JOIN engine_p2.assertion_version v"
    b" ON v.scope_id = m.scope_id AND v.known_from = m.knowledge_sequence WHERE m.group_id = %s"
)
_MANY: Final = b"SELECT count(*) FROM (SELECT 1" + _OF_GROUP + b" LIMIT %s) n"
_ASSERTIONS: Final = (
    b"SELECT v.scope_id, v.proposal_body->'current_policy_binding', array_agg(v.assertion_id::text"
    b' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"), array_agg(v.version::text'
    b' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"),'
    b" array_agg(v.proposal_effect_id::text)" + _OF_GROUP + b" GROUP BY 1, 2 LIMIT %s"
)
# The attachments of the group, each with the assertion that its row names and that one's own use.
_ATTACHMENTS: Final = (
    b"SELECT c.scope_id, c.artifact_id, c.version, s.assertion_id, s.assertion_version,"
    b" v.scope_id, v.proposal_body->'current_policy_binding'"
    b" FROM engine_p2.commit_group_member m JOIN engine_p2.accepted_artifact c"
    b" ON c.scope_id = m.scope_id AND c.knowledge_sequence = m.knowledge_sequence"
    b" AND c.kind = 'SupportAttachment' LEFT JOIN engine_p2.support_attachment s"
    b" ON s.scope_id = c.scope_id AND s.attachment_id = c.artifact_id AND s.version = c.version"
    b" LEFT JOIN engine_p2.assertion_version v"
    b" ON v.assertion_id = s.assertion_id AND v.version = s.assertion_version"
    b" WHERE m.group_id = %s LIMIT %s"
)
_ACCEPTING: Final = (
    b"SELECT m.group_id FROM engine_p2.accepted_artifact c JOIN engine_p2.commit_group_member m"
    b" ON m.scope_id = c.scope_id AND m.knowledge_sequence = c.knowledge_sequence"
    b" WHERE c.kind = %s AND c.artifact_id = %s AND c.version = %s"
)
_ARTIFACT: Final = (
    b"SELECT digest, digest_subject, body FROM engine_p2.artifact_version"
    b" WHERE kind = %s AND artifact_id = %s AND version = %s AND scope_id = ANY(%s)"
)


class StoredContent:
    """``ContentRecords`` over the accepted rows and the readers of their owners. ``limits``: what
    comparing one whole content may read, those of the validator that accepted it."""

    def __init__(self, limits: ContentLimits | None = None) -> None:
        self.limits = limits or ContentLimits()

    def change(self, conn: Connection, tenant_id: str, group_id: str) -> Change | None:
        view = read_group(conn, tenant_id, group_id)
        if view is None:
            return None
        named = conn.execute(_MANIFEST, (group_id,)).fetchall()
        require(len(named) == 1, "accepted_rows_differ", group_id)
        scope, kind, name, version, sequence = named[0]
        if kind != MANIFEST_KIND:
            return None  # a registration of native handles has no content
        members = dict(view.members)
        require(members.get(scope) == sequence, "accepted_rows_differ", group_id)
        manifest = (str(kind), str(name), str(version))
        assertions, effects = self._assertions(conn, group_id)
        attached, beside = self._attachments(conn, group_id)
        own = self._own(conn, group_id, manifest, assertions, beside)
        under = (*own, *assertions, *(u for _, u in beside))
        require(len(under) <= USES_MAX, "content_exceeds_read_bound", group_id)
        return Change(group_id, view.accepted_at, members, view.receipt_ref, manifest, str(scope),
                      under, effects, attached)  # fmt: skip

    def _assertions(
        self, conn: Connection, group_id: str
    ) -> tuple[tuple[Under, ...], frozenset[str]]:
        (many,) = conn.execute(_MANY, (group_id, RECORDS_MAX + 1)).fetchone() or (0,)
        require(many <= RECORDS_MAX, "content_exceeds_read_bound", group_id)
        under, effects = list[Under](), set[str]()
        for scope, use, names, versions, stated in conn.execute(
            _ASSERTIONS, (group_id, USES_MAX + 1)
        ).fetchall():
            nodes = tuple((ASSERTION, n, v) for n, v in zip(names, versions, strict=True))
            under.append(Under(str(scope), use, nodes))
            effects.update(stated)
        return tuple(under), frozenset(effects)

    def _attachments(
        self, conn: Connection, group_id: str
    ) -> tuple[frozenset[Attached], list[tuple[tuple[str, Node], Under]]]:
        """Each attachment, and beside it (with its scope) the assertion that it names."""
        rows = conn.execute(_ATTACHMENTS, (group_id, USES_MAX + 1)).fetchall()
        attached, beside = set[Attached](), []
        for scope, name, version, assertion, its_version, its_scope, use in rows:
            attached.add(Attached(str(name), str(version), str(assertion), str(its_version)))
            one = ((ASSERTION, str(assertion), str(its_version)),)
            # an attachment without its row names nobody knows what: no use is stated for it
            named = Under(str(its_scope or scope), use, one)
            beside.append(((str(scope), (ATTACHMENT, str(name), str(version))), named))
        return frozenset(attached), beside

    def _own(
        self, conn: Connection, group_id: str, manifest: Node, assertions: Sequence[Under],
        beside: Sequence[tuple[tuple[str, Node], Under]],
    ) -> tuple[Under, ...]:  # fmt: skip
        """The uses of the change itself, in every scope it wrote. The attachments rest on them. A
        scope without one is asked about a record of another: every record is asked about anyway,
        and only a change without records is asked about by its manifest."""
        kept: dict[str, list[Node]] = {}
        for (scope, node), _ in beside:
            kept.setdefault(scope, []).append(node)
        records = [*(u.nodes for u in assertions), *(tuple(n) for n in kept.values())]
        some = records[0][:1] if records else (manifest,)
        return tuple(
            Under(str(scope), use, tuple(kept.get(str(scope), some)))
            for scope, use in conn.execute(_CHANGE_USES, (group_id, USES_MAX + 1)).fetchall()
        )

    def accepting(self, conn: Connection, node: Node) -> str | None:
        row = conn.execute(_ACCEPTING, node).fetchone()
        return None if row is None else str(row[0])

    def artifact(self, conn: Connection, node: Node, scopes: Sequence[str]) -> Stored | None:
        row: Any = conn.execute(_ARTIFACT, (*node, list(scopes))).fetchone()
        if row is None:
            return None
        digest, profile, body = row
        return Stored(VersionRef(*node, str(digest)), str(profile), body)

    def inspected(
        self, conn: Connection, tenant_id: str, manifest: VersionRef
    ) -> ContentInspection | None:
        return inspect_content(conn, manifest, tenant_id=tenant_id, limits=self.limits)


__all__ = ["StoredContent"]
