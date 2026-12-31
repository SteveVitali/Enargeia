"""The rows of accepted support attachments: ``engine_p2.support_attachment`` and
``engine_p2.support_observation``, beside the attachment's own accepted artifact.

``SupportRows`` writes them inside the one semantic acceptance act and compares them afterwards.
``attachments_at`` starts from the accepted artifacts, not from the rows: an attachment is found
when either its body or its row names the assertion. The body, its reference and the rows must
agree member by member, or it is ``Unread``: a row that is missing, moved or changed is never read
around. What cannot be seen is an attachment whose body and row were both replaced by another's,
or whose accepted artifact is gone.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    ChangeProposal,
    CommitRefusal,
    accept_artifact,
    conforms,
    read_group,
    store_artifact,
)
from engine.codec import CodecError, SubjectError, VersionRef, owner_digest
from engine.schemas import D202
from engine.semantic_acceptance import (
    AcceptedAssertion,
    AssertionIdentity,
    Proposed,
    stated_retention,
)
from engine.semantic_rules import freeze, plain

from .attachments import CATEGORY, attached_assertion
from .records import ATTACHMENT, Connection, Cut, Doc, refuse, require

PRODUCER: Final = "engine.reconciliation"
_STORED: Final = (
    b"SELECT c.scope_id, c.knowledge_sequence, s.assertion_id, s.assertion_version, a.body,"
    b" a.digest, ARRAY(SELECT o.observation_id::text FROM engine_p2.support_observation o"
    b" WHERE o.scope_id = c.scope_id AND o.attachment_id = c.artifact_id"
    b" AND o.version = c.version), m.group_id, c.artifact_id, c.version,"
    b" (SELECT jsonb_path_query_array(p.proposal_body, '$.attempt.participants[*]"
    b' ? (@.scope_id == $scope).current_policy_bindings[*] ? (@.gate_act == "derive")\','
    b" jsonb_build_object('scope', c.scope_id)) FROM engine_p2.change_set p"
    b" WHERE p.group_id = m.group_id AND p.scope_id = c.scope_id)"
    b" FROM engine_p2.accepted_artifact c"
    b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
    b" JOIN engine_p2.commit_group_member m ON m.scope_id = c.scope_id"
    b" AND m.knowledge_sequence = c.knowledge_sequence"
    b" LEFT JOIN engine_p2.support_attachment s ON s.scope_id = c.scope_id"
    b" AND s.attachment_id = c.artifact_id AND s.version = c.version"
)
_KIND: Final = b" WHERE c.kind = 'SupportAttachment'"
_ONE: Final = _STORED + _KIND + b" AND c.scope_id = %s AND c.artifact_id = %s AND c.version = %s"
_AT_CUT: Final = (
    _STORED + b" JOIN unnest(%s::text[], %s::bigint[]) k (scope_id, cut)"
    b" ON k.scope_id = c.scope_id AND c.knowledge_sequence <= k.cut" + _KIND
    + b" AND EXISTS (SELECT 1 FROM unnest(%s::text[], %s::text[]) w (id, version)"
    b" WHERE (s.assertion_id = w.id AND s.assertion_version = w.version)"
    b" OR (a.body->'assertion_ref'->>'id' = w.id"
    b" AND a.body->'assertion_ref'->>'version' = w.version))"
    b' ORDER BY c.scope_id COLLATE "C", c.knowledge_sequence, c.artifact_id COLLATE "C",'
    b' c.version COLLATE "C" LIMIT %s'
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Attached:
    """One accepted attachment: its body, the assertion it supports, its own commit, and the
    ``derive`` uses that its change was accepted under in that scope."""

    ref: VersionRef
    assertion: VersionRef
    scope_id: str
    sequence: int
    body: Doc
    uses: tuple[Doc, ...] = ()

    @property
    def observations(self) -> tuple[str, ...]:
        return tuple(o["id"] for o in self.body["observation_refs"])


@dataclass(frozen=True, slots=True)
class Unread:
    """One accepted attachment whose body and rows do not agree: the refusal it is read as, and the
    uses its change was accepted under."""

    code: str
    name: str
    scope_id: str
    uses: tuple[Doc, ...] = ()


@dataclass(frozen=True, slots=True)
class SupportRows:
    """The ``ContentRows`` of support attachments."""

    @property
    def category(self) -> str:
        return CATEGORY

    def activations(
        self, conn: Connection, items: Sequence[Mapping[str, Any]], tenant_id: str
    ) -> list[Mapping[str, Any]]:
        """An attachment says what its assertion says, under the assertion's own activation."""
        found = (attached_assertion(conn, tenant_id, item) for item in items)
        return [a.envelope()["proposal"]["activation_ref"] for a in found]

    def write(
        self, conn: Connection, item: Mapping[str, Any], commit: tuple[str, int],
        change: ChangeProposal,
    ) -> None:  # fmt: skip
        ref, assertion = item["artifact"], item["assertion_ref"]
        clock = conn.execute(b"SELECT clock_timestamp()").fetchone()
        if clock is None:
            raise refuse("clock_unavailable", "unavailable")
        try:
            stored = store_artifact(
                conn, commit[0], plain(item), producer=PRODUCER,
                producer_ref=change.references["validator_version"].to_json(),
                retention_ref=stated_retention(change.body(), commit[0])[0], recorded_at=clock[0],
                schema=D202,
            )  # fmt: skip
            require(accept_artifact(conn, stored) == commit, "attachment_commit", "unavailable")
            conn.execute(
                b"INSERT INTO engine_p2.support_attachment (scope_id, kind, attachment_id,"
                b" version, knowledge_sequence, assertion_id, assertion_version)"
                b" VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (commit[0], ref["kind"], ref["id"], ref["version"], commit[1], assertion["id"],
                 assertion["version"]),
            )  # fmt: skip
            conn.execute(
                b"INSERT INTO engine_p2.support_observation (scope_id, attachment_id, version,"
                b" observation_id) SELECT %s::text, %s::text, %s::text, unnest(%s::text[])",
                (commit[0], ref["id"], ref["version"], [o["id"] for o in item["observation_refs"]]),
            )
        except psycopg.errors.UniqueViolation:
            raise refuse("identifier_conflict", "conflict", "an attachment is stored") from None
        except (psycopg.IntegrityError, psycopg.DataError) as error:
            name = type(error).__name__
            raise refuse("accepted_row_refused", "invalid", name) from None

    def require_written(
        self, conn: Connection, items: Sequence[Proposed], commits: Mapping[str, int],
        tenant_id: str,
    ) -> None:  # fmt: skip
        for item in items:
            ref = item.body["artifact"]
            row = conn.execute(_ONE, (item.scope_id, ref["id"], ref["version"])).fetchone()
            require(row is not None, "attachment_rows_differ", "unavailable", ref["id"])
            found = _attached(row)
            exact = plain(found.body) == plain(item.body)
            commit = found.sequence == commits.get(item.scope_id)
            require(exact and commit, "attachment_rows_differ", "unavailable", ref["id"])


def support_at(
    conn: Connection, tenant_id: str, assertions: Sequence[AcceptedAssertion], cut: Cut,
    most: int,
) -> tuple[Attached | Unread, ...]:  # fmt: skip
    """The attachments to ``assertions`` that the tenant's changes had accepted by ``cut``, in the
    order of their commits: at most ``most`` of them. One that cannot be read is among them as its
    refusal, because a reader may be told of only some."""
    named = {a.identity: a for a in assertions}
    ids, versions = [i.assertion_id for i in named], [i.version for i in named]
    values = (list(cut), list(cut.values()), ids, versions, most)
    found, groups = list[Attached | Unread](), dict[str, bool | CommitRefusal]()
    for row in conn.execute(_AT_CUT, values).fetchall():
        group = str(row[7])
        if group not in groups:
            groups[group] = _visible(conn, tenant_id, group)
        if groups[group]:
            found.append(_one(row, named, groups[group]))
    return tuple(found)


def _visible(conn: Connection, tenant_id: str, group: str) -> bool | CommitRefusal:
    """Whether the group is the tenant's, or the refusal of one whose rows are not whole."""
    try:
        return read_group(conn, tenant_id, group) is not None
    except CommitRefusal as refusal:
        return refusal


def _one(
    row: Any, named: Mapping[AssertionIdentity, AcceptedAssertion], group: bool | CommitRefusal
) -> Attached | Unread:  # fmt: skip
    try:
        if isinstance(group, CommitRefusal):
            raise group
        attached = _attached(row)
        of = named.get(AssertionIdentity(attached.assertion.id, attached.assertion.version))
        same = of is not None and (of.ref, of.scope_id) == (attached.assertion, attached.scope_id)
        require(same, "attachment_rows_differ", "unavailable", attached.ref.id)
    except CommitRefusal as refusal:
        return Unread(refusal.code, str(row[8]), str(row[0]), freeze(row[-1] or ()))
    return attached


def _attached(row: Any) -> Attached:
    """The attachment of one stored row, once its body, reference and rows agree."""
    scope, sequence, assertion_id, version, body, digest, observed, _, name, number, uses = row
    stated = VersionRef(ATTACHMENT, str(name), str(number), str(digest))
    try:
        exact = (
            isinstance(body, dict)
            and conforms(body, D202, ATTACHMENT)
            and body["artifact"] == stated.to_json()
            and owner_digest("logical-artifact/1", body).hex == digest
        )
    except (CodecError, SubjectError):
        exact = False
    require(exact, "attachment_body_differs", "unavailable", str(name))
    named, listed = body["assertion_ref"], [o["id"] for o in body["observation_refs"]]
    same = (
        "digest" in named
        and (named["id"], named["version"]) == (assertion_id, version)
        and sorted(listed) == sorted(observed)
    )
    require(same, "attachment_rows_differ", "unavailable", str(name))
    assertion = VersionRef.from_json(named)
    uses = freeze(uses or ())
    return Attached(stated, assertion, str(scope), int(sequence), freeze(body), uses)


__all__ = ["Attached", "SupportRows", "Unread", "support_at"]
