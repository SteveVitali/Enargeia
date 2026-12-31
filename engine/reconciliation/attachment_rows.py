"""The rows of accepted support attachments: ``engine_p2.support_attachment`` and
``engine_p2.support_observation``, beside the attachment's own accepted artifact.

``SupportRows`` writes them inside the one semantic acceptance act and compares them afterwards.
``support_at`` reads the attachments of accepted assertions that were accepted by a cut. Either way
the body, its reference and the rows must agree member by member, or there is no answer: a row that
is missing or was changed is never read around.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    ChangeProposal,
    accept_artifact,
    conforms,
    read_group,
    store_artifact,
)
from engine.codec import CodecError, SubjectError, VersionRef, owner_digest
from engine.schemas import D202
from engine.semantic_acceptance import AcceptedAssertion, Proposed, stated_retention
from engine.semantic_rules import freeze, plain

from .attachments import CATEGORY, attached_assertion
from .records import ATTACHMENT, Connection, Cut, Doc, refuse, require

PRODUCER: Final = "engine.reconciliation"
_STORED: Final = (
    b"SELECT s.scope_id, s.knowledge_sequence, s.assertion_id, s.assertion_version, a.body,"
    b" a.digest, ARRAY(SELECT o.observation_id::text FROM engine_p2.support_observation o"
    b" WHERE o.scope_id = s.scope_id AND o.attachment_id = s.attachment_id"
    b" AND o.version = s.version), m.group_id, s.attachment_id, s.version,"
    b" (SELECT jsonb_path_query_array(c.proposal_body, '$.attempt.participants[*]"
    b' ? (@.scope_id == $scope).current_policy_bindings[*] ? (@.gate_act == "derive")\','
    b" jsonb_build_object('scope', s.scope_id)) FROM engine_p2.change_set c"
    b" WHERE c.group_id = m.group_id AND c.scope_id = s.scope_id)"
    b" FROM engine_p2.support_attachment s"
    b" JOIN engine_p2.artifact_version a ON a.scope_id = s.scope_id AND a.kind = s.kind"
    b" AND a.artifact_id = s.attachment_id AND a.version = s.version"
    b" JOIN engine_p2.commit_group_member m ON m.scope_id = s.scope_id"
    b" AND m.knowledge_sequence = s.knowledge_sequence"
)
_ONE: Final = _STORED + b" WHERE s.scope_id = %s AND s.attachment_id = %s AND s.version = %s"
_AT_CUT: Final = _STORED + (
    b" JOIN unnest(%s::text[], %s::bigint[]) c (scope_id, cut) ON c.scope_id = s.scope_id"
    b" AND s.knowledge_sequence <= c.cut WHERE s.assertion_id = ANY(%s)"
    b' ORDER BY s.scope_id COLLATE "C", s.knowledge_sequence, s.attachment_id COLLATE "C",'
    b' s.version COLLATE "C" LIMIT %s'
)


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
                b" observation_id) SELECT %s, %s, %s, unnest(%s::text[])",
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
) -> tuple[Attached, ...]:  # fmt: skip
    """The attachments to ``assertions`` that the tenant's changes had accepted by ``cut``, in the
    order of their commits: at most ``most`` rows are read, so ask for one more than may count."""
    by_id = {a.identity.assertion_id: a for a in assertions}
    values = (list(cut), list(cut.values()), list(by_id), most)
    found, visible = [], dict[str, bool]()
    for row in conn.execute(_AT_CUT, values).fetchall():
        group = str(row[7])
        if group not in visible:
            visible[group] = read_group(conn, tenant_id, group) is not None
        if visible[group]:
            attached = _attached(row)
            assertion = by_id[attached.assertion.id]
            same = (attached.assertion, attached.scope_id) == (assertion.ref, assertion.scope_id)
            require(same, "attachment_rows_differ", "unavailable", attached.ref.id)
            found.append(attached)
    return tuple(found)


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


__all__ = ["Attached", "SupportRows", "support_at"]
