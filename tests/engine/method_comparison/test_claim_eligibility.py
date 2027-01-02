"""What stands between a comparison and a scoped claim (REQ-P2-EPI-0006; ADR-259 §4)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.evaluation_runs import EvaluationRuns, Observation
from engine.method_comparison import MethodComparisons
from tests.support.evaluation_design import (
    AUTHOR,
    ext_ref,
    http_protocol,
    plain_ref,
    study_bodies,
)
from tests.support.evaluation_runs import REVIEWER, REVIEWER_ROLE, claim
from tests.support.method_comparison import (
    METHOD_OF,
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    refused,
)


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
    assert comparison.blockers == (
        "scope_differs:arm-agent", "scope_beyond_maximum:arm-agent:jurisdictions"
    )  # fmt: skip
    assert comparison.eligibility == "inconclusive"


UNMEASURED = "required_metric_unmeasured:precision:arm-baseline"


def _measuring(metric: str, *more: Any) -> Any:
    """Study A's protocol whose untouched estimand states it measures ``metric``."""

    def protocol(refs: Any) -> Any:
        body = http_protocol(refs)
        body["estimands"][0]["metric_id"] = metric
        for estimand, plan in more:
            body["estimands"].append(body["estimands"][0] | estimand)
            body["interval_plans"].append(body["interval_plans"][0] | plan)
        return body

    return protocol


def test_the_frozen_protocol_says_which_metric_an_estimand_measures() -> None:
    """Study A's estimand ``accuracy`` states the required ``precision``; stating another metric,
    whatever the estimand is called, measures nothing the predicate requires."""
    world = comparison_world("A")
    comparison = world.compared(world.reviewed())
    assert UNMEASURED not in comparison.blockers
    found = next(m for m in comparison.document["arms"][0]["metrics"]
                 if m["metric_id"] == "accuracy")  # fmt: skip
    assert found["limits"][0] == "metric: precision"
    other = comparison_world("A", protocol=_measuring("yield"))
    assert UNMEASURED in other.compared(other.reviewed()).blockers


def test_an_exposed_challenge_estimate_never_measures_a_required_metric() -> None:
    """The required metric, estimated on the purposive challenge rows only."""
    challenge = {"estimand_id": "challenge-precision", "metric_id": "precision",
                 "analytic_role": "purposive_challenge", "sampling_design_id": "challenge",
                 "estimator": "descriptive_only"}  # fmt: skip
    plan = {"estimand_id": "challenge-precision", "method": "none_descriptive",
            "confidence_level": None, "alpha": None, "tail": "none",
            "bootstrap_resamples": None,
            "bootstrap_seed": None, "variance_basis": "not_applicable"}  # fmt: skip
    world = comparison_world("A", protocol=_measuring("yield", (challenge, plan)))
    comparison = world.compared(world.reviewed())
    held = {m["metric_id"]: m for m in comparison.document["arms"][0]["metrics"]}
    assert held["challenge-precision"]["limits"][0] == "metric: precision"
    assert UNMEASURED in comparison.blockers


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


def test_a_stratum_nobody_requires_never_blocks_the_claim() -> None:
    bodies = study_bodies()
    empty = bodies["strata"]["cells"][0] | {
        "cell_id": "T",
        "dimension_values": [{"dimension": "jurisdiction", "value": "elsewhere"}],
        "required": False,
    }
    minimum = bodies["minimum"] | {"per_stratum": [
        *bodies["minimum"]["per_stratum"],
        {"stratum_id": "T", "minimum_count": 1, "on_shortfall": "inconclusive"}]}  # fmt: skip
    cells = [*bodies["strata"]["cells"], empty]
    world = comparison_world("A", strata=bodies["strata"] | {"cells": cells}, minimum=minimum)
    comparison = world.compared(world.reviewed())
    frozen = world.base.frame.frozen
    assert frozen is not None
    assert [s["state"] for s in frozen["strata"]] == ["sufficient", "inconclusive"]
    assert comparison.document["missing_strata_refs"] == []
    assert not any(b.startswith("stratum_insufficient") for b in comparison.blockers)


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


def _lapse(world: ComparisonWorld) -> None:
    world.base.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))


def test_an_ended_lock_no_longer_locks_the_readout(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    _lapse(world)
    comparison = world.compared(run)
    assert comparison.eligibility == "invalidated"
    assert "readout_not_locked:arm-baseline" in comparison.blockers


def test_a_replacement_lock_keeps_the_ended_locks_duties() -> None:
    world = comparison_world("A")
    owed = ext_ref("Obligation", "retest-u2")
    world.base.evidence.hold("obligation", owed)
    run = world.reviewed()
    run, _ = world.base.lock(run, remaining_obligation_refs=[owed])
    _lapse(world)
    second = "principal-second-reviewer"
    world.base.design.appoint(second, REVIEWER_ROLE)
    world.compared(run)  # this read records the lock's end
    stored = world.base.runs.run(world.realm, run.run_id, tenant_id=world.tenant)
    assert stored is not None and stored.outcomes[0].head_readout is not None
    head = plain_ref(stored.outcomes[0].head_readout.ref)
    body = world.base.lock_body(run, readout_refs=[head], study_readout_ref=head)
    run, held = world.base.lock(run, body, actor=second)
    assert held.lock is not None and not held.lock.ended
    assert [dict(r) for r in world.compared(run).obligations] == [owed]


def test_every_duty_a_lock_left_is_named_on_the_comparison() -> None:
    world = comparison_world("A")
    owed = ext_ref("Obligation", "retest-u2")
    world.base.evidence.hold("obligation", owed)
    run = world.reviewed()
    run, _ = world.base.lock(run, index=2, remaining_obligation_refs=[owed])
    assert [dict(r) for r in world.compared(run).obligations] == [owed]


def test_a_superseded_charter_supports_no_new_claim(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refused as a lock on it is (409); what was recorded before stays, no longer supported."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    second = "principal-second-reviewer"
    world.base.design.appoint(second, REVIEWER_ROLE)
    approved = world.propose(run, decision="approve", actor=second)
    base = world.base
    charter = base.runs.charter(world.realm, run.charter_ref["id"], tenant_id=world.tenant)
    assert charter is not None
    base.runs.revise_charter(
        world.realm, charter.charter_id, base.charter_body(reviewer_role="another_role"),
        expected=charter.head.ref, tenant_id=world.tenant, actor=AUTHOR,
        command_id=base.design.command(), operation_id="revise", now=base.design.tick(),
    )  # fmt: skip
    with refused("conflict", "charter_superseded"):
        world.propose(run, decision="approve")
    comparison = world.compared(run)
    assert comparison.charter_superseded
    assert world.standing(approved, comparison) == "unsupported"


def test_a_pending_milestone_duty_blocks_the_claim(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    judged = EvaluationRuns.judged

    def pending(self: EvaluationRuns, *args: Any, **asked: Any) -> Any:
        found = judged(self, *args, **asked)
        lock = found.outcome.lock
        lock = dataclasses.replace(lock, pending=("human_truth_unexecuted",))
        return dataclasses.replace(found, outcome=dataclasses.replace(found.outcome, lock=lock))

    monkeypatch.setattr(EvaluationRuns, "judged", pending)
    first = "lock_pending:arm-baseline:human_truth_unexecuted"
    assert world.compared(run).blockers[0] == first
    with refused("invalid", f"claim_blocked:{first}"):
        world.propose(run, decision="approve")


def test_the_baseline_is_the_least_autonomous_arm(monkeypatch: pytest.MonkeyPatch) -> None:
    """11 section 4: with the most autonomous arm declared the baseline nothing is claimed, and
    the least autonomous arm is still never given up."""
    world = claimable_world(monkeypatch)
    world.methods.methods = dict(zip(("arm-agent", "arm-fixed", "arm-baseline"),
                                     METHOD_OF.values(), strict=True))  # fmt: skip
    run = world.lock_all(world.reviewed(SUPPORTED))
    assert world.compared(run).blockers == ("baseline_not_least_autonomous:arm-baseline",)
    with refused("invalid", "baseline_not_rejectable"):
        world.investigate(world.draft(run))


def test_an_invalidated_arm_of_a_run_with_no_protocol_invalidates_the_comparison() -> None:
    world = comparison_world(None)
    run, _ = world.base.invalidate(world.reviewed(), index=1)
    assert world.compared(run).eligibility == "invalidated"


def test_a_stratum_only_the_predicate_requires_is_required() -> None:
    bodies = study_bodies()
    cell = bodies["strata"]["cells"][0] | {"minimum_count": 6, "required": False}
    minimum = bodies["minimum"] | {"per_stratum": [
        {"stratum_id": "S", "minimum_count": 6, "on_shortfall": "inconclusive"}]}  # fmt: skip
    world = comparison_world("A", strata=bodies["strata"] | {"cells": [cell]}, minimum=minimum)
    assert "stratum_insufficient:S" in world.compared(world.reviewed()).blockers


def test_a_frozen_stratum_the_owners_count_disagrees_with_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = comparison_world("A")
    run = world.reviewed()
    frozen = MethodComparisons._frozen

    def differs(self: MethodComparisons, *args: Any) -> Any:
        draft, document = frozen(self, *args)
        cell = dict(document["strata"][0]) | {"count": 4}
        return draft, dict(document) | {"strata": [cell]}

    monkeypatch.setattr(MethodComparisons, "_frozen", differs)
    with refused("unavailable", "frozen_stratum_differs"):
        world.compared(run)
