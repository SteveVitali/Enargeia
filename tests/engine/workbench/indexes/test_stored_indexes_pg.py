"""The owner over the stored records on PostgreSQL: a command, its job's outcome, and each read.
The copy has a budget root of its own: whatever ran before, it still pays. Synthetic fixture state
only."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_projections import BUILT, INDEXES, IndexOperationHandler, Request
from engine.execution import claim, finish, read_job
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal
from engine.workbench.indexes import IndexesOwner, StoredIndexes
from engine.workbench.jobs import JobStore
from engine.workbench.routes import addressable
from tests.support.canonical_commits import TENANT, available_witness, context
from tests.support.canonical_projections import AT, BUILDER, fresh_root
from tests.support.execution import AUTHORITY
from tests.support.index_routes import IndexesProvider
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.semantic_acceptance import connections

from .support import wire_valid

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("index_owner", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        fresh_root(opened())
        yield opened


def test_a_rebuild_over_the_mounted_owner_is_told_by_every_read(connect: Connect) -> None:
    store = JobStore(connect, available_witness, lambda grant: frozenset({"A"}))
    owner = IndexesOwner(store, StoredIndexes(BUILDER, AUTHORITY), "A", catalog())
    caller: Any = SimpleNamespace(principal_id="p1", tenant_id=TENANT, principal_scope_ref="s")
    grant = IndexesProvider(None).current(caller, "synthetic", "canonical projections", AT)
    assert grant is not None

    def read(operation: str, name: str = "") -> Any:
        found = json.loads(json.dumps(owner.read(operation, grant, name, {})))
        assert wire_valid(found, f"Wire_{operation}") == []
        return found

    def asked(root: str) -> Any:
        wanted = Request("rebuild", "key", None, f"command-{root}", "p1", root)
        return store.act(
            TENANT, lambda c: owner.records.admit(c, wanted, store.context(c, "A", TENANT))
        )

    assert read("arch_c10_2", "key")["document"]["state"] == "stale"
    with pytest.raises(CommandRefusal, match="budget_root_differs"):
        asked("another")
    operation = asked("ledger-index")
    assert read("arch_c10_2", "lineage")["document"]["state"] == "staging"

    conn = connect()
    handler = IndexOperationHandler(connect, available_witness, BUILDER, "A")
    job = read_job(conn, operation.job_id, ["A"], TENANT)
    assert job is not None
    held = claim(conn, job.job_id, "attempt", handler.reservation(job), context("A"))
    conn.commit()
    outcome = handler.run(job, held, lambda: datetime.now(UTC))
    assert finish(conn, job.job_id, held.fence, outcome, context("A")) == "succeeded"
    conn.commit()

    states = {row["id"]: row["state"] for row in read("arch_c10_1")["items"]}
    assert states == {i: "valid" if kind in BUILT else "disabled" for i, kind in INDEXES.items()}
    shown = read("arch_c10_2", "key")["document"]
    assert shown["indexed_vector"] == [
        {"scope_id": "A", "sequence": 2}, {"scope_id": "B", "sequence": 2}
    ]  # fmt: skip
    assert [e["action"] for e in read("arch_c10_3", "key")["items"]] == [
        "rebuild asked for the key index", "rebuild completed"
    ]  # fmt: skip
    name = shown["generation_ref"]["id"]
    assert addressable("/v1/engine/generations/{id}/components", name)
    components = read("arch_c04_7", name)["items"]
    assert [c["kind"] for c in components] == list(BUILT)


def test_another_tenant_has_no_generation_operation_or_commit(connect: Connect) -> None:
    store = JobStore(connect, available_witness, lambda grant: frozenset({"A"}))
    found = store.snapshot("t2", lambda c: StoredIndexes(BUILDER, AUTHORITY).standing(c, "t2"))
    assert (found.vector, found.generation, found.operations) == ((), None, ())
