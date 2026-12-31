"""Accepted assertions in memory, as ``engine.causal_lineage`` reads them, for its tests, its routes
and the browser server. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import timedelta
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
    edges_checksum,
)
from engine.causal_lineage.records import CODEC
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
from .semantic_eligibility import TENANT, FakeConnection, journey_chain

Doc = dict[str, Any]
RESTS: Final = ("selection", "negative_coverage")


def assertion(name: str, version: str = "1") -> Node:
    return ASSERTION, name, version


def manifest_edge(
    child: Node, parent: Node, role: str = RESTS[0], kind: str = RESTS[1], *selectors: str
) -> Doc:
    def ref(node: Node) -> Doc:
        names = dict(zip(("kind", "id", "version"), node, strict=True))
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
class Records(Asked):
    """``LineageRecords`` in memory, the latest accepted last."""

    held: list[Held] = field(default_factory=list)
    beside: dict[str, list[Doc]] = field(default_factory=dict)  # a group's edges of other children
    attachments: list[tuple[str, Attached | Unread]] = field(default_factory=list)
    unreadable: set[str] = field(default_factory=set)  # groups whose stored rows disagree
    lost: set[str] = field(default_factory=set)  # artifacts whose bodies are not kept
    incoherent: bool | None = True

    def accept(
        self, name: str, *rests_on: Node | Doc, value: str = "Issued", scope: str = "A",
        version: str = "1", tenant: str = TENANT, use: str | None = None,
        group: str | None = None, closed: str | None = None, **members: Any,
    ) -> Node:  # fmt: skip
        """Accept the assertion with the next sequence of ``scope``, under the use ``use`` (its
        own: ``use-<name>``). ``rests_on``: assertions its manifest says excluded something, or
        whole edges of it."""
        body = copy.deepcopy(proposal()) | {"value": text(value)}
        body["current_policy_binding"]["f1_evaluation"]["id"] = use or f"use-{name}"
        body["support"][0]["observation_ref"]["id"] = f"observation-{name}"
        body |= members
        node = assertion(name, version)
        stated = [one if isinstance(one, dict) else manifest_edge(node, one) for one in rests_on]
        sequence = 1 + max((h.row.sequence for h in self.held if h.row.scope_id == scope),
                           default=0)  # fmt: skip
        row = Accepted(
            AssertionIdentity(name, version), scope, sequence, group or f"group-{name}",
            body["current_policy_binding"], len(encode(body)), cause=closed,
            closed_at=None if closed is None else sequence + 1,
            accepted_at=AT + timedelta(minutes=sequence),
            ended_at=None if closed is None else AT + timedelta(minutes=sequence + 1),
        )  # fmt: skip
        self.held.append(Held(tenant, row, body, stated))
        return node

    def attach(self, name: str, to: str, *observed: str, broken: bool = False) -> Node:
        held = next(h for h in self.held if h.row.identity.assertion_id == to)
        body = {"observation_refs": [{"kind": "C201.NativeObservationV2", "id": o}
                                     for o in observed]}  # fmt: skip
        ref = VersionRef("SupportAttachment", name, "1", "b" * 64)
        one: Attached | Unread = Attached(ref, held.accepted.ref, held.row.scope_id,
                                          held.row.sequence, freeze(body))  # fmt: skip
        if broken:
            one = Unread("attachment_rows_differ", name, held.row.scope_id)
        self.attachments.append((to, one))
        return "SupportAttachment", name, "1"

    # --- what the graph and the reader ask ----------------------------------------------------

    def _mine(self, tenant: str, cut: Mapping[str, int] | None) -> list[Held]:
        return [h for h in self.held if h.tenant == tenant
                and (cut is None or h.row.sequence <= cut.get(h.row.scope_id, 0))]  # fmt: skip

    def scopes(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int] | None
    ) -> dict[str, tuple[int, int]]:
        found: dict[str, tuple[int, int]] = {}
        for held in self._mine(tenant_id, cut):
            count, last = found.get(held.row.scope_id, (0, 0))
            found[held.row.scope_id] = count + 1, max(last, held.row.sequence)
        return found

    def elsewhere(self, conn: Any, tenant_id: str, scopes: Iterable[str]) -> set[str]:
        return {h.row.scope_id for h in self._mine(tenant_id, None)} - set(scopes)

    def listed(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int], most: int
    ) -> Sequence[Accepted]:
        rows = [h.row for h in self._mine(tenant_id, cut)]
        first = {row.group_id: n for n, row in reversed(list(enumerate(rows)))}
        found: Sequence[Accepted] = self.ask(
            "listed", lambda: sorted(rows, key=lambda r: (first[r.group_id], r.node))[:most]
        )
        return found

    def latest(
        self, conn: Any, tenant_id: str, only: str | None, most: int
    ) -> Sequence[Accepted]:  # fmt: skip
        def named(held: Held) -> bool:
            row, body = held.row, held.body
            ids = (row.identity.assertion_id, row.group_id, body["subject"]["id"],
                   body["predicate"]["id"])  # fmt: skip
            return only is None or only in ids

        rows = [h.row for h in reversed(self._mine(tenant_id, None)) if named(h)]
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
        mine = [h for h in self._mine(tenant_id, None) if h.row.group_id == group_id]
        if group_id in self.unreadable or not mine:
            raise CommitRefusal("accepted_index_differs", "unavailable", group_id)
        edges = [e for h in mine for e in h.stated] + self.beside.get(group_id, [])
        receipt = VersionRef("CommitGroupReceipt", group_id, "1", "c" * 64)
        return Group(tuple(h.accepted for h in mine), tuple(edges), receipt)

    def artifact(self, conn: Any, node: Node, scopes: Iterable[str]) -> Doc | None:
        self.asked.append(f"artifact {node[1]}")
        return None if node[1] in self.lost else stored_artifact(node[1])

    def attached(
        self, conn: Any, tenant_id: str, assertions: Sequence[AcceptedAssertion],
        cut: Mapping[str, int], most: int,
    ) -> Sequence[Attached | Unread]:  # fmt: skip
        named = {a.identity.assertion_id for a in assertions}
        return [a for to, a in self.attachments if to in named][:most]

    def index(
        self, conn: Any, tenant_id: str, cut: Mapping[str, int], most: int
    ) -> Sequence[Edge]:  # fmt: skip
        rows = [Edge(h.row.node, d.parent, d.role, d.dependency_kind, d.field_selector)
                for h in self._mine(tenant_id, cut) for d in h.accepted.dependencies]  # fmt: skip
        found: Sequence[Edge] = self.ask("index", lambda: rows)
        return found[:most]

    def coherent(self, conn: Any, cut: Mapping[str, int]) -> bool | None:
        return self.incoherent

    def frontier(self, conn: Any, tenant_id: str, group_id: str) -> dict[str, int] | None:
        """What the group and everything accepted before it is."""
        mine = self._mine(tenant_id, None)
        last = max((n for n, h in enumerate(mine) if h.row.group_id == group_id), default=None)
        if last is None:
            return None
        found: dict[str, int] = {}
        for held in mine[: last + 1]:
            found[held.row.scope_id] = max(found.get(held.row.scope_id, 0), held.row.sequence)
        return found


@cache
def _artifacts() -> Mapping[str, Doc]:
    return journey_chain().records


def stored_artifact(name: str) -> Doc | None:
    """The review journey's artifact of this ID: its activation, its program's closure."""
    return copy.deepcopy(_artifacts().get(name))


def coverage_of(records: Records, tenant: str = TENANT, **changes: Any) -> Any:
    """The owner of one generation that covers all of ``records`` exactly, but for ``changes``."""
    knowledge = {s: last for s, (_, last) in records.scopes(None, tenant, None).items()}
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

    def graph(self, **options: Any) -> DependencyGraph:
        return DependencyGraph(self.records, **(self.options | options))

    def reader(self) -> AcceptedLineage:
        generations: Any = SimpleNamespace()
        return AcceptedLineage(self.graph(), self.use, StoredControls(self.witness, generations))

    @contextmanager
    def connect(self) -> Iterator[Any]:
        yield self.conn


__all__ = [
    "Domain",
    "Held",
    "LineageWorld",
    "Records",
    "assertion",
    "coverage_of",
    "every_domain",
    "manifest_edge",
    "stored_artifact",
]
