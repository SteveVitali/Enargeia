"""Exact reading of one scope's sealed segments at one cut (ADR-335, ADR-338).

An answer is given only if the scope's sets cover every commit up to the cut, control says now that
the scope may be read, and every file that the answer needs is there with its recorded octets. Then
a sorted index file says whether a key is there, and the record is read at the address that the
index names and compared with its hash, its key and its own digests. ``None`` means that there is no
such record at the cut. Whatever is not known is refused; it is never told as "none", and nothing
else is read instead: not the rows, not another set, not an older copy. One file that the database
says is not to be read closes its whole set, and every cut that the set covers: a key that is there
and one that is not are answered alike (ADR-340 §7).

These files are a second representation of rows that stay the authority (``authority``). What is
read here says so, and has another type than an accepted row has, so the two are not one list. The
use of a record is its caller's to ask for: nothing here has judged who may be told of it.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, CurrentGates
from engine.causal_lineage import (
    ASSERTION,
    CODEC,
    Edge,
    IndexCoverage,
    Node,
    as_stored,
    edges_checksum,
)
from engine.codec import CodecError, encode, owner_digest, parse
from engine.schemas import InstanceError, json_instance
from engine.semantic_acceptance import AssertionIdentity, semantic_digest

from .accepted import Bounds, Connection
from .authority import ROWS
from .content import CLOSURE, ENTITY, Key
from .current import require_open
from .files import SegmentDamaged, SegmentFile
from .layouts import KEY_INDEX, LAYOUTS, REVERSE_INDEX, Row
from .sealing import open_segment
from .sets import SegmentSet, read_sets
from .stores import SegmentStore, StoreCalls, Traffic
from .validation import entry_names

RECORD_PROFILE: Final = "accepted-assertion-record/1"


@dataclass(frozen=True, slots=True)
class Closure:
    known_to: int
    cause: str
    decision_ref: str


@dataclass(frozen=True, slots=True)
class SegmentAssertion:
    """One accepted assertion as its segment has it. ``closure``: what had closed it by the cut.
    ``authority``: where the one that counts is."""

    identity: AssertionIdentity
    scope_id: str
    known_from: int
    closure: Closure | None
    set_id: str
    _envelope: bytes = field(repr=False)
    authority: str = ROWS

    def envelope(self) -> dict[str, Any]:
        """A private copy of the D201 ``AcceptedAssertionEnvelope``, its numbers exact."""
        return dict(json_instance(parse(self._envelope)))


@dataclass(frozen=True, slots=True)
class SegmentEntity:
    """One entity anchor as its segment has it."""

    entity_id: str
    scope_id: str
    known_from: int
    type_id: str
    type_version: str
    identity_scope: str
    evidence_basis: str
    set_id: str
    authority: str = ROWS


@dataclass(frozen=True, slots=True)
class _View:
    """The sets that cover the cut, their files read at most once each."""

    scope_id: str
    cut: int
    sets: Sequence[SegmentSet]
    open: Callable[[SegmentSet, str], SegmentFile]
    files: dict[tuple[str, str], SegmentFile] = field(default_factory=dict)
    indexes: dict[tuple[str, str], tuple[Row, ...]] = field(default_factory=dict)
    groups: dict[tuple[str, str, int], list[Row]] = field(default_factory=dict)

    def file(self, one: SegmentSet, kind: str) -> SegmentFile:
        name = (one.set_id, kind)
        if name not in self.files:
            self.files[name] = self.open(one, kind)
        return self.files[name]

    def index(self, one: SegmentSet, kind: str) -> tuple[Row, ...]:
        """The rows of an index, in strictly ascending order: what is not found in them is not
        there."""
        name = (one.set_id, kind)
        if name not in self.indexes:
            rows, key_of = self.file(one, kind).rows(), LAYOUTS[kind].key_of
            if any(a >= b for a, b in pairwise(map(key_of, rows))):
                raise SegmentDamaged(kind)
            self.indexes[name] = rows
        return self.indexes[name]

    def record(self, one: SegmentSet, index: str, row: Row) -> dict[str, Any]:
        """The record at the address of an index entry, which is the one that the entry names."""
        entry = LAYOUTS[index].named(row)
        kind = next((s.kind for s in one.segments.values()
                     if s.segment_id == entry["segment_id"]), None)  # fmt: skip
        if kind is None:
            raise SegmentDamaged(index)
        group = (one.set_id, kind, entry["row_group"])
        if group not in self.groups:
            self.groups[group] = self.file(one, kind).row_group(entry["row_group"])
        rows, at = self.groups[group], entry["row"]
        if not 0 <= at < len(rows) or not entry_names(index, entry, kind, rows[at]):
            raise SegmentDamaged(kind)
        return LAYOUTS[kind].named(rows[at])

    def find(self, key: Key) -> tuple[SegmentSet, dict[str, Any]] | None:
        """The one record of the key that was known by the cut. Every set that covers the cut is
        asked; the same key in two of them is no answer."""
        layout, found = LAYOUTS[KEY_INDEX], []
        for one in self.sets:
            rows = self.index(one, KEY_INDEX)
            at = bisect_left(rows, key, key=layout.key_of)
            if at == len(rows) or layout.key_of(rows[at]) != key:
                continue
            if layout.named(rows[at])["known_from"] <= self.cut:
                found.append((one, self.record(one, KEY_INDEX, rows[at])))
        if len(found) > 1:
            raise CommitRefusal("segment_records_differ", "unavailable", key[1])
        return found[0] if found else None


@dataclass(frozen=True, slots=True)
class SegmentReader:
    """``seconds``: how long one question may wait for the store. ``traffic``, in each question:
    where to count what was asked of it, also if the question is refused."""

    store: SegmentStore
    gates: CurrentGates
    bounds: Bounds = field(default_factory=Bounds)
    seconds: float = 30.0

    def assertions(
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int,
        identities: Sequence[AssertionIdentity], traffic: Traffic | None = None,
    ) -> dict[AssertionIdentity, SegmentAssertion | None]:  # fmt: skip
        """Each of the assertions as it was known at the cut."""

        def read(view: _View) -> dict[AssertionIdentity, SegmentAssertion | None]:
            return {name: _assertion(view, name) for name in identities}

        return self._at(conn, tenant_id, scope_id, cut, read, traffic)

    def entities(
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int, names: Sequence[str],
        traffic: Traffic | None = None,
    ) -> dict[str, SegmentEntity | None]:  # fmt: skip
        def read(view: _View) -> dict[str, SegmentEntity | None]:
            found: dict[str, SegmentEntity | None] = {}
            for name in names:
                held = view.find((ENTITY, name, ""))
                found[name] = None if held is None else SegmentEntity(
                    scope_id=scope_id, set_id=held[0].set_id, **held[1]
                )  # fmt: skip
            return found

        return self._at(conn, tenant_id, scope_id, cut, read, traffic)

    def resting_on(
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int, parents: Sequence[Node],
        traffic: Traffic | None = None,
    ) -> dict[Node, tuple[Edge, ...]]:  # fmt: skip
        """What of this scope rests on each of the parents, by the exact reverse index. A source
        record has two kinds by which it is named, and either finds both."""

        def read(view: _View) -> dict[Node, tuple[Edge, ...]]:
            return {parent: tuple(sorted(_edges(view, as_stored(parent)))) for parent in parents}

        return self._at(conn, tenant_id, scope_id, cut, read, traffic)

    def index_coverage(
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int,
        traffic: Traffic | None = None,
    ) -> IndexCoverage:  # fmt: skip
        """What the reverse index of the scope covers at the cut, in the terms by which the lineage
        owner believes one (``proof_problems``, ``checksum_problem``)."""

        def read(view: _View) -> IndexCoverage:
            edges = list(_edges(view, None))
            return IndexCoverage(
                view.sets[-1].manifest, frozenset({scope_id}), {scope_id: cut}, CODEC, True,
                edges_checksum(edges),
            )  # fmt: skip

        return self._at(conn, tenant_id, scope_id, cut, read, traffic)

    def _at[Answer](
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int,
        read: Callable[[_View], Answer], traffic: Traffic | None,
    ) -> Answer:  # fmt: skip
        """``read`` over the sets that cover the cut. Control is asked before a file is opened and
        again before anything is told: a barrier may have come while the store was read."""
        if type(cut) is not int or cut < 1:
            raise CommitRefusal("segment_range_invalid", "invalid", scope_id)
        before, _ = require_open(conn, self.gates, tenant_id, scope_id)
        sets = self._covering(conn, tenant_id, scope_id, cut)
        calls = StoreCalls(self.store, self.seconds, Traffic() if traffic is None else traffic)
        found = read(_View(
            scope_id, cut, sets, lambda one, kind: open_segment(calls, one, kind, self.bounds)
        ))  # fmt: skip
        after, _ = require_open(conn, self.gates, tenant_id, scope_id)
        if after != before or self._covering(conn, tenant_id, scope_id, cut) != sets:
            raise CommitRefusal("segment_view_moved", "stale", scope_id)
        return found

    def _covering(
        self, conn: Connection, tenant_id: str, scope_id: str, cut: int
    ) -> tuple[SegmentSet, ...]:
        sets = read_sets(conn, tenant_id, scope_id, self.bounds.sets)
        if not sets or sets[-1].asked.upto < cut:
            raise CommitRefusal("segment_coverage_incomplete", "unavailable", scope_id)
        covering = tuple(one for one in sets if one.asked.after < cut)
        for one in covering:
            for file in one.segments.values():
                if not file.available or file.store_id != self.store.store_id:
                    raise CommitRefusal("segment_object_unavailable", "unavailable", scope_id)
        return covering


def _assertion(view: _View, name: AssertionIdentity) -> SegmentAssertion | None:
    held = view.find((ASSERTION, name.assertion_id, name.version))
    if held is None:
        return None
    one, row = held
    _require_exact(view, name, row)
    closed = view.find((CLOSURE, name.assertion_id, name.version))
    closure = None
    if closed is not None:
        if closed[1]["known_from"] != row["known_from"]:
            raise SegmentDamaged(name.assertion_id)
        closure = Closure(closed[1]["known_to"], closed[1]["cause"], closed[1]["decision_ref"])
    return SegmentAssertion(
        name, view.scope_id, row["known_from"], closure, one.set_id, row["envelope"]
    )


def _require_exact(view: _View, name: AssertionIdentity, row: Mapping[str, Any]) -> None:
    """Both digests of the envelope computed again, and its identity and commit."""
    try:
        body = json_instance(parse(row["envelope"]))
        same = (
            encode(body) == row["envelope"]
            and (body["assertion_id"], body["version"]) == (name.assertion_id, name.version)
            and body["knowledge_commit"]
            == {"scope_id": view.scope_id, "sequence": row["known_from"]}
            and semantic_digest(name, body["proposal"]) == row["semantic_digest"]
            and body["semantic_digest"] == row["semantic_digest"]
            and owner_digest(RECORD_PROFILE, body).hex == row["record_digest"]
            and body["record_digest"] == row["record_digest"]
        )
    except (CodecError, InstanceError, CommitRefusal, KeyError, TypeError, ValueError):
        same = False
    if not same:
        raise SegmentDamaged(name.assertion_id)


def _edges(view: _View, parent: Node | None) -> list[Edge]:
    """The edges to ``parent`` that were known by the cut, or every edge."""
    layout, found = LAYOUTS[REVERSE_INDEX], []
    for one in view.sets:
        rows = view.index(one, REVERSE_INDEX)
        at = 0 if parent is None else bisect_left(rows, parent, key=lambda row: row[:3])
        for row in rows[at:]:
            if parent is not None and row[:3] != parent:
                break
            entry = layout.named(row)
            if entry["known_from"] > view.cut:
                continue
            edge = view.record(one, REVERSE_INDEX, row)
            child = (ASSERTION, edge["assertion_id"], edge["version"])
            found.append(Edge(child, (row[0], row[1], row[2]), edge["role"],
                              edge["dependency_kind"], edge["field_selector"]))  # fmt: skip
    return found


__all__ = ["Closure", "SegmentAssertion", "SegmentEntity", "SegmentReader"]
