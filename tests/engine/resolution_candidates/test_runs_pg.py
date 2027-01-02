"""Candidate runs over stored entities on PostgreSQL: freezing, admission, the job, a continuation
and what stops a search. Each test commits in a copy of its own, with a budget root of its own,
which pays for three runs and five attempts. Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import ROW_QUERY, build, current_generation, latest_vector
from engine.execution import cancel, claim, finish, read_job
from engine.resolution_candidates import (
    CandidateRunHandler,
    PolicyStanding,
    Request,
    Run,
    Side,
    admit,
    declare_policy,
    freeze_population,
    read_frame,
    read_run,
    read_runs,
    told_of,
)
from engine.resolution_candidates.inputs import Bounds
from engine.resolution_candidates.runs import lock_effect
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness
from tests.support.canonical_commits import context as context_of
from tests.support.canonical_projections import BUILDER
from tests.support.execution import AUTHORITY
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.resolution_candidate_rows import (
    CUT,
    KEYLESS,
    LICENCE_TYPE,
    LICENCES,
    NOBODY,
    PASSES,
    POPULATION,
    UNAVAILABLE,
    UNSEEN,
    Standing,
    asking,
    judge,
    prepared,
    seeded,
)
from tests.support.resolution_candidates import (
    SAME,
    one_pass,
    pairs_of,
    rows_by,
    schema_problems,
)
from tests.support.semantic_acceptance import connections

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]
EVERY_PAIR = [("e1", "e2"), ("e3", "e4")]


@pytest.fixture(scope="module")
def entities(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> str:
    """The accepted state with the entities. Nobody stays connected: it is copied."""
    owner = observed_again.migrator
    name = pg_cluster.database("entities", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        seeded(connect())
    return name


@pytest.fixture
def connect(
    pg_cluster: PgCluster, observed_again: RowSecurityDb, entities: str
) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("candidate_runs", owner=owner, copy_of=entities)
    yield from connections(pg_cluster, name, owner)


def asked(
    conn: Any, wanted: Request, *, use: FixtureUse | None = None, holds: Any = NO_HOLDS,
    policies: PolicyStanding | None = Standing(),  # noqa: B008
) -> Run:  # fmt: skip
    try:
        done = admit(conn, wanted, context=context_of("A"), authority=AUTHORITY, builder=BUILDER,
                     judge=judge(use, holds), policies=policies)  # fmt: skip
        conn.commit()
    except CommitRefusal:
        conn.rollback()
        raise
    return done


def refused(act: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code


def handler_of(connect: Connect, **options: Any) -> CandidateRunHandler:
    return CandidateRunHandler(
        connect, options.pop("witness", available_witness), BUILDER, "A",
        judge(options.pop("use", None), options.pop("holds", NO_HOLDS)),
        options.pop("policies", Standing()), **options,
    )  # fmt: skip


def claimed(conn: Any, run: Run) -> tuple[Any, Any]:
    job = read_job(conn, run.run_id, ["A"], TENANT)
    assert job is not None
    reserved = handler_of(lambda: conn).reservation(job)
    held = claim(conn, job.job_id, f"attempt-{job.job_id}-{job.attempts}", reserved,
                 context_of("A"))  # fmt: skip
    conn.commit()
    return job, held


def now() -> datetime:
    return datetime.now(UTC)


def attempt(connect: Connect, run: Run, **options: Any) -> Any:
    """One attempt as the worker makes it, settled, and its outcome. Another may follow at once."""
    conn = connect()
    job, held = claimed(conn, run)
    outcome = handler_of(connect, **options).run(job, held, now)
    finish(conn, job.job_id, held.fence, outcome, context_of("A"), uniform=lambda low, high: low)
    conn.commit()
    return outcome


def told(connect: Connect, run: Run) -> dict[str, Any]:
    conn = connect()
    held = read_run(conn, TENANT, run.run_id)
    assert held is not None
    frame = read_frame(conn, TENANT, held.frame_id)
    assert frame is not None
    try:
        found = told_of(conn, TENANT, held, frame).document
    finally:
        conn.rollback()
    assert schema_problems(found, "CandidateRun") == []
    return found


def standing(conn: Any, run: Run) -> Run:
    found = read_run(conn, TENANT, run.run_id)
    conn.rollback()
    assert found is not None
    return found


def blocks(conn: Any) -> int:
    """How many partitions are recorded."""
    found = CommitWorld(conn).value(
        "SELECT count(*) FROM engine_p2.artifact_version WHERE kind = 'CandidateBlock'"
    )
    conn.rollback()
    return int(found)


def changed(conn: Any, statement: str, *values: Any) -> None:
    conn.execute(statement.encode(), values)
    conn.commit()


def failing_at(call: int) -> Callable[[Any, str], Any]:
    """A witness that cannot be asked from its ``call``-th time on."""
    asked_for = []

    def witness(conn: Any, scope_id: str) -> Any:
        asked_for.append(scope_id)
        if len(asked_for) >= call:
            raise RuntimeError("the witness is gone")
        return available_witness(conn, scope_id)

    return witness


def steps(*moments: float) -> Callable[[], float]:
    """A clock that says each of ``moments`` once, and the last one for ever."""
    left = list(moments)
    return lambda: left.pop(0) if len(left) > 1 else left[0]


def test_a_run_finds_the_pairs_and_accounts_for_every_partition(connect: Connect) -> None:
    conn = connect()
    population, policy = prepared(conn, [*PASSES, one_pass("near", "spatial_neighbourhood")])
    assert population.vector == CUT and len(population.inputs) == 7
    assert population.counts == (5, None)
    wanted = asking(population, policy)
    run = asked(conn, wanted)
    assert run.open and asked(conn, wanted) == run  # the answer was lost: the same command again
    before = told(connect, run)
    assert (before["pairs"], before["outcome"]) == ([], "incomplete_search")
    assert before["passes"][0]["continuation_ref"] is None  # it waits for its job

    outcome = attempt(connect, run)
    assert (outcome.effect_state, outcome.result_ref) == ("committed", run.run_id)
    found = told(connect, run)
    assert pairs_of(found) == EVERY_PAIR
    by_pair = {p["left"]["id"]: p["generating_pass_ids"] for p in found["pairs"]}
    assert by_pair == {"e1": ["by-number", "by-link"], "e3": ["by-number"]}
    assert found["outcome"] == "incomplete_search"  # one declared pass cannot be run
    rows = rows_by(found)
    assert rows["near", "all"]["status"] == "unavailable"
    # three have no link, and each of them has a number, by which the other pass looked at it
    assert rows["by-link", "no-key"]["missing_feature_records"] == 3
    assert {r["status"] for r in found["passes"]} == {"complete", "unavailable"}
    assert len(found["passes"]) == 7
    (kept,) = read_runs(conn, TENANT, 10)
    assert kept.outcome is not None and kept.outcome["run"] == found and not kept.open
    assert read_runs(conn, "t2", 10) == () and read_run(conn, "t2", run.run_id) is None
    assert read_frame(conn, "t2", run.frame_id) is None
    conn.rollback()
    assert refused(lambda: asked(conn, asking(population, policy, "again"))) == (
        "task_already_searched"
    )


def test_a_run_that_stopped_is_continued_where_it_stopped(connect: Connect) -> None:
    """The parts together are what one run would have found, and nothing is searched twice. An
    attempt whose time is over before it begins searches one partition."""
    conn = connect()
    population, policy = prepared(conn)
    limits = {"max_elapsed_ms": 1000}
    first = asked(conn, asking(population, policy, limits=limits))
    assert refused(lambda: asked(conn, asking(population, policy, "two", limits=limits))) == (
        "task_run_open"
    )
    attempt(connect, first, elapsed=steps(0, 0, 0, 9))  # three partitions, then time is over
    part = told(connect, first)
    left = [r for r in part["passes"] if r["continuation_ref"] is not None]
    assert [r["pass_id"] for r in left] == ["by-link"] * 3
    assert pairs_of(part) == EVERY_PAIR and part["outcome"] == "deferred_budget"
    assert blocks(conn) == 3

    other = asking(population, policy, "three", limits=limits | {"max_bytes": 5})
    assert refused(lambda: asked(conn, other)) == "task_differs"
    another = asking(population, policy, "four", task_id="task-2")  # with the effect of the first
    assert refused(lambda: asked(conn, another)) == "effect_key_taken"
    busy = connect()
    lock_effect(busy, TENANT, "effect-task-1")  # somebody else is recording something of it
    assert refused(lambda: asked(conn, asking(population, policy, "two", limits=limits))) == (
        "task_run_open"
    )
    busy.rollback()
    second = asked(conn, asking(population, policy, "two", limits=limits))
    assert (second.position, second.frame_id) == (2, first.frame_id)
    attempt(connect, second, elapsed=steps(0, 9))
    assert blocks(conn) == 4 and told(connect, second)["outcome"] == "deferred_budget"
    # by its number it is the last one, also where the clock went back before it was recorded
    changed(conn, "UPDATE engine_p2.artifact_version SET recorded_at = recorded_at"
            " - interval '1 day' WHERE kind = 'CandidateRunPlan' AND artifact_id = %s",
            second.run_id)  # fmt: skip
    third = asked(conn, asking(population, policy, "three", limits=limits))
    assert third.position == 3
    attempt(connect, third, elapsed=steps(0))
    whole = told(connect, third)
    assert (whole["outcome"], whole["algorithm_complete"]) == ("candidates", True)
    assert pairs_of(whole) == EVERY_PAIR and whole["frame_ref"] == part["frame_ref"]
    assert {p["id"] for p in whole["pairs"]} == {p["id"] for p in part["pairs"]}
    assert told(connect, first) == part  # what was told stays


def test_what_another_run_found_counts_against_the_limit_of_the_task(connect: Connect) -> None:
    """Of four partitions the second and the last have a key of two permits, and the task may hold
    one pair: the second run finds the limit used up by the first."""
    conn = connect()
    population, policy = prepared(conn, [one_pass(partitions=4)])
    limits = {"max_candidate_pairs": 1, "max_elapsed_ms": 1000}
    for name, clock in (("one", steps(0, 0, 9)), ("two", steps(0))):
        run = asked(conn, asking(population, policy, name, limits=limits))
        attempt(connect, run, elapsed=clock)
        found = told(connect, run)
        assert pairs_of(found) == EVERY_PAIR[:1] and found["outcome"] == "deferred_budget"
    assert all(row["continuation_ref"] is None for row in found["passes"])
    last = rows_by(found)["by-number", "keys-03"]
    assert (last["status"], last["unsearched_pair_count"]) == ("overflow", 1)


def test_an_attempt_that_broke_off_keeps_what_it_had(connect: Connect) -> None:
    conn = connect()
    run = asked(conn, asking(*prepared(conn)))
    faults = list[Exception]()
    outcome = attempt(connect, run, witness=failing_at(3), on_fault=faults.append)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")
    assert [str(fault) for fault in faults] == ["the witness is gone"]
    assert standing(conn, run).open and blocks(conn) == 2
    found = told(connect, run)
    assert [r["status"] for r in found["passes"]].count("complete") == 2
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    assert attempt(connect, run).effect_state == "committed"
    assert told(connect, run)["outcome"] == "candidates" and blocks(conn) == 6


def test_a_run_that_ended_without_an_outcome_stays_what_it_was(connect: Connect) -> None:
    """Its last transaction failed, and nobody tried again: the kernel gave it up. The next command
    records the whole account, and says nothing of the first run that it did not find."""
    conn = connect()
    population, policy = prepared(conn)
    first = asked(conn, asking(population, policy))
    attempt(connect, first, witness=failing_at(7))  # six partitions, and then the run
    assert blocks(conn) == 5  # the last one is recorded with the run or not at all
    changed(conn, "UPDATE j1_contract.job SET state = 'dead_letter' WHERE job_id = %s",
            first.run_id)  # fmt: skip
    before = told(connect, first)
    assert not standing(conn, first).open and before["outcome"] == "incomplete_search"
    second = asked(conn, asking(population, policy, "two"))
    attempt(connect, second)
    assert told(connect, second)["outcome"] == "candidates"
    assert told(connect, first) == before


def test_a_run_that_nobody_took_before_its_deadline_is_in_nobodys_way(connect: Connect) -> None:
    """The kernel leaves its job as it was (D-OPS02-2)."""
    conn = connect()
    population, policy = prepared(conn)
    soon = CommitWorld(conn).value(
        "SELECT to_char(clock_timestamp() AT TIME ZONE 'UTC' + interval '2 seconds',"
        ' \'YYYY-MM-DD"T"HH24:MI:SS.US"Z"\')'
    )
    first = asked(conn, asking(population, policy, limits={"expires_at": soon}))
    other = asking(population, policy, "two", task_id="task-2")  # it has the same effect key
    assert refused(lambda: asked(conn, other)) == "effect_key_taken"
    changed(conn, "SELECT pg_sleep(2.1)")
    kept = standing(conn, first)
    assert (kept.job_state, kept.open, kept.outcome) == ("ready", False, None)
    second = asked(conn, other)
    assert second.position == 1 and second.open
    late = asking(population, policy, "three", limits={"expires_at": soon})
    assert refused(lambda: asked(conn, late)) == "task_expired"


def test_nothing_is_searched_that_may_not_be_used(connect: Connect) -> None:
    """A record that may not be used when the population is frozen is in none. One that may not be
    used any more refuses the task, and ends a run that had begun."""
    conn = connect()
    use = FixtureUse(denied={"use-e4-number"})
    fewer, _ = prepared(conn, name="fewer", use=use)
    assert len(fewer.inputs) == 6 and ("e4-number", "1") not in fewer.inputs
    assert fewer.counts == (4, None)
    population, policy = prepared(conn)
    wanted = asking(population, policy)
    assert refused(lambda: asked(conn, wanted, use=use)) == "population_absent"
    unknown = FixtureUse(unknown={"use-e4-number"})
    assert refused(lambda: asked(conn, wanted, use=unknown)) == "current_use_unknown"
    assert refused(lambda: prepared(conn, name="unknown", use=unknown)) == "current_use_unknown"
    conn.rollback()
    held = FixtureHolds(lambda node: node[1] == "e1-number")
    frozen = freeze_population(conn, TENANT, "held", POPULATION, None, judge(holds=held), BUILDER)
    assert ("e1-number", "1") not in frozen.inputs
    conn.rollback()

    run = asked(conn, wanted)
    # the same command again is told no more than a read of the run would tell
    assert refused(lambda: asked(conn, wanted, use=use)) == "population_absent"
    repaired = FixtureHolds(lambda node: False, lambda node, scope_id: node[1] == run.run_id)
    assert refused(lambda: asked(conn, wanted, holds=repaired)) == "population_absent"
    later = attempt(connect, run, use=unknown)
    assert (later.failure_class, blocks(conn)) == ("transient", 0)
    assert attempt(connect, run, use=use).effect_state == "committed"
    found = told(connect, run)
    assert {r["status"] for r in found["passes"]} == {"blocked"}
    assert (found["pairs"], found["outcome"]) == ([], "incomplete_search")


def test_the_last_partition_is_asked_for_like_every_other(connect: Connect) -> None:
    """The policy is suspended between the fifth partition and the last, and then active again."""
    conn = connect()
    population, policy = prepared(conn)
    run = asked(conn, asking(population, policy))
    nobody = attempt(connect, run, policies=Standing(None))
    assert (nobody.failure_class, blocks(conn)) == ("transient", 0)
    answers = [True] * 5
    suspended = Standing(lambda: answers.pop() if answers else False)
    assert attempt(connect, run, policies=suspended).effect_state == "committed"
    found = told(connect, run)
    assert [r["status"] for r in found["passes"]] == ["complete"] * 5 + ["blocked"]
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    second = asked(conn, asking(population, policy, "two"))
    attempt(connect, second)
    assert told(connect, second)["outcome"] == "candidates"


def test_a_generation_that_is_lost_ends_a_run_and_refuses_a_task(connect: Connect) -> None:
    """Also where there is one of an earlier cut, which is another index."""
    conn = connect()
    population, policy = prepared(conn)
    wanted, own = asking(population, policy), current_generation(conn, TENANT, CUT)
    assert own is not None
    build(conn, TENANT, (("A", 2), ("B", 2)), BUILDER, capabilities=ROW_QUERY, now=now())
    conn.commit()
    lost = b"UPDATE engine_p2.generation SET state = 'abandoned' WHERE generation_id = %s"
    conn.execute(lost, (own.generation_id,))  # the refusal undoes it
    assert refused(lambda: asked(conn, wanted)) == "index_generation_absent"
    run = asked(conn, wanted)
    conn.execute(lost, (own.generation_id,))
    conn.commit()
    attempt(connect, run)
    assert {r["status"] for r in told(connect, run)["passes"]} == {"blocked"}
    assert refused(lambda: asked(conn, asking(population, policy, "two"))) == (
        "index_generation_absent"
    )


def test_an_index_row_that_is_missing_stops_everything_until_it_is_repaired(
    connect: Connect,
) -> None:
    """An entity whose number the index lost is not one without a number."""
    conn = connect()
    lost = "DELETE FROM engine_p2.assertion_index WHERE assertion_id = 'e4-number'"

    def repaired() -> None:
        done = build(conn, TENANT, latest_vector(conn, TENANT), BUILDER, capabilities=ROW_QUERY,
                     now=now())  # fmt: skip
        conn.commit()
        assert (done.resumed, done.rewritten) == (True, 1)  # it is the same generation

    changed(conn, lost)
    assert refused(lambda: prepared(conn)) == "accepted_index_differs"
    conn.rollback()
    repaired()
    run = asked(conn, asking(*prepared(conn)))
    changed(conn, lost)
    outcome = attempt(connect, run)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")
    assert standing(conn, run).outcome is None and blocks(conn) == 0
    assert refused(lambda: told(connect, run)) == "accepted_index_differs"
    repaired()
    attempt(connect, run)
    found = told(connect, run)
    assert (pairs_of(found), found["outcome"]) == (EVERY_PAIR, "candidates")


@pytest.mark.parametrize("lost", ["fence", "lease", "cancelled"])
def test_an_attempt_that_may_not_act_any_more_records_nothing(connect: Connect, lost: str) -> None:
    conn = connect()
    run = asked(conn, asking(*prepared(conn)))
    job, held = claimed(conn, run)
    if lost == "fence":
        held = replace(held, fence=held.fence + 1)
    elif lost == "lease":
        changed(conn, "UPDATE j1_contract.lease_scope SET lease_until ="
                " clock_timestamp() - interval '1 second' WHERE current_job_id = %s",
                job.job_id)  # fmt: skip
    else:
        cancel(conn, job.cancellation_scope_id, "authority", context_of("A"))
        conn.commit()
    handler = handler_of(connect)
    outcome = handler.run(job, held, now)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_fence")
    assert blocks(conn) == 0 and standing(conn, run).outcome is None
    assert handler.recorded(job) == "absent"


@pytest.mark.parametrize("kept", [True, False])
def test_a_commit_of_the_run_that_did_not_answer_is_settled_by_its_record(
    connect: Connect, kept: bool
) -> None:
    conn = connect()
    run = asked(conn, asking(*prepared(conn)))
    job, held = claimed(conn, run)

    def unanswered() -> Any:
        """Its first commit is of the tenant setting, the next five are of the partitions."""
        opened, commits = connect(), list[int]()
        commit = opened.commit

        def once() -> None:
            commits.append(1)
            if len(commits) < 7:
                commit()
                return
            if kept:
                commit()
            raise OSError("the connection is gone")

        opened.commit = once  # type: ignore[method-assign]
        return opened

    with pytest.raises(OSError, match="gone"):
        handler_of(unanswered).run(job, held, now)
    at_close: list[Any] = []

    def watched() -> Any:
        opened = connect()
        close = opened.close

        def ended() -> None:
            at_close.append(opened.info.transaction_status)
            close()

        opened.close = ended  # type: ignore[method-assign]
        return opened

    assert handler_of(watched).recorded(job) == ("completed" if kept else "absent")
    assert at_close == [psycopg.pq.TransactionStatus.IDLE]  # so the effect's lock is free already
    assert blocks(conn) == (6 if kept else 5)
    assert (standing(conn, run).outcome is not None) is kept


def test_a_policy_that_nobody_says_is_active_runs_nothing(connect: Connect) -> None:
    conn = connect()
    wanted = asking(*prepared(conn))
    for policies in (None, Standing(None), Standing(1), Standing(RuntimeError("gone"))):
        code = refused(lambda p=policies: asked(conn, wanted, policies=p))  # type: ignore[misc]
        assert code == "resolution_policy_not_active"
    assert read_runs(conn, TENANT, 10) == ()


def test_what_a_task_names_has_to_fit_together(connect: Connect) -> None:
    conn = connect()
    population, policy = prepared(conn)

    def code(**changes: Any) -> str:
        return refused(lambda: asked(conn, asking(population, policy, **changes)))

    other = {"id": "predicate.identifier", "version": "1"}
    assert code(relation=other) == "relation_differs"
    assert code(base_snapshot=[{"scope_id": "A", "sequence": 2}]) == "base_snapshot_differs"
    assert code(limits={"max_input_records": 6}) == "input_limit_exceeded"
    assert code(limits={"expires_at": "2020-01-01T00:00:00Z"}) == "task_expired"
    assert code(root_budget_id="another") == "root_budget_differs"
    absent = population.ref.to_json() | {"digest": "0" * 64}
    assert code(eligible_population_manifest=absent) == "population_absent"
    absent = policy.ref.to_json() | {"digest": "0" * 64}
    assert code(blocking_policy_ref=absent) == "blocking_policy_absent"
    # a root that the command and the task agree on, and that is nobody's in this tenant
    nobodys = replace(asking(population, policy, root_budget_id="another"), root_id="another")
    assert refused(lambda: asked(conn, nobodys)) == "budget_root_differs"
    assert read_runs(conn, TENANT, 10) == ()

    asked(conn, asking(population, policy))
    for changes in ({"task_id": "task-2"}, {"effect_key": "another"}):
        assert code(**changes) == "candidate_run_differs"  # under the command of the first
    somebody = replace(asking(population, policy), actor_ref="p2")
    assert refused(lambda: asked(conn, somebody)) == "candidate_run_differs"


def test_a_name_is_one_policy_and_one_population(connect: Connect) -> None:
    conn = connect()
    population, policy = prepared(conn)
    assert prepared(conn) == (population, policy)  # the answer was lost
    fewer = [one_pass(max_pairs=1)]
    assert refused(lambda: declare_policy(conn, TENANT, "one", SAME, fewer, BUILDER)) == (
        "blocking_policy_differs"
    )
    wrong = [one_pass(predicate={"id": "predicate.text", "version": "1"})]
    assert refused(lambda: declare_policy(conn, TENANT, "w", SAME, wrong, BUILDER)) == (
        "pass_predicate_differs"
    )

    def frozen(name: str, left: Side, **options: Any) -> Any:
        return freeze_population(conn, TENANT, name, left, None, judge(), BUILDER, **options)

    assert refused(lambda: frozen("one", KEYLESS)) == "population_differs"
    for bounds in (Bounds(assertions=6), Bounds(octets=10)):
        with pytest.raises(CommitRefusal, match="population_exceeds_bound"):
            frozen("two", POPULATION, bounds=bounds)
    assert len(frozen("two", POPULATION, bounds=Bounds(assertions=7)).inputs) == 7


def searched(connect: Connect, conn: Any, name: str, *passes: Any, **sides: Any) -> dict[str, Any]:
    """One task of its own over one population of its own, run to its end."""
    about = prepared(conn, passes or [one_pass()], name=name, **sides)
    run = asked(conn, asking(*about, name, task_id=name, effect_key=name))
    attempt(connect, run)
    return told(connect, run)


def test_a_side_without_an_entity_is_no_search_and_never_no_match(connect: Connect) -> None:
    """What a real installation has: nobody writes an entity yet (ADR-342)."""
    conn = connect()
    nobody = Side(LICENCE_TYPE, "nobody's")
    for name, sides, there in (("none", {"left": NOBODY}, 0), ("right", {"right": nobody}, 5)):
        found = searched(connect, conn, name, **sides)
        assert {(r["status"], r["eligible_records"]) for r in found["passes"]} == {
            ("blocked", there)
        }
        assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    both = searched(connect, conn, "both", right=LICENCES)
    assert pairs_of(both) == [("e1", "l1"), ("e2", "l1")]
    assert (both["outcome"], both["algorithm_complete"]) == ("candidates", True)


def test_what_has_no_key_is_never_called_searched(connect: Connect) -> None:
    """One is said to have no number, of one the index holds none, of two it is unavailable."""
    conn = connect()
    found = searched(connect, conn, "keyless", left=KEYLESS)
    row = rows_by(found)["by-number", "no-key"]
    assert (row["status"], row["unsearched_pair_count"], row["missing_feature_records"]) == (
        "overflow", 1, 1
    )  # fmt: skip
    others = [found]
    for side, name in ((UNSEEN, "unseen"), (UNAVAILABLE, "unavailable")):
        others.append(searched(connect, conn, name, left=side))
        rows = {(r["status"], r["unsearched_pair_count"]) for r in others[-1]["passes"]}
        assert rows == {("partial", None)}
    for run in others:
        assert (run["pairs"], run["outcome"]) == ([], "incomplete_search")
        assert run["algorithm_complete"] is False
