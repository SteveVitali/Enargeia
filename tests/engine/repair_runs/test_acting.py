"""One command on a repair as a job of its own, and the reads for whoever lists repairs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.control import CONTROL_UNAVAILABLE
from engine.execution import Usage
from engine.repair_runs import (
    CommandDone,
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
    root_standing,
)
from tests.support.canonical_commits import RETENTION, ROOT, TENANT, context
from tests.support.execution import AUTHORITY
from tests.support.repair_rows import RowsWorld
from tests.support.repair_runs import (
    BARRIER,
    EFFECT,
    RUN,
    SEEN,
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
) -> CommandDone[RunView]:  # fmt: skip
    """The step ``to`` of ``run`` as the job of ``command``, which the step names as the owner of
    the routes has it; a refusal leaves nothing."""

    def work(actor: Any) -> tuple[RunView, str]:
        named = {"barrier": BARRIER, "evidence": [command.ref.to_json(), SEEN]}
        step = world.step(run, to, **(named | members))
        done = world.runs.advance(world.conn, actor, step)
        return done, done.last.body["artifact"]["id"]

    with world.conn.transaction():
        return act_as_job(world.conn, context("A"), _standing(world), command, work)


def _job(world: RepairWorld, command: RepairCommand) -> Any:
    return acting.read_job(world.conn, command.job_id, ("A",), TENANT)


def test_a_command_takes_its_step_as_a_job_that_is_over_with_it(repairs: RepairWorld) -> None:
    run = repairs.request()
    command = _command(run)
    told = _act(repairs, run, command)
    done = told.made
    assert done is not None and (done.revision, done.state) == (run.revision + 1, "contained")
    assert told.result_ref == done.last.body["artifact"]["id"]
    assert _job(repairs, command).state == "succeeded"
    last = repair_history(repairs.conn, context("A"), RUN)[0][-1]
    assert (last.body["job_id"], last.body["actor_ref"]) == (command.job_id, "person-1")
    assert ":" not in command.job_id


def test_the_same_command_again_takes_no_second_step(repairs: RepairWorld) -> None:
    """As after a COMMIT that did not answer: what was asked is found by what was said."""
    run = repairs.request()
    first = _act(repairs, run, _command(run))
    before = repairs.written()
    again = _act(repairs, run, _command(run))
    assert (again.result_ref, again.made) == (first.result_ref, None)
    assert repairs.written() == before
    other = _command(run, said={"operation": "resume", "revision": run.revision, "reason": "no"})
    assert other.job_id != _command(run).job_id
    with pytest.raises(CommitRefusal, match="repair_revision_stale"):
        _act(repairs, run, other)
    assert repairs.written() == before and _job(repairs, other) is None


def test_a_refused_step_leaves_no_job(repairs: RepairWorld) -> None:
    run = repairs.request()
    command = _command(run)
    assert refused(lambda: _act(repairs, run, command, "ready", barrier=None), repairs) == (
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


def test_what_is_asked_of_a_new_command_is_not_asked_of_one_that_was_done(
    repairs: RepairWorld,
) -> None:
    """It is asked before the job is there, and only then."""
    run = repairs.request()
    command = _command(run)

    def no() -> None:
        assert _job(repairs, command) is None
        raise CommitRefusal("repair_policy_superseded", "conflict", "synthetic")

    def asked() -> CommandDone[Any]:
        with repairs.conn.transaction():
            return act_as_job(
                repairs.conn, context("A"), _standing(repairs), command, _no_work, first=no
            )

    assert refused(asked, repairs) == "repair_policy_superseded"
    first = _act(repairs, run, command)
    assert (asked().result_ref, asked().made) == (first.result_ref, None)


def _end(world: RowsWorld, how: str) -> None:
    """The root pays for nothing more, in each way that the kernel has."""
    conn = world.conn
    if how == "expired":
        approved = replace(conn.ledger.limits, expires_at=conn.now)
        conn.ledger = replace(conn.ledger, limits=approved, opened_at=conn.now - timedelta(hours=1))
    elif how == "wall time":
        approved = replace(conn.ledger.limits, wall_seconds=1)
        conn.ledger = replace(conn.ledger, limits=approved)
    elif how == "deadline":
        conn.deadline = conn.now
    elif how == "being cancelled":
        conn.cancelling = True
    elif how in ("attempts", "child_jobs"):
        left = conn.ledger.remaining().counts[how]
        conn.ledger = conn.ledger.charge("all of it", Usage.of(**{how: left}), conn.now)
    else:
        conn.ended["job-A"] = how


OVER = (
    "succeeded",
    "dead_letter",
    "cancelled",
    "expired",
    "wall time",
    "deadline",
    "being cancelled",
)
SPENT = ("attempts", "child_jobs")


@pytest.mark.parametrize("ended", OVER)
def test_nothing_is_recorded_under_a_root_that_is_over(in_memory: RowsWorld, ended: str) -> None:
    run = in_memory.request()
    _end(in_memory, ended)
    assert refused(lambda: _act(in_memory, run, _command(run)), in_memory) == "repair_root_over"


@pytest.mark.parametrize("ended", [*OVER, *SPENT, None])
def test_what_is_said_of_a_root_is_what_admits_a_command(in_memory: RowsWorld, ended) -> None:
    in_memory.request()
    if ended is not None:
        _end(in_memory, ended)
    root = root_standing(in_memory.conn, context("A"), ROOT)
    assert root is not None and (root.over, root.spent) == (ended in OVER, ended in SPENT)
    assert root_standing(in_memory.conn, context("A"), "ledger-nobody") is None
    assert root_standing(in_memory.conn, context("B"), ROOT) is None


@pytest.mark.parametrize("ended", [*OVER, *SPENT])
def test_a_step_that_stands_is_told_whatever_became_of_its_root(
    in_memory: RowsWorld, ended: str
) -> None:
    """And of the repair: somebody went on with it since, and that is not this command's."""
    run = in_memory.request()
    first = _act(in_memory, run, _command(run))
    assert first.made is not None
    in_memory.go(first.made, "planning")
    _end(in_memory, ended)
    before = in_memory.written()
    again = _act(in_memory, run, _command(run))
    assert (again.result_ref, again.made) == (first.result_ref, None)
    assert in_memory.written() == before
    with pytest.raises(CommitRefusal, match="control_unavailable"):
        nobody = replace(context("A"), control=CONTROL_UNAVAILABLE)
        act_as_job(in_memory.conn, nobody, _standing(in_memory), _command(run), _no_work)


def _no_work(actor: Any) -> Any:
    raise AssertionError("the step was taken before")


def test_a_command_is_the_person_the_root_and_the_repair_too(repairs: RepairWorld) -> None:
    command = _command(repairs.request())
    others = [_command_as(command, **{m: "another"}) for m in ("actor_ref", "root_id", "run_id")]
    assert len({command.job_id, *(other.job_id for other in others)}) == 4


def _command_as(command: RepairCommand, **changes: str) -> RepairCommand:
    return replace(command, **changes)


def test_the_commands_of_one_repair_take_turns_and_none_outlasts_the_root(
    in_memory: RowsWorld,
) -> None:
    run = in_memory.request()
    other = in_memory.request(new_plan(name="second"), run="another", effect="second-1")
    done = _act(in_memory, run, _command(run)).made
    assert done is not None
    _act(in_memory, done, _command(done), "planning", barrier=None)
    _act(in_memory, other, _command(other))
    first, second, third = in_memory.conn.plans
    assert first.lease_key == second.lease_key != third.lease_key
    limits = in_memory.conn.ledger.limits
    assert in_memory.conn.deadline < limits.expires_at
    assert {p.deadline_at for p in in_memory.conn.plans} == {in_memory.conn.deadline}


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
