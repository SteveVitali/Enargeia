"""Candidate runs over stored entities on PostgreSQL: freezing, admission, the job, a continuation
and what stops a search. Each test commits in a copy of its own, with a budget root of its own.
Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.execution import claim, finish, read_job
from engine.resolution_candidates import (
    CandidateRunHandler,
    PolicyStanding,
    Request,
    Run,
    Side,
    admit,
    declare_policy,
    document_of,
    freeze_population,
    read_frame,
    read_run,
    read_runs,
)
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness
from tests.support.canonical_commits import context as context_of
from tests.support.canonical_projections import BUILDER
from tests.support.execution import AUTHORITY
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import FixtureHolds
from tests.support.resolution_candidate_rows import (
    CUT,
    PASSES,
    POPULATION,
    Standing,
    asking,
    judge,
    prepared,
    seeded,
)
from tests.support.resolution_candidates import (
    PERMIT_TYPE,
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
    """The accepted state with five entities. Nobody stays connected: it is copied."""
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
    conn: Any, wanted: Request, *, use: FixtureUse | None = None,
    policies: PolicyStanding | None = Standing(),  # noqa: B008
) -> Run:  # fmt: skip
    try:
        done = admit(conn, wanted, context=context_of("A"), authority=AUTHORITY, builder=BUILDER,
                     judge=judge(use), policies=policies)  # fmt: skip
        conn.commit()
    except CommitRefusal:
        conn.rollback()
        raise
    return done


def refused(act: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code


def attempt(connect: Connect, run: Run, **options: Any) -> Any:
    """One attempt as the worker makes it, settled, and its outcome."""
    conn = connect()
    handler = CandidateRunHandler(
        connect, options.pop("witness", available_witness), BUILDER, "A",
        judge(options.pop("use", None), options.pop("holds", FixtureHolds(lambda node: False))),
        options.pop("policies", Standing()), **options,
    )  # fmt: skip
    job = read_job(conn, run.run_id, ["A"], TENANT)
    assert job is not None
    held = claim(conn, job.job_id, f"attempt-{job.job_id}-{job.attempts}", handler.reservation(job),
                 context_of("A"))  # fmt: skip
    conn.commit()
    outcome = handler.run(job, held, lambda: datetime.now(UTC))
    finish(conn, job.job_id, held.fence, outcome, context_of("A"))
    conn.commit()
    return outcome


def told(connect: Connect, run: Run) -> dict[str, Any]:
    conn = connect()
    held = read_run(conn, TENANT, run.run_id)
    assert held is not None
    frame = read_frame(conn, TENANT, held.frame_id)
    assert frame is not None
    found = document_of(conn, TENANT, held, frame)
    conn.rollback()
    assert schema_problems(found, "CandidateRun") == []
    return found


def steps(*moments: float) -> Callable[[], float]:
    """A clock that says each of ``moments`` once, and the last one for ever."""
    left = list(moments)
    return lambda: left.pop(0) if len(left) > 1 else left[0]


def test_a_run_finds_the_pairs_and_accounts_for_every_partition(connect: Connect) -> None:
    conn = connect()
    population, policy = prepared(conn, [*PASSES, one_pass("near", "spatial_neighbourhood")])
    assert population.vector == CUT and len(population.inputs) == 7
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
    assert rows["by-number", "no-key"]["missing_feature_records"] == 1  # it denies its number
    assert rows["by-link", "no-key"]["missing_feature_records"] == 3
    assert len(found["passes"]) == 7
    (kept,) = read_runs(conn, TENANT, 10)
    assert kept.outcome is not None and kept.outcome["run"] == found
    assert read_runs(conn, "t2", 10) == () and read_run(conn, "t2", run.run_id) is None
    assert read_frame(conn, "t2", run.frame_id) is None
    conn.rollback()
    assert refused(lambda: asked(conn, asking(population, policy, "again"))) == (
        "task_already_searched"
    )


def test_a_run_that_stopped_is_continued_where_it_stopped(connect: Connect) -> None:
    """The parts together are what one run would have found, and nothing is searched twice."""
    conn = connect()
    population, policy = prepared(conn)
    limits = {"max_elapsed_ms": 1000}
    first = asked(conn, asking(population, policy, limits=limits))
    assert refused(lambda: asked(conn, asking(population, policy, "two", limits=limits))) == (
        "task_run_open"
    )
    attempt(connect, first, elapsed=steps(0, 0, 0, 0, 9))  # three partitions, then time is over
    part = told(connect, first)
    left = [r for r in part["passes"] if r["continuation_ref"] is not None]
    assert [r["pass_id"] for r in left] == ["by-link"] * 3
    assert pairs_of(part) == EVERY_PAIR and part["outcome"] == "deferred_budget"
    blocks = CommitWorld(conn).value(
        "SELECT count(*) FROM engine_p2.artifact_version WHERE kind = 'CandidateBlock'"
    )
    conn.rollback()
    assert blocks == 3

    changed = asking(population, policy, "three", limits=limits | {"max_bytes": 5})
    assert refused(lambda: asked(conn, changed)) == "task_differs"
    another = asking(population, policy, "four", task_id="task-2")  # with the effect of the first
    assert refused(lambda: asked(conn, another)) == "effect_key_taken"
    second = asked(conn, asking(population, policy, "two", limits=limits))
    assert (second.position, second.frame_id) == (2, first.frame_id)
    attempt(connect, second, elapsed=steps(0))
    whole = told(connect, second)
    assert (whole["outcome"], whole["algorithm_complete"]) == ("candidates", True)
    assert pairs_of(whole) == EVERY_PAIR and whole["frame_ref"] == part["frame_ref"]
    assert {p["id"] for p in whole["pairs"]} == {p["id"] for p in part["pairs"]}
    assert told(connect, first) == part  # what was told stays


def test_an_attempt_that_broke_off_keeps_what_it_had(connect: Connect) -> None:
    conn = connect()
    population, policy = prepared(conn)
    run = asked(conn, asking(population, policy))
    asked_for = []

    def failing(conn: Any, scope_id: str) -> Any:
        asked_for.append(scope_id)
        if len(asked_for) > 2:
            raise RuntimeError("the witness is gone")
        return available_witness(conn, scope_id)

    faults = list[Exception]()
    outcome = attempt(connect, run, witness=failing, on_fault=faults.append)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")
    assert [str(fault) for fault in faults] == ["the witness is gone"]
    conn = connect()
    held = read_run(conn, TENANT, run.run_id)
    assert held is not None and held.open
    searched = [r for r in told(connect, run)["passes"] if r["status"] == "complete"]
    assert len(searched) == 2


def test_nothing_is_searched_that_may_not_be_used(connect: Connect) -> None:
    """A record that may not be used when the population is frozen is in none. One that may not be
    used any more refuses the task, and ends a run that had begun."""
    conn = connect()
    use = FixtureUse(denied={"use-e4-number"})
    fewer, _ = prepared(conn, name="fewer", use=use)
    assert len(fewer.inputs) == 6 and ("e4-number", "1") not in fewer.inputs
    population, policy = prepared(conn)
    assert refused(lambda: asked(conn, asking(population, policy), use=use)) == "population_absent"
    unknown = FixtureUse(unknown={"use-e4-number"})
    assert refused(lambda: asked(conn, asking(population, policy), use=unknown)) == (
        "current_use_unknown"
    )
    assert refused(lambda: prepared(conn, name="unknown", use=unknown)) == "current_use_unknown"
    held = FixtureHolds(lambda node: node[1] == "e1-number")
    frozen = lambda: freeze_population(  # noqa: E731
        conn, TENANT, "held", POPULATION, None, judge(holds=held), BUILDER
    )
    assert ("e1-number", "1") not in frozen().inputs
    conn.rollback()

    run = asked(conn, asking(population, policy))
    assert attempt(connect, run, use=use).effect_state == "committed"
    found = told(connect, run)
    assert {r["status"] for r in found["passes"]} == {"blocked"}
    assert (found["pairs"], found["outcome"]) == ([], "incomplete_search")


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
    wrong = [one_pass(predicate={"id": "predicate.text", "version": "1"})]
    assert refused(lambda: declare_policy(conn, TENANT, "w", SAME, wrong, BUILDER)) == (
        "pass_predicate_differs"
    )


def test_a_type_without_an_entity_is_no_search_and_never_no_match(connect: Connect) -> None:
    """What a real installation has: nobody writes an entity yet (ADR-342)."""
    conn = connect()
    empty = freeze_population(conn, TENANT, "empty", Side(PERMIT_TYPE, "nobody's"), None, judge(),
                              BUILDER)  # fmt: skip
    policy = declare_policy(conn, TENANT, "empty", SAME, PASSES, BUILDER)
    conn.commit()
    assert empty.inputs == ()
    run = asked(conn, asking(empty, policy))
    attempt(connect, run)
    found = told(connect, run)
    assert {(r["status"], r["eligible_records"]) for r in found["passes"]} == {("blocked", 0)}
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
