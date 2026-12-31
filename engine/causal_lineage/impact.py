"""What a changed record reaches in one dependency graph, and what must be held because nobody can
say (09 §7.1, §7.3 steps 2-3).

``impact`` goes down from the changed records. ``full_impact`` is the oracle: it goes up from every
node and knows nothing of the other's way. ``differences`` compares two answers at one base by
their exact sets and causes, never by counts.

An answer is ``none`` only when every accepted assertion of the base was read, every record that
one rests on was known, and every consumer domain answered. Otherwise what could be reached is held
beside what is reached: a node that could not be read, one that rests on an assertion nobody came
to, all that rests on those, and each scope that was not come to, whole.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field

from engine.semantic_acceptance import ASSERTION

from .records import Counts, Cut, Edge, Graph, Node, as_stored


@dataclass(frozen=True, slots=True)
class Impact:
    """``affected``: every node that rests on a root, with each edge through which it does.
    ``uncertain``: every other node that may, with the reason of the first cause of it.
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

    @property
    def complete(self) -> bool:
        return not (self.uncertain or self.scopes or self.uncovered or self.stopped)

    @property
    def none(self) -> bool:
        """Whether it is shown that nothing rests on the roots."""
        return self.complete and not self.affected

    @property
    def held(self) -> frozenset[Node]:
        return frozenset(self.affected) | frozenset(self.uncertain)


def impact(graph: Graph, roots: Iterable[Node]) -> Impact:
    asked = _asked(roots)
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
    return _impact(graph, asked, affected, uncertain)


def full_impact(graph: Graph, roots: Iterable[Node]) -> Impact:
    """The same by a full scan: every node, and everything above it."""
    asked = _asked(roots)
    targets, doubtful = frozenset(asked), _doubtful(graph)
    parents: dict[Node, set[Node]] = {}
    above: dict[Node, list[Edge]] = {}
    for edge in graph.edges:
        parents.setdefault(edge.child, set()).add(edge.parent)
        above.setdefault(edge.child, []).append(edge)
    everything = {*graph.read, *doubtful, *parents}
    reaches = {node: _up(parents, node) for node in everything}
    hit = {node for node, up in reaches.items() if up & targets}
    affected = {
        node: frozenset(e for e in above[node] if e.parent in targets or e.parent in hit)
        for node in hit
    }
    uncertain = {}
    for node, up in reaches.items():
        reasons = frozenset(doubtful[n] for n in {node, *up} if n in doubtful)
        if reasons and node not in affected and node not in targets:
            uncertain[node] = reasons
    return _impact(graph, asked, affected, uncertain)


def _asked(roots: Iterable[Node]) -> tuple[Node, ...]:
    return tuple(sorted({as_stored(r) for r in roots}))


def _impact(
    graph: Graph, asked: tuple[Node, ...], affected: Mapping[Node, frozenset[Edge]],
    uncertain: Mapping[Node, frozenset[str]],
) -> Impact:  # fmt: skip
    return Impact(
        asked, dict(graph.cut), affected, uncertain, graph.scopes, graph.uncovered,
        _components(graph.edges, {*affected, *uncertain}), graph.counts, graph.stopped,
        graph.basis, graph.index_problems,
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
    """Each node whose own dependencies are not all known, and each assertion that another one
    rests on and that nobody came to."""
    found = {node: "unread" for node in graph.unread}
    known = {*graph.read, *graph.unread}
    for edge in graph.edges:
        if edge.parent[0] == ASSERTION and edge.parent not in known:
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
    if dict(one.uncertain) != dict(other.uncertain):
        yield "uncertainty"
    if (one.scopes, set(one.uncovered)) != (other.scopes, set(other.uncovered)):
        yield "coverage"
    if one.components != other.components:
        yield "components"


__all__ = ["Impact", "differences", "full_impact", "impact"]
