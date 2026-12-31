"""What a reader may be told of an accepted assertion's lineage and of what rests on it (ADR-296).

**Who may be told** (as for the reconciliations, ADR-290 §1). An accepted assertion is told of
while the use it was accepted under is current in its scope, judged twice: by the stored rows in
the snapshot it comes from, and by ``released`` with the current witness and a fresh clock, once
everything is read. One that is not told, another tenant's and one that never was are the same
``absent``.

**What it rests on.** Its body names most of its parents: whoever may read the body may read them.
One that only the lineage manifest states (a claim that lost, a frame that was searched) is told
only when it is an accepted assertion that may be told itself. Nothing says that another exists;
every answer says, whatever it holds, that it has only what this reader may be told.

**What rests on it.** The whole graph is read, withheld records included, because a told assertion
that rests on it through a withheld one must be held too. Such a one is told as if it rested on the
root itself, so the way there says nothing of what is between.

An answer that does not fit the reader's stated limits is refused, never cut: the first N of an
impact are no impact. Reads take no lock and change nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, UseGate
from engine.codec import VersionRef
from engine.normalization import UsesNow, Verdict, last_pass
from engine.semantic_acceptance import (
    ASSERTION,
    AcceptedAssertion,
    AssertionIdentity,
    body_dependencies,
    key_of,
)
from engine.semantic_eligibility import ObservedControl, StoredControls

from .graph import DependencyGraph
from .impact import Impact
from .records import Accepted, Connection, Cut, Edge, Group, Node, as_stored, refuse

ABSENT: Final = "artifact_absent"
UNKNOWN: Final = "artifact_unknown"
TOO_MUCH: Final = "answer_exceeds_stated_limits"
READ_MAX: Final = 1000  # accepted assertions of one list


Named = tuple[Node, str | None]  # a record and its digest, where one is stated


@dataclass(frozen=True, slots=True)
class Parent:
    """One parent that is told, with each role it plays. ``digest``: as the body, or else the
    manifest, names it."""

    node: Node
    digest: str | None
    roles: frozenset[str]


@dataclass(frozen=True, slots=True)
class Artifact:
    """One accepted assertion with what it rests on. ``parents`` are its body's own; ``beside``:
    the accepted assertions that its change's manifest alone names, each judged like any other.
    ``digest`` is ``None`` for one that must be held and whose group could not be read."""

    row: Accepted
    digest: str | None
    parents: tuple[Parent, ...] = field(repr=False)
    beside: tuple[tuple[Accepted, Parent], ...] = field(repr=False)
    receipt: VersionRef | None = None

    @property
    def node(self) -> Node:
        return self.row.node


@dataclass(frozen=True, slots=True)
class Question:
    """One stated question about the graph: E201's ``GraphInput``."""

    roots: tuple[Node, ...]
    cut: VersionRef  # the receipt of the group whose knowledge is the base
    direction: str
    roles: frozenset[str]  # empty: every one
    depth: int
    nodes: int
    edges: int


@dataclass(frozen=True, slots=True)
class Answer:
    """What of a question is told, nearest first. ``below``: the accepted assertions that rest on
    its roots; ``above``: what the root rests on."""

    root: Artifact
    below: tuple[Named, ...]
    above: tuple[Named, ...]


@dataclass(frozen=True, slots=True)
class Found:
    """What one snapshot holds for a question, before anything of it is ``released``."""

    question: Question
    root: Artifact
    reached: tuple[Artifact, ...] = field(repr=False)  # what may be told of what rests on it
    edges: frozenset[Edge] = field(repr=False)
    ancestors: tuple[Artifact, ...] = field(repr=False)

    @property
    def rows(self) -> tuple[Accepted, ...]:
        all_of = (self.root, *self.reached, *self.ancestors)
        return tuple(row for one in all_of for row in rows_of(one))


def rows_of(one: Artifact) -> tuple[Accepted, ...]:
    return one.row, *(row for row, _ in one.beside)


@dataclass(frozen=True, slots=True)
class AcceptedLineage:
    """The reader (module docstring)."""

    graph: DependencyGraph
    use: UseGate | None
    controls: StoredControls

    def reading(self, conn: Connection, tenant_id: str, now: datetime) -> Reading:
        return Reading(self, conn, tenant_id, self._uses(conn, tenant_id, now, False, {}))

    def released(
        self, conn: Connection, tenant_id: str, rows: Iterable[Accepted],
        clock: Callable[[Connection], datetime],
    ) -> Verdicts:  # fmt: skip
        """Every one of ``rows`` judged once more, now. A deadlock or a serialization failure
        stays itself: the caller judges all of it again."""
        scopes: dict[str, ObservedControl | None] = {}

        def uses() -> UsesNow:
            return self._uses(conn, tenant_id, clock(conn), True, scopes)

        asked = list(rows)
        last = Verdicts(last_pass(uses, (row.scope_id for row in asked)))
        for row in asked:
            last.of(row)
        return last

    def _uses(
        self, conn: Connection, tenant_id: str, now: datetime, witnessed: bool,
        scopes: dict[str, ObservedControl | None],
    ) -> UsesNow:  # fmt: skip
        return UsesNow(self.use, self.controls, conn, tenant_id, now, witnessed, scopes)


class Verdicts:
    """One pass of judgements, each assertion judged once."""

    def __init__(self, uses: UsesNow) -> None:
        self._uses = uses
        self.now = uses.now
        self._of: dict[AssertionIdentity, Verdict] = {}

    def of(self, row: Accepted) -> Verdict:
        if row.identity not in self._of:
            self._of[row.identity] = self._uses.stands(row.use, [row.scope_id])
        return self._of[row.identity]

    def require(self, row: Accepted) -> None:
        verdict = self.of(row)
        if not verdict:
            unknown = verdict is None
            raise refuse(UNKNOWN, "unavailable") if unknown else refuse(ABSENT, "absent")

    def told(self, one: Artifact) -> Artifact:
        """``one`` with those beside it that may be told."""
        beside = tuple((row, parent) for row, parent in one.beside if self.of(row))
        return Artifact(one.row, one.digest, one.parents, beside, one.receipt)


class Reading:
    """What one snapshot holds, each group read once."""

    def __init__(
        self, reader: AcceptedLineage, conn: Connection, tenant_id: str, uses: UsesNow
    ) -> None:
        self.graph, self.records = reader.graph, reader.graph.records
        self.conn, self.tenant_id = conn, tenant_id
        self.verdicts = Verdicts(uses)
        self._groups: dict[str, Group] = {}

    def listing(self, only: str | None = None) -> tuple[tuple[Accepted, ...], bool]:
        """The latest ``READ_MAX`` accepted assertions, those that may be told, and whether it is
        unknown of another."""
        rows = self.records.latest(self.conn, self.tenant_id, only, READ_MAX)
        told = [(row, self.verdicts.of(row)) for row in rows]
        return tuple(r for r, v in told if v), any(v is None for _, v in told)

    def about(self, identity: AssertionIdentity) -> Artifact:
        found = self.records.named(self.conn, self.tenant_id, [identity])
        if not found:
            raise refuse(ABSENT, "absent")
        self.verdicts.require(found[0])
        return self.artifact(found[0])

    def artifact(self, row: Accepted) -> Artifact:
        """The assertion of a row that may be told, out of its group, which is read whole."""
        group = self._group(row.group_id)
        one = group.assertion(row.identity)
        if one is None:
            raise refuse(UNKNOWN, "unavailable")
        body = one.envelope()["proposal"]
        digests, roles = dict(_digests(body)), dict[Node, set[str]]()
        for parent, role, _, _ in body_dependencies(body):
            roles.setdefault(parent, set()).add(role)
        parents = tuple(Parent(n, digests.get(n), frozenset(r)) for n, r in roles.items())
        beside = self._beside(one, roles, group)
        return Artifact(row, one.ref.digest, parents, beside, group.receipt)

    def _beside(
        self, one: AcceptedAssertion, own: Mapping[Node, object], group: Group
    ) -> tuple[tuple[Accepted, Parent], ...]:
        roles: dict[AssertionIdentity, set[str]] = {}
        for d in one.dependencies:
            if d.parent_kind == ASSERTION and d.parent not in own:
                named = AssertionIdentity(d.parent_id, d.parent_version)
                roles.setdefault(named, set()).add(d.role)
        rows = self.records.named(self.conn, self.tenant_id, roles)
        stated = {key_of(e["parent"]): e["parent"].get("digest") for e in group.edges}
        return tuple(
            (r, Parent(r.node, stated.get(r.node), frozenset(roles[r.identity])))
            for r in rows if self.verdicts.of(r)
        )  # fmt: skip

    def _group(self, group_id: str) -> Group:
        if group_id not in self._groups:
            try:
                self._groups[group_id] = self.records.group(self.conn, self.tenant_id, group_id)
            except CommitRefusal:  # which stored row disagrees is not this reader's business
                raise refuse(UNKNOWN, "unavailable") from None
        return self._groups[group_id]

    # --- one question about the graph -----------------------------------------------------------

    def ask(self, identity: AssertionIdentity, question: Question) -> Found:
        if question.roles and question.direction != "inbound":
            raise refuse("impact_not_narrowed", "invalid")  # what is left out rests on it too
        root = self.about(identity)
        allowed = {root.node, *(as_stored(p.node) for p in root.parents)}
        if root.node not in question.roots or not set(question.roots) <= allowed:
            raise refuse("root_not_of_the_artifact", "invalid")
        cut = self._cut(question.cut)
        if root.row.sequence > cut.get(root.row.scope_id, 0):
            raise refuse("root_after_cut", "invalid")
        reached, edges, ancestors = tuple[Artifact, ...](), frozenset[Edge](), [root]
        if question.direction != "inbound":
            found = self.graph.impact(self.conn, self.tenant_id, question.roots, cut)
            reached, edges = self._held(found, question.nodes)
        if question.direction != "outbound":
            ancestors = self._ancestors(root, question)
        return Found(question, root, reached, edges, tuple(ancestors[1:]))

    def _cut(self, receipt: VersionRef) -> Cut:
        """The base that a told assertion's group stands on, named by its exact receipt. A group
        with none is absent."""
        rows = self.records.latest(self.conn, self.tenant_id, receipt.id, READ_MAX)
        told = any(self.verdicts.of(r) for r in rows if r.group_id == receipt.id)
        if not told or self._group(receipt.id).receipt != receipt:
            raise refuse("cut_absent", "absent")
        cut = self.records.frontier(self.conn, self.tenant_id, receipt.id)
        if cut is None:
            raise refuse("cut_absent", "absent")
        return cut

    def _held(self, found: Impact, most: int) -> tuple[tuple[Artifact, ...], frozenset[Edge]]:
        """The held assertions that may be told, and the edges between nodes that are. More than
        ``most`` are no answer, so none of them is read."""
        held = [AssertionIdentity(n[1], n[2]) for n in sorted(found.held) if n[0] == ASSERTION]
        rows = self.records.named(self.conn, self.tenant_id, held)
        rows = [row for row in rows if self.verdicts.of(row)]
        if len(rows) > most:
            raise refuse(TOO_MUCH, "invalid")
        told = tuple(self._named(row) for row in rows)
        nodes = {*found.roots, *(one.node for one in told)}
        edges = frozenset(e for up in found.affected.values() for e in up
                          if e.child in nodes and e.parent in nodes)  # fmt: skip
        return told, edges

    def _named(self, row: Accepted) -> Artifact:
        """One that is held is named even if it cannot be read: then without its digest."""
        try:
            one = self._group(row.group_id).assertion(row.identity)
        except CommitRefusal:
            one = None
        return Artifact(row, None if one is None else one.ref.digest, (), ())

    def _ancestors(self, root: Artifact, question: Question) -> list[Artifact]:
        """The told assertions above ``root`` within the stated depth, nearest first."""
        found, level = {root.node: root}, [root]
        for _ in range(question.depth):
            above = {r.node: r for one in level for r, parent in one.beside
                     if r.node not in found and _in_role(parent, question)}  # fmt: skip
            if len(found) + len(above) > question.nodes:
                raise refuse(TOO_MUCH, "invalid")
            level = [self.artifact(row) for row in above.values()]
            found |= {one.node: one for one in level}
            if not level:
                break
        return list(found.values())


def answer(found: Found, verdicts: Verdicts) -> Answer:
    """What of ``found`` may be told now. It reads nothing."""
    asked = found.question
    verdicts.require(found.root.row)
    root = verdicts.told(found.root)
    below = [one for one in found.reached if verdicts.of(one.row) and one.node != root.node]
    depths = _depths(asked.roots, found.edges, {one.node for one in below})
    kept = {*asked.roots, *(one.node for one in below)}
    edges = [e for e in found.edges if e.child in kept and e.parent in kept]
    above = _above(root, found.ancestors, asked, verdicts)
    fits = (
        len(kept) + len(above) <= asked.nodes
        and len({(e.child, e.parent) for e in edges}) <= asked.edges
        and max(depths.values(), default=0) <= asked.depth
    )
    if not fits:
        raise refuse(TOO_MUCH, "invalid")
    near = sorted(below, key=lambda one: (depths[one.node], one.node))
    return Answer(root, tuple((one.node, one.digest) for one in near), above)


def _in_role(parent: Parent, asked: Question) -> bool:
    return not asked.roles or bool(parent.roles & asked.roles)


def _depths(roots: Sequence[Node], edges: Iterable[Edge], told: set[Node]) -> dict[Node, int]:
    """How far each told node is from a root over told nodes alone; 1 where no such way is."""
    children: dict[Node, set[Node]] = {}
    for edge in edges:
        if edge.child in told:
            children.setdefault(edge.parent, set()).add(edge.child)
    found = dict.fromkeys(roots, 0)
    level, depth = list(roots), 0
    while level:
        depth += 1
        below = {c for n in level for c in children.get(n, ()) if c not in found}
        found |= dict.fromkeys(below, depth)
        level = sorted(below)
    return {node: found.get(node, 1) for node in told}


def _above(
    root: Artifact, ancestors: Sequence[Artifact], asked: Question, verdicts: Verdicts
) -> tuple[Named, ...]:
    """What the root rests on, level by level: the parents that each told body names, and the told
    assertions beside them, which alone lead further."""
    if asked.direction == "outbound":
        return ()
    known = {one.node: one for one in ancestors if verdicts.of(one.row)}
    named: dict[Node, str | None] = {}
    level = [root]
    for _ in range(asked.depth):
        following: list[Artifact] = []
        for one in level:
            for parent in one.parents:
                if _in_role(parent, asked):
                    named.setdefault(parent.node, parent.digest)
            for row, parent in one.beside:
                above = known.get(row.node)
                if above is None or row.node in named or not _in_role(parent, asked):
                    continue
                named[row.node] = above.digest
                following.append(above)
        level = following
    named.pop(root.node, None)
    return tuple(named.items())


def _digests(value: Any) -> Iterable[tuple[Node, str]]:
    """The digest that each exact reference in ``value`` states."""
    if isinstance(value, Mapping):
        named = [value.get(m) for m in ("kind", "id", "version", "digest")]
        if all(type(m) is str for m in named):
            kind, name, version, digest = map(str, named)
            yield (kind, name, version), digest
        for one in value.values():
            yield from _digests(one)
    elif isinstance(value, (list, tuple)):
        for one in value:
            yield from _digests(one)


__all__ = [
    "ABSENT",
    "READ_MAX",
    "UNKNOWN",
    "AcceptedLineage",
    "Answer",
    "Artifact",
    "Found",
    "Named",
    "Parent",
    "Question",
    "Reading",
    "Verdicts",
    "answer",
    "rows_of",
]
