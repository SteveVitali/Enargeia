"""One run, one live interpretation, even when two stages of it race (ADR-172 §3; D-DISC03C-14
(a)): the early ``run_already_staged`` check is repeated under the lock that records the intake,
so the stage that records second is refused and only one intake exists."""

from __future__ import annotations

from typing import Any

import pytest

from engine.native_acceptance import AcceptanceRefusal
from tests.support.native_acceptance import IntakeWorld, permits
from tests.support.native_contracts import REALM


def test_two_racing_stages_of_one_run_record_one_intake(
    comparable_world: IntakeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both stages pass the early check; the second records first (it runs inside the first's
    stream read, after the first's early check and before its locked recording); the first is
    then refused under the lock."""
    world = comparable_world
    run = world.staged_run(permits(1, 2))
    contracts = world.intake.contracts
    original = contracts.record
    raced: list[Any] = []
    racing = [False]

    def record(*args: Any, **kwargs: Any) -> Any:
        if not racing[0]:
            racing[0] = True
            raced.append(world.stage(run, command_id="stage-racing"))
        return original(*args, **kwargs)

    monkeypatch.setattr(contracts, "record", record)
    with pytest.raises(AcceptanceRefusal) as refused:
        world.stage(run, command_id="stage-first")
    assert (refused.value.kind, refused.value.code) == ("conflict", "run_already_staged")
    staged = world.intake.staged_list(REALM, tenant_id=world.tenant)
    assert [s.batch_id for s in staged] == [raced[0].batch_id]
