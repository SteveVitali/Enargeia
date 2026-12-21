"""The F6 provenance authority: one owner of lineage, barriers, dispositions and propagation runs.

``ProvenanceAuthority`` composes the lineage book, the barrier book, the retention dispositions
and the propagation runs with the current-control witness and the current policy source it is
given (never a second control or policy owner), the registered layer consumer adapters and the
semantic impact seam. It is the sole F6 lawful-retention, all-input policy lineage and
propagation-run authority; the physical copy/disposition handlers and the semantic impact and
recompute are its consumers' adapters, not second F6 writers.

``release`` is the all-input check before every read and release (F6 §2 steps 2-6): the output's
complete lineage, no effective barrier covering anything it depends on at that gate, then the
one use-policy ``gate`` with the output's own retention disposition (``retention_allowed`` only
while it currently retains). Lineage or barrier withholding returns ``Withheld`` carrying the
exact F3 failure; nothing is released. ``impact`` is the lineage traversal plus the semantic
impact leg; without a semantic impact adapter the impact is incomplete for the declared scope,
so no run behind it can complete. In-process store (a durable F6 store is owed).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from threading import Lock
from typing import Final, Protocol

from engine import use_policy
from engine.control import CurrentControl
from engine.use_policy import (
    Binding,
    Evaluation,
    GateFailure,
    PolicySource,
    RecordVersion,
    ReleaseAudience,
    gate_failure,
)

from .barriers import Barrier, BarrierBook
from .dispositions import Disposition, accept_disposition
from .lineage import Impact, LineageBook
from .propagation import AdapterRegistry, PropagationRuns, Run
from .records import ArtifactKey, RecordRejected
from .recovery import (
    ReplayOutcome,
    RestoreVerdict,
    SnapshotItem,
    replay_outcome,
    restore_verdicts,
)

# The use-policy gate stage of a release -> the F6 barrier gates it must pass.
STAGE_GATES: Final = {
    "intake": ("acquisition", "storage", "derivation"),
    "commit": ("commit",),
    "publication": ("publication",),
    "serve": ("serve",),
    "replay": ("replay",),
}


@dataclass(frozen=True, slots=True)
class SemanticImpactReport:
    """The semantic impact owner's answer for the lineage nodes it was given."""

    complete: bool
    affected: tuple[RecordVersion, ...]


class SemanticImpact(Protocol):
    """The semantic impact and recompute owner's seam: which meaning depends on these nodes."""

    def affected(self, nodes: tuple[RecordVersion, ...]) -> SemanticImpactReport: ...


@dataclass(frozen=True, slots=True)
class ImpactReadout:
    """A lineage traversal with its semantic leg and its F6 impact state."""

    lineage: Impact
    semantic: SemanticImpactReport | None
    omissions: tuple[str, ...]

    @property
    def impact_state(self) -> str:
        return "incomplete" if self.omissions else "complete_for_declared_scope"


@dataclass(frozen=True, slots=True)
class Withheld:
    """A release withheld before the gate: why (internal), which barriers, the exact failure."""

    reason: str
    barriers: tuple[RecordVersion, ...]
    failure: GateFailure


class ProvenanceAuthority:
    """The sole F6 provenance authority (module docstring)."""

    def __init__(
        self,
        *,
        policy: PolicySource,
        control: CurrentControl,
        adapters: AdapterRegistry | None = None,
        semantic_impact: SemanticImpact | None = None,
    ) -> None:
        self.policy = policy
        self.control = control
        self.adapters = adapters or AdapterRegistry()
        self.semantic_impact = semantic_impact
        self.lineage = LineageBook()
        self.barriers = BarrierBook()
        self.runs = PropagationRuns()
        self._lock = Lock()
        self._dispositions: dict[RecordVersion, Disposition] = {}

    # --- dispositions ---------------------------------------------------------------------

    def record_disposition(self, raw: object) -> Disposition:
        """Accept one disposition; the same ref with another body is refused (immutable)."""
        disposition = accept_disposition(raw)
        with self._lock:
            known = self._dispositions.get(disposition.ref)
            if known is not None:
                if known.record != disposition.record:
                    raise RecordRejected("immutable", [f"disposition {disposition.ref}"])
                return known
            self._dispositions[disposition.ref] = disposition
        return disposition

    def disposition(self, ref: RecordVersion) -> Disposition | None:
        with self._lock:
            return self._dispositions.get(ref)

    # --- impact and release ---------------------------------------------------------------

    def impact(
        self,
        roots: Iterable[RecordVersion | ArtifactKey],
        direction: str,
        max_depth: int,
        max_nodes: int,
        max_edges: int,
    ) -> ImpactReadout:
        """The bounded lineage impact plus the semantic leg (module docstring)."""
        lineage = self.lineage.impact(roots, direction, max_depth, max_nodes, max_edges)
        omissions = set(lineage.omissions)
        semantic = None
        if self.semantic_impact is None:
            omissions.add("semantic_impact_unavailable")
        else:
            try:
                semantic = self.semantic_impact.affected(lineage.nodes)
            except Exception:
                semantic = None
            if type(semantic) is not SemanticImpactReport or semantic.complete is not True:
                omissions.add("semantic_impact_incomplete")
        return ImpactReadout(lineage, semantic, tuple(sorted(omissions)))

    def release(
        self,
        manifest: RecordVersion,
        evaluation: Evaluation | None,
        *,
        act: str,
        stage: str,
        release: ReleaseAudience,
        evidence_locator: str,
        now: datetime,
        product: str | None = None,
    ) -> Binding | GateFailure | Withheld:
        """The all-input release check of one output (module docstring)."""
        if stage not in STAGE_GATES:
            raise ValueError(f"unknown stage {stage!r}")
        completeness = self.lineage.completeness(manifest)
        found = self.lineage.get(manifest)
        if not completeness.complete or found is None:
            return Withheld("lineage_incomplete", (), gate_failure("evaluation_unavailable", stage))
        covering = {
            b.ref
            for name in STAGE_GATES[stage]
            for b in self.barriers.covering(
                name, completeness.artifacts, completeness.resources, release.tenant_id, product
            )
        }
        if covering:
            failure = gate_failure("evaluation_unavailable", stage)
            return Withheld("serving_barrier", tuple(sorted(covering)), failure)
        disposition = self.disposition(found.retention_ref)
        # The root binds the gate function (ADR-087 §5); it is reached through the package.
        return use_policy.gate(
            evaluation,
            act=act,
            stage=stage,
            policy=self.policy,
            control=self.control,
            retention_ref=found.retention_ref,
            retention_allowed=disposition is not None and disposition.retains_now(now),
            evidence_locator=evidence_locator,
            release=release,
            now=now,
        )

    # --- barriers and runs ----------------------------------------------------------------

    def install_barrier(
        self, barrier_id: str, expected: RecordVersion, containment_evidence: Sequence[object],
        now: datetime,
    ) -> Barrier:  # fmt: skip
        """Install a proposed barrier under the current-control witness."""
        evidence = [dict(e) for e in containment_evidence if isinstance(e, dict)]
        if len(evidence) != len(containment_evidence):
            raise RecordRejected("schema", ["containment evidence is a list of EvidenceRef"])
        return self.barriers.install(
            barrier_id, expected=expected, control=self.control, policy=self.policy,
            containment_evidence=evidence, now=now,
        )  # fmt: skip

    def advance(
        self, run_id: str, expected_revision: int, now: datetime, impact_state: str | None = None
    ) -> Run:
        """One bounded step of a run through every registered layer consumer."""
        run = self.runs.current(run_id)
        barrier = None if run is None else self.barriers.current(run.record["barrier_ref"]["id"])
        return self.runs.advance(
            run_id, expected_revision=expected_revision, barrier=barrier,
            adapters=self.adapters, dispositions=self.disposition, control=self.control, now=now,
            impact_state=impact_state,
        )  # fmt: skip

    # --- restore and replay ---------------------------------------------------------------

    def corrected(self) -> tuple[RecordVersion, ...]:
        """Every manifest a correction directive of a run names."""
        found = set()
        for run in self.runs.runs():
            directive = run.record["directive"]
            if "correct" in directive["actions"]:
                found |= {RecordVersion(r["id"], r["version"])
                          for r in directive["affected_lineage_refs"]}  # fmt: skip
        return tuple(sorted(found))

    def restore(
        self, items: Iterable[SnapshotItem], tenant_id: str | None, now: datetime
    ) -> tuple[RestoreVerdict, ...]:
        return restore_verdicts(
            items, tenant_id=tenant_id, lineage=self.lineage, barriers=self.barriers,
            dispositions=self.disposition, control=self.control, policy=self.policy, now=now,
        )  # fmt: skip

    def replay(
        self, manifest: RecordVersion, tenant_id: str | None, now: datetime
    ) -> ReplayOutcome:
        return replay_outcome(
            manifest, tenant_id=tenant_id, corrected=self.corrected(), lineage=self.lineage,
            barriers=self.barriers, dispositions=self.disposition, control=self.control,
            policy=self.policy, now=now,
        )  # fmt: skip


__all__ = [
    "STAGE_GATES",
    "ImpactReadout",
    "ProvenanceAuthority",
    "SemanticImpact",
    "SemanticImpactReport",
    "Withheld",
]
