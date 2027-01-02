"""One command on a repair as a job of its own, and the reads for whoever lists repairs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.control import CONTROL_UNAVAILABLE
from engine.repair_runs import (
    CommandStanding,
    RepairCommand,
    RunView,
    act_as_job,
    acting,
    action_names,
    find_repair,
    planned_containment,
    read_named_actions,
    read_repair,
    repair_history,
    repair_names,
    require_current,
)
from tests.support.canonical_commits import RETENTION, ROOT, TENANT, context
from tests.support.execution import AUTHORITY
from tests.support.repair_rows import RowsWorld
from tests.support.repair_runs import (
    BARRIER,
    EFFECT,
    RUN,
    RepairWorld,
    new_plan,
    settled,
)

from .support import refused


def _command(run: RunView, **changes: Any) -> RepairCommand:
    said = {"operation": "resume", "revision": run.revision, "reason": "go on"}
    return replace(RepairCommand(TENANT, run.run_id, "person-1", ROOT, said), **changes)


def _standing(world: RepairWorld) -> CommandStanding:
    return CommandStanding(AUTHORITY, world.actor().producer, RETENTION)


def _act(
    world: RepairWorld, run: RunView, command: RepairCommand, to: str = "contained",
    **members: Any,
) -> RunView | None:  # fmt: skip
    """The step ``to`` of ``run`` as the job of ``command``; a refusal leaves nothing."""

    def work(actor: Any) -> tuple[RunView, str]:
        step = world.step(run, to, **({"barrier": BARRIER} | members))
        done = world.runs.advance(world.conn, actor, step)
        return done, done.last.body["artifact"]["id"]

    with world.conn.transaction():
        return act_as_job(world.conn, context("A"), _standing(world), command, work)


def _job(world: RepairWorld, command: RepairCommand) -> Any:
    return acting.read_job(world.conn, command.job_id, ("A",), TENANT)


def test_a_command_takes_its_step_as_a_job_that_is_over_with_it(repairs: RepairWorld) -> None:
    run = repairs.request()
    command = _command(run)
    done = _act(repairs, run, command)
    assert done is not None and (done.revision, done.state) == (run.revision + 1, "contained")
    assert _job(repairs, command).state == "succeeded"
    last = repair_history(repairs.conn, context("A"), RUN)[0][-1]
    assert (last.body["job_id"], last.body["actor_ref"]) == (command.job_id, "person-1")
    assert ":" not in command.job_id


def test_the_same_command_again_takes_no_second_step(repairs: RepairWorld) -> None:
    """As after a COMMIT that did not answer: what was asked is found by what was said."""
    run = repairs.request()
    _act(repairs, run, _command(run))
    before = repairs.written()
    assert _act(repairs, run, _command(run)) is None and repairs.written() == before
    other = _command(run, said={"operation": "resume", "revision": run.revision, "reason": "no"})
    assert other.job_id != _command(run).job_id
    with pytest.raises(CommitRefusal, match="repair_revision_stale"):
        _act(repairs, run, other)


def test_a_refused_step_leaves_no_job(repairs: RepairWorld) -> None:
    run = repairs.request()
    command = _command(run)
    assert refused(lambda: _act(repairs, run, command, "ready"), repairs) == (
        "repair_state_skipped"
    )
    assert _job(repairs, command) is None


@pytest.mark.parametrize(
    ("changes", "code"),
    [({"root_id": "ledger-nobody"}, "repair_root_absent"), ({"tenant_id": "t2"}, "tenant_required"),
     ({"root_id": ""}, "identifier_malformed")],
)  # fmt: skip
def test_a_command_acts_for_its_own_tenant_under_a_root_of_it(
    repairs: RepairWorld, changes: dict[str, str], code: str
) -> None:
    run = repairs.request()
    assert refused(lambda: _act(repairs, run, _command(run, **changes)), repairs) == code


@pytest.mark.parametrize("ended", ["succeeded", "failed", "cancelled"])
def test_nothing_is_recorded_under_a_root_that_is_over(in_memory: RowsWorld, ended: str) -> None:
    run = in_memory.request()
    in_memory.conn.ended["job-A"] = ended
    assert refused(lambda: _act(in_memory, run, _command(run)), in_memory) == "repair_root_over"


def test_a_job_that_did_not_end_well_is_not_told_as_done(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = in_memory.request()
    monkeypatch.setattr(acting, "finish", lambda *_: "reconciliation_hold")
    assert refused(lambda: _act(in_memory, run, _command(run)), in_memory) == (
        "repair_job_unfinished"
    )


# --- what a list asks ------------------------------------------------------------------------


def test_the_names_of_runs_and_of_their_actions(repairs: RepairWorld) -> None:
    conn, scope = repairs.conn, context("A")
    run = repairs.request()
    repairs.request(new_plan(name="second"), run="another", effect="second-1")
    assert repair_names(conn, scope).names == ("another", RUN)
    for only, found in ((RUN, (RUN,)), (EFFECT, (RUN,)), ("second", ("another",)),
                        ("requested", ("another", RUN)), ("completed", ())):  # fmt: skip
        assert repair_names(conn, scope, only).names == found, only
    both = action_names(conn, scope)
    assert len(both.names) == 24 and not both.more and list(both.names) == sorted(both.names)
    mine = action_names(conn, scope, run_id=RUN).names
    assert [name[:2] for name in mine] == [(RUN, f"P{n:02d}") for n in range(1, 13)]
    assert action_names(conn, scope, "P03", RUN).names == (mine[2],)
    assert action_names(conn, scope, "completed").names == ()
    repairs.act(run, repairs.actions()["P03"], settled(repairs.actions()["P03"]))
    assert action_names(conn, scope, "completed").names == (mine[2],)
    told = read_named_actions(conn, scope, [*mine[1:3], (RUN, "P03", "nobody")])
    assert {key: body and body["state"] for key, body in told.items()} == {
        mine[1]: "pending", mine[2]: "completed",
    }  # fmt: skip


def test_an_action_that_contradicts_itself_is_named_and_not_told(repairs: RepairWorld) -> None:
    repairs.request()
    conn, scope = repairs.conn, context("A")
    repairs.commits.x(
        "UPDATE engine_p2.repair_action SET body = body || '{\"owner\": 7}' WHERE layer = 'P03'"
    )
    names = action_names(conn, scope).names
    told = read_named_actions(conn, scope, names)
    assert [key[1] for key, body in told.items() if body is None] == ["P03"] and len(told) == 12


def test_a_run_of_another_tenant_or_scope_is_not_named(repairs: RepairWorld) -> None:
    repairs.request()
    for other in (context("B"), context("A", "t2")):
        assert repair_names(repairs.conn, other).names == ()
        assert action_names(repairs.conn, other).names == ()
        assert read_named_actions(repairs.conn, other, [(RUN, "P01", "P01")]) == {}


def test_the_containment_record_of_a_present_plan_is_found_by_its_exact_name(
    repairs: RepairWorld,
) -> None:
    run = repairs.request()
    conn, held = repairs.conn, new_plan().containment
    ref = VersionRef.from_json(
        read_repair(conn, context("A"), run.run_id).plan.body["affected_scope_ref"]
    )
    assert planned_containment(conn, context("A"), ref) == held
    for other in (replace(ref, digest="0" * 63 + "1"), replace(ref, version="2")):
        assert planned_containment(conn, context("A"), other) is None
    assert planned_containment(conn, context("B"), ref) is None


Read = Callable[[Any, Any], Any]


@pytest.mark.parametrize(
    "read",
    [
        lambda conn, scope: read_repair(conn, scope, RUN, witnessed=False),
        lambda conn, scope: repair_history(conn, scope, RUN, witnessed=False),
        lambda conn, scope: find_repair(conn, scope, ROOT, EFFECT, witnessed=False),
    ],
)
def test_a_read_that_leaves_the_witness_to_its_caller_says_so(
    repairs: RepairWorld, read: Read
) -> None:
    """A read-only transaction cannot ask the witness. Whoever reads in one asks it next."""
    repairs.request()
    conn, unknown = repairs.conn, replace(context("A"), control=CONTROL_UNAVAILABLE)
    assert read(conn, unknown)
    with pytest.raises(CommitRefusal, match="control_unavailable"):
        require_current(conn, unknown)
    older = replace(context("A"), policy_epoch=2)
    for asked in (read, repair_names, action_names, require_current):
        with pytest.raises(CommitRefusal, match="policy_epoch_changed"):
            asked(conn, older)
