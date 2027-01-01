"""The life of a repair: every step, its compare and set, and what is refused."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from functools import partial
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.repair_runs import (
    NORMAL,
    ComparisonReceipt,
    Receipt,
    Replan,
    change_ref,
    find_repair,
    read_repair,
    repair_history,
)
from engine.repair_runs.steps import CONTROL_CAUSES
from tests.support.canonical_commits import ROOT, context
from tests.support.repair_runs import (
    BARRIER,
    CONTROL,
    EFFECT,
    FREE,
    ROOT_NODE,
    RUN,
    SAME,
    SEEN,
    RepairWorld,
    new_plan,
    node_plan,
    settled,
    the_change,
)

from .support import refused


def test_a_policy_repair_completes_by_a_control_receipt_alone(repairs: RepairWorld) -> None:
    """D202 scenario R30, and the shapes of schema examples 17 and 18."""
    commits = repairs.commits.count("g2_contract.commit_point")
    run = repairs.propagating()
    assert (run.revision, run.decided, run.body["completion_kind"]) == (6, "control_only", None)
    assert run.receipt == CONTROL.to_json() and run.body["containment"] == "installed"
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "obligations_open"
    repairs.settle(run)
    done = repairs.go(run, "completed")
    body = done.body
    assert (done.revision, done.state, body["completion_kind"]) == (7, "completed", "control_only")
    assert (body["processed_effect_count"], body["remaining_effect_count"]) == (12, 0)
    assert body["completion_receipt_ref"] == CONTROL.to_json() == done.last.evidence[0]
    nothing = ("commit", "commit_group_receipt_ref", "commit_vector", "supersedes_effect_key")
    assert [body[m] for m in nothing] == [None] * 4 and body["outbox_refs"] == []
    assert (body["root_job_id"], body["root_budget_id"], body["attempt"]) == ("job-A", ROOT, 1)
    assert repairs.commits.count("g2_contract.commit_point") == commits
    assert repairs.commits.count("engine_p2.commit_group") == 0
    history, more = repair_history(repairs.conn, context("A"), RUN)
    assert [t.to_state for t in history] == [s for s in NORMAL if s != "committed"] and not more
    assert history[7].body["cancellation_generation"] == 3 and history[7].body["fence"] == 1
    page, more = repair_history(repairs.conn, context("A"), RUN, 2, 3)
    assert [t.revision for t in page] == [3, 4, 5] and more


def test_a_step_from_an_older_revision_writes_nothing(repairs: RepairWorld) -> None:
    """D202 scenario R30: expected prior revision 5 while the current one is 6."""
    run = repairs.propagating()
    late = replace(repairs.step(run, "completed"), expected=5)
    assert refused(lambda: repairs.runs.advance(repairs.conn, repairs.actor(), late), repairs) == (
        "repair_revision_stale"
    )


def test_the_same_step_again_is_answered_and_another_is_not(repairs: RepairWorld) -> None:
    run = repairs.request()
    step = repairs.step(run, "contained", barrier=BARRIER)
    first = repairs.runs.advance(repairs.conn, repairs.actor(), step)
    before = repairs.written()
    again = repairs.runs.advance(repairs.conn, repairs.actor(), step)
    assert again.replayed and replace(again, replayed=False) == first
    assert repairs.written() == before
    for other in (replace(step, owner="somebody"), replace(step, evidence=[SEEN, SEEN]),
                  replace(step, barrier=None)):  # fmt: skip
        assert refused(lambda o=other: repairs.runs.advance(repairs.conn, repairs.actor(), o),
                       repairs) == "repair_revision_stale"  # fmt: skip
    asked = repairs.request()
    assert asked.replayed and asked.revision == 1
    assert refused(lambda: repairs.request(run="another"), repairs) == "effect_conflict"
    changed = new_plan(name="other-plan")
    assert refused(lambda: repairs.request(changed), repairs) == "effect_conflict"


def test_a_replay_too_needs_the_current_lease(repairs: RepairWorld) -> None:
    run = repairs.request()
    step, old = repairs.step(run, "contained", barrier=BARRIER), repairs.actor()
    repairs.runs.advance(repairs.conn, old, step)
    repairs.commits.refence("job-A")
    assert refused(lambda: repairs.runs.advance(repairs.conn, old, step), repairs) == "stale_fence"
    assert repairs.runs.advance(repairs.conn, repairs.actor(), step).replayed


def test_a_semantic_repair_keeps_its_whole_accepted_group(repairs: RepairWorld) -> None:
    """Behind the shape of D202 schema example 30: two owners, so no single commit."""
    plan = new_plan(node_plan("source_correction", complete=True))
    ready = repairs.ready(repairs.request(plan), change=the_change())
    assert refused(lambda: repairs.go(ready, "committed", change=the_change()), repairs) == (
        "change_not_accepted"
    )
    another = change_ref("another", "a" * 64)
    assert refused(lambda: repairs.go(ready, "committed", change=another), repairs) == (
        "change_not_named"
    )
    acceptable = partial(repairs.runs.require_acceptable, repairs.conn, repairs.actor(), RUN,
                         owning_scopes=["A", "B"])  # fmt: skip
    assert acceptable(the_change()).state == "ready"
    assert refused(lambda: acceptable(another), repairs) == "repair_not_ready"
    change, accepted = repairs.accept()
    # What was accepted is recorded or nothing is: it is never accepted, dropped or retried again.
    for to in ("stale", "failed", "cancelled"):
        assert refused(lambda t=to: repairs.go(ready, t), repairs) == "change_was_accepted"
    run = repairs.go(ready, "committed", change=change)
    receipt = accepted.receipt["artifact"]
    assert run.body["commit_group_receipt_ref"] == run.body["completion_receipt_ref"] == receipt
    assert run.body["commit_vector"] == [
        {"scope_id": s, "sequence": n} for s, n in sorted(accepted.members)
    ]
    assert run.body["commit"] is None and run.decided == "semantic_commit"
    assert len(run.body["outbox_refs"]) == 2
    assert {o["digest"] for o in run.body["outbox_refs"]} == {receipt["digest"]}
    # An interruption after acceptance keeps it all, and only propagation goes on.
    failed = repairs.go(run, "failed")
    assert refused(lambda: repairs.go(failed, "contained"), repairs) == "decided_repair_goes_on"
    assert refused(lambda: repairs.go(failed, "cancelled"), repairs) == "decided_repair_goes_on"
    run = repairs.go(failed, "propagating")
    assert run.body["commit_group_receipt_ref"] == receipt and run.body["attempt"] == 2
    repairs.settle(run)
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "outbox_owed"
    repairs.commits.x("UPDATE g2_contract.outbox SET state = 'done'")
    done = repairs.go(run, "completed")
    assert done.body["completion_kind"] == "semantic_commit"
    assert done.body["completion_receipt_ref"] == receipt
    assert set(read_repair(repairs.conn, context("A"), RUN).outboxes.values()) == {"done"}


def test_a_change_found_accepted_after_an_interruption_goes_on(repairs: RepairWorld) -> None:
    """The acceptance stood and nobody recorded it: the run was interrupted before."""
    ready = repairs.ready(repairs.request(new_plan(node_plan(complete=True))), change=the_change())
    failed = repairs.go(ready, "stale")
    accepting = partial(repairs.runs.require_acceptable, repairs.conn, repairs.actor(), RUN,
                        owning_scopes=["A", "B"])  # fmt: skip
    assert refused(lambda: accepting(the_change()), repairs) == "repair_not_ready"
    change, _ = repairs.accept()
    plan = Replan("effect-2", new_plan(node_plan(complete=True), version="2"))
    assert refused(lambda: repairs.go(failed, "contained", replan=plan), repairs) == (
        "change_was_accepted"
    )
    run = repairs.go(failed, "propagating", change=change)
    assert run.decided == "semantic_commit" and run.body["commit_vector"]
    assert repairs.commits.count("engine_p2.repair_outbox") == 2


def test_a_group_of_the_same_key_with_another_content_is_not_this_change(
    repairs: RepairWorld,
) -> None:
    plan = new_plan(node_plan("source_correction", complete=True))
    named = change_ref(the_change().id, "a" * 64)
    ready = repairs.ready(repairs.request(plan), change=named)
    repairs.accept()
    assert refused(lambda: repairs.go(ready, "committed", change=named), repairs) == (
        "change_is_another"
    )
    # It never was this repair's and never can be, so the run is not lost to it.
    stale = repairs.go(ready, "stale")
    again = Replan("effect-2", new_plan(node_plan("source_correction", complete=True), version="2"))
    run = repairs.go(stale, "contained", replan=again)
    assert (run.state, run.decided) == ("contained", None)


def test_an_unchanged_result_completes_by_a_comparison(repairs: RepairWorld) -> None:
    plan = new_plan(node_plan("historical_addition", complete=True))
    world = repairs
    world.fixture.same = ComparisonReceipt(SAME, EFFECT, plan_ref(plan), True)
    first = world.step(world.request(plan), "contained")
    run = world.runs.advance(world.conn, world.actor(), first)
    assert run.body["containment"] == "not_required" and run.body["barrier_ref"] is None
    run = world.go(run, "planning", "planned", "staging", "ready")
    receipt = Receipt("no_change", SAME)
    for wrong, code in (
        (ComparisonReceipt(SAME, "another", plan_ref(plan), True), "receipt_is_anothers"),
        (ComparisonReceipt(SAME, EFFECT, plan_ref(new_plan()), True), "receipt_is_anothers"),
        (ComparisonReceipt(SAME, EFFECT, plan_ref(plan), False), "comparison_differs"),
        (None, "comparison_unavailable"), (RuntimeError("down"), "comparison_unavailable"),
    ):  # fmt: skip
        world.fixture.same, good = wrong, world.fixture.same
        assert refused(lambda: world.go(run, "propagating", receipt=receipt), world) == code
        world.fixture.same = good
    run = world.go(run, "propagating", receipt=receipt)
    assert run.decided == "no_change" and run.receipt == SAME.to_json()
    run = world.go(run, "deferred_budget", "propagating")
    assert run.decided == "no_change"
    world.settle(run)
    done = world.go(run, "completed")
    assert done.body["completion_kind"] == "no_change" and done.body["commit_vector"] is None


def plan_ref(plan: Any) -> VersionRef:
    return VersionRef.from_json(plan.plan["artifact"])


def test_a_new_plan_supersedes_the_effect_and_keeps_the_run(repairs: RepairWorld) -> None:
    """D202 schema examples 31 and 34."""
    run = repairs.go(repairs.ready(), "deferred_budget", "contained", "planning")
    assert run.body["attempt"] == 2 and run.effect_key == EFFECT
    stale = repairs.go(run, "stale")
    assert refused(lambda: repairs.go(stale, "contained"), repairs) == (
        "stale_plan_needs_new_version"
    )
    for effect, plan, code in (
        (EFFECT, new_plan(version="2"), "effect_conflict"),
        ("effect-2", new_plan(), "plan_version_not_newer"),
        ("effect-2", new_plan(name="other", version="2"), "plan_version_not_newer"),
        ("effect-2", new_plan(node_plan("body_loss"), version="2"), "plan_trigger_differs"),
        ("effect-2", new_plan(version="2", change=one_action_less), "action_dropped_by_plan"),
    ):
        step = Replan(effect, plan)
        assert refused(lambda s=step: repairs.go(stale, "contained", replan=s), repairs) == code
    second = Replan("effect-2", new_plan(version="2"))
    now = repairs.go(stale, "contained", replan=second)
    assert (now.run_id, now.root_id, now.effect_key) == (RUN, ROOT, "effect-2")
    assert now.body["supersedes_effect_key"] == EFFECT == now.last.body["supersedes_effect_key"]
    assert now.body["plan_ref"] == second.plan.plan["artifact"] and now.body["attempt"] == 1
    assert now.last.body["from_state"] == "stale"
    kept = repairs.conn.execute(
        b"SELECT effect_key FROM engine_p2.operation_effect WHERE operation_kind = 'repair'"
        b" ORDER BY recorded_at"
    ).fetchall()
    assert [k for (k,) in kept] == [EFFECT, "effect-2"]
    for effect in (EFFECT, "effect-2"):
        found = find_repair(repairs.conn, context("A"), ROOT, effect)
        assert found is not None and found.revision == now.revision
    # The superseded key names this run for ever, whatever asks for it.
    assert refused(lambda: repairs.request(run="new", effect="effect-2"), repairs) == (
        "effect_conflict"
    )


def one_action_less(body: dict[str, Any]) -> None:
    body["obligations"][0]["action_id"] = "another"


def test_a_plan_that_lets_something_go_needs_the_impact_proven(repairs: RepairWorld) -> None:
    stale = repairs.go(repairs.request(), "contained", "stale")
    looser = new_plan(node_plan(known=(ROOT_NODE, FREE), complete=True), version="2")
    step = Replan("effect-2", looser)
    for answer, code in ((None, "impact_unproven"), (False, "impact_incomplete"),
                         (1, "impact_unproven"), (OSError(), "impact_unproven")):  # fmt: skip
        repairs.fixture.impact = answer
        assert refused(lambda: repairs.go(stale, "contained", replan=step), repairs) == code
    repairs.fixture.impact = True
    assert repairs.go(stale, "contained", replan=step).effect_key == "effect-2"


def test_containment_comes_before_planning(repairs: RepairWorld) -> None:
    run = repairs.request()
    assert run.body["containment"] == "pending"
    step = replace(repairs.step(run, "contained"), barrier=None)
    for barrier, answer, code in (
        (None, repairs.fixture.barrier, "barrier_missing"),
        (BARRIER, None, "barrier_not_current"),
        (BARRIER, RuntimeError("down"), "barrier_not_current"),
        (BARRIER, True, "barrier_not_current"),
        (CONTROL, repairs.fixture.barrier, "barrier_not_current"),
    ):
        repairs.fixture.barrier = answer
        named = replace(step, barrier=barrier)
        assert refused(lambda s=named: repairs.runs.advance(repairs.conn, repairs.actor(), s),
                       repairs) == code  # fmt: skip
    assert refused(lambda: repairs.go(run, "planning"), repairs) == "repair_state_skipped"


def test_an_impact_that_nobody_proves_stops_a_repair_that_rests_on_it(repairs: RepairWorld) -> None:
    """RES04A's impact is never complete today: such a plan says so itself and goes no further
    than staging. One that says otherwise needs the owner's word."""
    told = node_plan("source_correction", known=(ROOT_NODE, FREE))
    run = repairs.go(repairs.request(new_plan(told)), "contained", "planning", "planned", "staging")
    assert refused(lambda: repairs.go(run, "ready", change=the_change()), repairs) == (
        "impact_incomplete"
    )
    whole = repairs.request(new_plan(name="whole"), run="whole", effect="whole-1")
    held = repairs.go(whole, "contained", "planning", "planned", "staging")
    assert refused(lambda: repairs.go(held, "ready", change=the_change()), repairs) == (
        "impact_incomplete"
    )
    # Everything is held and no change is named: nothing rests on the impact yet. Its end does,
    # because a completed repair holds nothing, and no receipt is taken for a run without an end.
    repairs.fixture.impact = None
    repairs.fixture.control = replace(repairs.fixture.control, effect_key="whole-1")
    held = repairs.go(held, "ready")
    receipt = Receipt("control_only", CONTROL)
    assert refused(lambda: repairs.go(held, "propagating", receipt=receipt), repairs) == (
        "impact_incomplete"
    )


def test_a_control_receipt_is_this_repairs_and_settles_no_meaning(repairs: RepairWorld) -> None:
    ready = repairs.ready()
    good, receipt = repairs.fixture.control, Receipt("control_only", CONTROL)
    for wrong, code in (
        (None, "control_receipt_unavailable"), (RuntimeError(), "control_receipt_unavailable"),
        (replace(good, effect_key="another"), "receipt_is_anothers"),
        (replace(good, ref=SAME), "receipt_is_anothers"),
        (replace(good, barrier=SAME), "receipt_is_anothers"),
        (replace(good, barrier=replace(BARRIER, version="2")), "receipt_is_anothers"),
        (replace(good, barrier=replace(BARRIER, digest="0" * 64)), "receipt_is_anothers"),
        (replace(good, barrier=None), "control_receipt_unavailable"),  # type: ignore[arg-type]
        (replace(good, ref=CONTROL.to_json()), "control_receipt_unavailable"),  # type: ignore[arg-type]
    ):  # fmt: skip
        repairs.fixture.control = wrong
        assert refused(lambda: repairs.go(ready, "propagating", receipt=receipt), repairs) == code
    repairs.fixture.control = good
    assert refused(lambda: repairs.go(ready, "propagating"), repairs) == "repair_undecided"
    # The source took it back; or the evidence did not tell the change, whatever the plan says.
    for trigger in ("source_retraction", None):
        name = str(trigger)
        said = repairs.request(new_plan(node_plan(trigger), name=name), run=name, effect=name)
        assert trigger is not None or repairs_cause(said, repairs) in CONTROL_CAUSES
        said = repairs.ready(said)
        assert refused(lambda r=said: repairs.go(r, "propagating", receipt=receipt), repairs) == (
            "control_cannot_settle"
        )


def repairs_cause(run: Any, repairs: RepairWorld) -> str:
    detail = read_repair(repairs.conn, context("A"), run.run_id)
    return str(detail.plan.body["cause"])


def test_a_failed_erasure_stays_owed_with_its_evidence(repairs: RepairWorld) -> None:
    """D202 scenario R26: tried and failed is ``failed``; it is neither done nor forgotten."""
    run = repairs.propagating()
    raw = repairs.actions()["P02"]
    tried = settled(raw, "failed")
    assert refused(lambda: repairs.act(run, raw, tried), repairs) == "action_without_next_action"
    tried |= {"next_action": "erase the copy again"}
    assert repairs.act(run, raw, tried) == tried == repairs.actions()["P02"]
    assert repairs.act(run, raw, tried) == tried  # the same word again
    bare = settled(raw) | {"evidence_refs": [SEEN]}
    assert refused(lambda: repairs.act(run, tried, bare), repairs) == ("action_evidence_dropped")
    assert refused(lambda: repairs.act(run, raw, settled(tried)), repairs) == "action_state_stale"
    repairs.settle(run, but=["P02"])
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "obligations_open"
    interrupted = repairs.go(run, "failed")
    assert interrupted.body["next_action"] and interrupted.body["remaining_effect_count"] == 1


def test_only_the_layers_owner_settles_an_action(repairs: RepairWorld) -> None:
    from engine.repair_runs import LayerAnswer

    run, held = repairs.propagating(), repairs.actions()
    for answer, code in (
        (RuntimeError("down"), "layer_unconfirmed"), ("completed", "layer_unconfirmed"),
        (LayerAnswer("failed"), "layer_says_otherwise"),
    ):  # fmt: skip
        repairs.fixture.layer = answer
        for layer in ("P02", "P08"):
            new = settled(held[layer])
            assert refused(lambda n=new: repairs.act(run, held[n["layer"]], n), repairs) == code
    repairs.fixture.layer = LayerAnswer("completed")  # by a disposition: nobody's to make
    assert refused(lambda: repairs.act(run, held["P08"], settled(held["P08"])), repairs) == (
        "recipient_not_reached"
    )
    repairs.fixture.layer = None
    repairs.settle(run)
    repairs.fixture.layer = LayerAnswer("failed")
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "layer_says_otherwise"


def test_a_cancelled_repair_loses_nothing(repairs: RepairWorld) -> None:
    run = repairs.go(repairs.request(), "contained")
    assert refused(lambda: repairs.go(run, "cancelled"), repairs) == "repair_still_owed"
    assert refused(lambda: repairs.go(run, "cancelled", replacement=RUN), repairs) == (
        "replacement_unfit"
    )
    assert refused(lambda: repairs.go(run, "cancelled", replacement="none"), repairs) == (
        "replacement_absent"
    )
    commits = repairs.commits
    commits.root("job-C", "A", "cancel-C", ledger="other-root")
    commits.claim("job-C", scope="A")
    other = repairs.actor("job-C")
    taking = repairs.request(new_plan(name="next"), run="next", effect="next-1", actor=other)
    assert refused(lambda: repairs.go(run, "cancelled", replacement="next"), repairs) == (
        "replacement_unfit"  # it contains nothing yet
    )
    assert refused(lambda: repairs.go(run, "failed", actor=other), repairs) == "repair_root_differs"
    taking = repairs.go(taking, "contained", actor=other)
    # The old root admits no more work, so the run that takes over writes the cancellation.
    step = repairs.step(run, "cancelled", replacement="next")
    over = repairs.runs.advance(repairs.conn, other, step)
    assert (over.state, over.root_id, over.job_id) == ("cancelled", ROOT, "job-A")
    assert over.last.body["job_id"] == "job-C"
    assert over.last.evidence[0] == taking.last.body["artifact"]
    assert repairs.runs.advance(repairs.conn, other, step).replayed
    assert refused(lambda: repairs.go(over, "contained"), repairs) == "repair_is_over"


@pytest.mark.parametrize(
    "make",
    [
        lambda: new_plan(name="next", change=lambda b: b["obligations"][3].update(action_id="x")),
        lambda: new_plan(node_plan("body_loss"), name="next"),
        lambda: new_plan(node_plan(known=(ROOT_NODE, FREE), complete=True), name="next"),
    ],
)
def test_an_unfit_run_does_not_take_over(repairs: RepairWorld, make: Callable[[], Any]) -> None:
    """One owes less, repairs another change, or holds less."""
    run, other = repairs.go(repairs.request(), "contained"), repairs.another_job()
    taking = repairs.request(make(), run="next", effect="next-1", actor=other)
    repairs.go(taking, "contained", actor=other)
    assert refused(lambda: repairs.go(run, "cancelled", replacement="next"), repairs) == (
        "replacement_unfit"
    )


def test_a_repair_is_another_scopes_and_tenants_secret(repairs: RepairWorld) -> None:
    run = repairs.request()
    theirs = repairs.actor("job-B", "B")
    step = repairs.step(run, "contained", barrier=BARRIER)
    assert refused(lambda: repairs.runs.advance(repairs.conn, theirs, step), repairs) == (
        "repair_absent"
    )
    for reader in (context("B"), context("A", "t2")):
        with pytest.raises(CommitRefusal) as caught:
            read_repair(repairs.conn, reader, RUN)
        assert caught.value.code == "repair_absent"
        assert find_repair(repairs.conn, reader, ROOT, EFFECT) is None
    # Another scope's caller learns that a name is in use, and not whose.
    asked = lambda: repairs.request(new_plan(), effect="theirs", actor=theirs)  # noqa: E731
    assert refused(asked, repairs) == "identifier_conflict"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ("UPDATE engine_p2.repair_run SET owner_ref = 'x'", "repair_rows_differ"),
        ("UPDATE engine_p2.repair_run SET body = body || '{\"attempt\": 2, \"state\": \"stale\"}'",
         "repair_rows_differ"),
        ("UPDATE engine_p2.repair_transition SET evidence_refs = '[]'", "repair_rows_differ"),
        ("UPDATE engine_p2.repair_transition SET body = body || '{\"actor_ref\": \"x\"}'",
         "repair_rows_differ"),
        ("UPDATE engine_p2.repair_run SET control_receipt_ref = '{\"kind\": \"x\"}'",
         "repair_rows_differ"),
        ("UPDATE engine_p2.repair_run SET control_receipt_ref = NULL", "repair_rows_differ"),
        ("UPDATE engine_p2.repair_action SET body = body || '{\"target_refs\": [{\"kind\": \"k\","
         " \"id\": \"i\", \"version\": \"1\", \"digest\": \"" + "a" * 64 + "\"}]}'",
         "repair_rows_differ"),
        ("UPDATE engine_p2.artifact_version SET body = body || '{\"actor_ref\": \"x\"}'"
         " WHERE kind = 'RepairTransition'", "repair_rows_differ"),
    ],
)  # fmt: skip
def test_rows_that_disagree_are_no_answer(repairs: RepairWorld, change: str, code: str) -> None:
    run = repairs.propagating()
    repairs.commits.x(change)
    with pytest.raises(CommitRefusal) as caught:
        read_repair(repairs.conn, context("A"), run.run_id)
    assert caught.value.code == code
    assert refused(lambda: repairs.go(run, "failed"), repairs) == code
