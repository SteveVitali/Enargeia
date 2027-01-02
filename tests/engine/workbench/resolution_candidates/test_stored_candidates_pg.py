"""The owner over the stored records on PostgreSQL: one search, its job's outcome, and each read.
The copy has a budget root of its own. Synthetic fixture state only."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.execution import claim, finish, read_job
from engine.resolution_candidates import CandidateRunHandler
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import JobStore
from engine.workbench.released_reads import ReleasedReads
from engine.workbench.resolution_candidates import (
    RESOLUTION_CANDIDATES_PURPOSE,
    ResolutionCandidatesOwner,
    StoredCandidates,
)
from tests.support.canonical_commits import TENANT, FixtureUse, available_witness, context
from tests.support.canonical_projections import AT, BUILDER
from tests.support.execution import AUTHORITY
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import FixtureHolds
from tests.support.resolution_candidate_routes import CandidatesProvider
from tests.support.resolution_candidate_rows import Standing, asking, judge, prepared, seeded
from tests.support.resolution_candidates import pairs_of
from tests.support.semantic_acceptance import connections

from .support import wire_valid

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("candidate_owner", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        seeded(opened())
        yield opened


def test_a_search_over_the_mounted_owner_is_told_by_every_read(connect: Connect) -> None:
    use, repaired = FixtureUse(), set[str]()
    holds = FixtureHolds(lambda node: False, lambda node, scope_id: node[1] in repaired)
    records = StoredCandidates(BUILDER, AUTHORITY, judge(use, holds), Standing())
    store = JobStore(connect, available_witness, lambda grant: frozenset({"A"}))
    owner = ResolutionCandidatesOwner(
        store, ReleasedReads(connect, "candidate_records"), records, "A", catalog()
    )
    caller: Any = SimpleNamespace(principal_id="p1", tenant_id=TENANT, principal_scope_ref="s")
    grant = CandidatesProvider(None).current(caller, "synthetic", RESOLUTION_CANDIDATES_PURPOSE, AT)
    assert grant is not None

    def read(operation: str, name: str = "") -> Any:
        found = json.loads(json.dumps(owner.read(operation, grant, name, {})))
        assert wire_valid(found, f"Wire_{operation}") == []
        return found

    conn = connect()
    wanted = asking(*prepared(conn))
    run = store.act(TENANT, lambda c: records.admit(c, wanted, store.context(c, "A", TENANT)))
    assert read("res_c02_2", run.run_id)["state"]["lifecycle"] == run.job_state

    handler = CandidateRunHandler(
        connect, available_witness, BUILDER, "A", records.judge, records.policies
    )
    job = read_job(conn, run.run_id, ["A"], TENANT)
    assert job is not None and handler.recorded(job) == "absent"
    held = claim(conn, job.job_id, "attempt", handler.reservation(job), context("A"))
    conn.commit()
    outcome = handler.run(job, held, lambda: datetime.now(UTC))
    assert finish(conn, job.job_id, held.fence, outcome, context("A")) == "succeeded"
    conn.commit()
    assert handler.recorded(job) == "completed"

    found = read("res_c02_2", run.run_id)
    assert found["state"]["lifecycle"] == "candidates"
    assert pairs_of(found["document"]) == [("e1", "e2"), ("e3", "e4")]
    assert read("res_c02_1")["items"] == [found["document"]]
    assert [e["sequence"] for e in read("res_c02_3", run.run_id)["items"]] == [1, 2]

    # an open repair names the run itself, and then one input may not be used: it never was
    repaired.add(run.run_id)
    assert read("res_c02_1")["items"] == []
    repaired.clear()
    assert len(read("res_c02_1")["items"]) == 1
    use.denied.add("use-e3-number")
    assert read("res_c02_1")["items"] == []
    for operation in ("res_c02_2", "res_c02_3"):
        with pytest.raises(CommandRefusal) as told:
            read(operation, run.run_id)
        assert (told.value.status, told.value.guard) == (404, "candidate_run_absent")
