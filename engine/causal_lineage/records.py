"""The values of the one dependency graph: its nodes, edges, bounds and counts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, Disposition
from engine.codec import VersionRef
from engine.semantic_acceptance import ASSERTION, AcceptedAssertion, AssertionIdentity, as_stored

Connection = psycopg.Connection[Any]
Doc = Mapping[str, Any]
Cut = Mapping[str, int]  # the last knowledge sequence of each scope that counts
Node = tuple[str, str, str]  # kind, ID, version ("" for an identity without one)
CODEC: Final = "engine-p2-assertion-dependency/1"


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def node_of(identity: AssertionIdentity) -> Node:
    return ASSERTION, identity.assertion_id, identity.version


@dataclass(frozen=True, slots=True, order=True)
class Edge:
    """``child`` rests on ``parent`` in one role, through one field."""

    child: Node
    parent: Node
    role: str
    dependency_kind: str
    selector: str


@dataclass(frozen=True, slots=True)
class Limits:
    """What one answer may read. A group is read whole or not at all."""

    nodes: int = 10_000  # accepted assertions
    edges: int = 500_000
    octets: int = 256 * 1024 * 1024  # of the bodies that the groups are read from
    seconds: float = 20.0  # of the whole answer: the groups, the programs and every domain
    groups: int = 5_000

    def __post_init__(self) -> None:
        for one in fields(self):
            value = getattr(self, one.name)
            if type(value) not in (int, float) or not 0 < value < float("inf"):
                raise ValueError(f"{one.name}: a finite positive bound")


@dataclass(frozen=True, slots=True)
class Counts:
    """Of the accepted assertions of the base: ``discovered`` = ``processed`` + ``remaining`` (a
    bound was reached first) + ``unknown`` (they were come to and could not be read)."""

    discovered: int
    processed: int
    remaining: int
    unknown: int


@dataclass(frozen=True, slots=True)
class Accepted:
    """The row of one accepted assertion, before its group is read."""

    identity: AssertionIdentity
    scope_id: str
    sequence: int
    group_id: str
    use: Doc = field(repr=False)
    closed_at: int | None = None
    cause: str | None = None
    accepted_at: datetime | None = None
    ended_at: datetime | None = None  # when the commit that closed it was accepted

    @property
    def node(self) -> Node:
        return node_of(self.identity)


@dataclass(frozen=True, slots=True)
class ScopeHeld:
    """What a scope has of accepted groups: its assertions, its commits and the last of them."""

    assertions: int
    commits: int
    last: int


@dataclass(frozen=True, slots=True)
class Listed:
    """One accepted group before it is read: its commit in each member scope, its assertions with
    the scope of each, and the octets of everything that reading it takes."""

    group_id: str
    members: Cut
    assertions: tuple[tuple[Node, str], ...]
    octets: int


@dataclass(frozen=True, slots=True)
class Group:
    """One accepted group, complete: its assertions (it may have none), the edges of its lineage
    manifest and that manifest, the exact reference to its receipt, and the artifacts that it
    accepted, its attachments among them."""

    assertions: tuple[AcceptedAssertion, ...]
    edges: tuple[Doc, ...] = field(repr=False)
    receipt: VersionRef
    manifest: Node
    artifacts: frozenset[Node] = frozenset()

    def assertion(self, identity: AssertionIdentity) -> AcceptedAssertion | None:
        return next((a for a in self.assertions if a.identity == identity), None)


@dataclass(frozen=True, slots=True)
class Graph:
    """Everything one pass knows of who rests on whom at ``cut``.

    ``read``: the nodes whose dependencies are all in ``edges``. An artifact that a group accepted
    is such a node only where that group's own manifest says what it rests on, which each reader of
    a graph finds for itself: ``accepted_in`` has the group that accepted each artifact, and
    ``stated_in`` the groups whose manifests say anything of it. ``unread``: those that were come
    to and could not be read, with the reason. ``scopes``: those with accepted groups that nobody
    came to. ``uncovered``: the consumer domains nobody answered for. ``stopped``: the bound
    that ended the pass. ``basis``: ``index`` or ``manifests``; ``index_problems``: why the index
    was not enough."""

    cut: Cut
    read: frozenset[Node]
    edges: frozenset[Edge] = field(repr=False)
    unread: Mapping[Node, str] = MappingProxyType({})
    accepted_in: Mapping[Node, str] = field(default_factory=dict, repr=False)
    stated_in: Mapping[Node, frozenset[str]] = field(default_factory=dict, repr=False)
    scopes: frozenset[str] = frozenset()
    scope_of: Mapping[Node, str] = field(default_factory=dict, repr=False)
    uncovered: tuple[str, ...] = ()
    counts: Counts = Counts(0, 0, 0, 0)
    stopped: str | None = None
    basis: str = "manifests"
    index_problems: tuple[str, ...] = ()


__all__ = [
    "CODEC",
    "Accepted",
    "Connection",
    "Counts",
    "Cut",
    "Doc",
    "Edge",
    "Graph",
    "Group",
    "Limits",
    "Listed",
    "Node",
    "ScopeHeld",
    "as_stored",
    "node_of",
    "refuse",
]
