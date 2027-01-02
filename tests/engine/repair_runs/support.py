"""What the cases of the repair writer share."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import TRIGGERS, Classified, DependencyGraph, Node, contain
from engine.repair_runs import GraphImpacts, NewPlan
from tests.support.canonical_commits import TENANT
from tests.support.causal_lineage import Records, every_domain
from tests.support.repair_runs import RepairWorld, new_plan


def refused(work: Callable[[], Any], world: RepairWorld) -> str:
    """The code of a refusal that left every row as it was."""
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        work()
    assert world.written() == before
    return caught.value.code


class GraphWorld:
    """A repair over a real dependency graph of accepted records in memory."""

    def __init__(self, world: RepairWorld, monkeypatch: pytest.MonkeyPatch) -> None:
        self.world, self.records = world, Records()
        self.graph = DependencyGraph(self.records, domains=every_domain())
        plain = world.fixture.owners
        monkeypatch.setattr(
            world.fixture, "owners", lambda **more: plain(impacts=GraphImpacts(self.graph), **more)
        )

    def accept(self, name: str, *rests_on: Node, **members: Any) -> Node:
        return self.records.accept(name, *rests_on, tenant=TENANT, **members)

    def plan(self, *roots: Node, trigger: str = "source_correction", **members: Any) -> NewPlan:
        """RES04A's own containment of the roots as the graph is now, in a whole plan."""
        conn: Any = None
        found, graph = self.graph.impact_and_graph(conn, TENANT, roots)
        cause = Classified(TRIGGERS[trigger])
        return new_plan(contain(found, cause, graph.scope_of, graph.read), roots=roots, **members)
