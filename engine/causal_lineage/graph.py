"""One bounded pass over what was accepted, as the dependency graph of ``impact``.

**The base.** A cut names the last commit of each scope that counts. Without one, every commit so
far counts, whatever its group holds. A scope that has an accepted group and is not in the cut is
not come to.

**From the manifests.** Each accepted group is read whole and complete by its owner, which compares
its rows, bodies and lineage manifest. Beside it: the support attached to its assertions, and what
their activations rest on. What a manifest says of an artifact that its own change did not accept is
an edge, and no reading of that artifact (``Graph.accepted_in``). A group that cannot be read leaves
its assertions unread, or itself where it has none; one that no longer fits a bound, and every later
one, remain. A bound is met before a group is read, so nothing is read in part.

**From the index.** Only when a generation proves that it covers exactly the base (``coverage``):
the rows by parent then stand for the accepted bodies.

**Consumer domains.** What else is made of accepted assertions has other owners (``DOMAINS``, after
08 §6). Each is asked for what rests on the nodes found so far, until nothing new is said. One that
is not connected, raises or answers anything but edges from its own nodes is uncovered, and the
answer is then never complete.

**Time.** One bound covers all of it. It is met before each group, program and domain is asked, so
an answer is later than its bound by one such call at the most.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Final, Protocol

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import ATTACHMENT, Attached, Unread
from engine.semantic_acceptance import (
    ASSERTION,
    REFINES,
    AcceptedAssertion,
    edge_problem,
    key_of,
    use_dependencies,
)

from .coverage import NO_COVERAGE, CoverageRecords, checksum_problem, proof_problems
from .impact import Impact, asked_roots, impact
from .nodes import named_exactly
from .programs import ACTIVATION, MANIFEST, read_program
from .records import (
    Connection,
    Counts,
    Cut,
    Doc,
    Edge,
    Graph,
    Limits,
    Listed,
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
GROUP: Final = "commit_group"  # a whole accepted group, where nobody can say what it holds
ATTACHED_MAX: Final = 4096  # attachments of one group's assertions
_ROUNDS: Final = 64  # how often the domains are asked in turn


class ConsumerDomain(Protocol):
    """The owner of one domain of ``DOMAINS``."""

    def dependents(
        self, conn: Connection, tenant_id: str, parents: Sequence[Node], cut: Cut, most: int
    ) -> Sequence[Edge] | None:
        """Every edge from a node of this domain to one of ``parents`` at the base, or ``None``:
        not known, or more than ``most``. An accepted assertion and support are no nodes of any
        domain, and an influence is one that a lineage edge could state."""
        ...


NO_DOMAINS: Final[Mapping[str, ConsumerDomain]] = MappingProxyType({})


@dataclass
class _Deadline:
    """The one time bound of an answer."""

    ends: float
    clock: Callable[[], float]

    @property
    def late(self) -> bool:
        return self.clock() >= self.ends


@dataclass
class _Pass:
    """What one pass has read so far."""

    limits: Limits
    deadline: _Deadline
    edges: set[Edge] = field(default_factory=set)
    read: set[Node] = field(default_factory=set)
    unread: dict[Node, str] = field(default_factory=dict)
    accepted_in: dict[Node, str] = field(default_factory=dict)
    stated_in: dict[Node, set[str]] = field(default_factory=dict)
    scope_of: dict[Node, str] = field(default_factory=dict)
    accepted: int = 0
    unknown: int = 0
    octets: int = 0
    groups: int = 0
    stopped: str | None = None

    def fits(self, group: Listed) -> bool:
        limits, octets = self.limits, self.octets + group.octets
        reached = {
            "nodes": self.accepted + self.unknown + len(group.assertions) > limits.nodes,
            "octets": octets > limits.octets,
            "groups": self.groups >= limits.groups,
            "edges": len(self.edges) >= limits.edges,
            "seconds": self.deadline.late,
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
        asked = asked_roots(roots)
        return impact(self.graph(conn, tenant_id, asked, cut), asked)

    def impact_now(
        self, conn: Connection, tenant_id: str, roots: Iterable[Node]
    ) -> tuple[Impact, Mapping[Node, str]]:
        """The impact at the last commit of every scope, and the scope of each node that has one."""
        asked = asked_roots(roots)
        found = self.graph(conn, tenant_id, asked)
        return impact(found, asked), found.scope_of

    def graph(
        self, conn: Connection, tenant_id: str, roots: Iterable[Node], cut: Cut | None = None
    ) -> Graph:
        """The graph of the base, the index's if it is proved, with every connected domain's nodes
        that ``roots`` reach."""
        asked = asked_roots(roots)
        deadline = _Deadline(self.clock() + self.limits.seconds, self.clock)
        base = self.base(conn, tenant_id, cut)
        found, problems = self._indexed(conn, tenant_id, base, deadline)
        if found is None:
            found = replace(self._scan(conn, tenant_id, base, deadline), index_problems=problems)
        return self._with_domains(conn, tenant_id, found, asked, deadline)

    def base(self, conn: Connection, tenant_id: str, cut: Cut | None) -> dict[str, int]:
        """``cut``, once D201 lets anybody read at it, or the last commit of every scope."""
        if cut is None:
            held = self.records.scopes(conn, tenant_id, None)
            return {scope: found.last for scope, found in held.items()}
        coherent = self.records.coherent(conn, cut)
        if coherent is None:
            raise refuse("knowledge_vector_unavailable", "unavailable")
        if coherent is not True:
            raise refuse("inconsistent_knowledge_vector", "invalid")
        return dict(cut)

    def _scan(self, conn: Connection, tenant_id: str, base: Cut, deadline: _Deadline) -> Graph:
        """The graph of the authoritative bodies and manifests, within the limits."""
        records, limits = self.records, self.limits
        held = records.scopes(conn, tenant_id, base)
        total = sum(found.assertions for found in held.values())
        run = _Pass(limits, deadline)
        left, come_to = {scope: found.commits for scope, found in held.items()}, 0
        for group in records.listed(conn, tenant_id, base, limits.groups + 1):
            if not run.fits(group):
                break
            self._read_group(conn, tenant_id, base, group, run)
            come_to += len(group.assertions)
            for scope in group.members:
                left[scope] = left.get(scope, 0) - 1
        self._programs(conn, held, run)
        return Graph(
            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,
            scopes=frozenset({scope for scope, count in left.items() if count}
                             | records.elsewhere(conn, tenant_id, base)),
            accepted_in=run.accepted_in,
            stated_in={node: frozenset(groups) for node, groups in run.stated_in.items()},
            scope_of=run.scope_of, uncovered=DOMAINS,
            counts=Counts(total, run.accepted, total - come_to, run.unknown),
            stopped=run.stopped,
        )  # fmt: skip

    def _read_group(
        self, conn: Connection, tenant_id: str, base: Cut, listed: Listed, run: _Pass
    ) -> None:
        nodes = {node for node, _ in listed.assertions}
        run.scope_of |= dict(listed.assertions)
        try:
            group = self.records.group(conn, tenant_id, listed.group_id)
            found = group.assertions
            if {node_of(a.identity) for a in found} != nodes:
                raise refuse("accepted_rows_differ", "unavailable", listed.group_id)
            edges = {e for a in found for e in _of_assertion(a)}
            edges |= {e for one in group.edges for e in _of_manifest(one)}
            support: Sequence[Attached | Unread] = ()
            if found:
                support = self.records.attached(conn, tenant_id, found, base, ATTACHED_MAX + 1)
        except CommitRefusal as refusal:
            # nobody can say what the artifacts of a group without assertions rest on either
            run.unread |= dict.fromkeys(nodes or {(GROUP, listed.group_id, "")}, refusal.code)
            run.unknown += len(nodes)
            return
        run.accepted += len(nodes)
        run.edges |= edges
        run.read |= {*nodes, group.manifest}
        # the manifest is the whole closure of what its own change accepted, and of nothing else
        run.accepted_in |= dict.fromkeys(group.artifacts, listed.group_id)
        for child in {e.child for e in edges if e.child[0] not in (ASSERTION, ATTACHMENT)}:
            run.stated_in.setdefault(child, set()).add(listed.group_id)
        for one in support[:ATTACHED_MAX]:
            self._read_support(one, run)
        if len(support) > ATTACHED_MAX:
            run.unread[ATTACHMENT, listed.group_id, ""] = "support_attachments_exhausted"

    def _read_support(self, one: Attached | Unread, run: _Pass) -> None:
        if isinstance(one, Attached):
            node = (ATTACHMENT, one.ref.id, one.ref.version)
            try:
                edges = _of_attachment(node, one)
            except (KeyError, TypeError):  # a use that is not whole: its change's row was altered
                run.unread[node] = "attachment_use_differs"
            else:
                run.read.add(node)
                run.edges |= edges
        else:
            node = (ATTACHMENT, one.name, "")
            run.unread[node] = one.code
        run.scope_of[node] = one.scope_id

    def _programs(self, conn: Connection, scopes: Iterable[str], run: _Pass) -> None:
        """What the activations rest on. One with a missing or damaged body is unread itself, and
        so is every one that there was no time for."""
        readable = sorted(scopes)

        def body(node: Node) -> Doc | None:
            if run.deadline.late:
                run.stopped = run.stopped or "seconds"
                return None
            return self.records.artifact(conn, node, readable)

        for node in sorted({e.parent for e in run.edges if e.parent[0] == ACTIVATION}):
            found = read_program(node, body)
            if found is None:
                run.unread[node] = "program_not_read"
            else:
                edges, read = found
                run.read |= read
                run.edges |= edges

    def _indexed(
        self, conn: Connection, tenant_id: str, base: Cut, deadline: _Deadline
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
        run = _Pass(limits, deadline)
        run.edges |= set(rows)
        run.read |= {e.child for e in rows}
        held = records.scopes(conn, tenant_id, base)
        total = sum(found.assertions for found in held.values())
        if len(run.read) != total:  # an assertion always rests on something
            return None, ("index_children_differ",)
        self._programs(conn, held, run)
        return Graph(
            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,
            scopes=frozenset(records.elsewhere(conn, tenant_id, base)),
            # its rows are the assertions' alone: no attachment, no other child of a manifest
            uncovered=(ATTACHMENT, MANIFEST, *DOMAINS), counts=Counts(total, total, 0, 0),
            stopped=run.stopped, basis="index",
        ), ()  # fmt: skip

    def _with_domains(
        self, conn: Connection, tenant_id: str, graph: Graph, roots: Sequence[Node],
        deadline: _Deadline,
    ) -> Graph:  # fmt: skip
        """``graph`` with what the connected domains say of the nodes that are reached."""
        edges, read, stopped = set(graph.edges), set(graph.read), graph.stopped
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
                if deadline.late:
                    stopped = stopped or "seconds"
                    lost.append(name)
                    continue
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
            uncovered=tuple(d for d in graph.uncovered if d in lost), stopped=stopped,
        )  # fmt: skip

    def _dependents(
        self, conn: Connection, tenant_id: str, name: str, parents: Sequence[Node], cut: Cut
    ) -> set[Edge] | None:
        most, asked = self.limits.edges, set(parents)
        try:
            found = self.domains[name].dependents(conn, tenant_id, parents, cut, most)
            stated = isinstance(found, (list, tuple)) and len(found) <= most
            exact = stated and all(_of_domain(e, asked) for e in found or ())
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


def _of_attachment(node: Node, one: Attached) -> set[Edge]:
    """Support rests on what it supports, on what was seen again, on the uses its own change was
    accepted under and on that change's manifest. Its activation is its assertion's."""
    body, to = one.body, (ASSERTION, one.assertion.id, one.assertion.version)
    named = [(to, "membership", "evidence", "/assertion_ref")]
    named += [(key_of(o), "value", "evidence", "/observation_refs")
              for o in body["observation_refs"]]  # fmt: skip
    manifest = key_of(body["dependency_manifest_ref"])
    named.append((manifest, "inference", "mapping", "/dependency_manifest_ref"))
    named += [stated for use in one.uses for stated in use_dependencies(use)]
    return {Edge(node, as_stored(parent), *how) for parent, *how in named}


def _of_domain(edge: object, asked: Collection[Node]) -> bool:
    """Whether a domain's ``edge`` states a whole influence of one of ``asked`` on a node that can
    be the domain's own."""
    if type(edge) is not Edge or edge.parent not in asked or not named_exactly(edge.child):
        return False
    how = {"role": edge.role, "dependency_kind": edge.dependency_kind}
    return (
        edge.child[0] not in (ASSERTION, ATTACHMENT)
        and as_stored(edge.child) == edge.child
        and edge.dependency_kind in REFINES
        and edge_problem(how) is None
        and type(edge.selector) is str
    )


__all__ = [
    "ATTACHED_MAX",
    "DOMAINS",
    "NO_DOMAINS",
    "ConsumerDomain",
    "DependencyGraph",
]
