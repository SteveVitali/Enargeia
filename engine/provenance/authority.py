"""The F6 provenance authority: one owner of lineage, barriers, dispositions and propagation runs.

``ProvenanceAuthority`` composes the lineage book, the barrier book, the retention dispositions
and the propagation runs with the current-control witness and the current policy source it is
given (never a second control or policy owner), the registered layer consumer adapters and the
semantic impact seam. It is the sole F6 lawful-retention, all-input policy lineage and
propagation-run authority; the physical copy/disposition handlers and the semantic impact and
recompute are its consumers' adapters, not second F6 writers.

``release`` is the all-input check before every read and release (F6 §2 steps 2-6): the output's
complete lineage, its tenant scope, nothing in its closure erased or withdrawn, no effective
barrier covering anything it depends on at that gate, an evaluation of exactly this output whose
resources, field policies and (for a permit) decisions cover its whole closure (ADR-133 §2), then
the one use-policy ``gate`` with the current head of the output's retention disposition
(``retention_allowed`` only while it currently retains). Withholding returns ``Withheld`` carrying
the exact F3 failure; nothing is released.

A run starts and advances only behind a barrier bound to its directive (``barrier_binding``,
ADR-133 §1): the barrier names the directive and withholds every manifest the directive affects
from every audience at the ``serve`` gate; a tenant's barrier fronts only that tenant's manifests.
Erasure, withdrawal and supersession are per-manifest state (``withdrawal``, ADR-133 §3) derived
from every version of the manifest's disposition and from the runs that name it, never from a
barrier alone, so retiring a barrier never re-opens what a directive withdrew; they hold for the
output *artifact* too (``artifact_withdrawal``, ADR-134 §1): every manifest that names the same
output bytes, and every closure that uses them as an input, is withheld, and a new manifest may
not claim such an output again. A correcting or replacing directive supersedes the old body for
release and restore as it already did for replay (ADR-134 §3). ``impact`` is the lineage
traversal plus the semantic impact leg; without a semantic impact adapter the impact is
incomplete for the declared scope, so no run behind it can complete. In-process store (a durable
F6 store is owed).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from threading import Lock
from types import MappingProxyType
from typing import Any, Final, Protocol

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
from .lineage import Completeness, Impact, LineageBook, Manifest
from .propagation import AdapterRegistry, PropagationRuns, ResidualBases, Run
from .records import (
    CORRECTION_DIRECTIVE,
    PROPAGATION_BUDGET,
    ArtifactKey,
    RecordRejected,
    Refused,
    accepted,
    version_of,
)
from .recovery import (
    ReplayOutcome,
    RestoreVerdict,
    SnapshotItem,
    replay_outcome,
    restore_verdicts,
)

# Directive actions that withdraw the affected outputs, and those that supersede their bodies.
WITHDRAWING: Final = frozenset({"stop", "restrict", "delete"})
SUPERSEDING: Final = frozenset({"correct", "replace"})
# A manifest's withholding states, strongest first (ADR-134 §§1, 3).
WITHHOLDING_STATES: Final = ("erased", "withdrawn", "superseded_by_correction")
# A disposition version is a canonical decimal integer so that its head is its highest version.
_DECIMAL: Final = re.compile(r"(?:0|[1-9][0-9]*)")
# The gate at which a run's barrier must withhold every manifest its directive affects.
FRONTING_GATE: Final = "serve"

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
        self.lineage = LineageBook(admit=self._admit_manifest)
        self.barriers = BarrierBook()
        self.runs = PropagationRuns()
        self._lock = Lock()
        self._dispositions: dict[RecordVersion, Disposition] = {}
        self._disposition_versions: dict[str, list[RecordVersion]] = {}

    # --- dispositions ---------------------------------------------------------------------

    def record_disposition(self, raw: object) -> Disposition:
        """Accept one disposition; the same ref with another body is refused (immutable). Its
        version is a canonical decimal integer above the ID's current head (ADR-134 §2), so the
        head is always the highest version, whatever order versions arrive in."""
        disposition = accept_disposition(raw)
        version = disposition.ref.version
        if _DECIMAL.fullmatch(version) is None:
            raise RecordRejected("version_not_ordered", [f"disposition {disposition.ref}"])
        with self._lock:
            known = self._dispositions.get(disposition.ref)
            if known is not None:
                if known.record != disposition.record:
                    raise RecordRejected("immutable", [f"disposition {disposition.ref}"])
                return known
            versions = self._disposition_versions.get(disposition.ref.id, [])
            if versions and int(version) <= int(versions[-1].version):
                raise RecordRejected(
                    "version_not_newer",
                    [f"disposition {disposition.ref} is not above head {versions[-1]}"],
                )
            self._dispositions[disposition.ref] = disposition
            self._disposition_versions.setdefault(disposition.ref.id, []).append(disposition.ref)
        return disposition

    def disposition(self, ref: RecordVersion) -> Disposition | None:
        with self._lock:
            return self._dispositions.get(ref)

    def disposition_versions(self, disposition_id: str) -> tuple[Disposition, ...]:
        """Every recorded version of one disposition ID, in ascending version order (the last is
        its current head, ADR-134 §2)."""
        with self._lock:
            refs = self._disposition_versions.get(disposition_id, ())
            return tuple(self._dispositions[r] for r in refs)

    def disposition_of(self, manifest: Manifest) -> Disposition | None:
        """The current head of ``manifest``'s disposition ID; ``None`` while the version the
        manifest pinned is unknown (a missing basis withholds)."""
        if self.disposition(manifest.retention_ref) is None:
            return None
        return self.disposition_versions(manifest.retention_ref.id)[-1]

    def withdrawal(self, ref: RecordVersion) -> str | None:
        """The strongest withholding state that holds for one manifest version, else ``None``:
        ``"erased"`` once any version of its disposition decided ``delete`` or a completed run's
        directive deleted it; ``"withdrawn"`` while (or after) any run's directive stops,
        restricts or deletes it; ``"superseded_by_correction"`` once any run's directive corrects
        or replaces it (ADR-133 §3, ADR-134 §3). Each also holds for every manifest naming the
        same output artifact (ADR-134 §1). Neither a newer permission nor a retired barrier
        undoes any of them."""
        directed = self._directed()
        manifest = self.lineage.get(ref)
        if manifest is None:
            return directed.get(ref)
        return _strongest(
            self._own_state(manifest, directed), self._output_state(manifest.output, directed)
        )

    def artifact_withdrawal(self, artifact: ArtifactKey) -> str | None:
        """The strongest state of any manifest whose *output* is ``artifact`` (ADR-134 §1): the
        bytes, not one manifest version, are erased, withdrawn or superseded."""
        return self._output_state(artifact, self._directed())

    def _directed(self) -> dict[RecordVersion, str]:
        """The state every run's directive puts on the manifests it names."""
        states: dict[RecordVersion, str] = {}
        for run in self.runs.runs():
            directive = run.record["directive"]
            actions = set(directive["actions"])
            if "delete" in actions and run.state == "completed_with_limits":
                state = "erased"
            elif actions & WITHDRAWING:
                state = "withdrawn"
            elif actions & SUPERSEDING:
                state = "superseded_by_correction"
            else:
                continue
            for raw in directive["affected_lineage_refs"]:
                ref = version_of(raw)
                states[ref] = _strongest(states.get(ref), state) or state
        return states

    def _own_state(self, manifest: Manifest, directed: Mapping[RecordVersion, str]) -> str | None:
        versions = self.disposition_versions(manifest.retention_ref.id)
        erased = any(d.decision == "delete" for d in versions)
        return "erased" if erased else directed.get(manifest.ref)

    def _output_state(
        self, artifact: ArtifactKey, directed: Mapping[RecordVersion, str]
    ) -> str | None:
        found = None
        for ref in self.lineage.naming(artifact):
            manifest = self.lineage.get(ref)
            if manifest is not None and manifest.output == artifact:
                found = _strongest(found, self._own_state(manifest, directed))
        return found

    def _admit_manifest(self, manifest: Manifest) -> str | None:
        """A new manifest may not claim an output whose bytes are already erased, withdrawn or
        superseded (ADR-134 §1): a re-release is a rebuilt output, never the old bytes."""
        state = self.artifact_withdrawal(manifest.output)
        return None if state is None else f"output_{state}"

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
        return self._with_semantic(lineage)

    def _with_semantic(self, lineage: Impact) -> ImpactReadout:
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

    def impact_for(
        self,
        tenant_id: str | None,
        roots: Iterable[RecordVersion | ArtifactKey],
        direction: str,
        max_depth: int,
        max_nodes: int,
        max_edges: int,
    ) -> ImpactReadout:
        """``impact`` over one caller's view (ADR-133 §4): another tenant's private manifest is
        absent from the traversal itself (never a root, never expanded, never counted), so the
        readout is the same as if it did not exist and says nothing about it."""
        lineage = self.lineage.impact(
            roots, direction, max_depth, max_nodes, max_edges,
            visible=lambda m: m.tenant_id in (None, tenant_id),
        )  # fmt: skip
        return self._with_semantic(lineage)

    def run_impact(self, directive: Mapping[str, Any], budget: Mapping[str, Any]) -> ImpactReadout:
        """The impact a run rests on: every manifest its directive names, within the run's own
        node and edge budget (zero disables it), with the semantic leg."""
        roots = [version_of(r) for r in directive["affected_lineage_refs"]]
        return self.impact(roots, "both", 3, int(budget["max_impact_nodes"]),
                           int(budget["max_impact_edges"]))  # fmt: skip

    def start_run(
        self, run_id: str, directive: object, barrier_id: str, budget: object, now: datetime
    ) -> Run:
        """Queue a run behind the book's effective barrier, its impact state derived here."""
        checked = accepted(CORRECTION_DIRECTIVE, directive)
        limits = accepted(PROPAGATION_BUDGET, budget)
        state = (
            self.run_impact(checked, limits).impact_state
            if int(limits["max_impact_nodes"]) > 0
            else "incomplete"
        )
        return self.runs.start(
            run_id, directive=directive, barriers=self.barriers, barrier_id=barrier_id,
            impact_state=state, budget=budget, control=self.control, now=now,
            binding=self.barrier_binding,
        )  # fmt: skip

    def barrier_binding(self, barrier: Barrier, directive: Mapping[str, Any]) -> str | None:
        """Why ``barrier`` does not front ``directive``'s cleanup (``None``: it does). It must
        name the directive and withhold, at the ``serve`` gate and from every audience that
        could otherwise receive it, every manifest the directive affects (with its whole
        closure, as ``release`` checks it); a tenant's barrier fronts only that tenant's
        manifests, and a product barrier never fronts (it leaves other products' releases
        open). Checked when a run starts and again at every step (ADR-133 §1)."""
        if barrier.record["directive_id"] != directive["id"]:
            return "the barrier is not for this directive"
        if barrier.record["scope"]["precision"] == "product":
            return "a product barrier leaves other products' releases open"
        for raw in directive["affected_lineage_refs"]:
            ref = version_of(raw)
            manifest = self.lineage.get(ref)
            if manifest is None:
                return f"affected manifest {ref.id}@{ref.version} is not recorded"
            if barrier.tenant_id is not None and manifest.tenant_id != barrier.tenant_id:
                return f"{ref.id}@{ref.version} is not the barrier tenant's"
            closure = self.lineage.completeness(ref)
            private = {m.tenant_id for m in closure.closure if m.tenant_id is not None}
            audiences: set[str | None] = set(private) or {None}
            if not all(
                barrier.covers(FRONTING_GATE, closure.artifacts, closure.resources, tenant, None)
                for tenant in audiences
            ):
                return f"the barrier does not withhold {ref.id}@{ref.version} at serve"
        return None

    def residual_bases(
        self, barrier: Barrier | None, directive: Mapping[str, Any]
    ) -> ResidualBases:
        """The dispositions a run's residuals may name: the current disposition of the affected
        manifest the residual names and, for a coarse residual, the barrier's control
        disposition (ADR-133 §6, ADR-134 §4)."""
        subject: dict[RecordVersion, RecordVersion] = {}
        for raw in directive["affected_lineage_refs"]:
            manifest = self.lineage.get(version_of(raw))
            head = None if manifest is None else self.disposition_of(manifest)
            if manifest is not None and head is not None:
                subject[manifest.ref] = head.ref
        control = None if barrier is None else barrier.record["control_retention_ref"]
        coarse = set() if control is None else {version_of(control)}
        return ResidualBases(MappingProxyType(subject), frozenset(coarse))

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
        unavailable = gate_failure("evaluation_unavailable", stage)
        if not completeness.complete or found is None:
            return Withheld("lineage_incomplete", (), unavailable)
        if any(m.tenant_id not in (None, release.tenant_id) for m in completeness.closure):
            # A tenant-private manifest anywhere in the closure binds the output to its tenant.
            return Withheld("tenant_scope", (), unavailable)
        directed = self._directed()
        states = {
            *(_strongest(self._own_state(m, directed), self._output_state(m.output, directed))
              for m in completeness.closure),
            *(self._output_state(a, directed) for a in completeness.artifacts),
        }  # fmt: skip
        strongest = _strongest(*states)
        if strongest is not None:
            # Erased, withdrawn or superseded anywhere in the closure, by manifest or by artifact:
            # no gate, permission or barrier state brings the body back (ADR-133 §3, ADR-134).
            reason = "superseded" if strongest == "superseded_by_correction" else strongest
            return Withheld(reason, (), unavailable)
        covering = {
            b.ref
            for name in STAGE_GATES[stage]
            for b in self.barriers.covering(
                name, completeness.artifacts, completeness.resources, release.tenant_id, product
            )
        }
        if covering:
            return Withheld("serving_barrier", tuple(sorted(covering)), unavailable)
        if type(evaluation) is Evaluation and evaluation_gap(manifest, completeness, evaluation):
            # A sealed evaluation of other inputs never releases this output (ADR-133 §2).
            return Withheld("evaluation_inputs", (), unavailable)
        disposition = self.disposition_of(found)
        # The root binds the gate function (ADR-087 §5); it is reached through the package.
        return use_policy.gate(
            evaluation,
            act=act,
            stage=stage,
            policy=self.policy,
            control=self.control,
            retention_ref=found.retention_ref if disposition is None else disposition.ref,
            retention_allowed=disposition is not None and disposition.retains_now(now),
            evidence_locator=evidence_locator,
            release=release,
            now=now,
        )

    # --- barriers and runs ----------------------------------------------------------------

    def install_barrier(
        self,
        barrier_id: str,
        expected: RecordVersion,
        containment_evidence: Sequence[object],
        now: datetime,
        control_basis: Sequence[object] = (),
    ) -> Barrier:
        """Install a proposed barrier under the current-control witness."""
        evidence = [dict(e) for e in containment_evidence if isinstance(e, dict)]
        basis = [dict(e) for e in control_basis if isinstance(e, dict)]
        if len(evidence) != len(containment_evidence) or len(basis) != len(control_basis):
            raise RecordRejected("schema", ["evidence is a list of EvidenceRef"])
        return self.barriers.install(
            barrier_id, expected=expected, control=self.control, policy=self.policy,
            containment_evidence=evidence, now=now, control_basis=basis,
        )  # fmt: skip

    def advance(self, run_id: str, expected_revision: int, now: datetime) -> Run:
        """One bounded step of a run through every registered layer consumer; its impact state
        is recomputed here from the current lineage and semantic leg, never taken from a caller."""
        run = self.runs.current(run_id)
        if run is None:
            raise Refused("run_absent", run_id)
        budget = run.record["budget"]
        state = (
            self.run_impact(run.record["directive"], budget).impact_state
            if int(budget["max_impact_nodes"]) > 0
            else "incomplete"
        )
        barrier = self.barriers.current(run.record["barrier_ref"]["id"])
        return self.runs.advance(
            run_id, expected_revision=expected_revision, barriers=self.barriers,
            adapters=self.adapters, dispositions=self.disposition, control=self.control, now=now,
            impact_state=state, binding=self.barrier_binding,
            residual_bases=self.residual_bases(barrier, run.record["directive"]),
        )  # fmt: skip

    def add_repair(
        self,
        run_id: str,
        expected_revision: int,
        repair: object,
        notice: Evaluation | None,
        now: datetime,
    ) -> Run:
        """Append one recipient duty, checked against the sealed notice evaluation."""
        return self.runs.add_repair(
            run_id, expected_revision=expected_revision, repair=repair, notice=notice,
            control=self.control, now=now,
        )  # fmt: skip

    # --- restore and replay ---------------------------------------------------------------

    def corrected(self) -> tuple[RecordVersion, ...]:
        """Every manifest a correcting or replacing directive of a run names."""
        found = set()
        for run in self.runs.runs():
            directive = run.record["directive"]
            if SUPERSEDING & set(directive["actions"]):
                found |= {RecordVersion(r["id"], r["version"])
                          for r in directive["affected_lineage_refs"]}  # fmt: skip
        return tuple(sorted(found))

    def restore(
        self, items: Iterable[SnapshotItem], tenant_id: str | None, now: datetime
    ) -> tuple[RestoreVerdict, ...]:
        return restore_verdicts(
            items, tenant_id=tenant_id, lineage=self.lineage, barriers=self.barriers,
            current=self, control=self.control, policy=self.policy, now=now,
        )  # fmt: skip

    def replay(
        self, manifest: RecordVersion, tenant_id: str | None, now: datetime
    ) -> ReplayOutcome:
        return replay_outcome(
            manifest, tenant_id=tenant_id, corrected=self.corrected(), lineage=self.lineage,
            barriers=self.barriers, current=self, control=self.control, policy=self.policy,
            now=now,
        )  # fmt: skip


def _strongest(*states: str | None) -> str | None:
    """The strongest of ``WITHHOLDING_STATES`` among ``states`` (``None``: none holds)."""
    return next((s for s in WITHHOLDING_STATES if s in states), None)


def evaluation_gap(
    manifest: RecordVersion, completeness: Completeness, evaluation: Evaluation
) -> str | None:
    """Why ``evaluation`` is not an evaluation of releasing ``manifest`` (``None``: it is): the
    manifest is one of its input lineage refs, its request scope names every resource and field
    policy the closure rests on and, for a permit, its governing decisions include every decision
    the closure names (ADR-133 §2)."""
    record = evaluation.record
    if manifest not in {version_of(r) for r in record["input_lineage_refs"]}:
        return "manifest_not_evaluated"
    scope = record["request_scope"]
    if not completeness.resources <= {version_of(r) for r in scope["resource_versions"]}:
        return "resource_not_evaluated"

    def named(name: str) -> set[RecordVersion]:
        return {version_of(r) for m in completeness.closure for r in m.record[name]}

    if not named("field_policy_refs") <= {version_of(r) for r in scope["field_policy_versions"]}:
        return "field_policy_not_evaluated"
    decisions = {version_of(r) for r in record["decision_versions"]}
    if evaluation.result == "permit" and not named("governing_decision_refs") <= decisions:
        return "decision_not_evaluated"
    return None


__all__ = [
    "FRONTING_GATE",
    "STAGE_GATES",
    "SUPERSEDING",
    "WITHDRAWING",
    "WITHHOLDING_STATES",
    "ImpactReadout",
    "ProvenanceAuthority",
    "SemanticImpact",
    "SemanticImpactReport",
    "Withheld",
    "evaluation_gap",
]
