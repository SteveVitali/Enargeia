"""The semantic leg of an F6 impact: ``engine.provenance.SemanticImpact`` over the one graph.

Where the two lineages end (ADR-294 §5). F6 says which released output rests on which admitted
resource, field policy and decision, manifest by manifest. This graph says which accepted
assertion rests on what. They meet in one place: an accepted assertion's use evaluation names the
F6 manifests of its input (``input_lineage_refs``), so those manifests are parents here. F6 gives
the manifests it reached; the answer is the accepted assertions below them. Nothing here reads or
writes an F6 record.

One adapter answers for one tenant's assertions. A question for nobody in particular, or for
another tenant, is answered with nothing and as not complete. F6's report has no name for support or
for a consumer domain's node: when one of them must be held, the answer is not complete either.
Otherwise ``complete`` is the graph's own: with one consumer domain not connected it is ``False``,
and F6 then completes no run.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass

from engine.provenance import SemanticImpactReport
from engine.semantic_acceptance import ASSERTION
from engine.use_policy import RecordVersion

from .graph import DependencyGraph
from .records import Connection

F6_MANIFEST = "F6.LineageManifest"


@dataclass(frozen=True, slots=True)
class TenantSemanticImpact:
    """``connect`` opens one read-only snapshot of the tenant's store, and ends it."""

    graph: DependencyGraph
    connect: Callable[[], AbstractContextManager[Connection]]
    tenant_id: str

    def affected(
        self, nodes: tuple[RecordVersion, ...], tenant_id: str | None
    ) -> SemanticImpactReport:
        if tenant_id != self.tenant_id:
            return SemanticImpactReport(False, ())
        roots = [(F6_MANIFEST, node.id, node.version) for node in nodes]
        with self.connect() as conn:
            found = self.graph.impact(conn, self.tenant_id, roots)
        held = sorted(node for node in found.held if node[0] == ASSERTION)
        named = tuple(RecordVersion(name, version) for _, name, version in held)
        return SemanticImpactReport(found.complete and len(named) == len(found.held), named)


__all__ = ["F6_MANIFEST", "TenantSemanticImpact"]
