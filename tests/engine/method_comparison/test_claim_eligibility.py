"""What stands between a comparison and a scoped claim (REQ-P2-EPI-0006; ADR-259 §4)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.evaluation_runs import Observation
from tests.support.evaluation_design import ext_ref, study_bodies
from tests.support.evaluation_runs import claim
from tests.support.method_comparison import SUPPORTED, claimable_world, comparison_world


def test_no_production_result_is_eligible() -> None:
    """Every arm locked and every readout eligible, but nobody decided under an adopted threshold:
    the comparison stays inconclusive and says so."""
    with pytest.MonkeyPatch.context() as patch:
        world = claimable_world(patch)
        patch.undo()
        run = world.lock_all(world.reviewed(SUPPORTED))
        comparison = world.compared(run)
    assert comparison.eligibility == "inconclusive"
    assert comparison.blockers == tuple(
        f"result_undecided:{arm}" for arm in ("arm-baseline", "arm-fixed", "arm-agent")
    )


def test_every_condition_met_is_eligible_scoped(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    comparison = world.compared(world.lock_all(world.reviewed(SUPPORTED)))
    assert (comparison.blockers, comparison.eligibility) == ((), "eligible_scoped")
    assert len(comparison.document["study_readout_refs"]) == 3
    assert {r["version"] for r in comparison.document["study_readout_refs"]} == {"2"}


def test_an_unlocked_arm_blocks_the_claim(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.reviewed(SUPPORTED)
    run, _ = world.base.lock(run, index=0)
    run, _ = world.base.lock(run, index=1)
    comparison = world.compared(run)
    assert comparison.eligibility == "inconclusive"
    assert "readout_not_locked:arm-agent" in comparison.blockers


def test_an_ineligible_readout_blocks_the_claim(monkeypatch: pytest.MonkeyPatch) -> None:
    """An output whose latest feature time is unreported is unknown, so the study gives no
    estimate of that arm."""
    world = claimable_world(monkeypatch)
    world.base.observations.reports[("arm-fixed", "u2")] = Observation("emitted", claim("u2"))
    comparison = world.compared(world.reviewed(SUPPORTED))
    assert "readout_inconclusive:arm-fixed" in comparison.blockers
    assert "required_metric_unmeasured:precision:arm-fixed" in comparison.blockers


def test_arms_of_different_scopes_support_no_common_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An arm restricted to other inputs is shown as differently scoped, never qualified along."""
    world = claimable_world(monkeypatch)
    answer = world.base.artifacts.arm

    def arm(realm: str, tenant_id: str, ref: Any) -> Any:
        found = answer(realm, tenant_id, ref)
        if found is None or ref["id"] != "arm-agent":
            return found
        scope = dict(found.eligible_scope) | {"jurisdictions": ["another"]}
        return dataclasses.replace(found, eligible_scope=scope)

    monkeypatch.setattr(world.base.artifacts, "arm", arm)
    comparison = world.compared(world.lock_all(world.reviewed(SUPPORTED)))
    assert comparison.blockers == ("scope_differs:arm-agent",)
    assert comparison.eligibility == "inconclusive"


def test_a_metric_is_required_under_its_own_name() -> None:
    """``accuracy`` never stands in for the required ``precision``."""
    world = comparison_world("A")
    comparison = world.compared(world.reviewed())
    assert "required_metric_unmeasured:precision:arm-baseline" in comparison.blockers


def test_a_required_stratum_short_of_its_minimum_is_named() -> None:
    bodies = study_bodies()
    cell = bodies["strata"]["cells"][0] | {"minimum_count": 6}
    minimum = bodies["minimum"] | {"per_stratum": [
        {"stratum_id": "S", "minimum_count": 6, "on_shortfall": "inconclusive"}]}  # fmt: skip
    world = comparison_world("A", strata=bodies["strata"] | {"cells": [cell]}, minimum=minimum)
    comparison = world.compared(world.reviewed())
    assert "stratum_insufficient:S" in comparison.blockers
    (missing,) = comparison.document["missing_strata_refs"]
    frozen = world.base.frame.frozen
    assert frozen is not None and missing == dict(frozen["strata"][0]["ref"])


def test_a_model_proxy_truth_never_supports_a_claim() -> None:
    world = comparison_world(None)
    charter = world.base.charter(truth_basis="model_proxy")
    run = world.base.produce(world.base.admit(charter))
    comparison = world.compared(run)
    assert "truth_not_independent:model_proxy" in comparison.blockers
    assert comparison.eligibility == "inconclusive"


def test_a_run_with_no_protocol_has_no_study_claim() -> None:
    """``legacy-run-new-claim``: its arms are cited by their C202 bindings and no
    ``study_readout_refs`` member appears."""
    world = comparison_world(None)
    run = world.reviewed()
    comparison = world.compared(run)
    assert comparison.blockers[0] == "study_protocol_absent"
    assert "study_readout_refs" not in comparison.document
    assert [a["readout_ref"]["kind"] for a in comparison.document["arms"]] == [
        "EvaluationBinding"] * 3  # fmt: skip


def test_an_invalidated_arm_invalidates_the_comparison(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    run, _ = world.base.invalidate(run, index=1)
    comparison = world.compared(run)
    assert comparison.eligibility == "invalidated"
    invalidation = run.outcomes[1].invalidation
    assert invalidation is not None
    assert comparison.document["invalidation_refs"] == [dict(invalidation.control.ref)]
    assert "readout_invalidated:arm-fixed" in comparison.blockers


def test_a_relabel_after_production_invalidates_the_comparison() -> None:
    """The truth the arms were measured against changed: judged on every read, not once."""
    world = comparison_world("A")
    run = world.reviewed()
    before = world.compared(run)
    world.base.label_truth("u1", "contradicted", actor="principal-second-labeler")
    after = world.compared(run)
    assert (before.eligibility, after.eligibility) == ("inconclusive", "invalidated")
    assert before.ref["id"] == after.ref["id"] and before.ref["version"] != after.ref["version"]


def test_an_arm_that_did_nothing_anywhere_is_unexecuted() -> None:
    world = comparison_world("A")
    for arm in ("arm-baseline", "arm-fixed", "arm-agent"):
        for opportunity in ("dev", "cal", "u1", "u2", "challenge"):
            world.base.observations.reports[(arm, opportunity)] = Observation("unexecuted")
    comparison = world.compared(world.reviewed())
    assert comparison.eligibility == "unexecuted"
    world.base.observations.reports.clear()


def test_every_duty_a_lock_left_is_named_on_the_comparison() -> None:
    world = comparison_world("A")
    owed = ext_ref("Obligation", "retest-u2")
    world.base.evidence.hold("obligation", owed)
    run = world.reviewed()
    run, _ = world.base.lock(run, index=2, remaining_obligation_refs=[owed])
    assert [dict(r) for r in world.compared(run).obligations] == [owed]
