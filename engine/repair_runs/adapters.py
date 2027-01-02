"""The landed owners as the repair writer's ports (ADR-303, ADR-304). The shipped runtime
constructs none of them.

F6 (``engine.provenance``) is the authority for the copies of a layer and for barriers. This
package is the authority for what one repair still owes. An F6 record becomes evidence of a repair
by exact reference: its kind, ID, version and the SHA-256 of its body. F6 has no word for an action
that does not apply, so it never confirms one.

No landed owner makes a control receipt or a comparison receipt, so there is no adapter for either.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.causal_lineage import ASSERTION, DependencyGraph, Node
from engine.codec import VersionRef
from engine.provenance import (
    FRONTING_GATE,
    LAYER_IDS,
    BarrierBook,
    PropagationRuns,
    Run,
    artifact_key,
)
from engine.use_policy import body_sha256

from .containment import Installed
from .obligations import CONTROLLED, RECIPIENTS
from .ports import CurrentBarrier, CurrentImpact, LayerAnswer
from .records import Connection, Doc

BARRIER_KIND: Final = "ServingBarrier"
PROPAGATION_KIND: Final = "PropagationRun"
IMPACT_COMPLETE: Final = "complete_for_declared_scope"
_LAYER: Final = {layer[:3]: layer for layer in LAYER_IDS}


_F6_TYPE: Final = {ASSERTION: "F3.AssertionVersion"}  # what F6 calls an accepted assertion


def _f6(kind: str, name: str, version: str | None) -> tuple[str, ...]:
    return "versioned_owned_record", _F6_TYPE.get(kind, kind), name, str(version)


def exact_ref(kind: str, name: str, version: str, body: Mapping[str, Any]) -> VersionRef:
    return VersionRef(kind, name, version, body_sha256(body))


@dataclass(frozen=True, slots=True)
class ServingBarriers:
    """``Barriers`` over the F6 barrier book."""

    book: BarrierBook

    def current(
        self, conn: Connection, tenant_id: str, scope_id: str, ref: VersionRef, held: Installed
    ) -> CurrentBarrier | None:
        """The barrier, if it is the current version, serves nobody of this tenant and covers what
        is held. A set of artifacts covers a containment only if it names each root and each held
        node; one that holds whole scopes, or everything, needs the whole tenant withheld."""
        found = self.book.current(ref.id)
        if found is None or not found.effective or found.tenant_id != tenant_id:
            return None
        stands = exact_ref(BARRIER_KIND, found.ref.id, found.ref.version, found.record)
        if stands != ref or FRONTING_GATE not in found.record["enforcement_gates"]:
            return None
        scope = found.record["scope"]
        if scope["precision"] == "tenant_use":
            return CurrentBarrier(ref)
        if scope["precision"] != "artifact_set" or held.whole or held.scopes:
            return None
        named = {artifact_key(a) for a in scope["artifact_refs"]}
        nodes = {_f6(*node) for node in (*held.held, *held.roots)}
        return CurrentBarrier(ref) if nodes <= named else None


@dataclass(frozen=True, slots=True)
class PropagationLayers:
    """``LayerOwner`` over the F6 propagation runs. The action names the run by exact reference in
    its evidence; of the revisions it names, only the current one speaks.

    F6 shows which artifacts a layer worked on, and nothing about the scope of an action: its
    ``impact_scope`` is its barrier's. So an action that names no target is answered by no F6 run,
    and neither is one of a run whose own impact is not complete."""

    runs: PropagationRuns

    def answer(
        self, conn: Connection, tenant_id: str, action: Doc, barrier: VersionRef | None
    ) -> LayerAnswer | None:
        if barrier is None or not action["target_refs"]:
            return None
        found = {
            self._of(run, tenant_id, action, barrier)
            for named in action["evidence_refs"]
            if (run := self._current(named)) is not None
        } - {None}
        return found.pop() if len(found) == 1 else None  # two that differ settle nothing

    def _current(self, named: Doc) -> Run | None:
        """The run that ``named`` refers to, at exactly the revision it is at now."""
        if named["kind"] != PROPAGATION_KIND or "version" not in named:
            return None
        run = self.runs.current(named["id"])
        if run is None:
            return None
        stands = exact_ref(PROPAGATION_KIND, run.run_id, str(run.revision), run.record)
        return run if stands.to_json() == dict(named) else None

    def _of(self, run: Run, tenant_id: str, action: Doc, barrier: VersionRef) -> LayerAnswer | None:
        if run.record["barrier_ref"]["id"] != barrier.id:
            return None
        if run.record["impact_scope"]["tenant_id"] != tenant_id:
            return None
        if run.record["impact_state"] != IMPACT_COMPLETE:
            return None
        outcome = run.outcome(_LAYER[action["layer"]])
        worked = {artifact_key(a) for a in outcome["affected_refs"]}
        asked = {_f6(t["kind"], t["id"], t.get("version")) for t in action["target_refs"]}
        if not asked <= worked:
            return None
        state = str(outcome["state"])
        kept = state in ("restricted_retained", "uncontrolled") and action["layer"] in CONTROLLED
        if kept and "delete" in run.record["directive"]["actions"]:
            return LayerAnswer("requires_decision")  # F6 leaves such a run undecided itself
        # F6 does not say which duty is of which target, so every duty of the run counts.
        duties = [r["obligation_state"] for r in run.record["recipient_repairs"]]
        told = action["layer"] == RECIPIENTS and set(duties) == {"fulfilled_to_defined_extent"}
        return LayerAnswer(state, "notice" if told else "disposition")


@dataclass(frozen=True, slots=True)
class GraphImpacts:
    """``Impacts`` over the dependency graph: at the plan's own base, and at the last commits."""

    graph: DependencyGraph

    def complete(self, conn: Connection, tenant_id: str, plan: Doc, held: Installed) -> bool | None:
        if not held.base or not held.roots:
            return None
        found, graph = self.graph.impact_and_graph(conn, tenant_id, held.roots, dict(held.base))
        # What was not read there, as what was accepted since, nobody has shown to be clear.
        return found.complete and held.clear <= graph.read - found.held

    def now(self, conn: Connection, tenant_id: str, held: Installed) -> CurrentImpact | None:
        if not held.roots:
            return None
        found, graph = self.graph.impact_and_graph(conn, tenant_id, held.roots)
        reached = frozenset((node, graph.scope_of.get(node)) for node in found.held)
        return CurrentImpact(found.complete, reached)

    def never_accepted(
        self, conn: Connection, tenant_id: str, roots: frozenset[Node]
    ) -> frozenset[Node] | None:
        """Only of an assertion or support, of which the graph has every one (``unread_roots``),
        and only where it has read all that was accepted and every consumer domain answered: what
        rests on the name may be in the rest. Of any other kind it knows what it came to, and not
        what there is."""
        found, graph = self.graph.impact_and_graph(conn, tenant_id, roots)
        if graph.unread or graph.scopes or graph.stopped or graph.uncovered:
            return None
        named = {node for edge in graph.edges for node in (edge.child, edge.parent)}
        named |= graph.accepted_in.keys()
        return frozenset(root for root in found.unread_roots if root not in named)


__all__ = [
    "BARRIER_KIND",
    "PROPAGATION_KIND",
    "GraphImpacts",
    "PropagationLayers",
    "ServingBarriers",
    "exact_ref",
]
