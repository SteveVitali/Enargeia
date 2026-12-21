"""Propagation runs: barrier first, twelve layers, honest outcomes, no completion on unknowns."""

from __future__ import annotations

from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import (
    LAYER_IDS,
    LAYER_OUTCOME,
    LAYERS,
    PROPAGATION_RUN,
    AdapterRegistry,
    ProvenanceAuthority,
    RecordRejected,
    Refused,
    Residual,
    Run,
    SemanticImpactReport,
    accepted,
    run_problems,
)
from engine.use_policy import RecordVersion, enum_values, format_time, thaw
from tests.support.provenance import (
    ScriptedAdapter,
    all_adapters,
    assertion,
    authority,
    barrier,
    budget,
    directive,
    disposition,
    keep,
    manifest,
    rv,
)
from tests.support.use_policy import DAY, T0, World, evidence


def _installed(found: ProvenanceAuthority, barrier_id: str = "B") -> Any:
    found.barriers.propose(barrier(barrier_id))
    return found.install_barrier(barrier_id, rv(barrier_id), [evidence()], T0)


def _started(
    found: ProvenanceAuthority,
    *,
    actions: tuple[str, ...] = ("restrict", "delete"),
    run_budget: dict[str, Any] | None = None,
) -> Run:
    _installed(found)
    return found.start_run("RUN-1", directive(actions=actions), "B", run_budget or budget(), T0)


class _Semantic:
    """A semantic impact owner whose answer is complete (or not)."""

    def __init__(self, complete: bool = True) -> None:
        self.complete = complete

    def affected(self, nodes: tuple[RecordVersion, ...]) -> SemanticImpactReport:
        return SemanticImpactReport(self.complete, nodes)


def _with(adapters: AdapterRegistry, semantic: Any = "complete") -> ProvenanceAuthority:
    """An authority over lineage LM-A (the directive's target) with these layer consumers and,
    by default, a complete semantic impact owner."""
    owner = _Semantic() if semantic == "complete" else semantic
    found = authority(World().registry, adapters=adapters, semantic=owner)
    keep(found)
    found.lineage.record(manifest("LM-A"))
    return found


def test_the_layers_are_exactly_the_f6_matrix() -> None:
    """Twelve layers, P01..P12, exactly the F6 ``LayerOutcome.layer_id`` enum, in order."""
    assert enum_values(LAYER_OUTCOME, "properties", "layer_id") == LAYER_IDS
    assert len({spec.consumer for spec in LAYERS}) > 1
    copies = {c for spec in LAYERS for c in spec.copy_classes}
    assert {"response_caches", "debug_logs", "evaluations", "exports", "backups"} <= copies


def test_no_run_starts_before_its_barrier_is_installed() -> None:
    """Barrier before cleanup: a proposed barrier starts nothing and no adapter is asked."""
    adapter = ScriptedAdapter()
    found = _with(all_adapters(P02_raw_native_staging=adapter))
    found.barriers.propose(barrier("B"))
    with pytest.raises(Refused) as refused:
        found.start_run("RUN-1", directive(), "B", budget(), T0)
    assert refused.value.code == "barrier_not_installed"
    assert found.runs.current("RUN-1") is None and adapter.calls == []


def test_no_run_starts_or_advances_without_current_control() -> None:
    found = _with(all_adapters())
    run = _started(found)
    found.control = CONTROL_UNAVAILABLE
    with pytest.raises(Refused) as refused:
        found.advance("RUN-1", run.revision, T0)
    assert refused.value.code == "current_control_unavailable"
    with pytest.raises(Refused):
        found.start_run("RUN-2", directive(), "B", budget(), T0)


def test_a_new_run_has_one_pending_outcome_per_layer() -> None:
    run = _started(_with(AdapterRegistry()))
    assert [o["layer_id"] for o in run.record["layer_outcomes"]] == list(LAYER_IDS)
    assert {o["state"] for o in run.record["layer_outcomes"]} == {"pending"}
    assert run.state == "queued" and run.record["barrier_ref"] == {"id": "B", "version": "2"}
    assert "verify_restore" in run.outcome("P12_backup_restore")["actions"]


def test_every_controlled_layer_completing_completes_the_run_with_limits() -> None:
    """All twelve layers settled with evidence and a complete impact: completed_with_limits."""
    found = _with(all_adapters())
    run = found.advance("RUN-1", _started(found).revision, T0 + DAY)
    assert run.state == "completed_with_limits"
    assert run.record["ended_at"] == format_time(T0 + DAY)
    assert len(run.record["completion_evidence"]) == 12
    assert run.record["next_owner_action"] is None


@pytest.mark.parametrize("layer", LAYER_IDS)
def test_a_missing_consumer_adapter_blocks_completion(layer: str) -> None:
    """Unknown coverage of any layer never completes the whole propagation claim (AC4)."""
    adapters = AdapterRegistry()
    for spec in LAYERS:
        if spec.layer_id != layer:
            adapters = adapters.with_adapter(spec.layer_id, ScriptedAdapter())
    found = _with(adapters)
    run = found.advance("RUN-1", _started(found).revision, T0)
    missing = run.outcome(layer)
    assert missing["state"] == "unavailable"
    assert missing["limitations"] == ["consumer_adapter_missing"]
    assert "adapter" in missing["pending_owner_next_action"]
    assert run.state == "in_progress" and layer in run.record["next_owner_action"]


def test_the_semantic_impact_leg_is_required_for_completion() -> None:
    """Every layer done but the impact incomplete (no semantic impact owner): no completion."""
    found = _with(all_adapters(), semantic=None)
    readout = found.impact([rv("LM-A")], "both", 3, 200, 500)
    assert "semantic_impact_unavailable" in readout.omissions
    run = _started(found)
    assert run.record["impact_state"] == "incomplete"
    advanced = found.advance("RUN-1", run.revision, T0)
    assert advanced.state == "in_progress"
    assert advanced.record["next_owner_action"] == "complete the impact for the declared scope"


@pytest.mark.parametrize(
    ("layer", "omitted"),
    [
        pytest.param("P06_queues_caches", "response_caches", id="caches"),
        pytest.param("P10_logs_audit_lineage", "debug_logs", id="debug-logs"),
        pytest.param("P11_evaluation_models", "evaluations", id="evaluation"),
        pytest.param("P07_generated_exports", "exports", id="exports"),
        pytest.param("P12_backup_restore", "backups", id="backups"),
    ],
)
def test_a_completed_report_that_omits_a_copy_class_fails(layer: str, omitted: str) -> None:
    """Caches, debug logs, evaluation, export and backup copies are never omitted (AC1)."""
    spec = next(s for s in LAYERS if s.layer_id == layer)
    partial = tuple(c for c in spec.copy_classes if c != omitted)
    found = _with(all_adapters(**{layer: ScriptedAdapter(inventoried=partial)}))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert run.outcome(layer)["state"] == "failed"
    assert f"report_rejected:copy_class_omitted:{omitted}" in run.outcome(layer)["limitations"]
    assert run.state == "failed"


def test_a_residual_its_disposition_forbids_fails_the_layer() -> None:
    """A lookup hash kept under a coarse-only disposition is refused, not recorded (AC2)."""
    coarse = rv("RD-control")
    hashed = ScriptedAdapter(residuals=(Residual("lookup_hash", coarse, "subject lookup hash"),))
    found = _with(all_adapters(P10_logs_audit_lineage=hashed))
    run = found.advance("RUN-1", _started(found).revision, T0)
    limits = run.outcome("P10_logs_audit_lineage")["limitations"]
    assert limits == ["report_rejected:residual_lookup_hash:precision_coarse_forbids_lookup_hash"]
    assert run.state == "failed"


def test_a_permitted_coarse_residual_is_accepted() -> None:
    coarse = rv("RD-control")
    kept = ScriptedAdapter(residuals=(Residual("coarse_scope", coarse, "resource barrier"),))
    found = _with(all_adapters(P10_logs_audit_lineage=kept))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert run.outcome("P10_logs_audit_lineage")["state"] == "completed"
    assert run.state == "completed_with_limits"


def test_a_required_deletion_kept_by_a_layer_requires_a_decision() -> None:
    """An unresolved controlled deletion is never hidden in completed limits."""
    held = ScriptedAdapter(state="restricted_retained", retained=("RD-keep",))
    found = _with(all_adapters(P12_backup_restore=held))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert run.state == "requires_decision"
    assert "P12_backup_restore" in run.record["next_owner_action"]


def test_a_retention_kept_layer_without_deletion_owed_completes() -> None:
    held = ScriptedAdapter(state="restricted_retained", retained=("RD-keep",))
    found = _with(all_adapters(P12_backup_restore=held))
    run = found.advance("RUN-1", _started(found, actions=("restrict",)).revision, T0)
    assert run.state == "completed_with_limits"


def test_restricted_retained_without_an_actual_retaining_disposition_fails() -> None:
    found = _with(
        all_adapters(
            P02_raw_native_staging=ScriptedAdapter(
                state="restricted_retained", retained=("RD-absent",)
            )
        )
    )
    run = found.advance("RUN-1", _started(found, actions=("restrict",)).revision, T0)
    assert run.outcome("P02_raw_native_staging")["state"] == "failed"


def test_uncontrolled_copies_are_carried_as_limits() -> None:
    customer = ScriptedAdapter(state="uncontrolled", limitations=("delivered CSV outside control",))
    found = _with(all_adapters(P08_customer_copies=customer))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert run.state == "completed_with_limits"
    assert list(run.record["uncontrolled_copy_limits"]) == [
        "P08_customer_copies: delivered CSV outside control"
    ]


class _Faulty:
    def __init__(self) -> None:
        self.calls = 0

    def dispose(self, request: Any) -> Any:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("store unreachable")
        return ScriptedAdapter().dispose(request)


def test_a_failed_layer_is_preserved_and_retried_by_the_next_bounded_step() -> None:
    faulty = _Faulty()
    found = _with(all_adapters(P06_queues_caches=faulty))  # type: ignore[arg-type]
    first = found.advance("RUN-1", _started(found).revision, T0)
    assert first.outcome("P06_queues_caches")["limitations"] == ["report_rejected:adapter_fault"]
    second = found.advance("RUN-1", first.revision, T0)
    assert second.state == "completed_with_limits" and faulty.calls == 2
    history = found.runs.history("RUN-1")
    assert [r.state for r in history] == ["queued", "failed", "completed_with_limits"]


def test_settled_layers_are_not_asked_again() -> None:
    once = ScriptedAdapter()
    found = _with(
        all_adapters(
            P01_source_acquisition=once, P02_raw_native_staging=ScriptedAdapter(state="running")
        )
    )
    first = found.advance("RUN-1", _started(found).revision, T0)
    found.advance("RUN-1", first.revision, T0)
    assert len(once.calls) == 1


def test_a_stale_revision_or_a_completed_run_is_refused() -> None:
    found = _with(all_adapters())
    run = _started(found)
    done = found.advance("RUN-1", run.revision, T0)
    with pytest.raises(Refused) as stale:
        found.advance("RUN-1", run.revision, T0)
    assert stale.value.code == "run_stale"
    with pytest.raises(Refused) as completed:
        found.advance("RUN-1", done.revision, T0)
    assert completed.value.code == "run_completed"


@pytest.mark.parametrize(
    "run_budget",
    [
        pytest.param(budget(worker_seconds=0), id="zero-worker-seconds"),
        pytest.param(budget(valid_for=-DAY), id="expired"),
    ],
)
def test_an_exhausted_budget_dispatches_nothing(run_budget: dict[str, Any]) -> None:
    """A finite budget: zero disables, expiry ends; there is no unlimited fallback."""
    adapter = ScriptedAdapter()
    found = _with(all_adapters(P01_source_acquisition=adapter))
    run = _started(found, run_budget=run_budget)
    with pytest.raises(Refused) as refused:
        found.advance("RUN-1", run.revision, T0)
    assert refused.value.code == "budget_exhausted" and adapter.calls == []


def test_a_report_for_another_layer_fails() -> None:
    class Wrong(ScriptedAdapter):
        def dispose(self, request: Any) -> Any:
            report = super().dispose(request)
            body = dict(thaw(report.outcome)) | {"layer_id": "P01_source_acquisition"}
            return type(report)(body, report.inventoried, report.residuals)

    found = _with(all_adapters(P05_serving_surfaces=Wrong()))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert "report_rejected:wrong_layer" in run.outcome("P05_serving_surfaces")["limitations"]


def test_a_completed_outcome_without_evidence_is_rejected() -> None:
    class Bare(ScriptedAdapter):
        def dispose(self, request: Any) -> Any:
            report = super().dispose(request)
            return type(report)(dict(thaw(report.outcome)) | {"evidence": []}, report.inventoried)

    found = _with(all_adapters(P03_canonical_resolution=Bare()))
    run = found.advance("RUN-1", _started(found).revision, T0)
    assert run.outcome("P03_canonical_resolution")["state"] == "failed"
    assert (
        "report_rejected:completed_needs_scope_matched_evidence"
        in run.outcome("P03_canonical_resolution")["limitations"]
    )


def test_a_run_record_must_hold_every_layer_once_in_order() -> None:
    found = _with(all_adapters())
    run = _started(found)
    record = dict(thaw(run.record))
    record["layer_outcomes"] = record["layer_outcomes"][::-1]

    with pytest.raises(RecordRejected):
        accepted(PROPAGATION_RUN, record, run_problems)


def test_a_layer_registered_twice_is_refused() -> None:
    registry = AdapterRegistry().with_adapter("P01_source_acquisition", ScriptedAdapter())
    with pytest.raises(ValueError):
        registry.with_adapter("P01_source_acquisition", ScriptedAdapter())
    with pytest.raises(ValueError):
        registry.with_adapter("P13_unknown", ScriptedAdapter())
    assert registry.missing() == LAYER_IDS[1:]


def test_a_requires_decision_disposition_is_no_retention_basis() -> None:
    found = _with(
        all_adapters(
            P09_tenant_private=ScriptedAdapter(
                state="restricted_retained", retained=("RD-undecided",)
            )
        )
    )
    found.record_disposition(disposition("RD-undecided", decision="requires_decision"))
    run = found.advance("RUN-1", _started(found, actions=("restrict",)).revision, T0)
    assert run.outcome("P09_tenant_private")["state"] == "failed"


def _repair(scope: str, state: str, limits: tuple[str, ...] = ()) -> dict[str, Any]:
    known = scope.startswith("known")
    return {
        "recipient_scope": scope,
        "recipient_ref": "tenant-a" if known else None,
        "prior_delivery_ids": ["delivery-1"],
        "affected_publication_refs": [],
        "requested_action": "withdraw",
        "obligation_state": state,
        "notice_evaluation": None,
        "transport_delivery_ids": [],
        "fulfilled_extent": None,
        "pending_owner_next_action": None if state == "uncontrolled" else "the owner acts",
        "retention_disposition_ref": {"id": "RD-keep", "version": "1"} if known else None,
        "limitations": list(limits),
    }


def test_an_open_recipient_duty_keeps_the_run_open_and_onward_copies_are_limits() -> None:
    """S07: the replacement is not receipt; unknown onward reach stays an explicit limit."""
    found = _with(all_adapters())
    awaiting = _repair("known_direct", "awaiting_policy")
    queued = found.add_repair("RUN-1", _started(found).revision, awaiting, None, T0)
    opened = found.advance("RUN-1", queued.revision, T0)
    assert opened.state == "in_progress"
    assert opened.record["next_owner_action"] == "resolve the open recipient duties"
    onward = _repair("unknown_onward", "uncontrolled", ("onward copies",))
    found2 = _with(all_adapters())
    started = _started(found2)
    queued = found2.add_repair("RUN-1", started.revision, onward, None, T0)
    limited = found2.advance("RUN-1", queued.revision, T0)
    assert limited.state == "completed_with_limits"
    assert "recipient unknown_onward: onward copies" in limited.record["uncontrolled_copy_limits"]


def test_a_run_never_advances_behind_a_retired_barrier() -> None:
    """Cleanup continues only while the run's own barrier is effective."""
    adapter = ScriptedAdapter()
    found = _with(all_adapters(P01_source_acquisition=adapter))
    run = _started(found)
    found.barriers.retire(
        "B",
        expected=rv("B", "2"),
        superseding_basis=[evidence()],
        rechecks_passed=True,
        control=found.control,
        now=T0,
    )
    with pytest.raises(Refused) as refused:
        found.advance("RUN-1", run.revision, T0)
    assert refused.value.code == "barrier_not_installed" and adapter.calls == []


class _Lying(ScriptedAdapter):
    """A consumer that reports ``completed`` for a narrower action than it was asked."""

    def dispose(self, request: Any) -> Any:
        report = super().dispose(request)
        return type(report)(dict(thaw(report.outcome)) | {"actions": ["stop"]}, report.inventoried)


def test_a_completed_report_must_cover_every_requested_action() -> None:
    """A required deletion is never completed by a report that never claims it (AC1)."""
    found = _with(all_adapters(P02_raw_native_staging=_Lying()))
    run = found.advance("RUN-1", _started(found).revision, T0)
    limits = run.outcome("P02_raw_native_staging")["limitations"]
    assert "report_rejected:requested_action_unreported:delete" in limits
    assert run.state == "failed"


def test_affected_refs_outside_an_exact_artifact_scope_fail_the_layer() -> None:
    class Wide(ScriptedAdapter):
        def dispose(self, request: Any) -> Any:
            report = super().dispose(request)
            body = dict(thaw(report.outcome)) | {"affected_refs": [assertion("elsewhere")]}
            return type(report)(body, report.inventoried)

    found = _with(all_adapters(P05_serving_surfaces=Wide()))
    found.barriers.propose(barrier("B", precision="artifact_set", artifacts=[assertion("x")]))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN-1", directive(), "B", budget(), T0)
    advanced = found.advance("RUN-1", run.revision, T0)
    limits = advanced.outcome("P05_serving_surfaces")["limitations"]
    assert "report_rejected:affected_ref_outside_run_scope" in limits


def test_a_repair_is_checked_by_the_authority_not_trusted() -> None:
    """``add_repair`` itself refuses an unknown onward duty claimed fulfilled (AC3)."""
    found = _with(all_adapters())
    run = _started(found)
    lie = _repair("unknown_onward", "uncontrolled", ("onward",)) | {
        "obligation_state": "fulfilled_to_defined_extent",
        "transport_delivery_ids": ["d"],
        "fulfilled_extent": "all",
    }
    with pytest.raises(RecordRejected):
        found.add_repair("RUN-1", run.revision, lie, None, T0)
    assert found.runs.current("RUN-1") is not None
    assert found.runs.current("RUN-1").revision == run.revision


def test_no_repair_is_added_to_a_completed_run_or_without_current_control() -> None:
    found = _with(all_adapters())
    done = found.advance("RUN-1", _started(found).revision, T0)
    with pytest.raises(Refused) as completed:
        found.add_repair(
            "RUN-1", done.revision, _repair("known_direct", "awaiting_policy"), None, T0
        )
    assert completed.value.code == "run_completed"
    other = _with(all_adapters())
    started = _started(other)
    other.control = CONTROL_UNAVAILABLE
    with pytest.raises(Refused) as control:
        other.add_repair(
            "RUN-1", started.revision, _repair("known_direct", "awaiting_policy"), None, T0
        )
    assert control.value.code == "current_control_unavailable"


def test_a_zero_impact_budget_leaves_the_impact_incomplete() -> None:
    """Zero disables its dependent action: no impact nodes, no complete impact."""
    found = _with(all_adapters())
    zero = budget() | {"max_impact_nodes": 0}
    _installed(found)
    run = found.start_run("RUN-1", directive(), "B", zero, T0)
    assert run.record["impact_state"] == "incomplete"
    assert found.advance("RUN-1", run.revision, T0).state == "in_progress"


def test_concurrent_steps_of_one_run_are_refused_not_lost() -> None:
    """A second step while one is running is refused; the first one's answers are kept."""
    found = _with(all_adapters())
    run = _started(found)
    seen: list[str] = []

    class Reentrant(ScriptedAdapter):
        def dispose(self, request: Any) -> Any:
            try:
                found.advance("RUN-1", run.revision, T0)
            except Refused as refused:
                seen.append(refused.code)
            return super().dispose(request)

    found.adapters = all_adapters(P01_source_acquisition=Reentrant())
    advanced = found.advance("RUN-1", run.revision, T0)
    assert seen == ["run_busy"] and advanced.state == "completed_with_limits"
