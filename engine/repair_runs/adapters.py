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

from engine.causal_lineage import ASSERTION, DependencyGraph
from engine.codec import VersionRef
from engine.provenance import (
    FRONTING_GATE,
    LAYER_IDS,
    BarrierBook,
    PropagationRuns,
    artifact_key,
)
from engine.use_policy import body_sha256

from .containment import Installed
from .obligations import CONTROLLED, RECIPIENTS
from .ports import CurrentBarrier, LayerAnswer
from .records import Connection, Doc

BARRIER_KIND: Final = "ServingBarrier"
PROPAGATION_KIND: Final = "PropagationRun"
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
    its evidence."""

    runs: PropagationRuns

    def answer(
        self, conn: Connection, tenant_id: str, action: Doc, barrier: VersionRef | None
    ) -> LayerAnswer | None:
        for named in action["evidence_refs"]:
            if named["kind"] == PROPAGATION_KIND and "version" in named:
                break
        else:
            return None
        run = self.runs.current(named["id"])
        if run is None or barrier is None:
            return None
        stands = exact_ref(PROPAGATION_KIND, run.run_id, str(run.revision), run.record)
        fronted = run.record["barrier_ref"]["id"] == barrier.id
        if stands.to_json() != dict(named) or not fronted:
            return None
        if run.record["impact_scope"]["tenant_id"] != tenant_id:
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
        told = action["layer"] == RECIPIENTS and any(
            r["obligation_state"] == "fulfilled_to_defined_extent"
            for r in run.record["recipient_repairs"]
        )  # fmt: skip
        return LayerAnswer(state, "notice" if told else "disposition")


@dataclass(frozen=True, slots=True)
class GraphImpacts:
    """``Impacts`` over the dependency graph, read again at the plan's own base."""

    graph: DependencyGraph

    def complete(self, conn: Connection, tenant_id: str, plan: Doc, held: Installed) -> bool | None:
        if not held.base or not held.roots:
            return None
        found = self.graph.impact(conn, tenant_id, held.roots, dict(held.base))
        return found.complete and not (found.held & held.clear)


__all__ = [
    "BARRIER_KIND",
    "PROPAGATION_KIND",
    "GraphImpacts",
    "PropagationLayers",
    "ServingBarriers",
    "exact_ref",
]
