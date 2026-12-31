"""What a changed record reaches in one dependency graph, and what must be held because nobody can
say (09 §7.1, §7.3 steps 2-3).

``impact`` goes down from the changed records. ``full_impact`` is the oracle: it goes up from every
node and knows nothing of the other's way. ``differences`` compares two answers at one base by
their exact sets and causes, never by counts.

An answer is ``none`` only when every accepted group of the base was read, every record that one
rests on was read or is of a kind that ends the graph (``nodes.LEAVES``), every consumer domain
answered, and an assertion or support that was asked for is itself one of those read. An artifact is
read where the change that accepted it says what it rests on; what another change says of it does
not end the doubt. Otherwise what could be reached is held beside what is reached: a node that could
not be read, one that rests on a record nobody read, all that rests on those, and each scope that
was not come to, whole.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from engine.reconciliation import ATTACHMENT
from engine.semantic_acceptance import ASSERTION

from .nodes import is_leaf, root_problem
from .records import Counts, Cut, Edge, Graph, Node, as_stored, refuse

ACCEPTED: Final = (ASSERTION, ATTACHMENT)  # the kinds of which the graph has every one


@dataclass(frozen=True, slots=True)
class Impact:
    """``affected``: every node that rests on a root, with each edge through which it does.
    ``uncertain``: every other node that may, with the reason of the first cause of it.
    ``unread_roots``: the asked assertions and support that the graph did not read, or never saw.
    ``components``: both together, in groups no edge connects; one is planned whole."""

    roots: tuple[Node, ...]
    cut: Cut
    affected: Mapping[Node, frozenset[Edge]] = field(repr=False)
    uncertain: Mapping[Node, frozenset[str]] = field(repr=False)
    scopes: frozenset[str]
    uncovered: tuple[str, ...]
    components: tuple[tuple[Node, ...], ...] = field(repr=False)
    counts: Counts
    stopped: str | None
    basis: str
    index_problems: tuple[str, ...] = ()
    unread_roots: tuple[Node, ...] = ()

    @property
    def complete(self) -> bool:
        held = self.uncertain or self.scopes or self.uncovered or self.stopped
        return not (held or self.unread_roots or self.counts.unknown)

    @property
    def none(self) -> bool:
        """Whether it is shown that nothing rests on the roots."""
        return self.complete and not self.affected

    @property
    def held(self) -> frozenset[Node]:
        return frozenset(self.affected) | frozenset(self.uncertain)


def impact(graph: Graph, roots: Iterable[Node]) -> Impact:
    asked = asked_roots(roots)
    children: dict[Node, list[Edge]] = {}
    for edge in graph.edges:
        children.setdefault(edge.parent, []).append(edge)
    affected = {n: frozenset(found) for n, found in _down(children, asked).items()}
    doubtful = _doubtful(graph)
    reasons: dict[Node, set[str]] = {}
    for reason in sorted(set(doubtful.values())):
        first = [n for n, why in doubtful.items() if why == reason]
        for node in {*first, *_down(children, first)}:
            reasons.setdefault(node, set()).add(reason)
    uncertain = {n: frozenset(why) for n, why in reasons.items()
                 if n not in affected and n not in asked}  # fmt: skip
    unread = tuple(root for root in asked if root[0] in ACCEPTED and root not in graph.read)
    return _impact(graph, asked, affected, uncertain, unread)


def full_impact(graph: Graph, roots: Iterable[Node]) -> Impact:
    """The same by a full scan: every node, and everything above it. What is not known it finds
    node by node, by a way of its own."""
    asked = asked_roots(roots)
    targets = frozenset(asked)
    parents: dict[Node, set[Node]] = {}
    above: dict[Node, list[Edge]] = {}
    for edge in graph.edges:
        parents.setdefault(edge.child, set()).add(edge.parent)
        above.setdefault(edge.child, []).append(edge)
    named = {parent for up in parents.values() for parent in up}
    doubts = {node: doubt for node in {*named, *graph.unread}
              if (doubt := _doubt(graph, node)) is not None}  # fmt: skip
    reaches = {node: _up(parents, node) for node in {*graph.read, *parents, *doubts}}
    hit = {node for node, up in reaches.items() if up & targets}
    affected = {
        node: frozenset(e for e in above[node] if e.parent in targets or e.parent in hit)
        for node in hit
    }
    uncertain = {}
    for node, up in reaches.items():
        reasons = frozenset(doubts[n] for n in {node, *up} if n in doubts)
        if reasons and node not in affected and node not in targets:
            uncertain[node] = reasons
    accepted = {node for node in graph.read if node[0] in ACCEPTED}
    unread = [root for root in asked if root[0] in ACCEPTED and not {root} <= accepted]
    return _impact(graph, asked, affected, uncertain, tuple(unread))


def _doubt(graph: Graph, node: Node) -> str | None:
    """What is not known of ``node``, which something rests on or which was come to."""
    if node in graph.unread:
        return "unread"
    if node in graph.read or is_leaf(node):
        return None
    own = graph.accepted_in.get(node)  # the one group that can say all that the artifact rests on
    return None if own is not None and own in graph.stated_in.get(node, ()) else "parent_not_read"


def asked_roots(roots: Iterable[Node]) -> tuple[Node, ...]:
    """The roots of one question, each once and as the graph names it. One that names no record is
    refused: nothing would rest on it, whatever was meant."""
    asked = list(roots)
    problems = {problem for root in asked if (problem := root_problem(root)) is not None}
    if problems:
        raise refuse(min(problems), "invalid")
    return tuple(sorted({as_stored(root) for root in asked}))


def _impact(
    graph: Graph, asked: tuple[Node, ...], affected: Mapping[Node, frozenset[Edge]],
    uncertain: Mapping[Node, frozenset[str]], unread: tuple[Node, ...],
) -> Impact:  # fmt: skip
    return Impact(
        asked, dict(graph.cut), affected, uncertain, graph.scopes, graph.uncovered,
        _components(graph.edges, {*affected, *uncertain}), graph.counts, graph.stopped,
        graph.basis, graph.index_problems, unread,
    )  # fmt: skip


def _down(children: Mapping[Node, Sequence[Edge]], roots: Iterable[Node]) -> dict[Node, set[Edge]]:
    """Every node below ``roots`` with the edges that lead to it from them."""
    found: dict[Node, set[Edge]] = {}
    waiting = list(roots)
    seen = set(waiting)
    while waiting:
        for edge in children.get(waiting.pop(), ()):
            found.setdefault(edge.child, set()).add(edge)
            if edge.child not in seen:
                seen.add(edge.child)
                waiting.append(edge.child)
    return found


def _up(parents: Mapping[Node, Iterable[Node]], node: Node) -> set[Node]:
    found: set[Node] = set()
    waiting = [node]
    while waiting:
        for parent in parents.get(waiting.pop(), ()):
            if parent not in found:
                found.add(parent)
                waiting.append(parent)
    return found


def _doubtful(graph: Graph) -> dict[Node, str]:
    """Each node whose own dependencies are not all known, and each one that another rests on, that
    nobody read and whose kind does not end the graph."""
    found = {node: "unread" for node in graph.unread}
    described = {(node, group) for node, groups in graph.stated_in.items() for group in groups}
    known = {*graph.read, *graph.unread}
    known |= {node for node, _ in described & set(graph.accepted_in.items())}
    for edge in graph.edges:
        if edge.parent not in known and not is_leaf(edge.parent):
            found[edge.parent] = "parent_not_read"
    return found


def _components(edges: Iterable[Edge], nodes: set[Node]) -> tuple[tuple[Node, ...], ...]:
    beside: dict[Node, set[Node]] = {node: set() for node in nodes}
    for edge in edges:
        if edge.child in nodes and edge.parent in nodes:
            beside[edge.child].add(edge.parent)
            beside[edge.parent].add(edge.child)
    left, found = set(nodes), []
    for node in sorted(nodes):
        if node in left:
            whole = {node, *_up(beside, node)}
            left -= whole
            found.append(tuple(sorted(whole)))
    return tuple(found)


def differences(one: Impact, other: Impact) -> tuple[str, ...]:
    """What two answers do not have in common (``()``: the same answer). How each was found, its
    bounds and its counts are no part of the answer."""
    return tuple(_differing(one, other))


def _differing(one: Impact, other: Impact) -> Iterator[str]:
    if dict(one.cut) != dict(other.cut):
        yield "base"
    if one.roots != other.roots:
        yield "roots"
    if one.affected.keys() != other.affected.keys():
        yield "affected"
    if any(one.affected[n] != other.affected[n] for n in one.affected.keys() & other.affected):
        yield "causes"
    if one.unread_roots != other.unread_roots:
        yield "unread_roots"
    if dict(one.uncertain) != dict(other.uncertain):
        yield "uncertainty"
    if (one.scopes, set(one.uncovered)) != (other.scopes, set(other.uncovered)):
        yield "coverage"
    if one.components != other.components:
        yield "components"


__all__ = ["Impact", "asked_roots", "differences", "full_impact", "impact"]
