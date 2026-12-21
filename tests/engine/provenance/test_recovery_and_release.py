"""Release, restore and replay are decided from current state: no resurrection, no laundering."""

from __future__ import annotations

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import (
    ProvenanceAuthority,
    SemanticImpactReport,
    SnapshotItem,
    Withheld,
    artifact_key,
)
from engine.use_policy import (
    Binding,
    Evaluation,
    GateFailure,
    RecordVersion,
    ReleaseAudience,
    evaluate_use,
)
from tests.support.provenance import (
    all_adapters,
    assertion,
    barrier,
    budget,
    derived,
    directive,
    disposition,
    manifest,
    rv,
)
from tests.support.use_policy import DAY, T0, World, evidence

AUDIENCE = ReleaseAudience("tenant-a", frozenset({"tenant-a"}), frozenset({"pull_api"}))


@pytest.fixture
def permit(policy_world: World) -> Evaluation:
    found = evaluate_use(policy_world.request(), policy_world.registry, policy_world.control, T0)
    assert isinstance(found, Evaluation) and found.result == "permit"
    return found


def _serve(found: ProvenanceAuthority, ref: RecordVersion, evaluation: Evaluation) -> object:
    return found.release(
        ref,
        evaluation,
        act="serve",
        stage="serve",
        release=AUDIENCE,
        evidence_locator="synthetic://evaluation",
        now=T0,
    )


def _contain(found: ProvenanceAuthority, resource: str = "R1") -> None:
    found.barriers.propose(barrier("B", resources=(resource,)))
    found.install_barrier("B", rv("B"), [evidence()], T0)


def test_a_complete_unbarred_retained_output_binds(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    provenance.lineage.record(manifest("LM-A"))
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, Binding) and result.executable and result.sealed


def test_a_selection_dependency_keeps_the_output_withheld(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """S01: O used A's selection and B's value; A is restricted. Removing A's displayed value
    does not free O; O2 (B only) passes; a complete B-only rebuild Onew may pass."""
    book = provenance.lineage
    book.record(manifest("LM-A", resources=("R1",)))
    book.record(manifest("LM-B", resources=("R2",)))
    book.record(
        derived("LM-O", "LM-A", roles=("selection",))
        | {
            "inputs": [
                *derived("LM-O", "LM-A", roles=("selection",))["inputs"],
                *derived("LM-O", "LM-B")["inputs"],
            ]
        }
    )
    book.record(derived("LM-O2", "LM-B"))
    book.record(derived("LM-Onew", "LM-B"))
    _contain(provenance, "R1")
    withheld = _serve(provenance, rv("LM-O"), permit)
    assert isinstance(withheld, Withheld) and withheld.reason == "serving_barrier"
    assert withheld.failure.record["payload"] is None
    assert withheld.failure.record["execution_eligible"] is False
    assert isinstance(_serve(provenance, rv("LM-O2"), permit), Binding)
    assert isinstance(_serve(provenance, rv("LM-Onew"), permit), Binding)
    assert provenance.lineage.get(rv("LM-O")) is not None  # the old lineage is not overwritten


def test_incomplete_lineage_withholds_with_the_exact_failure(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    provenance.lineage.record(derived("LM-O", "LM-missing"))
    result = _serve(provenance, rv("LM-O"), permit)
    assert isinstance(result, Withheld) and result.reason == "lineage_incomplete"
    assert result.failure.record["reason_code"] == "evaluation_unavailable"


def test_a_deleted_retention_basis_makes_the_binding_non_executable(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    provenance.record_disposition(disposition("RD-gone", decision="delete"))
    provenance.lineage.record(manifest("LM-A", retention="RD-gone"))
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, Binding) and not result.executable


def test_current_control_unavailable_fails_closed(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    provenance.lineage.record(manifest("LM-A"))
    provenance.control = CONTROL_UNAVAILABLE
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, GateFailure)
    assert result.record["reason_code"] == "current_epoch_unavailable"


def _item(ref: str) -> SnapshotItem:
    return SnapshotItem(artifact_key(assertion(f"out-{ref}")), rv(ref))


def test_an_old_snapshot_cannot_resurrect_a_withdrawn_body(provenance: ProvenanceAuthority) -> None:
    """Restore decides from current barriers and dispositions; the snapshot has no say (AC3)."""
    provenance.record_disposition(disposition("RD-gone", decision="delete"))
    provenance.lineage.record(manifest("LM-A", resources=("R1",)))
    provenance.lineage.record(manifest("LM-B", resources=("R2",), retention="RD-gone"))
    provenance.lineage.record(manifest("LM-C", resources=("R3",)))
    _contain(provenance, "R1")
    verdicts = {
        v.item.manifest.id: v
        for v in provenance.restore([_item("LM-A"), _item("LM-B"), _item("LM-C")], "tenant-a", T0)
    }
    assert verdicts["LM-A"].outcome == "withheld"
    assert verdicts["LM-A"].reasons == ("serving_barrier",)
    assert verdicts["LM-B"].reasons == ("erased",)
    assert verdicts["LM-C"].outcome == "rebuild_eligible" and verdicts["LM-C"].reasons == ()


def test_permission_restoration_never_restores_erased_bytes(
    provenance: ProvenanceAuthority,
) -> None:
    provenance.record_disposition(disposition("RD-gone", decision="delete"))
    provenance.lineage.record(manifest("LM-B", retention="RD-gone"))
    _contain(provenance, "R1")
    provenance.barriers.retire(
        "B",
        expected=rv("B", "2"),
        superseding_basis=[evidence()],
        rechecks_passed=True,
        control=provenance.control,
        now=T0,
    )
    (verdict,) = provenance.restore([_item("LM-B")], None, T0)
    assert verdict.reasons == ("erased",)
    assert provenance.replay(rv("LM-B"), None, T0).state == "erased"


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        pytest.param(
            disposition("RD-x", precision="coarse", retained=("coarse_scope", "process_outcome")),
            "precision_lost",
            id="coarse-residual-only",
        ),
        pytest.param(
            disposition("RD-x", review_at=T0 - DAY), "retention_not_current", id="review-overdue"
        ),
    ],
)
def test_lost_precision_or_stale_retention_keeps_restore_offline(
    provenance: ProvenanceAuthority, raw: dict[str, object], reason: str
) -> None:
    provenance.record_disposition(raw)
    provenance.lineage.record(manifest("LM-A", retention="RD-x"))
    (verdict,) = provenance.restore([_item("LM-A")], None, T0)
    assert verdict.outcome == "withheld" and reason in verdict.reasons


def test_restore_without_current_control_or_policy_is_withheld(
    provenance: ProvenanceAuthority,
) -> None:
    provenance.lineage.record(manifest("LM-A"))
    provenance.control = CONTROL_UNAVAILABLE
    (verdict,) = provenance.restore([_item("LM-A")], "tenant-a", T0)
    assert verdict.reasons == ("current_control_unavailable",)


def test_replay_outcomes_are_explicit(provenance: ProvenanceAuthority) -> None:
    """Replay says available, erased, corrected or unavailable, with its level (AC3)."""
    provenance.record_disposition(disposition("RD-none", replay_level="unavailable"))
    provenance.lineage.record(manifest("LM-A"))
    provenance.lineage.record(manifest("LM-N", retention="RD-none"))
    provenance.lineage.record(manifest("LM-K", resources=("R2",)))
    available = provenance.replay(rv("LM-A"), None, T0)
    assert (available.state, available.level) == ("available", "projection")
    assert provenance.replay(rv("LM-N"), None, T0).reasons == ("replay_level_unavailable",)
    provenance.barriers.propose(barrier("B", resources=("R2",)))
    provenance.install_barrier("B", rv("B"), [evidence()], T0)
    provenance.start_run(
        "RUN-1", directive(actions=("correct",), affected=("LM-A",)), "B", budget(), T0
    )
    assert provenance.replay(rv("LM-A"), None, T0).state == "corrected"
    barred = provenance.replay(rv("LM-K"), None, T0)
    assert barred.state == "unavailable" and "serving_barrier" in barred.reasons


class _Semantic:
    def __init__(self, complete: bool) -> None:
        self.complete = complete

    def affected(self, nodes: tuple[RecordVersion, ...]) -> SemanticImpactReport:
        return SemanticImpactReport(self.complete, nodes)


@pytest.mark.parametrize(
    ("semantic", "state"),
    [
        pytest.param(None, "incomplete", id="no-semantic-owner"),
        pytest.param(_Semantic(False), "incomplete", id="semantic-incomplete"),
        pytest.param(_Semantic(True), "complete_for_declared_scope", id="semantic-complete"),
    ],
)
def test_the_full_impact_needs_the_semantic_leg(
    policy_world: World, semantic: _Semantic | None, state: str
) -> None:
    """RES-owned semantic impact is required for the full graph leg (AC4)."""
    found = ProvenanceAuthority(
        policy=policy_world.registry,
        control=policy_world.control,
        adapters=all_adapters(),
        semantic_impact=semantic,
    )
    found.lineage.record(manifest("LM-A"))
    assert found.impact([rv("LM-A")], "both", 3, 200, 500).impact_state == state


def test_a_private_ancestor_binds_the_output_to_its_tenant(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """Tenant-private origin and any private parent impose exact tenant scope (F6)."""
    provenance.lineage.record(manifest("LM-P", origin="tenant_private", tenant_id="tenant-b"))
    provenance.lineage.record(derived("LM-O", "LM-P") | {"tenant_id": "tenant-b"})
    withheld = _serve(provenance, rv("LM-O"), permit)
    assert isinstance(withheld, Withheld) and withheld.reason == "tenant_scope"


def test_a_caller_sees_no_other_tenants_private_manifest_in_an_impact(
    provenance: ProvenanceAuthority,
) -> None:
    provenance.lineage.record(manifest("LM-A"))
    provenance.lineage.record(derived("LM-B", "LM-A") | {"tenant_id": "tenant-b"})
    provenance.lineage.record(derived("LM-C", "LM-A"))
    seen = provenance.impact_for("tenant-a", [rv("LM-A")], "outbound", 3, 200, 500)
    assert seen.lineage.nodes == (rv("LM-A"), rv("LM-C"))
    assert "outside_caller_scope" in seen.omissions
    own = provenance.impact_for("tenant-b", [rv("LM-A")], "outbound", 3, 200, 500)
    assert rv("LM-B") in own.lineage.nodes
