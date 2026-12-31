"""Accepted assertions in memory, as ``engine.causal_lineage`` reads them, for its tests, its routes
and the browser server. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import copy
import hashlib
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import cache
from types import SimpleNamespace
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import (
    DOMAINS,
    Accepted,
    AcceptedLineage,
    DependencyGraph,
    Edge,
    Group,
    IndexCoverage,
    Node,
    as_stored,
    edges_checksum,
)
from engine.causal_lineage.records import CODEC, Listed, ScopeHeld
from engine.codec import VersionRef, encode
from engine.reconciliation import Attached, Unread
from engine.semantic_acceptance import (
    ASSERTION,
    AcceptedAssertion,
    AssertionIdentity,
    stated_dependencies,
)
from engine.semantic_eligibility import StoredControls
from engine.semantic_rules import freeze

from .canonical_commits import FixtureUse, available_witness
from .normalization import AT, Asked
from .reconciliation import proposal, text
from .release_holds import NO_HOLDS
from .semantic_eligibility import TENANT, FakeConnection, journey_chain

Doc = dict[str, Any]
RESTS: Final = ("selection", "negative_coverage")


def assertion(name: str, version: str = "1") -> Node:
    return ASSERTION, name, version


def receipt_of(group_id: str) -> VersionRef:
    """The receipt of an accepted group, named as the kernel names it."""
    return VersionRef("CommitGroupReceipt", f"receipt:{group_id}", "1", "c" * 64)


def manifest_edge(
    child: Node, parent: Node, role: str = RESTS[0], kind: str = RESTS[1], *selectors: str
) -> Doc:
    """An edge of a lineage manifest, as if the digest of what has a version were of its name."""

    def ref(node: Node) -> Doc:
        names = dict(zip(("kind", "id", "version"), node, strict=True))
        if not node[2]:
            return {m: names[m] for m in ("kind", "id")}
        return names | {"digest": hashlib.sha256(encode(list(node))).hexdigest()}

    return {"child": ref(child), "parent": ref(parent), "parent_scope": "A", "role": role,
            "dependency_kind": kind, "field_selectors": list(selectors) or ["/status"]}  # fmt: skip


@dataclass
class Held:
    """One accepted assertion of a tenant, and the edges that its change's manifest states of it."""

    tenant: str
    row: Accepted
    body: Doc
    stated: list[Doc]

    @property
    def accepted(self) -> AcceptedAssertion:
        one = self.row.identity
        digest = hashlib.sha256(encode([one.assertion_id, one.version, self.body])).hexdigest()
        envelope = freeze({"proposal": self.body, "record_digest": digest})
        rests = stated_dependencies(one, self.body, self.stated, self.row.scope_id)
        return AcceptedAssertion(one, self.body["effect_id"], self.row.scope_id, self.row.sequence,
                                 "lossless", envelope, rests)  # fmt: skip


@dataclass
class Commit:
    """One accepted group of a tenant: its commit in each member scope, in order of acceptance."""

    tenant: str
    members: dict[str, int]
    accepted_at: datetime


@dataclass
class Records(Asked):
    """``LineageRecords`` in memory, the latest accepted last. It answers as the statements of
    ``StoredLineage`` do: by the tenant, by the cut, by the scopes that may be read, and with the
    first or the latest of what does not fit. A test must not learn from it what no store does."""

    held: list[Held] = field(default_factory=list)
    commits: dict[str, Commit] = field(default_factory=dict)
    beside: dict[str, list[Doc]] = field(default_factory=dict)  # a group's edges of other children
    artifacts: dict[str, set[Node]] = field(default_factory=dict)  # that a group accepted
    attachments: list[tuple[str, Attached | Unread]] = field(default_factory=list)
    unreadable: set[str] = field(default_factory=set)  # groups whose stored rows disagree
    lost: set[str] = field(default_factory=set)  # artifacts whose bodies are not kept
    kept_in: str = "A"  # the scope that the artifacts are stored in
    octets: int = 1000  # of each accepted body, as the database counts them
    incoherent: bool | None = True

    def accept(
        self, name: str, *rests_on: Node | Doc, value: str = "Issued", scope: str = "A",
        version: str = "1", tenant: str = TENANT, use: str | None = None,
        group: str | None = None, closed: str | None = None, **members: Any,
    ) -> Node:  # fmt: skip
        """Accept the assertion with the next sequence of ``scope``, under the use ``use`` (its
        own: ``use-<name>``). ``rests_on``: assertions its manifest says excluded something, or
        whole edges of it. An accepted parent is named by its record digest."""
        body = copy.deepcopy(proposal()) | {"value": text(value)}
        body["current_policy_binding"]["f1_evaluation"]["id"] = use or f"use-{name}"
        body["support"][0]["observation_ref"]["id"] = f"observation-{name}"
        body |= members
        node = assertion(name, version)
        stated = [one if isinstance(one, dict) else self._edge(node, one) for one in rests_on]
        named = group or f"group-{name}"
        sequence = self.commit(named, scope, tenant=tenant)
        at = self.commits[named].accepted_at
        row = Accepted(
            AssertionIdentity(name, version), scope, sequence, named,
            body["current_policy_binding"], cause=closed,
            closed_at=None if closed is None else sequence + 1, accepted_at=at,
            ended_at=None if closed is None else at + timedelta(minutes=1),
        )  # fmt: skip
        self.held.append(Held(tenant, row, body, stated))
        return node

    def _edge(self, node: Node, parent: Node) -> Doc:
        edge = manifest_edge(node, parent)
        held = next((h for h in self.held if h.row.node == parent), None)
        if held is not None:
            edge["parent"]["digest"] = held.accepted.ref.digest
        return edge

    def commit(
        self, group: str, *scopes: str, tenant: str = TENANT, edges: Iterable[Doc] = (),
        artifacts: Iterable[Node] = (),
    ) -> int:  # fmt: skip
        """Have ``group`` accepted in ``scopes``, whatever it holds: a scope that it is not in yet
        gets its next sequence. ``artifacts``: what it accepts beside assertions. ``edges``: what
        its manifest says beside them. The last scope's sequence."""
        found = self.commits.setdefault(
            group, Commit(tenant, {}, AT + timedelta(minutes=len(self.commits) + 1))
        )
        for scope in scopes:
            others = [c.members[scope] for c in self.commits.values() if scope in c.members]
            found.members.setdefault(scope, 1 + max(others, default=0))
        self.beside.setdefault(group, []).extend(edges)
        self.artifacts.setdefault(group, set()).update(artifacts)
        return found.members[scopes[-1]]

    def attach(self, name: str, to: str, *observed: str, broken: bool = False) -> Node:
        """Support of the assertion ``to``, accepted in the next group of its scope."""
        held = next(h for h in self.held if h.row.identity.assertion_id == to)
        scope, group = held.row.scope_id, f"group-{name}"
        node: Node = ("SupportAttachment", name, "1")
        sequence = self.commit(group, scope, tenant=held.tenant, artifacts=[node])
        use = copy.deepcopy(held.body["current_policy_binding"])
        use["f1_evaluation"]["id"] = f"use-{name}"
        body = {
            "observation_refs": [{"kind": "C201.NativeObservationV2", "id": o} for o in observed],
            "dependency_manifest_ref": dict(zip(("kind", "id", "version"), self.manifest(group),
                                                strict=True)),
        }  # fmt: skip
        ref = VersionRef("SupportAttachment", name, "1", "b" * 64)
        one: Attached | Unread = Attached(ref, held.accepted.ref, scope, sequence, freeze(body),
                                          (freeze(use),))  # fmt: skip
        if broken:
            one = Unread("attachment_rows_differ", name, scope)
        self.attachments.append((to, one))
        return node

    @staticmethod
    def manifest(group: str) -> Node:
        return "DependencyManifest", f"lineage-{group}", "1"

    # --- what the graph and the reader ask ----------------------------------------------------

    def _by(self, commit: Commit, tenant: str, cut: Mapping[str, int] | None) -> dict[str, int]:
        """The members of the tenant's group that are within the cut."""
        return {s: n for s, n in commit.members.items() if commit.tenant == tenant
                and (cut is None or n <= cut.get(s, 0))}  # fmt: skip

    def _mine(self, tenant: str, cut: Mapping[str, int] | None) -> list[Held]:
        """In the order of their groups' acceptance."""
        order = {group: n for n, group in enumerate(self.commits)}
        mine = [h for h in self.held if h.tenant == tenant
                and (cut is None or h.row.sequence <= cut.get(h.row.scope_id, 0))]  # fmt: skip
        return sorted(mine, key=lambda h: (order[h.row.group_id], h.row.node))

    def scopes(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int] | None
    ) -> dict[str, ScopeHeld]:
        found: dict[str, list[int]] = {}
        for commit in self.commits.values():
            for scope, sequence in self._by(commit, tenant_id, cut).items():
                found.setdefault(scope, []).append(sequence)
        counts = Counter(h.row.scope_id for h in self._mine(tenant_id, cut))
        return {s: ScopeHeld(counts[s], len(all_of), max(all_of)) for s, all_of in found.items()}

    def elsewhere(self, conn: Any, tenant_id: str, scopes: Iterable[str]) -> set[str]:
        return set(self.scopes(conn, tenant_id, None)) - set(scopes)

    def listed(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int], most: int
    ) -> Sequence[Listed]:
        def rows() -> list[Listed]:
            whole = []
            for group, commit in self.commits.items():
                if not self._by(commit, tenant_id, cut):
                    continue
                held = sorted((h.row for h in self.held if h.row.group_id == group),
                              key=lambda r: r.node)  # fmt: skip
                named = tuple((r.node, r.scope_id) for r in held)
                octets = self.octets * (1 + len(held))
                whole.append(Listed(group, dict(commit.members), named, octets))
            return whole[:most]

        found: Sequence[Listed] = self.ask("listed", rows)
        return found

    def latest(
        self, conn: Any, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Accepted]:  # fmt: skip
        def named(held: Held) -> bool:
            row, body = held.row, held.body
            ids = (row.identity.assertion_id, row.group_id, body["subject"]["id"],
                   body["predicate"]["id"])  # fmt: skip
            return only is None or only in ids

        rows = [h.row for h in self._mine(tenant_id, None) if named(h)]
        rows.sort(key=lambda r: r.accepted_at or AT, reverse=True)  # stable within a group
        found: Sequence[Accepted] = self.ask("latest", lambda: rows[:most])
        return found

    def named(
        self, conn: Any, tenant_id: str, identities: Iterable[AssertionIdentity],
        cut: Mapping[str, int] | None = None,
    ) -> Sequence[Accepted]:  # fmt: skip
        asked = set(identities)
        return [h.row for h in self._mine(tenant_id, cut) if h.row.identity in asked]

    def group(self, conn: Any, tenant_id: str, group_id: str) -> Group:
        self.asked.append(f"group {group_id}")
        commit = self.commits.get(group_id)
        if group_id in self.unreadable or commit is None or commit.tenant != tenant_id:
            raise CommitRefusal("accepted_index_differs", "unavailable", group_id)
        mine = [h for h in self._mine(tenant_id, None) if h.row.group_id == group_id]
        edges = [e for h in mine for e in h.stated] + self.beside.get(group_id, [])
        accepted = tuple(h.accepted for h in mine)
        artifacts = frozenset(as_stored(node) for node in self.artifacts[group_id])
        manifest = self.manifest(group_id)
        return Group(accepted, tuple(edges), receipt_of(group_id), manifest, artifacts)

    def received(self, conn: Any, tenant_id: str, receipt: VersionRef) -> str | None:
        """By its name alone, as the kernel gives it (``acceptance.accept``): no group ID."""
        return next((group for group, commit in self.commits.items() if commit.tenant == tenant_id
                     and replace(receipt, digest="c" * 64) == receipt_of(group)), None)  # fmt: skip

    def artifact(self, conn: Any, node: Node, scopes: Iterable[str]) -> Doc | None:
        self.asked.append(f"artifact {node[1]}")
        body = None if node[1] in self.lost else stored_artifact(node[1])
        exact = body is not None and body["artifact"]["kind"] == node[0]
        return body if exact and self.kept_in in set(scopes) else None

    def attached(
        self, conn: Any, tenant_id: str, assertions: Sequence[AcceptedAssertion],
        cut: Mapping[str, int], most: int,
    ) -> Sequence[Attached | Unread]:  # fmt: skip
        """As ``support_at``: what is attached within the cut, in the order of its commits."""
        named = {a.identity.assertion_id for a in assertions}
        found = []
        for to, one in self.attachments:
            name = one.name if isinstance(one, Unread) else one.ref.id
            commit = self.commits[f"group-{name}"]
            if to in named and one.scope_id in self._by(commit, tenant_id, cut):
                found.append(((one.scope_id, commit.members[one.scope_id], name), one))
        return [one for _, one in sorted(found, key=lambda f: f[0])][:most]

    def index(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int], most: int
    ) -> Sequence[Edge]:  # fmt: skip
        rows = [Edge(h.row.node, as_stored(d.parent), d.role, d.dependency_kind, d.field_selector)
                for h in self._mine(tenant_id, cut) for d in h.accepted.dependencies]  # fmt: skip
        found: Sequence[Edge] = self.ask("index", lambda: rows)
        return found[:most]

    def coherent(self, conn: Any, cut: Mapping[str, int]) -> bool | None:
        return self.incoherent

    def frontier(self, conn: Any, tenant_id: str, group_id: str) -> dict[str, int] | None:
        """What the group and everything accepted before it is."""
        mine = {group: c for group, c in self.commits.items() if c.tenant == tenant_id}
        if group_id not in mine:
            return None
        found: dict[str, int] = {}
        for group, commit in mine.items():
            for scope, sequence in commit.members.items():
                found[scope] = max(found.get(scope, 0), sequence)
            if group == group_id:
                break
        return found


@cache
def _artifacts() -> Mapping[str, Doc]:
    return journey_chain().records


def stored_artifact(name: str) -> Doc | None:
    """The review journey's artifact of this ID: its activation, its program's closure."""
    return copy.deepcopy(_artifacts().get(name))


def coverage_of(records: Records, tenant: str = TENANT, **changes: Any) -> Any:
    """The owner of one generation that covers all of ``records`` exactly, but for ``changes``."""
    knowledge = {s: held.last for s, held in records.scopes(None, tenant, None).items()}
    held = IndexCoverage(
        VersionRef("ReverseIndexGeneration", "generation-1", "1", "d" * 64),
        frozenset(knowledge), knowledge, CODEC, True,
        edges_checksum(records.index(None, tenant, knowledge, 10**6)),
    )  # fmt: skip
    held = replace(held, **changes)
    return SimpleNamespace(current=lambda conn, tenant_id: held)


@dataclass
class Domain(Asked):
    """One consumer domain: the edges it has, or whatever ``answers['dependents']`` says."""

    edges: list[Edge] = field(default_factory=list)

    def dependents(
        self, conn: Any, tenant_id: str, parents: Sequence[Node], cut: Any, most: int
    ) -> Any:  # fmt: skip
        return self.ask("dependents", lambda: [e for e in self.edges if e.parent in parents])


def every_domain(**edges: Iterable[Edge]) -> dict[str, Any]:
    """Every consumer domain connected; ``edges``: what one of them has."""
    return {name: Domain(edges=list(edges.get(name, ()))) for name in DOMAINS}


@dataclass
class LineageWorld:
    """The graph and its reader over ``records``, with the fixture's use gate and control."""

    records: Records = field(default_factory=Records)
    use: FixtureUse = field(default_factory=FixtureUse)
    witness: Any = available_witness
    conn: Any = field(default_factory=FakeConnection)
    options: dict[str, Any] = field(default_factory=dict)  # of the graph
    holds: Any = NO_HOLDS

    def graph(self, **options: Any) -> DependencyGraph:
        return DependencyGraph(self.records, **(self.options | options))

    def reader(self) -> AcceptedLineage:
        generations: Any = SimpleNamespace()
        controls = StoredControls(self.witness, generations)
        return AcceptedLineage(self.graph(), self.use, controls, self.holds)

    @contextmanager
    def connect(self) -> Iterator[Any]:
        yield self.conn


__all__ = [
    "Commit",
    "Domain",
    "Held",
    "LineageWorld",
    "Records",
    "assertion",
    "coverage_of",
    "every_domain",
    "manifest_edge",
    "receipt_of",
    "stored_artifact",
]
