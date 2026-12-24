"""The acceptance transaction's current guards (AC2): the separate ``store`` evaluation judged at
the act, the policy epoch, the claim's fence and cancellation, and the expected native head. Each
refusal comes before any native row is written."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from engine.native_acceptance import AcceptanceRefusal
from engine.use_policy import SourceHold
from tests.support.canonical_commits import CommitWorld
from tests.support.native_acceptance import IntakeWorld, accept_here, native_counts, permits
from tests.support.native_contracts import REALM
from tests.support.use_policy import R1, resource_json

pytestmark = pytest.mark.pg


def _epoch_moved(world: IntakeWorld, rows: CommitWorld) -> None:
    world.acquisition.contracts.desk.policy.record_resource(
        resource_json("R-later"), actor="agent", now=world.tick()
    )


def _cancelled(world: IntakeWorld, rows: CommitWorld) -> None:
    rows.x(
        "UPDATE j1_contract.cancellation_scope SET generation = generation + 1"
        " WHERE cancellation_scope_id = 'cancel-A'"
    )


def _refenced(world: IntakeWorld, rows: CommitWorld) -> None:
    rows.refence("job-A")


def _hold(world: IntakeWorld) -> None:
    hold = SourceHold(
        "H-1", frozenset({R1}), frozenset(), "protected file", True, "operator", world.tick()
    )
    world.acquisition.contracts.desk.policy.install_hold(hold, now=world.tick())


@pytest.mark.parametrize(
    ("change", "kind", "code"),
    [
        pytest.param(_epoch_moved, "stale", "policy_epoch_changed", id="policy-epoch-moved"),
        pytest.param(_cancelled, "conflict", "cancelled", id="cancellation-won"),
        pytest.param(_refenced, "conflict", "stale_fence", id="claim-superseded"),
    ],
)
def test_a_guard_that_changed_after_the_proposal_refuses_the_act_and_writes_nothing(
    comparable_world: IntakeWorld,
    native_rows: CommitWorld,
    change: Callable[[IntakeWorld, CommitWorld], None],
    kind: str,
    code: str,
) -> None:
    """AC2: a policy epoch, cancellation generation or fence that moved between the proposal
    and the acceptance refuses the acceptance; nothing is written and nothing decided."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged)
    fence = rows.claims["job-A"].fence
    change(world, rows)
    before = native_counts(rows)
    with pytest.raises(AcceptanceRefusal) as refused:
        accept_here(world, rows, proposal, fence=fence)
    assert (refused.value.kind, refused.value.code) == (kind, code)
    assert native_counts(rows) == before
    assert world.intake.decision(REALM, staged.decision_id, tenant_id=world.tenant) is None


def test_another_job_than_the_proposals_decides_nothing(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """Only the job admitted for the proposal decides it, under its own claim."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged, job="job-other")
    with pytest.raises(AcceptanceRefusal) as refused:
        accept_here(world, rows, proposal)
    assert refused.value.code == "job_not_the_proposals"


def test_a_withdrawn_extraction_right_is_never_accepted_on_the_old_grant(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """The observations' separate ``extract`` evaluation is judged again at the act: after a
    hold, the extraction is denied and the proposal is refused (a registry change also moves the
    policy epoch, so the store sidecar is stale first); nothing is written."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged)
    world.intake.check_extract(REALM, staged, world.tick())  # permitted before the hold
    _hold(world)
    with pytest.raises(AcceptanceRefusal) as denied:
        world.intake.check_extract(REALM, staged, world.tick())
    assert denied.value.kind == "forbidden"
    with pytest.raises(AcceptanceRefusal) as refused:
        accept_here(world, rows, proposal)
    assert (refused.value.kind, refused.value.code) == ("stale", "policy_epoch_changed")
    assert native_counts(rows)["engine_p2.native_batch"] == 0
