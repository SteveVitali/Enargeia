"""Which assertions share an origin (09 §3 "Source-copy/derivation dependence", §4.3).

Two assertions are in one group when the evidence says that they go back to one origin:

* they cite one capture: the same observation, or two observations of one original observation,
  in the assertion itself or in support attached to it since; or
* their owner assigned it: an evidenced, versioned ``copy_of`` or ``derived_from`` between their
  captures or the assertions themselves, known by the cut, for the member they were read from.

Everything else is unknown, and unknown earns nothing: no rule here ever says that two groups are
independent. Different publishers or hostnames are no evidence of that. Who assigns copies has no
landed owner, so ``DependenceOwner`` is a port. While it is not connected, only shared captures are
grouped and the answer says that nobody assessed the rest.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal, Protocol

from engine.codec import VersionRef

from .records import OBSERVATION, RETRYABLE, Connection, Cut, Statement

RELATIONS: Final = frozenset({"copy_of", "derived_from"})
CAPTURE: Final = OBSERVATION


@dataclass(frozen=True, slots=True)
class Node:
    """An end of an assignment: an observation (its original one, by ID) or an exact assertion."""

    kind: str
    id: str
    version: str | None = None


@dataclass(frozen=True, slots=True)
class Assignment:
    """``child`` is a copy of, or was derived from, ``parent``. ``evidence`` names what shows it,
    ``known`` the knowledge cut (scope, sequence) it was recorded at. ``selectors``: the members
    it holds for; ``None``: the whole record."""

    ref: VersionRef
    relation: Literal["copy_of", "derived_from"]
    child: Node
    parent: Node
    evidence: tuple[VersionRef, ...]
    known: tuple[str, int]
    selectors: frozenset[str] | None = None


class DependenceOwner(Protocol):
    def assignments(
        self, conn: Connection, tenant_id: str, nodes: tuple[Node, ...], cut: Cut | None
    ) -> tuple[Assignment, ...] | None:
        """Every assignment on a path from one of ``nodes`` to its origins, by ``cut``, or, without
        one, all that the snapshot of ``conn`` holds; ``None``: unknown."""
        ...


def capture_of(observation: Mapping[str, Any]) -> str:
    """The capture an observation goes back to: the original one it names, or itself."""
    return str(observation["origin_observation_id"] or observation["id"])


def node_of(statement: Statement) -> Node:
    return Node(statement.ref.kind, statement.ref.id, statement.ref.version)


def nodes(statements: Sequence[Statement]) -> tuple[Node, ...]:
    """The assertions and the original captures an owner is asked about."""
    found = [node_of(s) for s in statements]
    origins = sorted({o for s in statements for o in (*(s.origins or {}).values(), *s.later)})
    return (*found, *(Node(CAPTURE, o) for o in origins))


def assigned(
    owner: DependenceOwner | None, conn: Connection, tenant_id: str,
    statements: Sequence[Statement], cut: Cut | None,
) -> tuple[tuple[Assignment, ...] | None, bool]:  # fmt: skip
    """What the owner assigned by the cut, and whether that is all it assigned. An owner that is
    missing, raises, answers nothing or answers anything that is not an evidenced assignment has
    said nothing: ``None``. Without a cut, all that it answers is known. Nobody can say whether one
    recorded in a scope that a cut does not name was known by it: it does not count, and the rest
    is not all."""
    if owner is None:
        return None, False
    try:
        answer = owner.assignments(conn, tenant_id, nodes(statements), cut)
        if type(answer) is not tuple or not all(_exact(a) for a in answer):
            return None, False
    except RETRYABLE:
        raise
    except Exception:
        return None, False
    if cut is None:
        return answer, True
    known = tuple(a for a in answer if a.known[1] <= cut.get(a.known[0], -1))
    return known, all(a.known[0] in cut for a in answer)


def _exact(value: object) -> bool:
    if type(value) is not Assignment:
        return False
    ends = all(type(n) is Node and type(n.id) is str and n.id for n in (value.child, value.parent))
    evidenced = type(value.evidence) is tuple and bool(value.evidence)
    named = type(value.ref) is VersionRef and all(type(e) is VersionRef for e in value.evidence)
    scope, sequence = value.known
    dated = type(scope) is str and type(sequence) is int
    limited = value.selectors is None or type(value.selectors) is frozenset
    return ends and evidenced and named and dated and limited and value.relation in RELATIONS


def grouped(
    statements: Sequence[Statement], assignments: Iterable[Assignment]
) -> tuple[tuple[VersionRef, ...], ...]:
    """The statements in groups of one shared origin, each in the given order (module docstring).
    An assignment for some members counts for an assertion that was read from one of them, along
    the whole path to its origin."""
    above: dict[Node, list[Assignment]] = {}
    for assignment in assignments:
        above.setdefault(assignment.child, []).append(assignment)
    parents: dict[Node, Node] = {}

    def root(node: Node) -> Node:
        while parents.get(node, node) != node:
            node = parents[node]
        return node

    for s in statements:
        reads = _reads(s)
        path = [(Node(CAPTURE, origin), selector) for origin, selector in reads]
        path += [(node_of(s), selector) for _, selector in reads] or [(node_of(s), "")]
        seen = set(path)
        while path:
            node, selector = path.pop()
            parents[root(node)] = root(node_of(s))
            for a in above.get(node, ()):
                step = (a.parent, selector)
                if (a.selectors is None or selector in a.selectors) and step not in seen:
                    seen.add(step)
                    path.append(step)
    groups: dict[Node, list[VersionRef]] = {}
    for s in statements:
        groups.setdefault(root(node_of(s)), []).append(s.ref)
    return tuple(tuple(g) for g in groups.values())


def _reads(statement: Statement) -> list[tuple[str, str]]:
    """The original capture and the member of each supporting locator whose capture is known. Later
    support repeats the assertion, so it was read from the same members."""
    origins, support = statement.origins or {}, statement.body["support"]
    own = [
        (origins[e["observation_ref"]["id"]], e["selector"])
        for e in support
        if e["observation_ref"]["id"] in origins
    ]
    selectors = dict.fromkeys(e["selector"] for e in support)
    return own + [(capture, member) for capture in sorted(statement.later) for member in selectors]


__all__ = [
    "CAPTURE",
    "Assignment",
    "DependenceOwner",
    "Node",
    "assigned",
    "capture_of",
    "grouped",
    "nodes",
]
