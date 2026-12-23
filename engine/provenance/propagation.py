"""Propagation runs: one directive's work across the twelve F6 layers, with honest outcomes.

``LAYERS`` are the twelve rows of the F6 propagation matrix (P01 source acquisition … P12 backup
and restore), each with its accountable owners and the controlled copy classes its consumer must
inventory (caches, debug logs, evaluation artefacts, exports and backups are never omitted). Each
layer's work is done by its consumer through a registered ``LayerAdapter``; the owners of physical
copies and dispositions and of semantic impact and recompute are such consumers. A layer with no
registered adapter gets an honest ``unavailable`` outcome naming the missing consumer, and the run
cannot complete: unknown coverage never completes the whole propagation claim.

``PropagationRuns.start`` needs an effective serving barrier (installed first; F6 §3) bound to
the run's directive (the caller's ``binding`` check: the barrier is for this directive and
withholds everything it affects, ADR-133 §1) and the current-control witness; every ``advance``
rechecks that binding on the barrier's current version, then asks each unsettled layer's adapter
for its outcome under the run's finite budget (expired or zero worker budget: refused) and checks
every report: the exact ``LayerOutcome`` schema and its invariants, every required copy class
inventoried (an ``uncontrolled`` report too), every residual the layer keeps named under the
affected manifests' own disposition (a coarse one also under the barrier's control disposition)
and permitted by it (F6 §5; ADR-133 §6). A rejected report becomes a ``failed`` outcome naming
why; failures are preserved and retried by a later bounded ``advance``.

``settle`` derives the run state: ``requires_decision`` (any layer, or a controlled deletion the
directive requires that a layer kept), else ``failed``, else ``in_progress`` (any layer pending,
running or unavailable, an incomplete impact, an open recipient duty), else
``completed_with_limits`` with its completion evidence and uncontrolled-copy limits. It never
means universal erasure. In-process store; run history is append-only.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.control import CurrentControl, is_available
from engine.use_policy import Evaluation, RecordVersion, aware, format_time, thaw

from .barriers import Barrier, BarrierBook
from .dispositions import COARSE_RESIDUALS, RETAINING, Disposition, Residual, residual_refusal
from .recipients import NOTICE_STATES, accept_repair
from .records import (
    CORRECTION_DIRECTIVE,
    LAYER_OUTCOME,
    PROPAGATION_BUDGET,
    PROPAGATION_RUN,
    RecordRejected,
    Refused,
    accepted,
    artifact_key,
    time_of,
    version_of,
)


@dataclass(frozen=True, slots=True)
class LayerSpec:
    """One F6 propagation-matrix row: its accountable owners, consumer and copy classes."""

    layer_id: str
    owners: str
    consumer: str
    copy_classes: tuple[str, ...]


# The F6 /propagation_matrix rows, in order (owners verbatim); ``consumer`` names the
# responsibility whose adapter does the layer's work; ``copy_classes`` the controlled copies its
# report must inventory. See ADR-130 §3.
LAYERS: Final = (
    LayerSpec("P01_source_acquisition", "F1/F2/G4", "acquisition and job fencing",
              ("jobs", "plans")),
    LayerSpec("P02_raw_native_staging", "F2/G3/G5", "physical copy and disposition",
              ("raw", "transient", "staging", "native", "batch")),
    LayerSpec("P03_canonical_resolution", "F3/F4/G2", "semantic impact and recompute",
              ("assertions", "identity", "mappings")),
    LayerSpec("P04_case_event_publication", "F5/G2", "semantic impact and recompute",
              ("cases", "events", "publications")),
    LayerSpec("P05_serving_surfaces", "G2/G3/H3/H4", "serving and query",
              ("indices", "search", "counts", "cursors")),
    LayerSpec("P06_queues_caches", "G2/G4/G5", "physical copy and disposition",
              ("queues", "outboxes", "response_caches", "edge_caches")),
    LayerSpec("P07_generated_exports", "G2/H4", "physical copy and disposition",
              ("exports", "download_grants")),
    LayerSpec("P08_customer_copies", "H2/H4/G5", "customer correction and notice",
              ("delivered_copies",)),
    LayerSpec("P09_tenant_private", "G3/H3/H4/H5", "tenant-private records",
              ("watchlists", "preferences", "support")),
    LayerSpec("P10_logs_audit_lineage", "G3/G5/F6", "physical copy and disposition",
              ("logs", "debug_logs", "audit", "metrics", "lineage")),
    LayerSpec("P11_evaluation_models", "F4/I1/I2/G7", "evaluation and model artefacts",
              ("fixtures", "labels", "features", "evaluations", "models")),
    LayerSpec("P12_backup_restore", "G2/G3/G5", "physical copy and disposition",
              ("backups", "snapshots", "replicas")),
)  # fmt: skip
LAYER_IDS: Final = tuple(spec.layer_id for spec in LAYERS)
UNSETTLED: Final = frozenset({"pending", "running", "unavailable"})
OWNER_DUTY: Final = frozenset({"pending", "running", "failed", "requires_decision", "unavailable"})
OPEN_RECIPIENT: Final = frozenset({"awaiting_policy", "awaiting_recipient", "queued", "attempted"})
# Layers whose copies are controlled: a deletion the directive requires is owed there.
CONTROLLED_LAYERS: Final = frozenset(LAYER_IDS) - {"P01_source_acquisition", "P08_customer_copies"}


@dataclass(frozen=True, slots=True)
class ResidualBases:
    """The dispositions a run's residuals may name (ADR-133 §6, ADR-134 §4): ``subject`` maps
    each manifest the directive affects to its current disposition. A residual that names its
    manifest rests on that manifest's own current disposition (any residual class), never on
    another affected manifest's; a coarse residual may instead rest on the barrier's own control
    retention disposition (``coarse``: a coarse barrier survives on its own basis), with or
    without a manifest, but a manifest it names must be one the directive affects (``affected``,
    ADR-135 §5). A residual that names no manifest has no other basis."""

    subject: Mapping[RecordVersion, RecordVersion]
    coarse: frozenset[RecordVersion]
    affected: frozenset[RecordVersion]

    def refusal(self, residual: Residual) -> str | None:
        if residual.manifest is not None and residual.manifest not in self.affected:
            # Whatever its basis, a residual never names a manifest the directive leaves alone.
            return "residual_manifest_not_affected"
        if residual.kind in COARSE_RESIDUALS and residual.disposition in self.coarse:
            return None
        if residual.manifest is None:
            return "residual_names_no_manifest"
        if residual.manifest not in self.subject:
            return "residual_manifest_not_affected"
        if residual.disposition != self.subject[residual.manifest]:
            return "disposition_not_the_subjects"
        return None


# The caller's check that a barrier fronts a directive: ``None`` when bound, else why not.
BarrierBinding = Callable[[Barrier, Mapping[str, Any]], "str | None"]


@dataclass(frozen=True, slots=True)
class LayerRequest:
    """What a consumer adapter is asked to do for one layer of one run."""

    run_id: str
    layer: LayerSpec
    actions: tuple[str, ...]
    directive: Mapping[str, Any]
    barrier: Mapping[str, Any]
    impact_scope: Mapping[str, Any]
    now: datetime


@dataclass(frozen=True, slots=True)
class LayerReport:
    """A consumer's answer: its ``LayerOutcome``, the copy classes it inventoried and what it
    keeps afterwards (each residual under its own disposition)."""

    outcome: Mapping[str, Any]
    inventoried: tuple[str, ...] = ()
    residuals: tuple[Residual, ...] = ()


class LayerAdapter(Protocol):
    """A layer consumer's adapter: does (or reports) that layer's controlled work."""

    def dispose(self, request: LayerRequest) -> LayerReport: ...


@dataclass(frozen=True, slots=True)
class AdapterRegistry:
    """The registered consumer adapter of each layer (``with_adapter`` adds one; never two)."""

    adapters: Mapping[str, LayerAdapter] = field(default_factory=lambda: MappingProxyType({}))

    def with_adapter(self, layer_id: str, adapter: LayerAdapter) -> AdapterRegistry:
        if layer_id not in LAYER_IDS:
            raise ValueError(f"unknown layer {layer_id!r}")
        if layer_id in self.adapters:
            raise ValueError(f"{layer_id} already has a registered adapter")
        return AdapterRegistry(MappingProxyType({**self.adapters, layer_id: adapter}))

    def missing(self) -> tuple[str, ...]:
        return tuple(layer for layer in LAYER_IDS if layer not in self.adapters)


def outcome_problems(
    outcome: Mapping[str, Any], dispositions: Callable[[RecordVersion], Disposition | None]
) -> list[str]:
    """The F6 invariants of one ``LayerOutcome`` (empty: none violated)."""
    problems = []
    state = outcome["state"]
    if state == "completed":
        if outcome["completed_at"] is None:
            problems.append("completed_needs_completed_at")
        if not outcome["evidence"]:
            problems.append("completed_needs_scope_matched_evidence")
    if state in OWNER_DUTY and outcome["pending_owner_next_action"] is None:
        problems.append(f"{state}_needs_pending_owner_next_action")
    if state == "restricted_retained":
        refs = [version_of(r) for r in outcome["retention_disposition_refs"]]
        held = [dispositions(r) for r in refs]
        if not refs or any(d is None or d.decision not in RETAINING for d in held):
            problems.append("restricted_retained_needs_actual_retention_basis")
    if state in ("uncontrolled", "unavailable") and not outcome["limitations"]:
        problems.append(f"{state}_needs_specific_limits")
    started, completed = time_of(outcome["started_at"]), time_of(outcome["completed_at"])
    if started is not None and completed is not None and completed < started:
        problems.append("completed_before_started")
    return problems


def _pending(spec: LayerSpec, actions: tuple[str, ...]) -> dict[str, Any]:
    return {
        "layer_id": spec.layer_id,
        "owner": spec.owners,
        "actions": list(actions),
        "state": "pending",
        "affected_refs": [],
        "scope_description": f"{spec.layer_id} under the run's barrier scope",
        "basis_refs": [],
        "retention_disposition_refs": [],
        "current_use_binding": None,
        "started_at": None,
        "completed_at": None,
        "evidence": [],
        "pending_owner_next_action": f"the {spec.consumer} consumer reports this layer",
        "limitations": [],
    }


def _missing(spec: LayerSpec, actions: tuple[str, ...]) -> dict[str, Any]:
    return _pending(spec, actions) | {
        "state": "unavailable",
        "pending_owner_next_action": f"connect the {spec.consumer} adapter",
        "limitations": ["consumer_adapter_missing"],
    }


def _failed(spec: LayerSpec, actions: tuple[str, ...], reasons: Sequence[str]) -> dict[str, Any]:
    return _pending(spec, actions) | {
        "state": "failed",
        "pending_owner_next_action": f"the {spec.consumer} consumer repairs and reports again",
        "limitations": [f"report_rejected:{reason}" for reason in reasons],
    }


def layer_actions(spec: LayerSpec, directive: Mapping[str, Any]) -> tuple[str, ...]:
    """The F6 layer actions this directive asks of ``spec``'s layer."""
    asked = list(directive["actions"])
    if spec.layer_id == "P12_backup_restore":
        asked.append("verify_restore")
    if spec.layer_id == "P08_customer_copies" and "notify" not in asked:
        asked.append("notify")
    return tuple(dict.fromkeys(asked))


@dataclass(frozen=True, slots=True)
class Run:
    """One version of a ``PropagationRun`` and the next version number."""

    record: Mapping[str, Any]
    revision: int

    @property
    def run_id(self) -> str:
        return str(self.record["id"])

    @property
    def state(self) -> str:
        return str(self.record["state"])

    def outcome(self, layer_id: str) -> dict[str, Any]:
        """A plain copy of one layer's outcome."""
        found = next(o for o in self.record["layer_outcomes"] if o["layer_id"] == layer_id)
        return dict(thaw(found))


def run_problems(record: Mapping[str, Any]) -> list[str]:
    """Exactly one outcome per layer, in matrix order; a finished run has its end time."""
    problems = []
    if tuple(o["layer_id"] for o in record["layer_outcomes"]) != LAYER_IDS:
        problems.append("one_outcome_per_layer_in_matrix_order")
    finished = record["state"] in ("completed_with_limits",)
    if finished and (record["ended_at"] is None or not record["completion_evidence"]):
        problems.append("completed_with_limits_needs_end_and_evidence")
    if not finished and record["state"] != "failed" and record["next_owner_action"] is None:
        problems.append("open_run_needs_next_owner_action")
    return problems


def settle(record: dict[str, Any], now: datetime) -> dict[str, Any]:
    """``record`` with its run state derived from its layers, impact and recipient duties."""
    outcomes = record["layer_outcomes"]
    states = {o["layer_id"]: o["state"] for o in outcomes}
    deletion_owed = "delete" in record["directive"]["actions"]
    kept = [
        o["layer_id"]
        for o in outcomes
        if deletion_owed
        and o["layer_id"] in CONTROLLED_LAYERS
        and o["state"] in ("restricted_retained", "uncontrolled")
    ]
    open_repairs = [
        r for r in record["recipient_repairs"] if r["obligation_state"] in OPEN_RECIPIENT
    ]
    unsettled = [layer for layer, state in states.items() if state in UNSETTLED]
    next_action: str | None
    if "requires_decision" in states.values() or kept:
        state = "requires_decision"
        held = sorted([*kept, *(k for k, v in states.items() if v == "requires_decision")])
        next_action = "decide the controlled disposition of " + ", ".join(held)
    elif "failed" in states.values():
        state = "failed"
        failed = sorted(k for k, v in states.items() if v == "failed")
        next_action = "retry or repair " + ", ".join(failed)
    elif unsettled:
        state, next_action = "in_progress", "settle " + ", ".join(unsettled)
    elif record["impact_state"] != "complete_for_declared_scope":
        state, next_action = "in_progress", "complete the impact for the declared scope"
    elif open_repairs:
        state, next_action = "in_progress", "resolve the open recipient duties"
    else:
        state, next_action = "completed_with_limits", None
    evidence = [e for o in outcomes for e in o["evidence"]]
    limits = sorted(
        {f"{o['layer_id']}: {limit}" for o in outcomes if o["state"] == "uncontrolled"
         for limit in o["limitations"]}
        | {f"recipient {r['recipient_scope']}: {limit}" for r in record["recipient_repairs"]
           if r["recipient_scope"] in ("unknown_onward", "unavailable_history")
           for limit in (r["limitations"] or ["outside direct control"])}
    )  # fmt: skip
    finished = state == "completed_with_limits"
    return record | {
        "state": state,
        "next_owner_action": next_action,
        "ended_at": format_time(now) if finished else None,
        "completion_evidence": evidence if finished else [],
        "uncontrolled_copy_limits": limits,
    }


class PropagationRuns:
    """Every propagation run's versions, by run ID (module docstring)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._history: dict[str, list[Run]] = {}
        self._in_flight: set[str] = set()

    def start(
        self,
        run_id: str,
        *,
        directive: object,
        barriers: BarrierBook,
        barrier_id: str,
        impact_state: str,
        budget: object,
        control: CurrentControl,
        now: datetime,
        binding: BarrierBinding,
    ) -> Run:
        """Queue a run for a directive behind its effective barrier (barrier first). The barrier
        is the book's current version of ``barrier_id``, never a caller-built object, and it must
        be bound to the directive (``binding``)."""
        now = aware(now)
        barrier = barriers.current(barrier_id)
        if barrier is None or not barrier.effective:
            raise Refused("barrier_not_installed", "install the serving barrier first")
        accepted_directive = accepted(CORRECTION_DIRECTIVE, directive)
        accepted(PROPAGATION_BUDGET, budget)
        unbound = binding(barrier, accepted_directive)
        if unbound is not None:
            raise Refused("barrier_scope_mismatch", unbound)
        if not is_available(control, barrier.tenant_id or "", now):
            raise Refused("current_control_unavailable")
        record = {
            "kind": "PropagationRun",
            "id": run_id,
            "directive": thaw(accepted_directive),
            "barrier_ref": barrier.ref.to_json(),
            "impact_state": impact_state,
            "impact_scope": thaw(barrier.record["scope"]),
            "budget": thaw(budget),
            "layer_outcomes": [
                _pending(spec, layer_actions(spec, accepted_directive)) for spec in LAYERS
            ],
            "recipient_repairs": [],
            "state": "queued",
            "started_at": format_time(now),
            "ended_at": None,
            "completion_evidence": [],
            "uncontrolled_copy_limits": [],
            "next_owner_action": "advance the run through every layer consumer",
        }
        with self._lock:
            if run_id in self._history:
                raise Refused("run_exists", run_id)
            run = Run(accepted(PROPAGATION_RUN, record, run_problems), 1)
            self._history[run_id] = [run]
        return run

    def current(self, run_id: str) -> Run | None:
        with self._lock:
            history = self._history.get(run_id)
            return None if not history else history[-1]

    def history(self, run_id: str) -> tuple[Run, ...]:
        with self._lock:
            return tuple(self._history.get(run_id, ()))

    def runs(self) -> tuple[Run, ...]:
        with self._lock:
            return tuple(h[-1] for h in self._history.values())

    def advance(
        self,
        run_id: str,
        *,
        expected_revision: int,
        barriers: BarrierBook,
        adapters: AdapterRegistry,
        dispositions: Callable[[RecordVersion], Disposition | None],
        control: CurrentControl,
        now: datetime,
        impact_state: str,
        binding: BarrierBinding,
        residual_bases: ResidualBases,
    ) -> Run:
        """One bounded step: every unsettled or failed layer asks its adapter (docstring). One
        step per run at a time: a concurrent step or repair is refused, so no adapter answer is
        lost."""
        now = aware(now)
        with self._lock:
            run = self._head(run_id, expected_revision)
            if run_id in self._in_flight:
                raise Refused("run_busy", run_id)
            self._in_flight.add(run_id)
        try:
            return self._advance(
                run, barriers, adapters, dispositions, control, now, impact_state, binding,
                residual_bases,
            )  # fmt: skip
        finally:
            with self._lock:
                self._in_flight.discard(run_id)

    def _advance(
        self,
        run: Run,
        barriers: BarrierBook,
        adapters: AdapterRegistry,
        dispositions: Callable[[RecordVersion], Disposition | None],
        control: CurrentControl,
        now: datetime,
        impact_state: str,
        binding: BarrierBinding,
        residual_bases: ResidualBases,
    ) -> Run:
        record = dict(thaw(run.record))
        barrier = barriers.current(record["barrier_ref"]["id"])
        if barrier is None or not barrier.effective:
            raise Refused("barrier_not_installed", "the run's barrier is not effective")
        unbound = binding(barrier, record["directive"])
        if unbound is not None:
            raise Refused("barrier_scope_mismatch", unbound)
        if not is_available(control, barrier.tenant_id or "", now):
            raise Refused("current_control_unavailable")
        budget = record["budget"]
        valid_until = time_of(budget["valid_until"])
        if (valid_until is not None and now >= valid_until) or budget["max_worker_seconds"] == 0:
            raise Refused("budget_exhausted", "the run's budget is expired or zero")
        if run.state == "completed_with_limits":
            raise Refused("run_completed", run.run_id)
        record["impact_state"] = impact_state
        outcomes = []
        for spec, outcome in zip(LAYERS, record["layer_outcomes"], strict=True):
            if outcome["state"] in UNSETTLED | {"failed"}:
                outcome = self._ask(
                    spec, outcome, record, barrier, adapters, dispositions, residual_bases, now
                )
            outcomes.append(outcome)
        record["layer_outcomes"] = outcomes
        settled = settle(record, now)
        with self._lock:
            self._head(run.run_id, run.revision)
            advanced = Run(accepted(PROPAGATION_RUN, settled, run_problems), run.revision + 1)
            self._history[run.run_id].append(advanced)
        return advanced

    def add_repair(
        self,
        run_id: str,
        *,
        expected_revision: int,
        repair: object,
        notice: Evaluation | None,
        control: CurrentControl,
        now: datetime,
    ) -> Run:
        """Append one recipient duty, checked here by ``recipients.accept_repair`` against the
        sealed notice evaluation, under current control, to an open run that is not mid-step
        (``run_busy``: a step's adapter answers are never discarded) and whose budget still
        allows another notice when the duty is a notice (``max_notice_attempts`` counts the
        run's notice duties)."""
        now = aware(now)
        record_of_repair = accept_repair(repair, notice)
        with self._lock:
            run = self._head(run_id, expected_revision)
            if run_id in self._in_flight:
                raise Refused("run_busy", run_id)
            if run.state == "completed_with_limits":
                raise Refused("run_completed", run_id)
            scope_tenant = run.record["impact_scope"]["tenant_id"]
            if not is_available(control, "" if scope_tenant is None else str(scope_tenant), now):
                raise Refused("current_control_unavailable")
            notices = sum(
                r["obligation_state"] in NOTICE_STATES for r in run.record["recipient_repairs"]
            )
            if (
                record_of_repair["obligation_state"] in NOTICE_STATES
                and notices >= run.record["budget"]["max_notice_attempts"]
            ):
                raise Refused("budget_exhausted", "the run's notice budget is spent")
            record = dict(thaw(run.record))
            record["recipient_repairs"] = [*record["recipient_repairs"], thaw(record_of_repair)]
            settled = settle(record, now) if run.state != "queued" else record
            advanced = Run(accepted(PROPAGATION_RUN, settled, run_problems), run.revision + 1)
            self._history[run_id].append(advanced)
            return advanced

    @staticmethod
    def _ask(
        spec: LayerSpec,
        outcome: Mapping[str, Any],
        record: Mapping[str, Any],
        barrier: Barrier,
        adapters: AdapterRegistry,
        dispositions: Callable[[RecordVersion], Disposition | None],
        residual_bases: ResidualBases,
        now: datetime,
    ) -> dict[str, Any]:
        actions = tuple(outcome["actions"])
        adapter = adapters.adapters.get(spec.layer_id)
        if adapter is None:
            return _missing(spec, actions)
        request = LayerRequest(
            record["id"], spec, actions, record["directive"], barrier.record,
            record["impact_scope"], now,
        )  # fmt: skip
        try:
            report = adapter.dispose(request)
            reported = dict(thaw(report.outcome))
            accepted(LAYER_OUTCOME, reported, lambda o: outcome_problems(o, dispositions))
        except RecordRejected as rejected:
            return _failed(spec, actions, rejected.problems or (rejected.code,))
        except Exception:  # an adapter fault is an honest failure, never a completion
            return _failed(spec, actions, ("adapter_fault",))
        reasons = []
        if reported["layer_id"] != spec.layer_id:
            reasons.append("wrong_layer")
        if reported["state"] in ("completed", "restricted_retained", "uncontrolled"):
            reasons += [
                f"requested_action_unreported:{a}" for a in actions if a not in reported["actions"]
            ]
        scope = record["impact_scope"]
        if scope["precision"] == "artifact_set":
            inside = {artifact_key(a) for a in scope["artifact_refs"]}
            if any(artifact_key(a) not in inside for a in reported["affected_refs"]):
                reasons.append("affected_ref_outside_run_scope")
        if reported["state"] in ("completed", "restricted_retained", "uncontrolled"):
            reasons += [
                f"copy_class_omitted:{c}" for c in spec.copy_classes if c not in report.inventoried
            ]
        for residual in report.residuals:
            refusal = residual_bases.refusal(residual) or residual_refusal(
                residual, dispositions(residual.disposition), now
            )
            if refusal is not None:
                reasons.append(f"residual_{residual.kind}:{refusal}")
        return _failed(spec, actions, reasons) if reasons else reported

    def _head(self, run_id: str, expected_revision: int) -> Run:
        history = self._history.get(run_id)
        if not history:
            raise Refused("run_absent", run_id)
        if history[-1].revision != expected_revision:
            raise Refused("run_stale", f"{run_id} is at revision {history[-1].revision}")
        return history[-1]


__all__ = [
    "CONTROLLED_LAYERS",
    "LAYERS",
    "LAYER_IDS",
    "AdapterRegistry",
    "BarrierBinding",
    "LayerAdapter",
    "LayerReport",
    "LayerRequest",
    "LayerSpec",
    "PropagationRuns",
    "ResidualBases",
    "Run",
    "layer_actions",
    "outcome_problems",
    "run_problems",
    "settle",
]
