"""The owner over the stored records on PostgreSQL: a generation is asked for, validated,
published, read and compared over the one mounted owner. Each test commits in a copy of its own.
Synthetic fixture state only: nobody approved a release here, and none was delivered."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_projections import ROW_QUERY, build
from engine.execution import claim, finish, read_job
from engine.generation_releases import ReleaseOperationHandler
from engine.schemas import D201
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, PathParameter
from engine.workbench.evaluation_design import MilestonePhases
from engine.workbench.generation_releases import ReleasesOwner, StoredReleases
from engine.workbench.jobs import JobStore
from tests.support.canonical_commits import TENANT, available_witness, context
from tests.support.canonical_projections import AT, BUILDER, fresh_root
from tests.support.execution import AUTHORITY
from tests.support.generation_releases import (
    HOME,
    PUBLISHER,
    ROOT,
    FixtureSources,
    publication_scope,
    release_gates,
)
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_routes import ReleasesProvider, approval
from tests.support.semantic_acceptance import connections

from .support import COMPARE, CREATE, PUBLISH, VALIDATE, entries, names, wire_valid

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]
CUT = (("A", 2), ("B", 2))


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("release_owner", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        conn = opened()
        publication_scope(conn)
        fresh_root(conn)
        build(conn, TENANT, CUT, BUILDER, capabilities=ROW_QUERY, now=datetime.now(UTC))
        conn.commit()
        yield opened


class World:
    """The mounted owner, one caller, and the worker of its jobs."""

    def __init__(self, connect: Connect) -> None:
        self.connect = connect
        records = StoredReleases(PUBLISHER, BUILDER, release_gates(), FixtureSources(), AUTHORITY)
        store = JobStore(connect, available_witness, lambda grant: frozenset({"A", HOME}))
        self.owner = ReleasesOwner(
            store, records, {TENANT: HOME}, catalog(), MilestonePhases(None, catalog()),  # type: ignore[arg-type]
        )  # fmt: skip
        caller: Any = SimpleNamespace(principal_id="p1", tenant_id=TENANT, principal_scope_ref="s")
        found = ReleasesProvider(None).current(caller, "synthetic", "generation releases", AT)
        assert found is not None
        self.grant, self.sent = found, 0

    def read(self, operation: str, name: str = "") -> Any:
        found = json.loads(json.dumps(self.owner.read(operation, self.grant, name, {})))
        assert wire_valid(found, f"Wire_{operation}") == []
        return found

    def send(self, operation: str, body: Any, name: str = "", command: str = "",
             root: str = ROOT) -> Any:  # fmt: skip
        self.sent += 1
        invocation: Any = SimpleNamespace(
            operation_id=operation, command_id=command or f"command-{self.sent}",
            phase="ordinary_constituent" if operation == PUBLISH else None, principal_id="p1",
            tenant_id=TENANT, realm="synthetic", input=body, now=AT,
            path_parameters=(PathParameter("id", name),) if name else (),
            context=SimpleNamespace(guard=SimpleNamespace(budget_root_id=root)),
        )  # fmt: skip
        handlers = {VALIDATE: self.owner.validate, PUBLISH: self.owner.publish,
                    CREATE: self.owner.create, COMPARE: self.owner.compare}  # fmt: skip
        return handlers[operation](invocation)

    def work(self, job_id: str) -> None:
        conn = self.connect()
        handler = ReleaseOperationHandler(
            self.connect, release_gates(), PUBLISHER, FixtureSources()
        )
        job = read_job(conn, job_id, [HOME], TENANT)
        assert job is not None
        held = claim(conn, job_id, f"attempt-{job_id}", handler.reservation(job), context(HOME))
        conn.commit()
        outcome = handler.run(job, held, lambda: datetime.now(UTC))
        assert finish(conn, job_id, held.fence, outcome, context(HOME)) == "succeeded"
        conn.commit()

    def publish(self) -> str:
        """The generation is validated and published as a client and the worker do it."""
        target = self.target()
        body = {"target_ref": target, "checkpoint_ref": None, "basis_refs": []}
        self.work(self.send(VALIDATE, body, target["id"]).job_id)
        shown = self.read("arch_c04_2", target["id"])["document"]
        sent = {"release_manifest": shown, "review": approval(shown)}
        self.work(self.send(PUBLISH, sent, target["id"]).job_id)
        return str(shown["release_id"])

    def target(self) -> dict[str, Any]:
        conn = self.connect()
        row = conn.execute("SELECT generation_id FROM engine_p2.generation").fetchone()
        conn.rollback()
        assert row is not None
        return {"schema_uri": D201.uri, "kind": "GenerationManifest", "id": row[0]}


def refused(act: Callable[[], Any]) -> tuple[int, str]:
    with pytest.raises(CommandRefusal) as caught:
        act()
    return caught.value.status, caught.value.guard


def test_a_generation_is_published_over_the_mounted_owner_and_told_by_every_read(
    connect: Connect,
) -> None:
    world = World(connect)
    assert world.read("arch_c05_5")["items"] == [] and world.read("arch_c04_1")["items"] == []
    first = world.publish()
    second = world.publish()  # validated again, so another candidate after the first one
    assert names(world.read("arch_c05_1")) == [second, first]
    assert names(world.read("arch_c05_5")) == [second]
    shown = world.read("arch_c05_2", second)
    assert shown["state"]["lifecycle"] == "serving, head revision 2"
    assert shown["document"]["expected_prior_release"] == first
    generation = shown["document"]["generation_id"]
    assert names(world.read("arch_c04_1"), "generation_id") == [generation]
    assert [a for a in entries(world.read("arch_c04_3", generation)) if "completed" in a] == [
        "validate completed", "publish completed"
    ] * 2  # fmt: skip
    refs = [world.read("arch_c05_2", n)["state"]["ref"] for n in (first, second)]
    body = {"before_ref": refs[0], "after_ref": refs[1], "query_ref": None,
            "temporal_mode": "as_published", "max_rows": 500}  # fmt: skip
    done = [world.send(COMPARE, body, command="compare") for _ in range(2)]
    assert done[0] == done[1] and done[0].job_id is None
    said = entries(world.read("arch_c05_3", second))
    assert sum(action.startswith("compared: ") for action in said) == 1
    assert "a later transaction saw the release" in said


def creation(world: World, name: str) -> dict[str, Any]:
    """What asks for a build after the release, as the reads tell it."""
    manifest = world.read("arch_c05_2", name)["document"]
    plan = {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "ValidationPlan",
            "id": "row-query/1"}  # fmt: skip
    head = {"scope_id": HOME, "kind": "release_head", "object_id": HOME, "version": name,
            "revision": 1}  # fmt: skip
    return {"scope": manifest["scope_vector"][0], "component_refs": manifest["components"],
            "expected_heads": [head], "validation_plan_ref": plan}  # fmt: skip


def test_a_build_is_asked_only_with_the_scope_and_the_head_that_there_are(connect: Connect) -> None:
    world = World(connect)
    body = creation(world, world.publish())
    scope, (head,) = body["scope"], body["expected_heads"]

    def sent(**changes: Any) -> Any:
        return world.send(CREATE, body | changes, root="ledger-index")

    other = scope | {"coverage_ref": scope["coverage_ref"] | {"id": "mine"}}
    assert refused(lambda: sent(scope=other)) == (409, "scope_differs")
    later = scope | {"knowledge_sequence": scope["knowledge_sequence"] + 1}
    assert refused(lambda: sent(scope=later)) == (412, "scope_changed")
    component = body["component_refs"][0] | {"digest": "a" * 64}
    assert refused(lambda: sent(component_refs=[component])) == (409, "component_differs")
    for wrong in ({"version": None}, {"revision": 2}):
        assert refused(lambda w=wrong: sent(expected_heads=[head | w])) == (412, "stale_head")
    assert sent().producer_state == "ready"
    assert refused(sent) == (409, "index_operation_open")


def test_a_reader_in_a_read_only_snapshot_asks_every_question(connect: Connect) -> None:
    """The reads lock nothing, for the database would refuse it there. A head that they do not tell
    is none for a build too (ADR-330 §5)."""
    world = World(connect)
    name = world.publish()
    body = creation(world, name)
    conn = connect()
    conn.execute("UPDATE g2_contract.control_scope SET barrier_installed = true"
                 " WHERE scope_id = 'B'")  # fmt: skip
    conn.commit()
    assert world.read("arch_c05_5")["items"] == []
    assert refused(lambda: world.read("arch_c05_2", name)) == (404, "release_absent")
    assert refused(lambda: world.send(CREATE, body, root="ledger-index")) == (412, "stale_head")
    none = body["expected_heads"][0] | {"version": None, "revision": 0}
    asked = body | {"expected_heads": [none]}
    assert world.send(CREATE, asked, root="ledger-index").producer_state == "ready"
