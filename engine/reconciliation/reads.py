"""The reconciliations a reader may be told of: the accepted assertions of one question, and what
they say together, at one exact cut (ADR-290).

A question is one subject, one exact predicate version and one exact valid extent. Nobody registers
a question: it exists while an accepted assertion states it. Its ``question_id`` is a digest of the
three and the tenant.

**Who may be told** (as for kept runs, ADR-281 §1). An accepted assertion is told of while the use
it was accepted under (``current_policy_binding``) is current in its scope. It is judged twice: by
the stored rows in the snapshot it comes from, and by ``released``, once everything is read, with
the current witness and a fresh clock in a transaction of its own (``last_pass``). ``answer`` then
judges what is left, when no row is locked.

* A question none of whose assertions is told is ``absent``, as one that never was; when nobody can
  judge one of them, it is ``unavailable``.
* A question of which some are told is told by those alone. For the rest it is ``unavailable`` with
  one word (``evidence_unavailable``), whether an assertion that counts is withheld, cannot be
  judged, cannot be read, is one more than ``READ_MAX`` or is in a scope that the stated cut does
  not name. A conflict among those told stays one.
* What cannot change the answer and is not told changes nothing at all: an assertion that was
  closed, an attachment, and their commits. No reason, cut or count hints at it. What a reader is
  told is therefore only what this reader may be told, and every route says so whatever it holds.
* An assertion of the same subject and predicate version over another extent counts as one of them:
  it could contradict the answer. One of another predicate version changes no answer, and is said of
  only while it is told.
* An attachment is told while its assertion is and every ``derive`` use its own change was accepted
  under stands. It never changes the state. What it cites counts for what shares an origin, until
  it is corrected. One that may be told and whose stored rows do not agree is no secret: then the
  answer says ``evidence_unavailable`` beside its state.

**The cut.** A stated cut must be coherent (D201). What was accepted or closed after it does not
count. Without one, everything accepted so far counts, and the answer names the last told commit of
each scope of the told assertions: the last commit of a scope would tell of one that is withheld.
The owners of policy and dependence are asked by the stated cut, or else for the latest state.
An observation has no knowledge sequence, so a correction counts at every cut.

Reads take no lock and change nothing; ``released`` lets the control witness lock its rows.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, UseGate
from engine.codec import VersionRef, encode
from engine.normalization import ReleaseHolds, UsesNow, Verdict, every, last_pass
from engine.semantic_acceptance import ASSERTION, AcceptedAssertion, AssertionIdentity
from engine.semantic_eligibility import ObservedControl, StoredControls
from engine.semantic_rules import freeze, plain

from .attachment_rows import Attached, Unread
from .dependence import Assignment, DependenceOwner, assigned, capture_of
from .judgement import Beside, judge
from .policy import PolicyOwner, ScopedAuthority, stated_policy
from .records import (
    Connection,
    Cut,
    Judgement,
    PredicateFacts,
    Question,
    Statement,
    refuse,
    require,
)
from .stored_questions import QuestionRecords, Row

READ_MAX: Final = 1000  # assertions of one subject and predicate, or of one list
ROWS_MAX: Final = 5000  # assertions that one pass reads, whatever it lists
OBSERVATIONS_MAX: Final = 4096  # supporting observations that one pass reads, and attached ones
UNREAD: Final = "UnreadAttachment"  # one whose own version nobody can read
ABSENT: Final = "reconciliation_absent"
UNKNOWN: Final = "reconciliation_unknown"


@dataclass(frozen=True, slots=True)
class Event:
    """One commit about the question. ``after``: the assertion or the attachment it accepted, or
    ``None`` where it closed the assertion ``before``; ``evidence``: the observations it cites."""

    at: datetime
    scope_id: str
    sequence: int
    action: str
    before: VersionRef | None
    after: VersionRef | None
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Reconciled:
    """One question at ``cut``: what holds of it (``judgement``), the assertions that count, the
    attachments that support them now, and every told commit about it."""

    question: Question
    judgement: Judgement
    cut: Cut
    assertions: tuple[VersionRef, ...]
    attachments: tuple[VersionRef, ...]
    events: tuple[Event, ...]

    @property
    def whole(self) -> bool:
        """Whether everything that could change the answer, and that may be told, was read."""
        return "evidence_unavailable" not in self.judgement.reasons


@dataclass(frozen=True, slots=True)
class Listing:
    """The questions with an assertion that may be told, among the latest ``READ_MAX`` accepted
    assertions, the latest first. ``unknown``: whether some other may be told is not known."""

    question_ids: tuple[str, ...]
    unknown: bool


@dataclass(frozen=True, slots=True)
class Support:
    """One attachment that may be told. ``captures``: what its observations go back to, or ``None``
    when one could not be read; ``corrected``: one of them was superseded."""

    attached: Attached
    captures: frozenset[str] | None
    corrected: bool


@dataclass(frozen=True, slots=True)
class Found:
    """What one read found of a question: nothing of it is told before it is ``released``."""

    question: Question
    facts: PredicateFacts
    cut: Cut = field(repr=False)  # it may name a commit that is not told
    stated: bool  # the cut is the caller's own
    policy: ScopedAuthority | str | None
    assignments: tuple[Assignment, ...] | None
    all_assigned: bool
    told: tuple[tuple[Row, Statement], ...] = field(repr=False)
    other_versions: tuple[Row, ...] = field(repr=False)
    support: tuple[Support, ...] = field(repr=False)
    unread: tuple[Unread, ...] = field(repr=False)
    times: dict[tuple[str, int], datetime] = field(repr=False)
    missing: bool  # an assertion that counts is not told
    assertion_id: str | None = None  # the assertion it was asked for by, if any

    @property
    def rows(self) -> tuple[Row, ...]:
        return (*(row for row, _ in self.told), *self.other_versions)

    def answer(self) -> Reconciled:
        """What the told assertions say together. It reads nothing."""
        mine = [(r, s) for r, s in self.told if r.question_id == self.question.question_id]
        open_ones = _with_later([s for r, s in mine if not r.closed(self.cut)], self.support)
        others = tuple(s for r, s in self.told
                       if r.question_id != self.question.question_id
                       and not r.closed(self.cut))  # fmt: skip
        named, counted = {s.ref for _, s in mine}, {s.ref for s in open_ones}
        support = [s for s in self.support if s.attached.assertion in named]
        current = [s for s in support if s.attached.assertion in counted]
        also = {
            "evidence_unavailable": bool(self.unread),
            "support_corrected": any(s.corrected for s in current),
            "dependence_not_assessed": not self.all_assigned
            or any(s.captures is None for s in current),
        }
        judgement = judge(
            self.question, open_ones, self.facts, policy=self.policy,
            assignments=self.assignments, beside=Beside(others, bool(self.other_versions)),
            missing=self.missing, also=[code for code, holds in also.items() if holds],
        )  # fmt: skip
        attached = [s.attached for s in support]
        return Reconciled(
            self.question, judgement, self._told_cut(attached),
            tuple(sorted(counted, key=lambda r: (r.id, r.version))),
            tuple(s.attached.ref for s in current if not s.corrected),
            self._events(mine, attached),
        )  # fmt: skip

    def _told_cut(self, attached: Sequence[Attached]) -> dict[str, int]:
        """The stated cut, or the last told commit, of each scope of the told assertions."""
        scopes = {row.scope_id for row, _ in self.told}
        if self.stated:
            return {scope: self.cut[scope] for scope in scopes}
        last = dict.fromkeys(scopes, 0)
        commits = [(row.scope_id, n) for row, _ in self.told
                   for n in (row.sequence, row.closed_at or 0)]  # fmt: skip
        for scope, sequence in (*commits, *((a.scope_id, a.sequence) for a in attached)):
            last[scope] = max(last[scope], sequence)
        return last

    def _events(
        self, mine: Sequence[tuple[Row, Statement]], attached: Sequence[Attached]
    ) -> tuple[Event, ...]:
        found = []
        for row, statement in mine:
            scope, ref = row.scope_id, statement.ref
            cited = tuple(dict.fromkeys(
                e["observation_ref"]["id"] for e in statement.body["support"]
            ))  # fmt: skip
            found.append(self._event(scope, row.sequence, "assertion accepted", None, ref, cited))
            if row.closed(self.cut) and row.closed_at is not None:
                closed = f"assertion closed: {row.cause}"
                found.append(self._event(scope, row.closed_at, closed, ref, None))
        for a in attached:
            found.append(self._event(a.scope_id, a.sequence, "support attached", None, a.ref,
                                     a.observations))  # fmt: skip
        return tuple(sorted(found, key=_when))

    def _event(
        self, scope: str, sequence: int, action: str, before: VersionRef | None,
        after: VersionRef | None, evidence: tuple[str, ...] = (),
    ) -> Event:  # fmt: skip
        at = self.times[scope, sequence]
        return Event(at, scope, sequence, action, before, after, evidence)


def _with_later(
    statements: Sequence[Statement], support: Sequence[Support]
) -> list[Statement]:  # fmt: skip
    """``statements``, each with the captures of the support attached to it that still counts."""
    later: dict[VersionRef, set[str]] = {}
    for s in support:
        if not s.corrected:
            later.setdefault(s.attached.assertion, set()).update(s.captures or ())
    return [replace(s, later=frozenset(later.get(s.ref, ()))) for s in statements]


def _when(event: Event) -> tuple[Any, ...]:
    named = event.after or event.before
    assert named is not None
    return event.at, event.scope_id, event.sequence, event.action, named.id, named.version


@dataclass(frozen=True, slots=True)
class AcceptedQuestions:
    """The reader (module docstring). Without ``dependence`` or ``policies`` nobody assessed the
    dependence and the default policy holds."""

    records: QuestionRecords
    use: UseGate | None
    controls: StoredControls
    holds: ReleaseHolds | None
    dependence: DependenceOwner | None = None
    policies: PolicyOwner | None = None

    def reading(self, conn: Connection, tenant_id: str, now: datetime) -> Reading:
        """One read-only pass over the store at ``now``, by the stored rows alone."""
        return Reading(self, conn, tenant_id, self._uses(conn, tenant_id, now, False))

    def released(
        self, conn: Connection, tenant_id: str, found: Sequence[Found],
        clock: Callable[[Connection], datetime],
    ) -> tuple[tuple[Found | CommitRefusal, ...], datetime]:  # fmt: skip
        """What of each of ``found`` may be told now, or the refusal of one that may not, and the
        moment its uses were judged at. A deadlock or a serialization failure stays itself: the
        caller judges all of it again."""
        scopes: dict[str, ObservedControl | None] = {}

        def uses() -> UsesNow:
            return self._uses(conn, tenant_id, clock(conn), True, scopes)

        last = _Verdicts(last_pass(uses, (row.scope_id for f in found for row in f.rows)))
        return tuple(_still(last, f) for f in found), last.uses.now

    def _uses(
        self, conn: Connection, tenant_id: str, now: datetime, witnessed: bool,
        scopes: dict[str, ObservedControl | None] | None = None,
    ) -> UsesNow:  # fmt: skip
        shared = {} if scopes is None else scopes
        return UsesNow(self.use, self.controls, self.holds, conn, tenant_id, now, witnessed, shared)


class _Verdicts:
    """One pass of judgements, each assertion judged once."""

    def __init__(self, uses: UsesNow) -> None:
        self.uses = uses
        self._of: dict[AssertionIdentity, Verdict] = {}

    def stands(self, row: Row) -> Verdict:
        if row.identity not in self._of:
            node = (ASSERTION, row.identity.assertion_id, row.identity.version)
            self._of[row.identity] = self.uses.stands(row.use, [row.scope_id], node)
        return self._of[row.identity]

    def told(self, attached: Attached | Unread) -> bool:
        """Whether each use that the attachment was accepted under stands."""
        if isinstance(attached, Unread):
            node = (UNREAD, attached.name, "")
        else:
            node = (attached.ref.kind, attached.ref.id, attached.ref.version)
        verdicts = [self.uses.stands(use, [attached.scope_id], node) for use in attached.uses]
        return every(verdicts) is True


class Reading:
    """What one snapshot holds, everything in it read once. It reads at most ``ROWS_MAX`` assertions
    in all: a question it did not come to is unknown, not absent."""

    def __init__(
        self, reader: AcceptedQuestions, conn: Connection, tenant_id: str, uses: UsesNow
    ) -> None:
        self.reader, self.records = reader, reader.records
        self.conn, self.tenant_id = conn, tenant_id
        self._verdicts = _Verdicts(uses)
        self._stands = self._verdicts.stands
        self.left = ROWS_MAX
        self._questions: dict[str, Question] = {}
        self._rows: dict[bytes, tuple[list[Row], bool]] = {}
        self._groups: dict[str, dict[AssertionIdentity, AcceptedAssertion]] = {}
        self._statements: dict[AssertionIdentity, Statement] = {}
        self._observations: dict[str, Mapping[str, Any] | None] = {}
        # apart: what is attached never takes the place of what an assertion itself rests on
        self._attached: dict[str, Mapping[str, Any] | None] = {}

    def listing(self, only: str | None = None) -> Listing:
        """``only``: the ID of a question, or of a subject, a predicate or an assertion."""
        told, unknown, closed = dict[str, None](), False, set[str]()
        for row in self._known(self.records.listed(self.conn, self.tenant_id, only, READ_MAX)):
            verdict = self._stands(row)
            if verdict:
                told[row.question_id] = None
            if verdict is None and row.closed_at is not None:
                closed.add(row.question_id)
            unknown = unknown or (verdict is None and row.closed_at is None)
        # a closed one is of no account beside one that is told, as in ``read``
        return Listing(tuple(told), unknown or not closed <= told.keys())

    def about(self, assertion_id: str) -> Found:
        """The question that the accepted assertion ``assertion_id`` states."""
        rows = self._known(self.records.versions(self.conn, self.tenant_id, assertion_id, READ_MAX))
        verdicts = [self._stands(row) for row in rows]
        _require_told(verdicts)
        questions = {r.question_id for r, told in zip(rows, verdicts, strict=True) if told}
        require(len(questions) == 1, "assertion_questions_differ", "conflict")
        found = self.read(questions.pop())
        read = {row.identity.assertion_id for row, _ in found.told}
        require(assertion_id in read, UNKNOWN, "unavailable")
        return replace(found, assertion_id=assertion_id)

    def read(self, question_id: str, cut: Cut | None = None) -> Found:
        """What is accepted about the question. Refused unless some assertion of it is told."""
        conn, tenant_id = self.conn, self.tenant_id
        coherent = True if cut is None else self.records.coherent(conn, cut)
        require(coherent is not None, "knowledge_vector_unavailable", "unavailable")
        require(coherent is True, "inconsistent_knowledge_vector", "invalid")
        question = self._questions.get(question_id) or self.records.question(
            conn, tenant_id, question_id
        )
        if question is None:
            raise refuse(ABSENT, "absent")
        rows, beyond = self._beside(question, cut)
        version = question.predicate["version"]
        same = [r for r in rows if r.predicate_version == version]
        # nobody can say whether the caller's cut has an assertion of a scope that it does not name
        named = {r.scope_id for r in rows} if cut is None else set(cut)
        read = [(r, self._accepted(r) if r.scope_id in named else None) for r in same]
        told = tuple((r, self._statement(a)) for r, a in read if a is not None)
        mine = [a for r, a in read if a is not None and r.question_id == question_id]
        lost = [r for r, a in read if a is None]
        withheld = [r for r in lost if r.question_id == question_id]
        if not mine:  # one that may be told and could not be read is unknown
            verdicts = [None if self._stands(r) else self._stands(r) for r in withheld]
            _require_told([*verdicts, None] if beyond else verdicts)
        facts = self.records.facts(conn, question)
        if facts is None:
            raise refuse(UNKNOWN, "unavailable", "the predicate or the subject is not registered")
        at = self.records.high_water(conn, {r.scope_id for r in same}) if cut is None else cut
        support, unread = self._support(mine, at)
        # the owners get the caller's cut or none: ``at`` may name a scope only a withheld row has
        counted = [s for r, s in told if r.question_id == question_id and not r.closed(at)]
        assignments, all_assigned = assigned(
            self.reader.dependence, conn, tenant_id, _with_later(counted, support), cut
        )
        found = Found(
            question=question, facts=facts, cut=dict(at), stated=cut is not None,
            policy=stated_policy(self.reader.policies, conn, tenant_id, question, cut),
            assignments=assignments, all_assigned=all_assigned, told=told,
            other_versions=tuple(
                r for r in rows
                if r.predicate_version != version and r.scope_id in named and self._stands(r)
            ),
            support=support, unread=unread, times={},
            missing=beyond or any(not r.closed(at) for r in lost),
        )  # fmt: skip
        return replace(found, times=self.records.times(conn, _commits(found)))

    def _known(self, rows: Sequence[Row]) -> Sequence[Row]:
        """``rows``, whose questions need not be looked up again."""
        self._questions |= {row.question_id: row.question for row in rows}
        return rows

    def _beside(self, question: Question, cut: Cut | None) -> tuple[list[Row], bool]:
        """The rows of the question's subject and predicate, and whether there are more."""
        key = encode([plain(question.subject), question.predicate["id"],
                      None if cut is None else dict(cut)])  # fmt: skip
        if key not in self._rows:
            require(self.left > 0, UNKNOWN, "unavailable")
            rows = self.records.beside(self.conn, self.tenant_id, question, cut, READ_MAX + 1)
            self.left -= len(rows)
            self._rows[key] = list(rows[:READ_MAX]), len(rows) > READ_MAX
        return self._rows[key]

    def _accepted(self, row: Row) -> AcceptedAssertion | None:
        """The row's assertion out of its group, read complete, if it may be told. ``None``: it may
        not, or it could not be read."""
        if not self._stands(row):
            return None
        if row.group_id not in self._groups:
            try:
                group = self.records.group(self.conn, self.tenant_id, row.group_id)
            except CommitRefusal:
                group = ()
            self._groups[row.group_id] = {a.identity: a for a in group}
        return self._groups[row.group_id].get(row.identity)

    def _support(
        self, assertions: Sequence[AcceptedAssertion], cut: Cut
    ) -> tuple[tuple[Support, ...], tuple[Unread, ...]]:
        """The first ``READ_MAX`` attachments that count by the cut, those that may be told."""
        conn, tenant_id = self.conn, self.tenant_id
        found = self.records.attached(conn, tenant_id, assertions, cut, READ_MAX)
        told = [a for a in found if self._verdicts.told(a)]
        attached = [a for a in told if isinstance(a, Attached)]
        names = dict.fromkeys(o for a in attached for o in a.observations)
        corrected = self.records.corrected(conn, tenant_id, list(names))
        for name in names:
            self._read(name, self._attached)
        support = []
        for a in attached:
            read = [self._attached.get(name) for name in a.observations]
            captures = [None if o is None else capture_of(o) for o in read]
            whole = None if None in captures else frozenset(c for c in captures if c is not None)
            support.append(Support(a, whole, bool(corrected & set(a.observations))))
        return tuple(support), tuple(a for a in told if isinstance(a, Unread))

    def _statement(self, accepted: AcceptedAssertion) -> Statement:
        if accepted.identity not in self._statements:
            self._statements[accepted.identity] = self._read_statement(accepted)
        return self._statements[accepted.identity]

    def _read_statement(self, accepted: AcceptedAssertion) -> Statement:
        body = accepted.envelope()["proposal"]
        cited = list(dict.fromkeys(e["observation_ref"]["id"] for e in body["support"]))
        read = {name: self._read(name, self._observations) for name in cited}
        known = {name: o for name, o in read.items() if o is not None}
        whole = bool(known) and len(known) == len(read)
        origins = {name: capture_of(o) for name, o in known.items()}
        return Statement(
            accepted.ref, accepted.scope_id, accepted.sequence, freeze(body),
            origins=origins if whole else None,
            resources=frozenset(o["resource_ref"]["id"] for o in known.values()) if whole else None,
            corrected=bool(self.records.corrected(self.conn, self.tenant_id, cited)),
        )  # fmt: skip

    def _read(
        self, name: str, among: dict[str, Mapping[str, Any] | None]
    ) -> Mapping[str, Any] | None:
        if name not in among and len(among) < OBSERVATIONS_MAX:
            among[name] = self.records.observation(self.conn, self.tenant_id, name)
        return among.get(name)


def _still(uses: _Verdicts, found: Found) -> Found | CommitRefusal:
    question_id = found.question.question_id
    verdicts = [uses.stands(row) for row, _ in found.told]
    told = tuple(t for t, stands in zip(found.told, verdicts, strict=True) if stands)
    lost = [row for (row, _), v in zip(found.told, verdicts, strict=True) if not v]
    mine = [v for (row, _), v in zip(found.told, verdicts, strict=True)
            if row.question_id == question_id
            and found.assertion_id in (None, row.identity.assertion_id)]  # fmt: skip
    others = tuple(r for r in found.other_versions if uses.stands(r))
    try:
        _require_told(mine)
    except CommitRefusal as refusal:
        return refusal
    return replace(
        found, told=told, other_versions=others,
        support=tuple(s for s in found.support if uses.told(s.attached)),
        unread=tuple(u for u in found.unread if uses.told(u)),
        missing=found.missing or any(not row.closed(found.cut) for row in lost),
    )  # fmt: skip


def _require_told(verdicts: Iterable[Verdict]) -> None:
    """At least one of a question's assertions may be told."""
    judged = list(verdicts)
    if not any(judged):
        unknown = None in judged
        raise refuse(UNKNOWN, "unavailable") if unknown else refuse(ABSENT, "absent")


def _commits(found: Found) -> set[tuple[str, int]]:
    """Every commit that ``found`` tells of."""
    cuts = {(row.scope_id, n) for row, _ in found.told for n in (row.sequence, row.closed_at) if n}
    return cuts | {(s.attached.scope_id, s.attached.sequence) for s in found.support}


__all__ = [
    "ABSENT",
    "READ_MAX",
    "UNKNOWN",
    "AcceptedQuestions",
    "Event",
    "Found",
    "Listing",
    "Reading",
    "Reconciled",
]
