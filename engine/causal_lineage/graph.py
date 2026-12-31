"""One bounded pass over what was accepted, as the dependency graph of ``impact``.

**The base.** A cut names the last commit of each scope that counts. Without one, every commit so
far counts. A scope that has accepted assertions and is not in the cut is not come to.

**From the manifests.** Each accepted group is read whole and complete by its owner, which compares
its rows, bodies and lineage manifest. Beside it: the support attached to its assertions, and what
their activations rest on. A group that cannot be read leaves its assertions unread; one that no
longer fits a bound, and every later one, remain. A bound is met before a group is read, so
nothing is read in part.

**From the index.** Only when a generation proves that it covers exactly the base (``coverage``):
the rows by parent then stand for the accepted bodies.

**Consumer domains.** What else is made of accepted assertions has other owners (``DOMAINS``, after
08 §6). Each is asked for what rests on the nodes found so far, until nothing new is said. One that
is not connected, raises or answers anything but edges from its own nodes is uncovered, and the
answer is then never complete.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import groupby
from types import MappingProxyType
from typing import Final, Protocol

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import ATTACHMENT, Attached
from engine.semantic_acceptance import ASSERTION, AcceptedAssertion, key_of

from .coverage import NO_COVERAGE, CoverageRecords, checksum_problem, proof_problems
from .impact import Impact, impact
from .programs import ACTIVATION, MANIFEST, activation_edges, manifest_edges
from .records import (
    Accepted,
    Connection,
    Counts,
    Cut,
    Doc,
    Edge,
    Graph,
    Limits,
    Node,
    as_stored,
    node_of,
    refuse,
)
from .stored import LineageRecords

# 08 §6: what a reverse lookup must reach beside the assertions, their support and their programs.
DOMAINS: Final = (
    "identity_resolution", "canonical_bundles", "projections", "query_results", "publications",
    "exports", "evaluations", "delivered_copies", "backups",
)  # fmt: skip
ATTACHED_MAX: Final = 4096  # attachments of one group's assertions
_ROUNDS: Final = 64  # how often the domains are asked in turn


class ConsumerDomain(Protocol):
    """The owner of one domain of ``DOMAINS``."""

    def dependents(
        self, conn: Connection, tenant_id: str, parents: Sequence[Node], cut: Cut, most: int
    ) -> Sequence[Edge] | None:
        """Every edge from a node of this domain to one of ``parents`` at the base, or ``None``:
        not known, or more than ``most``."""
        ...


NO_DOMAINS: Final[Mapping[str, ConsumerDomain]] = MappingProxyType({})


@dataclass
class _Pass:
    """What one pass has read so far."""

    limits: Limits
    ends: float
    clock: Callable[[], float]
    edges: set[Edge] = field(default_factory=set)
    read: set[Node] = field(default_factory=set)
    unread: dict[Node, str] = field(default_factory=dict)
    accepted: int = 0
    unknown: int = 0
    octets: int = 0
    groups: int = 0
    stopped: str | None = None

    def fits(self, rows: Sequence[Accepted]) -> bool:
        limits = self.limits
        octets = self.octets + sum(row.octets for row in rows)
        reached = {
            "nodes": self.accepted + self.unknown + len(rows) > limits.nodes,
            "octets": octets > limits.octets,
            "groups": self.groups >= limits.groups,
            "edges": len(self.edges) >= limits.edges,
            "seconds": self.clock() >= self.ends,
        }
        self.stopped = next((name for name, over in reached.items() if over), None)
        if self.stopped is None:
            self.octets, self.groups = octets, self.groups + 1
        return self.stopped is None


@dataclass(frozen=True, slots=True)
class DependencyGraph:
    """The one forward and reverse dependency index (module docstring)."""

    records: LineageRecords
    coverage: CoverageRecords = NO_COVERAGE
    domains: Mapping[str, ConsumerDomain] = NO_DOMAINS
    limits: Limits = field(default_factory=Limits)
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        unknown = set(self.domains) - set(DOMAINS)
        if unknown:
            raise ValueError(f"no such consumer domain: {sorted(unknown)}")

    def impact(
        self, conn: Connection, tenant_id: str, roots: Iterable[Node], cut: Cut | None = None
    ) -> Impact:
        """What rests on ``roots`` at the base, and what must be held beside it."""
        asked = list(roots)
        return impact(self.graph(conn, tenant_id, asked, cut), asked)

    def graph(
        self, conn: Connection, tenant_id: str, roots: Sequence[Node], cut: Cut | None = None
    ) -> Graph:
        """The graph of the base, the index's if it is proved, with every connected domain's nodes
        that ``roots`` reach."""
        base = self.base(conn, tenant_id, cut)
        found, problems = self._indexed(conn, tenant_id, base)
        if found is None:
            found = replace(self.scan(conn, tenant_id, base), index_problems=problems)
        return self._with_domains(conn, tenant_id, found, roots)

    def base(self, conn: Connection, tenant_id: str, cut: Cut | None) -> dict[str, int]:
        """``cut``, once D201 lets anybody read at it, or the last commit of every scope."""
        if cut is None:
            return {s: last for s, (_, last) in self.records.scopes(conn, tenant_id, None).items()}
        coherent = self.records.coherent(conn, cut)
        if coherent is None:
            raise refuse("knowledge_vector_unavailable", "unavailable")
        if coherent is not True:
            raise refuse("inconsistent_knowledge_vector", "invalid")
        return dict(cut)

    def scan(self, conn: Connection, tenant_id: str, base: Cut) -> Graph:
        """The graph of the authoritative bodies and manifests, within the limits."""
        records, limits = self.records, self.limits
        held = records.scopes(conn, tenant_id, base)
        total = sum(count for count, _ in held.values())
        rows = records.listed(conn, tenant_id, base, limits.nodes + 1)
        run = _Pass(limits, self.clock() + limits.seconds, self.clock)
        come_to: list[Accepted] = []
        for group_id, listed in groupby(rows, key=lambda row: row.group_id):
            members = list(listed)
            if not run.fits(members):
                break
            come_to += members
            self._read_group(conn, tenant_id, base, group_id, members, run)
        self._programs(conn, held, run)
        done = dict.fromkeys(held, 0)
        for row in come_to:
            done[row.scope_id] = done.get(row.scope_id, 0) + 1
        left = {scope for scope, (count, _) in held.items() if done[scope] != count}
        return Graph(
            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,
            scopes=frozenset(left | records.elsewhere(conn, tenant_id, base)),
            scope_of={row.node: row.scope_id for row in come_to}, uncovered=DOMAINS,
            counts=Counts(total, run.accepted, total - len(come_to), run.unknown),
            stopped=run.stopped if len(come_to) != total else None,
        )  # fmt: skip

    def _read_group(
        self, conn: Connection, tenant_id: str, base: Cut, group_id: str,
        rows: Sequence[Accepted], run: _Pass,
    ) -> None:  # fmt: skip
        listed = {row.node for row in rows}
        try:
            group = self.records.group(conn, tenant_id, group_id)
            found = group.assertions
            if {node_of(a.identity) for a in found} != listed:
                raise refuse("accepted_rows_differ", "unavailable", group_id)
            edges = {e for a in found for e in _of_assertion(a)}
            edges |= {e for one in group.edges for e in _of_manifest(one)}
            support = self.records.attached(conn, tenant_id, found, base, ATTACHED_MAX + 1)
        except CommitRefusal as refusal:
            run.unread |= dict.fromkeys(listed, refusal.code)
            run.unknown += len(listed)
            return
        run.accepted += len(listed)
        run.read |= listed
        run.edges |= edges
        for one in support[:ATTACHED_MAX]:
            if isinstance(one, Attached):
                run.read.add((ATTACHMENT, one.ref.id, one.ref.version))
                run.edges |= _of_attachment(one)
            else:
                run.unread[ATTACHMENT, one.name, ""] = one.code
        if len(support) > ATTACHED_MAX:
            run.unread[ATTACHMENT, group_id, ""] = "support_attachments_exhausted"

    def _programs(self, conn: Connection, scopes: Iterable[str], run: _Pass) -> None:
        """What the activations rest on. One with a missing body is unread itself."""
        readable = sorted(scopes)
        for node in sorted({e.parent for e in run.edges if e.parent[0] == ACTIVATION}):
            late = self.clock() >= run.ends
            body = None if late else self.records.artifact(conn, node, readable)
            found = None if body is None else set(activation_edges(node, body))
            for edge in found or ():
                if edge.parent[0] == MANIFEST:
                    closure = self.records.artifact(conn, edge.parent, readable)
                    found = None if closure is None or found is None else (
                        found | set(manifest_edges(edge.parent, closure)))  # fmt: skip
            if found is None:
                run.unread[node] = "program_not_read"
            else:
                run.read.add(node)
                run.edges |= found

    def _indexed(
        self, conn: Connection, tenant_id: str, base: Cut
    ) -> tuple[Graph | None, tuple[str, ...]]:
        """The graph of a proved index generation, or why there is none."""
        try:
            coverage = self.coverage.current(conn, tenant_id)
        except psycopg.Error:
            raise
        except Exception:  # whatever an owner raises, it proved nothing
            coverage = None
        problems = proof_problems(coverage, base, base)
        if problems or coverage is None:
            return None, problems
        records, limits = self.records, self.limits
        rows = records.index(conn, tenant_id, base, limits.edges + 1)
        if len(rows) > limits.edges:
            return None, ("index_exceeds_bound",)
        problems = checksum_problem(coverage, rows)
        if problems:
            return None, problems
        run = _Pass(limits, self.clock() + limits.seconds, self.clock)
        run.edges |= set(rows)
        run.read |= {e.child for e in rows}
        held = records.scopes(conn, tenant_id, base)
        total = sum(count for count, _ in held.values())
        if len(run.read) != total:  # an assertion always rests on something
            return None, ("index_children_differ",)
        self._programs(conn, held, run)
        return Graph(
            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,
            scopes=frozenset(records.elsewhere(conn, tenant_id, base)),
            # its rows are the assertions' alone: no attachment, no other child of a manifest
            uncovered=(ATTACHMENT, MANIFEST, *DOMAINS), counts=Counts(total, total, 0, 0),
            basis="index",
        ), ()  # fmt: skip

    def _with_domains(
        self, conn: Connection, tenant_id: str, graph: Graph, roots: Sequence[Node]
    ) -> Graph:
        """``graph`` with what the connected domains say of the nodes that are reached."""
        edges, read = set(graph.edges), set(graph.read)
        lost = [d for d in graph.uncovered if d not in self.domains]
        asked: dict[str, set[Node]] = {name: set() for name in self.domains}
        for _ in range(_ROUNDS):
            now = replace(graph, edges=frozenset(edges), read=frozenset(read))
            reached = impact(now, roots)
            parents = {*reached.roots, *reached.held}
            new = {name: sorted(parents - done) for name, done in asked.items()
                   if name not in lost and parents - done}  # fmt: skip
            if not new:
                break
            for name, nodes in new.items():
                asked[name] |= set(nodes)
                found = self._dependents(conn, tenant_id, name, nodes, graph.cut)
                if found is None:
                    lost.append(name)
                    continue
                edges |= found
                read |= {e.child for e in found}
        else:
            lost += [name for name in self.domains if name not in lost]
        return replace(
            graph, edges=frozenset(edges), read=frozenset(read),
            uncovered=tuple(d for d in graph.uncovered if d in lost),
        )  # fmt: skip

    def _dependents(
        self, conn: Connection, tenant_id: str, name: str, parents: Sequence[Node], cut: Cut
    ) -> set[Edge] | None:
        most, asked = self.limits.edges, set(parents)
        try:
            found = self.domains[name].dependents(conn, tenant_id, parents, cut, most)
            stated = isinstance(found, (list, tuple)) and len(found) <= most
            exact = stated and all(type(e) is Edge and e.parent in asked for e in found or ())
        except psycopg.Error:
            raise
        except Exception:  # whatever an owner raises, it did not say what rests on them
            return None
        return set(found or ()) if exact else None


def _of_assertion(one: AcceptedAssertion) -> Iterable[Edge]:
    child = node_of(one.identity)
    for d in one.dependencies:
        yield Edge(child, as_stored(d.parent), d.role, d.dependency_kind, d.field_selector)


def _of_manifest(stated: Doc) -> Iterable[Edge]:
    """An edge of the group's lineage manifest: what it says of an artifact counts as well."""
    child, parent = as_stored(key_of(stated["child"])), as_stored(key_of(stated["parent"]))
    for selector in stated["field_selectors"]:
        yield Edge(child, parent, stated["role"], stated["dependency_kind"], selector)


def _of_attachment(one: Attached) -> set[Edge]:
    child = (ATTACHMENT, one.ref.id, one.ref.version)
    to = (ASSERTION, one.assertion.id, one.assertion.version)
    observed = {Edge(child, key_of(o), "value", "evidence", "/observation_refs")
                for o in one.body["observation_refs"]}  # fmt: skip
    return {Edge(child, to, "membership", "evidence", "/assertion_ref"), *observed}


__all__ = [
    "ATTACHED_MAX",
    "DOMAINS",
    "NO_DOMAINS",
    "ConsumerDomain",
    "DependencyGraph",
]
