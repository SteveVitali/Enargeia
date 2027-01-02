"""Reads hand out copies, a kernel outage is unknown authority, and every opportunity keeps its
accounting row (ADR-248 §6)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import BUCKETS, Observation, RunRefusal
from tests.support.evaluation_design import REALM
from tests.support.evaluation_runs import run_world


def test_a_read_never_changes_what_is_stored() -> None:
    """Audit p8: rewriting a read's readout or binding never reaches the stored version."""
    world = run_world("A")
    run = world.completed()
    for leaked in (
        world.runs.run(REALM, run.run_id, tenant_id=run.tenant_id),
        world.runs.runs(REALM, tenant_id=run.tenant_id)[0],
        run,
    ):
        assert leaked is not None and leaked.outcomes[0].readout is not None
        leaked.outcomes[0].readout.body["document"]["current_eligibility"] = "eligible_scoped"
        leaked.outcomes[0].binding.body["result"] = "pass"  # type: ignore[index]
    again = world.runs.run(REALM, run.run_id, tenant_id=run.tenant_id)
    assert again is not None and again.outcomes[0].readout is not None
    stored = again.outcomes[0].readout.document()["document"]["current_eligibility"]
    assert stored == "inconclusive"
    assert again.outcomes[0].binding.document()["result"] == "inconclusive"
    charter = world.runs.charter(REALM, str(run.charter_ref["id"]), tenant_id=run.tenant_id)
    assert charter is not None
    charter.head.body["truth_basis"] = "model_proxy"  # type: ignore[index]
    kept = world.runs.charter(REALM, str(run.charter_ref["id"]), tenant_id=run.tenant_id)
    assert kept is not None and kept.head.body["truth_basis"] == "independent_human"


def test_an_unreachable_kernel_is_a_typed_unavailable_refusal() -> None:
    """Audit h5 (library half): the kernel seam raising is 503 ``kernel_unavailable``."""
    world = run_world("A")
    run = world.admit(world.charter())
    world.stage(run)

    def unreachable(*_: Any) -> Any:
        raise OSError("connection refused")

    world.jobs.outcome = unreachable  # type: ignore[method-assign]
    with pytest.raises(RunRefusal) as caught:
        world.runs.settle_pending(REALM, run.tenant_id, now=world.design.tick())
    assert (caught.value.kind, caught.value.code) == ("unavailable", "kernel_unavailable")
    again = world.runs.run(REALM, run.run_id, tenant_id=run.tenant_id)
    assert again is not None and again.state == "admitted" and again.staged is not None


def test_a_cancelled_row_keeps_its_accounting_row() -> None:
    """MINOR-3 (kills M11): a cancelled observation is a ``failed`` row, never dropped; the
    buckets sum to the opportunity count."""
    world = run_world("A")
    arm = world.arms[0]
    world.observations.reports[(str(arm["id"]), "u2")] = Observation("cancelled")
    run = world.completed({"u1": "supported"})
    accounting = run.outcomes[0].accounting
    rows = {r["opportunity_id"]: r for r in accounting["rows"]}
    assert (rows["u2"]["bucket"], rows["u2"]["reason"]) == ("failed", "cancelled")
    assert sum(accounting["buckets"][b] for b in BUCKETS) == accounting["opportunity_count"]
    assert len(accounting["rows"]) == accounting["opportunity_count"]
    readout = run.outcomes[0].readout
    assert readout is not None
    metric = readout.document()["document"]["metrics"][0]
    assert "u2" in metric["opportunity_ids"]
