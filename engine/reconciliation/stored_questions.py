"""The stored rows behind the questions of accepted assertions, for ``reads``.

A question's ID is computed by the database, from the exact stored subject, predicate and extent and
the tenant: every row can be compared with it, and nothing else keeps it. It is an opaque name and
no D201 digest. ``assertion_version`` has no index by subject, predicate or question, so each of
these queries reads the table (D-RES01C-3).

Every row is the tenant's by the kernel's one rule (``visible_group``). A row is found by what it
says itself: an assertion whose row was deleted is not missed here, only by a read of its group.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.canonical_commits import validate_vector, visible_group
from engine.codec import encode
from engine.native_acceptance import read_corrections, read_observation
from engine.semantic_acceptance import AcceptedAssertion, AssertionIdentity, read_accepted
from engine.semantic_rules import freeze, plain

from .attachment_rows import Attached, Unread, support_at
from .records import Connection, Cut, Doc, PredicateFacts, Question

_QUESTION: Final = (
    "encode(sha256(convert_to(jsonb_build_array(%(tenant)s::text, v.proposal_body->'subject',"
    " v.proposal_body->'predicate', v.proposal_body->'valid_extent')::text, 'UTF8')), 'hex')"
)
_FROM: Final = (
    " FROM engine_p2.assertion_version v JOIN engine_p2.commit_group_member n"
    " ON n.scope_id = v.scope_id AND n.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = n.group_id"
    " LEFT JOIN engine_p2.assertion_closure c"
    " ON c.assertion_id = v.assertion_id AND c.version = v.version"
    " WHERE " + visible_group("%(tenant)s") + " AND "
)
_ROWS: Final = (
    f"SELECT {_QUESTION}, v.assertion_id, v.version, v.scope_id, v.known_from, g.group_id,"
    " v.proposal_body->'current_policy_binding', c.known_to, c.cause, v.proposal_body->'subject',"
    " v.proposal_body->'predicate', v.proposal_body->'valid_extent'" + _FROM
)
_LATEST: Final = (
    ' ORDER BY g.accepted_at DESC, v.scope_id COLLATE "C", v.known_from DESC,'
    ' v.assertion_id COLLATE "C", v.version COLLATE "C" LIMIT %(most)s'
)
_LISTED: Final = (
    _ROWS + "(%(only)s::text IS NULL OR %(only)s IN (v.source_record_id, v.entity_id,"
    f" v.predicate_id, v.assertion_id, {_QUESTION}))" + _LATEST
).encode()
_STATED: Final = (
    "SELECT v.proposal_body->'subject', v.proposal_body->'predicate',"
    " v.proposal_body->'valid_extent'" + _FROM + _QUESTION + " = %(question)s LIMIT 1"
).encode()
_BESIDE: Final = (
    _ROWS + "v.predicate_id = %(predicate)s AND v.proposal_body->'subject' = %(subject)s::jsonb"
    " AND coalesce(v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint, true)"
    + _LATEST
).encode()  # fmt: skip
_NAMED: Final = (_ROWS + "v.assertion_id = %(assertion)s" + _LATEST).encode()
_FACTS: Final = (
    b"SELECT p.multiplicity, p.relation_semantics, coalesce(s.registered_type, e.type_id)"
    b" FROM engine_p2.predicate_revision p"
    b" LEFT JOIN engine_p2.source_subject s ON %(kind)s = 'source_record'"
    b" AND s.source_record_id = %(subject)s"
    b" LEFT JOIN engine_p2.entity_anchor e ON %(kind)s = 'entity' AND e.entity_id = %(subject)s"
    b" WHERE p.predicate_id = %(predicate)s AND p.version = %(version)s"
)


@dataclass(frozen=True, slots=True)
class Row:
    """One accepted assertion as a read finds it, before its group is read whole."""

    question: Question
    identity: AssertionIdentity
    scope_id: str
    sequence: int
    group_id: str
    use: Doc = field(repr=False)
    closed_at: int | None
    cause: str | None

    @property
    def question_id(self) -> str:
        return self.question.question_id

    @property
    def predicate_version(self) -> str:
        return str(self.question.predicate["version"])

    def closed(self, cut: Cut) -> bool:
        return self.closed_at is not None and self.closed_at <= cut.get(self.scope_id, 0)


class QuestionRecords(Protocol):
    """What ``reads`` needs of the store. A list of rows has at most ``most``, the latest first."""

    def listed(
        self, conn: Connection, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Row]:
        """The tenant's assertions; ``only``: of this question, subject, predicate or ID."""
        ...

    def versions(
        self, conn: Connection, tenant_id: str, assertion_id: str, most: int
    ) -> Sequence[Row]: ...

    def question(self, conn: Connection, tenant_id: str, question_id: str) -> Question | None: ...

    def beside(
        self, conn: Connection, tenant_id: str, question: Question, cut: Cut | None, most: int
    ) -> Sequence[Row]:
        """The assertions of the question's subject and predicate, of any version and extent, that
        were accepted by the cut, and every one of a scope that the cut does not name."""
        ...

    def facts(self, conn: Connection, question: Question) -> PredicateFacts | None: ...

    def group(self, conn: Connection, tenant_id: str, group_id: str) -> Sequence[AcceptedAssertion]:
        """The assertions of one accepted group, complete, or a ``CommitRefusal``."""
        ...

    def observation(
        self, conn: Connection, tenant_id: str, observation_id: str
    ) -> Mapping[str, Any] | None: ...

    def corrected(
        self, conn: Connection, tenant_id: str, observation_ids: Sequence[str]
    ) -> set[str]:
        """Those of ``observation_ids`` that were superseded."""
        ...

    def attached(
        self, conn: Connection, tenant_id: str, assertions: Sequence[AcceptedAssertion], cut: Cut,
        most: int,
    ) -> tuple[Attached | Unread, ...]: ...  # fmt: skip

    def coherent(self, conn: Connection, cut: Cut) -> bool | None:
        """Whether D201 lets anybody read at ``cut``; ``None``: a commit's requirements are gone."""
        ...

    def high_water(self, conn: Connection, scope_ids: Iterable[str]) -> dict[str, int]: ...

    def times(
        self, conn: Connection, cuts: Iterable[tuple[str, int]]
    ) -> dict[tuple[str, int], datetime]:
        """When each commit was accepted."""
        ...


@dataclass(frozen=True, slots=True)
class StoredQuestions:
    """``QuestionRecords`` over the accepted rows and the readers of their owners."""

    def listed(
        self, conn: Connection, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Row]:
        return _rows(conn, _LISTED, tenant=tenant_id, only=only, most=most)

    def versions(
        self, conn: Connection, tenant_id: str, assertion_id: str, most: int
    ) -> Sequence[Row]:
        return _rows(conn, _NAMED, tenant=tenant_id, assertion=assertion_id, most=most)

    def question(self, conn: Connection, tenant_id: str, question_id: str) -> Question | None:
        row = conn.execute(_STATED, {"tenant": tenant_id, "question": question_id}).fetchone()
        return None if row is None else Question(question_id, *(freeze(part) for part in row))

    def beside(
        self, conn: Connection, tenant_id: str, question: Question, cut: Cut | None, most: int
    ) -> Sequence[Row]:
        return _rows(
            conn, _BESIDE, tenant=tenant_id, predicate=question.predicate["id"], most=most,
            subject=encode(plain(question.subject)).decode(),
            cut=None if cut is None else encode(dict(cut)).decode(),
        )  # fmt: skip

    def facts(self, conn: Connection, question: Question) -> PredicateFacts | None:
        subject, predicate = question.subject, question.predicate
        values = {"kind": subject["kind"], "subject": subject["id"],
                  "predicate": predicate["id"], "version": predicate["version"]}  # fmt: skip
        row = conn.execute(_FACTS, values).fetchone()
        return None if row is None or None in row else PredicateFacts(*row)

    def group(self, conn: Connection, tenant_id: str, group_id: str) -> Sequence[AcceptedAssertion]:
        return read_accepted(conn, tenant_id, group_id) or ()

    def observation(
        self, conn: Connection, tenant_id: str, observation_id: str
    ) -> Mapping[str, Any] | None:
        found = read_observation(conn, tenant_id, observation_id)
        return None if found is None else found[1]

    def corrected(
        self, conn: Connection, tenant_id: str, observation_ids: Sequence[str]
    ) -> set[str]:
        found = read_corrections(conn, tenant_id, observation_ids) if observation_ids else ()
        return {corrected for _, corrected in found} & set(observation_ids)

    def attached(
        self, conn: Connection, tenant_id: str, assertions: Sequence[AcceptedAssertion], cut: Cut,
        most: int,
    ) -> tuple[Attached | Unread, ...]:  # fmt: skip
        return support_at(conn, tenant_id, assertions, cut, most)

    def coherent(self, conn: Connection, cut: Cut) -> bool | None:
        result = validate_vector(conn, sorted(cut.items())).result
        return None if result == "unavailable" else result == "coherent"

    def high_water(self, conn: Connection, scope_ids: Iterable[str]) -> dict[str, int]:
        rows = conn.execute(
            b"SELECT scope_id, knowledge_high_water FROM g2_contract.control_scope"
            b" WHERE scope_id = ANY(%s)",
            (sorted(scope_ids),),
        ).fetchall()
        return {str(scope): int(sequence) for scope, sequence in rows}

    def times(
        self, conn: Connection, cuts: Iterable[tuple[str, int]]
    ) -> dict[tuple[str, int], datetime]:
        asked = sorted(cuts)
        rows = conn.execute(
            b"SELECT p.scope_id, p.sequence, p.committed_at FROM g2_contract.commit_point p"
            b" JOIN unnest(%s::text[], %s::bigint[]) w (scope_id, sequence)"
            b" ON w.scope_id = p.scope_id AND w.sequence = p.sequence",
            ([scope for scope, _ in asked], [sequence for _, sequence in asked]),
        ).fetchall()
        return {(str(scope), int(sequence)): at for scope, sequence, at in rows}


def _rows(conn: Connection, query: bytes, **values: Any) -> list[Row]:
    return [
        Row(
            Question(str(r[0]), *(freeze(part) for part in r[9:])),
            AssertionIdentity(str(r[1]), str(r[2])), str(r[3]), int(r[4]), str(r[5]), r[6],
            None if r[7] is None else int(r[7]), r[8],
        )
        for r in conn.execute(query, values).fetchall()
    ]  # fmt: skip


__all__ = ["QuestionRecords", "Row", "StoredQuestions"]
