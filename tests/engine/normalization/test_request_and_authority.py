"""Every control identity, clock, limit and current authority a run names is judged, on the first
run, on the final confirmation and before a recorded result is served."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.normalization import UNCONNECTED, NormalizationRefusal
from tests.support.execution import RaisingWitness
from tests.support.normalization import AT, PERMIT, NormalizationWorld, later
from tests.support.semantic_eligibility import ACTIVATION, EPOCH, FakeConnection

from .support import refused

Edit = Callable[[NormalizationWorld], Any]
Case = tuple[Edit, str, str]


def request(**changes: Any) -> Edit:
    return lambda w: w.request.update(changes)


def execution(**changes: Any) -> Edit:
    return lambda w: w.execution.update(changes)


def limit(**changes: Any) -> Edit:
    return lambda w: w.request["limits"].update(changes)


def job(**changes: Any) -> Edit:
    return lambda w: [setattr(w.jobs, k, v) for k, v in changes.items()]


def evaluation(**changes: Any) -> Edit:
    return lambda w: w.execution["current_policy_binding"]["f1_evaluation"].update(changes)


def use_scope(**changes: Any) -> Edit:
    return lambda w: w.execution["current_policy_binding"]["f1_evaluation"]["request_scope"].update(
        changes
    )


def fails(owner: str, question: str) -> Edit:
    return lambda w: getattr(w, owner).fails.add(question)


def answers(owner: str, question: str, answer: Any) -> Edit:
    return lambda w: getattr(w, owner).answers.update({question: answer})


def both(*edits: Edit) -> Edit:
    return lambda w: [edit(w) for edit in edits]


def generation(request_too: int) -> Edit:
    return both(request(cancellation_generation=request_too),
                execution(current_control_generation=request_too))  # fmt: skip


def repeat(member: str) -> Edit:
    return lambda w: w.execution[member].append(w.execution[member][0])


def undecidable(w: NormalizationWorld) -> None:
    w.conn.info = None


def idle(w: NormalizationWorld) -> None:
    w.conn.info.transaction_status = psycopg.pq.TransactionStatus.IDLE


REFUSED: dict[str, Case] = {
    # --- the request with itself
    "two root budgets": (
        request(root_budget_id="another-root"), "invalid", "root_budget_differs",
    ),
    "two control generations": (
        request(cancellation_generation=4), "invalid", "control_generation_differs",
    ),
    "a subject that is an entity": (
        lambda w: w.execution["native_subject_bindings"][0]["source_subject"].update(
            kind="entity"),
        "invalid", "subject_not_native",
    ),
    "a batch twice": (
        lambda w: w.execution["native_batch_refs"].append(
            w.execution["native_batch_refs"][0] | {"evidence_locator": "elsewhere"}),
        "invalid", "batch_repeated",
    ),
    "an observation without a binding": (
        lambda w: w.execution["native_subject_bindings"].pop(), "invalid", "binding_missing",
    ),
    "an observation bound twice": (
        lambda w: w.execution["native_subject_bindings"].append(
            copy.deepcopy(w.execution["native_subject_bindings"][0])
            | {"registered_type": "Other"}),
        "invalid", "binding_repeated",
    ),
    "a binding of an unrequested observation": (
        lambda w: w.execution["observation_ids"].pop(), "invalid", "binding_missing",
    ),
    "a mode nobody can run yet": (
        execution(mode="mapping_only_replay"), "unavailable", "mode_unavailable",
    ),
    "expected heads of a first mapping": (
        request(expected_heads=[{"scope_id": "A", "kind": "scope_manifest", "object_id": "A",
                                 "version": None, "revision": 0}]),
        "invalid", "expected_heads_of_first_mapping",
    ),
    # --- clocks and limits
    "an inference in the future": (
        lambda w: setattr(w, "at", later(-6)), "invalid", "inference_in_future",
    ),
    "limits that expired": (
        limit(expires_at="2026-11-12T12:16:05Z"), "exhausted", "limits_expired",
    ),
    "an inference older than the run may last": (
        limit(max_elapsed_ms=4999), "exhausted", "run_timeout",
    ),
    "more records than allowed": (
        limit(max_input_records=1), "exhausted", "input_records_exhausted",
    ),
    "more output than allowed": (
        limit(max_output_assertions=1), "exhausted", "output_assertions_exhausted",
    ),
    "more pairs than allowed": (
        limit(max_candidate_pairs=0), "exhausted", "candidate_pairs_exhausted",
    ),
    "more nodes than allowed": (
        limit(max_dependency_nodes=3), "exhausted", "dependencies_exhausted",
    ),
    "more edges than allowed": (
        limit(max_dependency_edges=2), "exhausted", "dependencies_exhausted",
    ),
    "more bytes than allowed": (limit(max_bytes=100), "exhausted", "result_bytes_exhausted"),
    "no database clock": (
        lambda w: setattr(w, "clock", lambda conn: None), "unavailable", "clock_unknown",
    ),
    "a clock without a zone": (
        lambda w: setattr(w, "at", datetime(2026, 11, 12, 12, 16, 5)), "unavailable",
        "clock_unknown",
    ),
    "a clock that raises": (
        lambda w: setattr(w, "clock", lambda conn: 1 / 0), "unavailable", "clock_unknown",
    ),
    # --- the transaction
    "no open transaction": (idle, "invalid", "transaction_required"),
    "a connection nobody can read": (undecidable, "invalid", "transaction_required"),
    # --- the activation
    "another program": (
        lambda w: w.execution["program_ref"].update(version="2"), "conflict",
        "not_the_activated_record",
    ),
    "another dependency manifest": (
        lambda w: w.execution["dependency_manifest_ref"].update(digest="e" * 64), "conflict",
        "not_the_activated_record",
    ),
    "another budget profile": (
        lambda w: w.execution["budget_ref"].update(digest="e" * 64), "conflict",
        "not_the_activated_record",
    ),
    "an activation in effect only after the inference": (
        lambda w: w.program(lambda b: b.update(effective_at="2026-11-12T12:16:01Z"), ACTIVATION),
        "invalid", "inference_precedes_activation",
    ),
    "an activation that is not the slot's": (
        lambda w: setattr(w.chain, "head", None), "conflict", "activation_head_changed",
    ),
    "a policy epoch that moved": (
        lambda w: w.conn.rows.update(A=(EPOCH + 1, True, False)), "stale", "policy_epoch_changed",
    ),
    "a policy epoch that moved in a scope the base only reads": (
        lambda w: w.conn.rows.update(B=(EPOCH + 1, True, False)), "stale", "policy_epoch_changed",
    ),
    "an activation owner that is down": (
        lambda w: w.chain.fails.add("binding"), "unavailable", "activation_unknown",
    ),
    # --- the job
    "another job": (request(job_id="job-B"), "unavailable", "unknown_job"),
    "an old fence": (request(fence=2), "stale", "stale_fence"),
    "a job of another effect": (
        job(effect_key="other"), "stale", "job_of_another_effect",
    ),
    "a job of another root": (job(root="other"), "stale", "job_of_another_root"),
    "another cancellation scope": (
        request(cancellation_scope_id="cancel-B"), "stale", "another_cancellation_scope",
    ),
    "a cancellation since": (
        job(generation=4), "stale", "cancellation_generation_changed",
    ),
    "a generation that is not the activation's": (
        both(generation(4), job(generation=4)), "stale", "control_generation_changed",
    ),
    "an inference before the claim": (
        job(claimed_at=datetime(2026, 11, 12, 12, 16, 1, tzinfo=UTC)), "invalid",
        "inference_precedes_claim",
    ),
    "a claim nobody dated": (job(claimed_at=None), "unavailable", "job_unknown"),
    "a job owner that is down": (fails("jobs", "held"), "unavailable", "job_unknown"),
    "a job owner that says nothing": (
        answers("jobs", "held", None), "unavailable", "job_unknown",
    ),
    "a job owner that says something else": (
        answers("jobs", "held", True), "unavailable", "job_unknown",
    ),
    "a control witness that raises": (
        lambda w: w.changes.update(control=lambda conn, scope: 1 / 0), "unavailable",
        "control_unavailable",
    ),
    # --- the current use
    "a gate of another act": (
        lambda w: w.execution["current_policy_binding"].update(gate_act="extract"), "forbidden",
        "use_act_mismatch",
    ),
    "an evaluation of another act": (use_scope(act="store"), "forbidden", "use_act_mismatch"),
    "a use that was denied": (evaluation(result="deny"), "forbidden", "use_denied"),
    "a use evaluated at another epoch": (
        evaluation(policy_epoch=2), "stale", "policy_epoch_changed",
    ),
    "a gate of another epoch": (
        lambda w: w.execution["current_policy_binding"].update(current_policy_epoch_at_gate=2),
        "stale", "policy_epoch_changed",
    ),
    "a use evaluated after the inference": (
        evaluation(evaluated_at="2026-11-12T12:16:01Z"), "stale", "use_expired",
    ),
    "a use that starts after the inference": (
        use_scope(valid_from="2026-11-12T12:16:01Z"), "stale", "use_expired",
    ),
    "a use that ended": (evaluation(valid_until="2026-11-12T12:16:05Z"), "stale", "use_expired"),
    "a use whose scope ended": (
        use_scope(valid_until="2026-11-12T12:16:05Z"), "stale", "use_expired",
    ),
    "a use without the projection it lets out": (
        evaluation(allowed_projection_ref=None), "forbidden", "use_without_projection",
    ),
    "no use owner": (lambda w: setattr(w, "use", None), "unavailable", "current_use_unknown"),
    "a use owner that denies": (
        lambda w: w.use.denied.add("semantic-execution-use"), "forbidden", "use_denied",
    ),
    "a use denied in a read scope only": (
        lambda w: w.use.denied_in.add(("semantic-execution-use", "B")), "forbidden", "use_denied",
    ),
    "a use owner that does not know": (
        lambda w: w.use.unknown.add("semantic-execution-use"), "unavailable",
        "current_use_unknown",
    ),
    "a use owner that raises": (
        lambda w: w.use.raising.update({"semantic-execution-use": OSError()}), "unavailable",
        "current_use_unknown",
    ),
    "a use owner's own refusal": (
        lambda w: w.use.raising.update(
            {"semantic-execution-use": CommitRefusal("own_code", "stale", "synthetic")}),
        "stale", "own_code",
    ),
    # --- the knowledge head
    "a head nobody can resolve": (
        execution(expected_knowledge_head="unknown-head"), "unavailable", "knowledge_head_unknown",
    ),
    "a head that is another vector": (
        lambda w: setattr(w.facts, "head", [("A", 2), ("B", 1)]), "stale", "knowledge_head_differs",
    ),
    "a head owner that is down": (
        fails("facts", "knowledge_head"), "unavailable", "knowledge_head_unknown",
    ),
    # --- the run record
    "a run store that cannot say": (
        fails("runs", "recorded"), "unavailable", "run_effect_unknown",
    ),
    "a run store that says something else": (
        answers("runs", "recorded", {}), "unavailable", "run_effect_unknown",
    ),
    "a run store that cannot record": (
        fails("runs", "record"), "unavailable", "run_record_unknown",
    ),
    "a lineage nobody staged": (
        answers("facts", "lineage", None), "unavailable", "lineage_manifest_unknown",
    ),
    "a rule owner that is down": (
        lambda w: w.changes.update(rules=lambda realm, tenant: 1 / 0), "unavailable",
        "rules_unknown",
    ),
    "a mapping that changed after the check": (
        lambda w: setattr(w.chain, "before", _remapped_after(w)), "stale", "mapping_not_exact",
    ),
    "a lineage reference that is none": (
        answers("facts", "lineage", {"kind": "DependencyManifest"}), "invalid", "result_malformed",
    ),
    "a mapping owner that is down": (
        lambda w: setattr(w.chain, "before", _down_after(w, "compiled", 1)), "unavailable",
        "mapping_unknown",
    ),
}  # fmt: skip


def _remapped_after(w: NormalizationWorld) -> Callable[[str], None]:
    """The mapping proposal the check judged is another body when the kernel reads it."""

    def before(name: str) -> None:
        if name == "compiled" and w.chain.asked.count(name) == 2:
            w.chain.records["mapping-proposal-1"]["unmapped_selectors"] = ["changed"]

    return before


def _down_after(w: NormalizationWorld, question: str, times: int) -> Callable[[str], None]:
    """The chain owner's ``question`` raises after ``times`` answers."""

    def before(name: str) -> None:
        if name == question and w.chain.asked.count(name) > times:
            raise ConnectionError("synthetic")

    return before


@pytest.mark.parametrize("case", REFUSED)
def test_a_run_that_breaks_one_rule_is_refused_and_records_nothing(
    world: NormalizationWorld, case: str
) -> None:
    edit, kind, code = REFUSED[case]
    edit(world)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == (kind, code), str(caught.value)
    assert world.runs.rows == {}


@pytest.mark.parametrize(
    "cut", [{"scope_id": "A", "sequence": 0}, {"scope_id": "C", "sequence": 1}]
)
def test_a_base_out_of_order_or_repeated_has_no_fingerprint(
    world: NormalizationWorld, cut: dict[str, Any]
) -> None:
    world.request["base_snapshot"].insert(0, cut)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run(exact=True)
    assert (caught.value.kind, caught.value.code) == ("invalid", "request_malformed")


def test_a_changed_request_is_not_its_fingerprint(world: NormalizationWorld) -> None:
    world.request["limits"]["max_bytes"] -= 1
    with pytest.raises(NormalizationRefusal) as caught:
        world.run(exact=True)
    assert caught.value.code == "fingerprint_differs"


@pytest.mark.parametrize(
    ("tenant", "scope", "kind", "code"),
    [("another-tenant", "A", "absent", "activation_unresolved"),
     ("tenant-eligibility", "B", "unavailable", "unknown_job"),
     ("tenant-eligibility", "C", "forbidden", "job_scope_not_in_base")],
)  # fmt: skip
def test_a_run_is_one_tenants_in_its_jobs_scope(
    world: NormalizationWorld, tenant: str, scope: str, kind: str, code: str
) -> None:
    with pytest.raises(NormalizationRefusal) as caught:
        world.run(tenant_id=tenant, scope=scope)
    assert (caught.value.kind, caught.value.code) == (kind, code)
    assert world.native.asked == [] and world.runs.asked == []


LAST_MOMENTS: dict[str, Edit] = {
    "an inference exactly as old as the run may last": limit(max_elapsed_ms=5000),
    "exactly the records allowed": limit(max_input_records=2),
    "exactly the output allowed": limit(max_output_assertions=2),
    "exactly the pairs allowed": limit(max_candidate_pairs=1),
    "exactly the nodes and edges allowed": limit(max_dependency_nodes=4, max_dependency_edges=3),
    "limits one instant from their end": limit(expires_at="2026-11-12T12:16:05.000001Z"),
    "a use one instant from its end": evaluation(valid_until="2026-11-12T12:16:05.000001Z"),
    "a claim at the inference": job(claimed_at=datetime(2026, 11, 12, 12, 16, tzinfo=UTC)),
    "a use evaluated at the inference": evaluation(evaluated_at="2026-11-12T12:16:00Z"),
    "an inference now": lambda w: setattr(w, "at", later(-5)),
    "an activation in effect at the inference": lambda w: w.program(
        lambda b: b.update(effective_at="2026-11-12T12:16:00Z"), ACTIVATION
    ),
}


@pytest.mark.parametrize("case", LAST_MOMENTS)
def test_a_run_at_its_very_limits_is_made(world: NormalizationWorld, case: str) -> None:
    LAST_MOMENTS[case](world)
    assert len(world.run().result["emission_batch"]["proposals"]) == 2


# --- check to use ------------------------------------------------------------------------------

FALLS: dict[str, Case] = {
    "the activation falls": (lambda w: setattr(w.chain, "head", None), "conflict",
                             "activation_head_changed"),
    "the job is cancelled": (job(generation=4), "stale", "cancellation_generation_changed"),
    "the job is taken over": (job(fence=2), "stale", "stale_fence"),
    "the use is withdrawn": (lambda w: w.use.denied.add("semantic-execution-use"), "forbidden",
                             "use_denied"),
    "a read scope's epoch moves": (
        lambda w: w.conn.rows.update(B=(EPOCH + 1, True, False)), "stale", "eligibility_changed"),
    "the time runs out": (lambda w: setattr(w, "at", AT + timedelta(minutes=1)), "exhausted",
                          "run_timeout"),
}  # fmt: skip


@pytest.mark.parametrize("case", FALLS)
@pytest.mark.parametrize("replayed", [False, True])
def test_what_falls_while_the_run_executes_refuses_it(
    world: NormalizationWorld, case: str, replayed: bool
) -> None:
    """Judged again after everything else, on a first run and on a recorded one."""
    if replayed:
        world.run()
    fall, kind, code = FALLS[case]
    fallen = []

    def before(name: str) -> None:
        if name == "placed" and not fallen:
            fallen.append(name)
            fall(world)

    world.facts.before = before
    recorded = dict(world.runs.rows)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == (kind, code)
    assert world.runs.rows == recorded and fallen


def test_the_scopes_are_locked_first_owned_before_read_in_order(world: NormalizationWorld) -> None:
    world.run()
    assert world.conn.locked[:2] == ["A", "B"]
    assert "FOR UPDATE" in world.conn.statements[0].upper()
    assert "FOR SHARE" in world.conn.statements[1].upper()


def test_the_scopes_are_locked_in_ascending_order_whichever_is_the_jobs(
    world: NormalizationWorld,
) -> None:
    """The job runs in the second scope: the first is still locked first, only to be read."""
    world.jobs.scope = "B"
    world.run(scope="B")
    assert world.conn.locked[:2] == ["A", "B"]
    assert "FOR SHARE" in world.conn.statements[0].upper()
    assert "FOR UPDATE" in world.conn.statements[1].upper()


@pytest.mark.parametrize("replayed", [False, True])
@pytest.mark.parametrize("change", ["outside", "narrower"])
def test_a_placement_that_changed_while_the_run_executed_refuses(
    world: NormalizationWorld, replayed: bool, change: str
) -> None:
    """No lock holds what its owner answers from, so it is asked again before the record."""
    if replayed:
        world.run()
    recorded = dict(world.runs.rows)

    def before(name: str) -> None:
        if name == "placed" and world.facts.asked.count(name) == (3 + 4 * replayed):
            if change == "outside":
                world.facts.outside.add(PERMIT)
            else:
                world.facts.scope["representation_versions"] = ["rep-1"]

    world.facts.before = before
    assert refused(world) == ("stale", "observation_scope_changed")
    assert world.runs.rows == recorded


@pytest.mark.parametrize(
    ("limits", "pointer"),
    [({"max_dependency_nodes": 3}, "/limits/max_dependency_nodes"),
     ({"max_dependency_edges": 2}, "/limits/max_dependency_edges")],
)  # fmt: skip
def test_a_refused_limit_names_itself(
    world: NormalizationWorld, limits: dict[str, int], pointer: str
) -> None:
    limit(**limits)(world)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.code, caught.value.pointer) == ("dependencies_exhausted", pointer)


def test_a_run_stops_while_it_executes_once_its_time_is_over(
    world: NormalizationWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not only at its end: the runtime asks the elapsed time as it evaluates."""
    ticks = iter(range(0, 10**9, 10**6))
    monkeypatch.setattr("engine.normalization.kernel.time.monotonic", lambda: float(next(ticks)))
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == ("exhausted", "evaluation_cancelled")
    assert "lineage" not in world.facts.asked


def test_reading_the_clock_opens_no_transaction_for_the_caller(world: NormalizationWorld) -> None:
    """psycopg opens a transaction at the first statement, so an idle connection is refused before
    any statement: the kernel never judges inside a transaction its caller did not open."""
    idle(world)
    asked: list[str] = []

    def clock(conn: Any) -> Any:
        asked.append("clock")
        conn.info.transaction_status = psycopg.pq.TransactionStatus.INTRANS
        return later(6)

    world.changes.update(clock=clock)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.code, asked) == ("transaction_required", [])


def test_a_transaction_that_ended_meanwhile_returns_nothing(world: NormalizationWorld) -> None:
    def end(name: str) -> None:
        if name == "record":
            idle(world)

    world.runs.before = end
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert caught.value.code == "transaction_ended"


def test_an_owner_that_began_another_transaction_is_noticed(world: NormalizationWorld) -> None:
    """A transaction is open again, but the locks and the judgement went with the first one."""

    def swap(name: str) -> None:
        if name == "record":
            world.conn.transaction = "741"

    world.runs.before = swap
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == ("unavailable", "transaction_ended")


@pytest.mark.parametrize(
    "error", [psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected]
)
@pytest.mark.parametrize("question", ["batch", "handle", "binding", "coherent"])
def test_a_retryable_failure_stays_itself(
    world: NormalizationWorld, error: type[Exception], question: str
) -> None:
    def fail(name: str) -> None:
        if name == question:
            raise error

    world.native.before = fail
    with pytest.raises(error):
        world.run()


# --- the shipped runtime -----------------------------------------------------------------------


@pytest.mark.parametrize("member", ["runs", "facts", "use"])
def test_what_nobody_connected_refuses(world: NormalizationWorld, member: str) -> None:
    world.changes[member] = None if member == "use" else UNCONNECTED
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert caught.value.kind == "unavailable"


def test_unavailable_current_control_refuses_everything(world: NormalizationWorld) -> None:
    world.changes["eligibility"] = world.chain.check(lambda conn, scope: RaisingWitness())
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert caught.value.kind == "unavailable"


def test_another_realm_has_no_activation(world: NormalizationWorld) -> None:
    """A synthetic activation is no production one, whatever the request says."""
    world.changes["realm"] = "production"
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == ("absent", "activation_unresolved")


def test_a_connection_of_two_scopes_is_the_worlds(world: NormalizationWorld) -> None:
    world.conn = FakeConnection({"A": (EPOCH, True, False)})
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert caught.value.kind == "unavailable"
