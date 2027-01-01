"""The accepted rows behind a content inspection, on PostgreSQL.

A group is the tenant's by the kernel's one rule (``read_group``); no other query here is asked
before that one answered, except which group accepted an artifact, whose answer goes to it. The
bodies of assertions are never sent: the database gives their names and, once each, their uses.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any, Final

from engine.canonical_commits import read_group
from engine.canonical_content import (
    MANIFEST_KIND,
    ContentInspection,
    ContentLimits,
    inspect_content,
)
from engine.codec import VersionRef
from engine.normalization import CHANGE_USES
from engine.semantic_acceptance import ASSERTION

from .records import (
    ARTIFACTS_MAX,
    ATTACHMENT,
    RECORDS_MAX,
    USES_MAX,
    Attached,
    Change,
    Connection,
    Node,
    Partly,
    Stored,
    Under,
    content_of,
)

# Its keys make each a manifest that the group itself accepted, in the scope of one of its members.
_MANIFEST: Final = (
    b"SELECT DISTINCT manifest_scope, manifest_kind, manifest_id, manifest_version"
    b" FROM engine_p2.change_set WHERE group_id = %s"
)
# The ``derive`` uses that each member of the group was accepted under; NULL: it states none.
_CHANGE_USES: Final = (
    b"SELECT DISTINCT m.scope_id, u.use FROM engine_p2.commit_group_member m"
    b" LEFT JOIN engine_p2.change_set c ON c.group_id = m.group_id AND c.scope_id = m.scope_id"
    b" LEFT JOIN LATERAL jsonb_path_query(c.proposal_body, '" + CHANGE_USES + b"',"
    b" jsonb_build_object('scope', c.scope_id)) AS u (use) ON true"
    b" WHERE m.group_id = %s LIMIT %s"
)
_ASSERTIONS: Final = (
    b'SELECT r.scope_id, r.use, array_agg(r.id ORDER BY r.id COLLATE "C", r.version COLLATE "C"),'
    b' array_agg(r.version ORDER BY r.id COLLATE "C", r.version COLLATE "C"), array_agg(r.effect)'
    b" FROM (SELECT v.scope_id::text AS scope_id, v.proposal_body->'current_policy_binding' AS use,"
    b" v.assertion_id::text AS id, v.version::text AS version,"
    b" v.proposal_effect_id::text AS effect FROM engine_p2.commit_group_member m"
    b" JOIN engine_p2.assertion_version v ON v.scope_id = m.scope_id"
    b" AND v.known_from = m.knowledge_sequence WHERE m.group_id = %s LIMIT %s) r"
    b" GROUP BY 1, 2 LIMIT %s"
)
# The attachments of the group by the use of the assertion that each supports, which another change
# accepted; no use where a row of either is missing.
_ATTACHMENTS: Final = (
    b"SELECT r.its_scope, r.use, "
    + b", ".join(
        b"array_agg(r." + column + b' ORDER BY r.id COLLATE "C", r.version COLLATE "C")'
        for column in (b"scope_id", b"id", b"version", b"assertion", b"its_version")
    )
    + b" FROM (SELECT c.scope_id::text AS scope_id, c.artifact_id::text AS id,"
    b" c.version::text AS version, s.assertion_id::text AS assertion,"
    b" s.assertion_version::text AS its_version, v.scope_id::text AS its_scope,"
    b" v.proposal_body->'current_policy_binding' AS use"
    b" FROM engine_p2.commit_group_member m JOIN engine_p2.accepted_artifact c"
    b" ON c.scope_id = m.scope_id AND c.knowledge_sequence = m.knowledge_sequence"
    b" AND c.kind = 'SupportAttachment' LEFT JOIN engine_p2.support_attachment s"
    b" ON s.scope_id = c.scope_id AND s.attachment_id = c.artifact_id AND s.version = c.version"
    b" LEFT JOIN engine_p2.assertion_version v"
    b" ON v.assertion_id = s.assertion_id AND v.version = s.assertion_version"
    b" WHERE m.group_id = %s LIMIT %s) r GROUP BY 1, 2 LIMIT %s"
)
_ACCEPTED: Final = (
    b"SELECT c.scope_id, c.kind, c.artifact_id, c.version, c.knowledge_sequence"
    b" FROM engine_p2.commit_group_member m JOIN engine_p2.accepted_artifact c"
    b" ON c.scope_id = m.scope_id AND c.knowledge_sequence = m.knowledge_sequence"
    b" WHERE m.group_id = %s AND c.kind <> 'SupportAttachment' LIMIT %s"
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

    def change(self, conn: Connection, tenant_id: str, group_id: str) -> Change | Partly | None:
        view = read_group(conn, tenant_id, group_id)
        if view is None:
            return None
        named = conn.execute(_MANIFEST, (group_id,)).fetchall()
        if len(named) == 1 and named[0][1] != MANIFEST_KIND:
            return None  # a registration of native handles has no content
        members = dict(view.members)
        assertions, effects = self._assertions(conn, group_id)
        supported, attached, kept = self._attachments(conn, group_id)
        under = _once((*self._own(conn, group_id, kept), *assertions, *supported))
        artifacts = {
            (str(kind), str(name), str(version)): (str(scope), int(sequence))
            for scope, kind, name, version, sequence in conn.execute(
                _ACCEPTED, (group_id, ARTIFACTS_MAX + 1)
            ).fetchall()
        }
        records = sum(len(u.nodes) for u in assertions) + len(attached)
        if (
            len(named) != 1 or records > RECORDS_MAX or len(under) > USES_MAX
            or len(artifacts) > ARTIFACTS_MAX
        ):  # fmt: skip
            return Partly(under, content_of(artifacts, view.receipt_ref, members))
        scope, kind, name, version = named[0]
        return Change(
            group_id, view.accepted_at, members, view.receipt_ref,
            (str(kind), str(name), str(version)), str(scope), under, artifacts, effects, attached,
            owed=any(state != "done" for _, state in view.outboxes),
        )  # fmt: skip

    def _assertions(
        self, conn: Connection, group_id: str
    ) -> tuple[tuple[Under, ...], frozenset[str]]:
        under, effects = list[Under](), set[str]()
        for scope, use, names, versions, stated in conn.execute(
            _ASSERTIONS, (group_id, RECORDS_MAX + 1, USES_MAX + 1)
        ).fetchall():
            nodes = tuple((ASSERTION, n, v) for n, v in zip(names, versions, strict=True))
            under.append(Under(str(scope), use, nodes))
            effects.update(stated)
        return tuple(under), frozenset(effects)

    def _attachments(
        self, conn: Connection, group_id: str
    ) -> tuple[list[Under], frozenset[Attached], dict[str, list[Node]]]:
        """The assertions that the change supports by their use, its attachments, and those of each
        scope."""
        supported, attached, kept = list[Under](), set[Attached](), dict[str, list[Node]]()
        for its_scope, use, *columns in conn.execute(
            _ATTACHMENTS, (group_id, RECORDS_MAX + 1, USES_MAX + 1)
        ).fetchall():
            nodes = dict[Node, None]()
            for scope, name, version, assertion, its_version in zip(*columns, strict=True):
                attached.add(Attached(name, version, str(assertion), str(its_version)))
                kept.setdefault(scope, []).append((ATTACHMENT, name, version))
                nodes[ASSERTION, str(assertion), str(its_version)] = None
            supported.append(Under(str(its_scope or columns[0][0]), use, tuple(nodes)))
        return supported, frozenset(attached), kept

    def _own(
        self, conn: Connection, group_id: str, kept: Mapping[str, Sequence[Node]]
    ) -> list[Under]:
        """The uses of the change itself, in every scope it wrote. Its attachments rest on them."""
        return [
            Under(str(scope), use, tuple(kept.get(str(scope), ())))
            for scope, use in conn.execute(_CHANGE_USES, (group_id, USES_MAX + 1)).fetchall()
        ]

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


def _once(found: Iterable[Under]) -> tuple[Under, ...]:
    """Each use of a scope once, with all that rests on it. The database keeps the members of an
    object in one order, so equal uses read alike."""
    under = dict[tuple[str, str], Under]()
    for one in found:
        key = one.scope_id, repr(one.use)
        before = under[key].nodes if key in under else ()
        under[key] = replace(one, nodes=tuple(dict.fromkeys((*before, *one.nodes))))
    return tuple(under.values())


__all__ = ["StoredContent"]
