"""What the stored runs of a tenant hold, and that rows which disagree are no answer."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import encode
from engine.repair_runs import (
    StoredHolds,
    acting,
    checked_plan,
    holds,
    require_within_limits,
    seal,
)
from tests.support.canonical_commits import TENANT, context
from tests.support.repair_runs import (
    FREE,
    ROOT_NODE,
    RUN,
    RepairWorld,
    new_plan,
    node_plan,
)

from .support import refused


def held(world: RepairWorld) -> Any:
    return StoredHolds().held(world.conn, TENANT)


def test_a_run_holds_from_its_request_to_its_end(repairs: RepairWorld) -> None:
    run = repairs.request(new_plan(node_plan(known=(ROOT_NODE, FREE), complete=True)))
    assert held(repairs).blocks(ROOT_NODE) and not held(repairs).blocks(FREE)
    assert not held(repairs).nothing and StoredHolds().held(repairs.conn, "t2").nothing
    run = repairs.go(run, "contained", "failed")
    assert held(repairs).blocks(ROOT_NODE)
    assert StoredHolds().held(repairs.conn, "t2").plans == ()
    other = repairs.another_job()
    taking = repairs.request(new_plan(name="next"), run="next", effect="next-1", actor=other)
    taking = repairs.go(taking, "contained", actor=other)
    assert taking.state == "contained" and len(held(repairs).plans) == 2
    repairs.go(run, "cancelled", replacement="next")
    assert len(held(repairs).plans) == 1 and held(repairs).blocks(FREE)


def test_the_open_runs_of_a_tenant_name_what_any_of_them_names(repairs: RepairWorld) -> None:
    manifest, part = ("ContentManifest", "m", "1"), ("PartitionContent", "p", "1")
    clear = node_plan(known=(ROOT_NODE, FREE), complete=True)
    assert not held(repairs).names(manifest, "A")
    repairs.request(new_plan(clear))
    assert held(repairs).blocks(manifest) and not held(repairs).names(manifest, "A")
    other = repairs.another_job()
    second = new_plan(clear, name="next", roots=(manifest,))
    repairs.request(second, run="next", effect="next-1", actor=other)
    assert held(repairs).names(manifest, "A") and not held(repairs).names(part, "A")
    assert not StoredHolds().held(repairs.conn, "t2").names(manifest, "A")


def test_a_completed_run_holds_nothing_and_its_row_and_body_say_so(repairs: RepairWorld) -> None:
    run = repairs.propagating()
    repairs.settle(run)
    repairs.go(run, "completed")
    assert held(repairs).plans == ()
    repairs.commits.x('UPDATE engine_p2.repair_run SET body = body || \'{"state": "failed"}\'')
    with pytest.raises(ValueError, match="differs from its body"):
        held(repairs)


def another_containment(repairs: RepairWorld, named: Any = None) -> str:
    """The stored plan, sealed again over the containment of another run, which holds nothing;
    ``named``: under this reference instead of its own."""
    repairs.request(new_plan(node_plan("historical_addition"), name="add"), run="add", effect="add")
    other = checked_plan(new_plan(node_plan("historical_addition"), name="add")).body
    body = dict(new_plan().plan) | {"affected_scope_ref": other["affected_scope_ref"]}
    sealed = dict(seal(body, "RepairPlan", "policy-plan"))
    return encode(sealed | ({} if named is None else {"artifact": dict(named)})).decode()


def test_more_open_repairs_than_are_read_hold_everything(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    repairs.request(new_plan(node_plan(known=(ROOT_NODE, FREE), complete=True)))
    monkeypatch.setattr(holds, "HOLDS_MAX", 0)
    assert held(repairs).whole and held(repairs).blocks(FREE) and held(repairs).names(FREE, "A")
    assert not held(repairs).nothing


def _of_another(body: dict[str, Any]) -> None:
    body["trigger_ref"] = dict(body["trigger_ref"]) | {"id": "another-change"}


def test_a_worker_records_one_repair_more_than_are_read_and_it_holds_everything(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refused, its change would be withheld by no reader."""
    monkeypatch.setattr(holds, "HOLDS_MAX", 1)
    monkeypatch.setattr(acting, "HOLDS_MAX", 1)
    narrow = node_plan(known=(ROOT_NODE, FREE), complete=True)
    repairs.request(new_plan(narrow))
    assert not held(repairs).blocks(FREE)
    other = new_plan(narrow, name="other", change=_of_another)
    repairs.request(other, run="other", effect="other-1")
    assert held(repairs).whole and held(repairs).blocks(FREE)


def test_people_add_no_more_open_repairs_than_are_read(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The last place is kept for a repair of a change that an open one repairs already: it can
    take over, so the one that it ends gives the place back."""

    def ask(name: str, actor: Any = None, **plan: Any) -> Any:
        with repairs.conn.transaction():
            run = repairs.request(
                new_plan(name=name, **plan), run=name, effect=f"{name}-1", actor=actor
            )
            return require_within_limits(repairs.conn, context("A"), run, added=True)

    monkeypatch.setattr(acting, "HOLDS_MAX", 2)
    run = repairs.go(repairs.request(), "contained")
    another = lambda: ask("other", change=_of_another)  # noqa: E731
    assert refused(another, repairs) == "too_many_open_repairs"
    actor = repairs.another_job()
    heir = ask("heir", actor)
    assert refused(lambda: ask("third"), repairs) == "too_many_open_repairs"
    require_within_limits(repairs.conn, context("A"), run, added=False)  # a new plan adds none
    repairs.go(heir, "contained", actor=actor)
    repairs.go(run, "cancelled", replacement="heir")
    monkeypatch.setattr(acting, "HOLDS_MAX", 3)
    assert another().state == "requested"


@pytest.mark.parametrize("sealed", [None, False, True])
def test_a_plan_that_points_to_another_containment_is_no_answer(
    repairs: RepairWorld, sealed: bool | None
) -> None:
    """Its bytes give it away where it kept its name, or its own name or the run's reference."""
    run = repairs.go(repairs.request(), "contained")
    changed = another_containment(repairs, run.body["plan_ref"] if sealed is None else None)
    where = " WHERE artifact_id = 'policy-plan'"
    repairs.commits.x(f"UPDATE engine_p2.artifact_version SET body = '{changed}'{where}")
    if sealed:
        digest = json.loads(changed)["artifact"]["digest"]
        repairs.commits.x(f"UPDATE engine_p2.artifact_version SET digest = '{digest}'{where}")
    with pytest.raises(ValueError, match="differs from its reference"):
        held(repairs)


@pytest.mark.parametrize("kind", ["RepairPlan", "RepairContainment"])
def test_a_body_that_no_digest_can_be_taken_of_is_no_answer(
    repairs: RepairWorld, kind: str
) -> None:
    repairs.go(repairs.request(), "contained")
    repairs.commits.x("UPDATE engine_p2.artifact_version SET body = body || '{\"n\": 1.50}'"
                      f" WHERE kind = '{kind}'")  # fmt: skip
    with pytest.raises(ValueError, match="differs from its reference"):
        held(repairs)


@pytest.mark.parametrize("state", ["completed", "cancelled", "failed"])
def test_a_state_that_only_the_column_has_is_no_answer(repairs: RepairWorld, state: str) -> None:
    repairs.go(repairs.request(), "contained")
    check = "" if state != "completed" else (
        ", completion_kind = 'no_change', completion_receipt_ref = '{}'"
    )  # fmt: skip
    if check:  # what the DDL asks of the state
        for part in ("completion_kind = 'no_change'", "completion_receipt_ref = '{}'"):
            repairs.commits.x(f"UPDATE engine_p2.repair_run SET {part} WHERE run_id = '{RUN}'")
    repairs.commits.x(f"UPDATE engine_p2.repair_run SET state = '{state}' WHERE run_id = '{RUN}'")
    with pytest.raises(ValueError, match="differs from its body"):
        held(repairs)
