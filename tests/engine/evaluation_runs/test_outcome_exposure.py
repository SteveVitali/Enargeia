"""One frozen final look: a served run exposes the frozen outcomes it used (ADR-248 §1, §6)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import JobOutcome, RunRefusal
from tests.support.evaluation_design import REALM, fixture_protocol, plain_ref, retime
from tests.support.evaluation_runs import RunWorld, run_world


def _refused(call: Any, kind: str, code: str) -> RunRefusal:
    with pytest.raises(RunRefusal) as caught:
        call()
    assert (caught.value.kind, caught.value.code) == (kind, code)
    return caught.value


def _second_protocol(world: RunWorld) -> Any:
    """Study B's protocol over the same frozen frame, frozen now (after A's readout)."""
    return world.design.protocol(retime(fixture_protocol("B", world.refs), world.design.clock))


def test_a_second_protocol_never_looks_again_at_served_untouched_outcomes() -> None:
    """Audit p7: after study A's run is served, a protocol frozen later over the same frame and
    the same untouched rows u1/u2 is refused (EVAL01B's exposed-row rule)."""
    world = run_world("A")
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    first = world.produce(world.admit(world.charter()))
    assert first.state == "completed"
    other = _second_protocol(world)
    untouched = {
        o["opportunity_id"]
        for o in other.head.body()["opportunities"]
        if o["analytic_role"] == "untouched_representative"
    }
    assert untouched == {"u1", "u2"}
    charter = world.charter(study_protocol_ref=plain_ref(other.head.ref))
    refusal = _refused(lambda: world.admit(charter), "conflict",
                       "protocol_blocked:untouched_exposed")  # fmt: skip
    assert refusal.pointer is not None and refusal.pointer.startswith("/opportunities/")
    assert len(world.runs.runs(REALM, tenant_id=world.design.tenant)) == 1


def test_the_exposure_is_the_design_owners_record_of_the_served_run() -> None:
    world = run_world("A")
    run = world.produce(world.admit(world.charter()))
    frame_id = str(world.refs["frame"]["id"])
    for identifier in ("u1", "u2", "dev"):
        seen = world.design.designs.outcome_exposure(
            REALM, frame_id, identifier, tenant_id=world.design.tenant
        )
        assert seen is not None and dict(seen.exposed_by) == dict(run.request.ref)


def test_an_unserved_run_exposes_nothing_and_a_pending_one_blocks_another_look() -> None:
    world = run_world("A")
    world.admit(world.charter())
    frame_id = str(world.refs["frame"]["id"])
    assert world.design.designs.outcome_exposure(
        REALM, frame_id, "u1", tenant_id=world.design.tenant
    ) is None  # fmt: skip
    other = _second_protocol(world)
    charter = world.charter(study_protocol_ref=plain_ref(other.head.ref))
    _refused(lambda: world.admit(charter), "conflict", "untouched_outcomes_pending")


def test_a_job_cancelled_before_staging_is_withheld_and_releases_its_protocol() -> None:
    """Audit p5: a read settles every admitted run; one whose job ended with nothing staged is
    withheld (it served nothing) and no longer blocks its protocol."""
    world = run_world("A")
    charter = world.charter()
    run = world.admit(charter)
    world.jobs.outcomes[run.job_id] = JobOutcome("cancelled", None, None, None)
    world.runs.settle_pending(REALM, run.tenant_id, now=world.design.tick())
    again = world.runs.run(REALM, run.run_id, tenant_id=run.tenant_id)
    assert again is not None and again.state == "withheld"
    assert again.omissions == ("kernel_cancelled",)
    assert world.admit(charter, actor="principal-evaluator-2").state == "admitted"


def test_its_own_exposure_never_invalidates_the_served_readout() -> None:
    world = run_world("A")
    run = world.completed()
    document, reasons = world.runs.current_readout(
        REALM, run.tenant_id, run, run.outcomes[0], world.design.tick()
    )
    assert not [r for r in reasons if r.startswith("invalidated:")], reasons
    assert document["current_eligibility"] != "invalidated"
