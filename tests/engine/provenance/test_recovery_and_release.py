"""Release, restore and replay are decided from current state: no resurrection, no laundering."""

from __future__ import annotations

from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import (
    ProvenanceAuthority,
    RecordRejected,
    SemanticImpactReport,
    SnapshotItem,
    Withheld,
    artifact_key,
)
from engine.provenance.authority import MAX_VERSION_DIGITS
from engine.use_policy import (
    Binding,
    Evaluation,
    GateFailure,
    RecordVersion,
    ReleaseAudience,
)
from tests.support.provenance import (
    all_adapters,
    assertion,
    authority,
    barrier,
    budget,
    derived,
    directive,
    disposition,
    keep,
    manifest,
    permit_for,
    rv,
)
from tests.support.use_policy import DAY, T0, World, evidence

AUDIENCE = ReleaseAudience("tenant-a", frozenset({"tenant-a"}), frozenset({"pull_api"}))
OUT_A = artifact_key(assertion("out-LM-A"))


@pytest.fixture
def permit(policy_world: World) -> Evaluation:
    """A permit of serving exactly LM-A's output (on R1): the evaluation its release needs."""
    return permit_for(policy_world, "LM-A")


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
    provenance: ProvenanceAuthority, policy_world: World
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
    withheld = _serve(provenance, rv("LM-O"), permit_for(policy_world, "LM-O", "R1", "R2"))
    assert isinstance(withheld, Withheld) and withheld.reason == "serving_barrier"
    assert withheld.failure.record["payload"] is None
    assert withheld.failure.record["execution_eligible"] is False
    for independent in ("LM-O2", "LM-Onew"):
        evaluation = permit_for(policy_world, independent, "R2")
        assert isinstance(_serve(provenance, rv(independent), evaluation), Binding)
    assert provenance.lineage.get(rv("LM-O")) is not None  # the old lineage is not overwritten


def test_incomplete_lineage_withholds_with_the_exact_failure(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    provenance.lineage.record(derived("LM-O", "LM-missing"))
    result = _serve(provenance, rv("LM-O"), permit)
    assert isinstance(result, Withheld) and result.reason == "lineage_incomplete"
    assert result.failure.record["reason_code"] == "evaluation_unavailable"


def test_a_deleted_retention_basis_withholds_the_output_as_erased(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """A delete disposition erases the body: nothing binds, not even a non-executable binding
    (ADR-133 §3; before it, a non-executable binding)."""
    provenance.record_disposition(disposition("RD-gone", decision="delete"))
    provenance.lineage.record(manifest("LM-A", retention="RD-gone"))
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, Withheld) and result.reason == "erased"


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
    provenance.barriers.propose(barrier("B-A", resources=("R1",), gates=("serve",)))
    provenance.install_barrier("B-A", rv("B-A"), [evidence()], T0)
    provenance.start_run(
        "RUN-1", directive(actions=("correct",), affected=("LM-A",)), "B-A", budget(), T0
    )
    assert provenance.replay(rv("LM-A"), None, T0).state == "corrected"
    barred = provenance.replay(rv("LM-K"), None, T0)
    assert barred.state == "unavailable" and "serving_barrier" in barred.reasons


class _Semantic:
    def __init__(self, complete: bool) -> None:
        self.complete = complete

    def affected(
        self, nodes: tuple[RecordVersion, ...], tenant_id: str | None
    ) -> SemanticImpactReport:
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
    # Nothing in the readout tells a hidden manifest from one that does not exist (ADR-133 §4).
    assert seen.omissions == ("semantic_impact_unavailable",)
    own = provenance.impact_for("tenant-b", [rv("LM-A")], "outbound", 3, 200, 500)
    assert rv("LM-B") in own.lineage.nodes


# --- the release is bound to the evaluation's inputs (ADR-133 §2) ----------------------------


@pytest.mark.parametrize(
    ("raw", "gap"),
    [
        pytest.param(manifest("LM-X"), "manifest_not_evaluated", id="other-manifest"),
        pytest.param(
            manifest("LM-A", resources=("R1", "R9")), "resource_not_evaluated", id="resource"
        ),
        pytest.param(
            manifest("LM-A") | {"field_policy_refs": [{"id": "FP-person", "version": "1"}]},
            "field_policy_not_evaluated",
            id="field-policy",
        ),
        pytest.param(
            manifest("LM-A") | {"governing_decision_refs": [{"id": "D9", "version": "1"}]},
            "decision_not_evaluated",
            id="decision",
        ),
    ],
)
def test_a_release_needs_an_evaluation_of_exactly_that_output(
    provenance: ProvenanceAuthority, permit: Evaluation, raw: dict[str, object], gap: str
) -> None:
    """A permit for LM-A on R1 never releases another output, nor LM-A resting on a resource,
    field policy or decision that evaluation did not cover."""
    from engine.provenance import evaluation_gap

    provenance.lineage.record(raw)
    ref = rv(str(raw["ref"]["id"]))  # type: ignore[index]
    result = _serve(provenance, ref, permit)
    assert isinstance(result, Withheld) and result.reason == "evaluation_inputs"
    assert result.failure.record["reason_code"] == "evaluation_unavailable"
    assert evaluation_gap(ref, provenance.lineage.completeness(ref), permit) == gap


# --- erased and withdrawn stay so (ADR-133 §3) ------------------------------------------------


def _delete_run(found: ProvenanceAuthority, actions: tuple[str, ...] = ("delete",)) -> None:
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN", directive(actions=actions), "B", budget(), T0)
    found.advance("RUN", run.revision, T0)


def test_an_outstanding_withdrawal_holds_replay_restore_and_release(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """A serve-only barrier and a delete run in progress: replay, restore and release are all
    withheld (the directive is reconciled, not only the barrier's gates)."""
    provenance.lineage.record(manifest("LM-A"))
    _delete_run(provenance)
    assert provenance.runs.current("RUN").state == "in_progress"  # no layer consumer
    replay = provenance.replay(rv("LM-A"), "tenant-a", T0)
    assert replay.state == "unavailable" and "withdrawn" in replay.reasons
    (verdict,) = provenance.restore([_item("LM-A")], "tenant-a", T0)
    assert verdict.outcome == "withheld" and "withdrawn" in verdict.reasons
    released = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(released, Withheld) and released.reason == "withdrawn"


def test_an_erased_body_stays_erased_after_permission_and_barrier_retirement(
    policy_world: World, permit: Evaluation
) -> None:
    from tests.support.provenance import CompleteSemantic, authority, keep

    found = authority(policy_world.registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    _delete_run(found)
    assert found.runs.current("RUN").state == "completed_with_limits"
    found.record_disposition(disposition("RD-keep") | {"ref": {"id": "RD-keep", "version": "2"}})
    found.barriers.retire(
        "B", expected=rv("B", "2"), superseding_basis=[evidence()], rechecks_passed=True,
        control=found.control, now=T0,
    )  # fmt: skip
    assert found.withdrawal(rv("LM-A")) == "erased"
    assert found.replay(rv("LM-A"), "tenant-a", T0).state == "erased"
    (verdict,) = found.restore([_item("LM-A")], "tenant-a", T0)
    assert verdict.outcome == "withheld" and "erased" in verdict.reasons
    released = _serve(found, rv("LM-A"), permit)
    assert isinstance(released, Withheld) and released.reason == "erased"


def test_a_later_delete_version_of_the_disposition_erases_the_pinned_output(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """The manifest pins RD-keep@1; RD-keep@2 decides delete: erased (the head, never only the
    pinned version, and no later version brings it back)."""
    provenance.lineage.record(manifest("LM-A"))
    deleted = disposition("RD-keep", decision="delete") | {"ref": {"id": "RD-keep", "version": "2"}}
    provenance.record_disposition(deleted)
    provenance.record_disposition(
        disposition("RD-keep") | {"ref": {"id": "RD-keep", "version": "3"}}
    )
    assert provenance.replay(rv("LM-A"), None, T0).state == "erased"
    released = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(released, Withheld) and released.reason == "erased"


def test_the_current_disposition_head_decides_retention(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """A newer version that no longer retains makes the release non-executable."""
    provenance.lineage.record(manifest("LM-A"))
    stale = disposition("RD-keep", review_at=T0 - DAY) | {"ref": {"id": "RD-keep", "version": "2"}}
    provenance.record_disposition(stale)
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, Binding) and not result.executable
    assert "retention_not_current" in provenance.replay(rv("LM-A"), None, T0).reasons


def test_a_dispositions_head_is_its_highest_version(
    provenance: ProvenanceAuthority, permit: Evaluation
) -> None:
    """An older version recorded after a newer one is kept but never becomes the head, so the
    head never moves back to a version that still retains (ADR-134 §2, ADR-135 §1)."""
    provenance.lineage.record(manifest("LM-A"))
    stale = disposition("RD-keep", review_at=T0 - DAY) | {"ref": {"id": "RD-keep", "version": "3"}}
    provenance.record_disposition(stale)
    older = disposition("RD-keep") | {"ref": {"id": "RD-keep", "version": "2"}}
    assert provenance.record_disposition(older).ref == rv("RD-keep", "2")
    assert [d.ref.version for d in provenance.disposition_versions("RD-keep")] == ["1", "2", "3"]
    assert provenance.disposition_of(provenance.lineage.get(rv("LM-A"))).ref == rv("RD-keep", "3")
    result = _serve(provenance, rv("LM-A"), permit)
    assert isinstance(result, Binding) and not result.executable
    # Re-recording a known version is still the same record, not a new head.
    assert provenance.record_disposition(disposition("RD-keep")).ref == rv("RD-keep")


def _version(record: dict[str, Any], version: str) -> dict[str, Any]:
    return record | {"ref": {"id": record["ref"]["id"], "version": version}}


def test_a_late_delete_version_erases_whatever_the_arrival_order(
    policy_world: World, permit: Evaluation
) -> None:
    """A delete decided at RD-keep@2 erases LM-A although RD-keep@3 (retaining) arrived first:
    erasure is "any version decided delete", not "the versions that arrived in order"
    (ADR-135 §1)."""
    for order in (("3", "2"), ("2", "3")):
        found = authority(policy_world.registry)
        keep(found)
        found.lineage.record(manifest("LM-A"))
        versions = {
            "2": _version(disposition("RD-keep", decision="delete", precision="none"), "2"),
            "3": _version(disposition("RD-keep"), "3"),
        }
        for version in order:
            found.record_disposition(versions[version])
        assert found.withdrawal(rv("LM-A")) == "erased", order
        assert found.disposition_of(found.lineage.get(rv("LM-A"))).ref == rv("RD-keep", "3")
        released = _serve(found, rv("LM-A"), permit)
        assert isinstance(released, Withheld) and released.reason == "erased", order


def test_a_manifest_pinned_to_a_late_version_resolves_once_it_arrives(
    policy_world: World, permit: Evaluation
) -> None:
    """RD-x@2 arrives before RD-x@1, which LM-A pins: LM-A is withheld only until @1 arrives,
    then the head (@2) decides (ADR-135 §1)."""
    found = authority(policy_world.registry)
    keep(found)
    found.record_disposition(_version(disposition("RD-x"), "2"))
    found.lineage.record(manifest("LM-A", retention="RD-x"))
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-A"))], "tenant-a", T0)
    assert "retention_missing" in verdict.reasons
    found.record_disposition(disposition("RD-x"))
    assert found.disposition_of(found.lineage.get(rv("LM-A"))).ref == rv("RD-x", "2")
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-A"))], "tenant-a", T0)
    assert "retention_missing" not in verdict.reasons
    released = _serve(found, rv("LM-A"), permit)
    assert isinstance(released, Binding) and released.executable


def test_versions_order_by_magnitude_not_by_text(provenance: ProvenanceAuthority) -> None:
    for version in ("10", "9", "100"):
        provenance.record_disposition(_version(disposition("RD-x"), version))
    assert [d.ref.version for d in provenance.disposition_versions("RD-x")] == ["9", "10", "100"]


def test_an_over_long_version_is_a_typed_refusal(provenance: ProvenanceAuthority) -> None:
    """A version past ``MAX_VERSION_DIGITS`` is ``version_too_long``, never a bare ValueError from
    an integer conversion (a schema-valid 5000-digit version, ADR-135 §1)."""
    provenance.record_disposition(_version(disposition("RD-x"), "9" * MAX_VERSION_DIGITS))
    for version in ("9" * (MAX_VERSION_DIGITS + 1), "9" * 5000):
        with pytest.raises(RecordRejected) as refused:
            provenance.record_disposition(_version(disposition("RD-x"), version))
        assert refused.value.code == "version_too_long"
    assert len(provenance.disposition_versions("RD-x")) == 1


def test_a_disposition_version_must_be_ordered(provenance: ProvenanceAuthority) -> None:
    unordered = disposition("RD-x") | {"ref": {"id": "RD-x", "version": "02"}}
    with pytest.raises(RecordRejected) as refused:
        provenance.record_disposition(unordered)
    assert refused.value.code == "version_not_ordered"


def test_a_withdrawn_input_withholds_what_was_derived_from_it(
    provenance: ProvenanceAuthority, policy_world: World
) -> None:
    provenance.lineage.record(manifest("LM-A"))
    provenance.lineage.record(derived("LM-O", "LM-A"))
    _delete_run(provenance, actions=("restrict",))
    assert "input_withdrawn" in provenance.replay(rv("LM-O"), None, T0).reasons
    released = _serve(provenance, rv("LM-O"), permit_for(policy_world, "LM-O"))
    assert isinstance(released, Withheld) and released.reason == "withdrawn"


def test_a_replacing_directive_replays_as_corrected(provenance: ProvenanceAuthority) -> None:
    provenance.lineage.record(manifest("LM-A"))
    _delete_run(provenance, actions=("replace",))
    assert provenance.replay(rv("LM-A"), None, T0).state == "corrected"


def test_replay_and_restore_apply_the_release_tenant_rule(
    provenance: ProvenanceAuthority,
) -> None:
    """Another tenant's private output is neither replayable nor restorable, and nothing more
    is said about it."""
    provenance.lineage.record(manifest("LM-P", origin="tenant_private", tenant_id="tenant-b"))
    replay = provenance.replay(rv("LM-P"), "tenant-a", T0)
    assert (replay.state, replay.reasons) == ("unavailable", ("tenant_scope",))
    (verdict,) = provenance.restore([_item("LM-P")], "tenant-a", T0)
    assert (verdict.outcome, verdict.reasons) == ("withheld", ("tenant_scope",))
    assert provenance.replay(rv("LM-P"), "tenant-b", T0).state == "available"


# --- impact over the caller's view (ADR-133 §4) -----------------------------------------------


def test_a_hidden_manifest_is_absent_from_the_callers_traversal(
    provenance: ProvenanceAuthority,
) -> None:
    """Another tenant's private manifest is never a root, never expanded and adds no omission:
    the readout is the one an unknown ID gives, and its shared parents are not reached."""
    provenance.lineage.record(manifest("S1"))
    provenance.lineage.record(manifest("S2", resources=("R2",)))
    provenance.lineage.record(derived("P", "S1", "S2") | {"tenant_id": "tenant-a"})
    hidden = provenance.impact_for("tenant-b", [rv("P")], "inbound", 3, 200, 500)
    unknown = provenance.impact_for("tenant-b", [rv("NOPE")], "inbound", 3, 200, 500)
    assert hidden.lineage.nodes == () and hidden.omissions == unknown.omissions
    through = provenance.impact_for("tenant-b", [rv("S1")], "both", 3, 200, 500)
    assert through.lineage.nodes == (rv("S1"),)
    own = provenance.impact_for("tenant-a", [rv("S1")], "both", 3, 200, 500)
    assert set(own.lineage.nodes) == {rv("S1"), rv("S2"), rv("P")}
    # A visible manifest whose parent is hidden: the edge is simply absent, never an omission.
    provenance.lineage.record(derived("Q", "P"))
    above = provenance.impact_for("tenant-b", [rv("Q")], "inbound", 3, 200, 500)
    assert above.lineage.nodes == (rv("Q"),)
    assert above.omissions == ("semantic_impact_unavailable",)
