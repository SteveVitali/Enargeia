"""The transactions of the repair owner over PostgreSQL."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.repair_runs import RepairCommand, act_as_job
from engine.workbench.commands import CommandRefusal, OwnerResult, Progress, Ref
from tests.support.canonical_commits import ROOT, TENANT
from tests.support.repair_routes import StoredRepairs

pytestmark = pytest.mark.pg


def test_a_step_that_no_receipt_could_tell_does_not_stand(pg_cluster, storage_factory) -> None:
    """The receipt is checked before the COMMIT: a command never stands that its own answer could
    not say, and the same one with a receipt is taken as if nothing had been."""
    database = storage_factory("repair_store")
    mounted = StoredRepairs(
        lambda: pg_cluster.connect(database.name, role=database.migrator), TENANT
    )
    store, standing = mounted.owner.store, mounted.owner.standing
    command = RepairCommand(TENANT, "repair-1", "person-1", ROOT, {"said": "anything"})
    ref = Ref("urn:fixture", "Fixture", "one")
    good = OwnerResult(
        ref, command.job_id, "succeeded", Progress(0, None, "nothing", None), (), ref
    )

    def jobs() -> int:
        count = mounted.world.commits.value("SELECT count(*) FROM j1_contract.job")
        mounted.world.conn.rollback()
        return int(count)

    def acting(told: OwnerResult) -> Any:
        def work(conn: Any, context: Any) -> OwnerResult:
            act_as_job(conn, context, standing, command, lambda actor: (None, "fixture/1"))
            return told

        return store.act(TENANT, work)

    before = jobs()
    with pytest.raises(CommandRefusal) as refused:
        acting(replace(good, job_id=""))
    assert (refused.value.status, refused.value.guard) == (422, "receipt_unrepresentable")
    assert jobs() == before
    assert acting(good) == good and jobs() == before + 1
