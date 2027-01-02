"""``resolved_truth``'s adjudication rules and the one writer of outcome exposure (ADR-248 §1,
§4): an adjudication decides truth only when it was recorded by the label cutoff by an
adjudicator still appointed."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.evaluation_design import DesignRefusal, instant_of
from tests.support.evaluation_design import ADJUDICATOR, REALM, ext_ref
from tests.support.evaluation_runs import RunWorld, claim, run_world


def _disputed(world: RunWorld) -> None:
    first = world.label_truth("u2", "supported")
    second = world.label_truth("u2", "contradicted", actor="principal-labeler-2")
    world.design.appoint(ADJUDICATOR, "adjudicator")
    world.design.adjudicate(first, [world.design.ref_of(first), world.design.ref_of(second)])


def _truth(world: RunWorld, **changes: object) -> object:
    opportunity = world.design.opportunity_ref(world.frame, "u2")["id"]
    arguments: dict[str, object] = {
        "tenant_id": world.design.tenant, "basis": "independent_human",
        "now": world.design.tick(),
    } | changes  # fmt: skip
    return world.design.designs.resolved_truth(
        REALM,
        str(opportunity),
        claim("u2"),
        **arguments,  # type: ignore[arg-type]
    )


def test_an_approved_adjudication_settles_a_timely_dispute() -> None:
    world = run_world("A")
    _disputed(world)
    truth = _truth(world)
    assert (truth.verdict, truth.reason) == ("supported", None)  # type: ignore[attr-defined]


def test_an_adjudication_after_the_label_cutoff_never_decides() -> None:
    """Audit p2: labels within the cutoff, the adjudication a day after it."""
    world = run_world("A")
    first = world.label_truth("u2", "supported")
    second = world.label_truth("u2", "contradicted", actor="principal-labeler-2")
    cutoff = instant_of(world.design.clock)
    world.design.clock += timedelta(days=1)
    world.design.appoint(ADJUDICATOR, "adjudicator")
    world.design.adjudicate(first, [world.design.ref_of(first), world.design.ref_of(second)])
    late = _truth(world, label_cutoff=cutoff)
    assert (late.verdict, late.reason) == (None, "truth_disputed")  # type: ignore[attr-defined]
    timely = _truth(world, label_cutoff=None)
    assert timely.verdict == "supported"  # type: ignore[attr-defined]


def test_a_revoked_adjudicators_decision_settles_nothing() -> None:
    """Audit p3: as a revoked labeler's label stops counting."""
    world = run_world("A")
    _disputed(world)
    world.design.authorities.appointed.discard((ADJUDICATOR, "adjudicator"))
    truth = _truth(world)
    assert (truth.verdict, truth.reason) == (None, "truth_disputed")  # type: ignore[attr-defined]


def test_an_unknown_adjudicator_appointment_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    world = run_world("A")
    _disputed(world)
    authorities = world.design.authorities
    judge = authorities.judge

    def unknown_adjudicator(*arguments: Any) -> Any:
        return None if arguments[3] == "adjudicator" else judge(*arguments)

    monkeypatch.setattr(authorities, "judge", unknown_adjudicator)
    with pytest.raises(DesignRefusal) as caught:
        _truth(world)
    assert (caught.value.kind, caught.value.code) == (
        "unavailable", "adjudicator_authority_unknown"
    )  # fmt: skip


def test_outcome_exposure_has_one_writer_that_keeps_the_first() -> None:
    world = run_world("A")
    designs, tenant = world.design.designs, world.design.tenant
    frame_id = str(world.refs["frame"]["id"])
    first, later = ext_ref("EvaluationRunRequest", "run-1"), ext_ref("EvaluationRunRequest", "r2")
    at = world.design.tick()
    designs.record_outcome_exposure(REALM, world.refs["frame"], ["u1"], tenant_id=tenant,
                                    exposed_by=first, at=at)  # fmt: skip
    designs.record_outcome_exposure(REALM, world.refs["frame"], ["u1", "u2"], tenant_id=tenant,
                                    exposed_by=later, at=world.design.tick())  # fmt: skip
    seen = designs.outcome_exposure(REALM, frame_id, "u1", tenant_id=tenant)
    assert seen is not None and seen.at == at and dict(seen.exposed_by) == first
    with pytest.raises(DesignRefusal) as caught:
        designs.record_outcome_exposure(REALM, world.refs["frame"], ["u3-unknown"],
                                        tenant_id=tenant, exposed_by=first, at=at)  # fmt: skip
    assert caught.value.code == "opportunity_not_included"
    assert designs.outcome_exposure(REALM, frame_id, "u3-unknown", tenant_id=tenant) is None
    assert designs.outcome_exposure(REALM, frame_id, "u1", tenant_id="other") is None


def test_a_recorded_exposure_blocks_an_untouched_row_of_any_protocol() -> None:
    world = run_world("A")
    assert world.protocol is not None
    designs, tenant, cited = world.design.designs, world.design.tenant, world.protocol.head.ref
    before = world.design.tick()
    designs.runnable_protocol(REALM, cited, tenant_id=tenant, now=before)
    designs.record_outcome_exposure(REALM, world.refs["frame"], ["u2"], tenant_id=tenant,
                                    exposed_by=ext_ref("EvaluationRunRequest", "run-1"),
                                    at=world.design.tick())  # fmt: skip
    with pytest.raises(DesignRefusal) as caught:
        designs.runnable_protocol(REALM, cited, tenant_id=tenant, now=world.design.tick())
    assert caught.value.code == "protocol_blocked:untouched_exposed"
    # A reader re-judging a run admitted before the exposure does not count it.
    designs.runnable_protocol(
        REALM, cited, tenant_id=tenant, now=world.design.tick(), exposed_before=before
    )
