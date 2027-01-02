"""``res_c01_5`` and ``e201_semantic_execute``: what each leaves behind, how each is admitted,
replayed and recovered, and how each refusal is stated."""

from __future__ import annotations

import copy
import json
from typing import Any

import psycopg
import pytest

from engine.normalization import NormalizationRefusal
from engine.schemas import C202, schema_registry
from engine.workbench.commands import CommandRefusal, presentation_state
from engine.workbench.normalization.owner import refused
from engine.workbench.normalization.projection import producer_state
from tests.support.canonical_commits import _d202
from tests.support.normalization import refingerprinted
from tests.support.normalization_routes import PATHS, ROOT, another_run, context_body

from .support import EXECUTE, PREVIEW, RUN, wire_valid

BOTH = pytest.mark.parametrize(
    ("operation", "mode"), [(PREVIEW, "preview"), (EXECUTE, "execution")]
)


@BOTH
def test_a_command_runs_the_kernel_and_names_its_record(routes, operation, mode) -> None:
    receipt = routes.accepted(operation)
    assert wire_valid(receipt, "Operation") == []
    (target,) = receipt["result_refs"]
    assert (target["kind"], target["id"], target["version"]) == ("NormalizeResult", RUN, mode)
    assert receipt["job_id"] == "job-A"
    assert routes.kept() == [(mode, RUN)]
    assert routes.json(f"/{RUN}")["document"] == routes.recorded()


def test_a_preview_leaves_the_effect_unspent_and_is_never_served_as_an_execution(routes) -> None:
    routes.accepted(PREVIEW)
    assert routes.records.effect(None, routes.tenant, "execution", "program-1:native-batch-v2-1") \
        is None  # fmt: skip
    assert routes.json(f"/{RUN}")["state"]["lifecycle"] == "previewed"
    routes.accepted(EXECUTE)
    assert routes.kept() == [("preview", RUN), ("execution", RUN)]
    assert routes.json(f"/{RUN}")["state"]["lifecycle"] == "executed"


@BOTH
def test_the_same_key_answers_the_same_receipt_and_runs_nothing_again(
    routes, operation, mode
) -> None:
    first, if_match, key = routes.command(operation)
    opened = len(routes.mounted.connections)
    again, _, _ = routes.command(operation, key=key, if_match=if_match)
    assert again.status_code == 202
    assert json.loads(again.content)["command_id"] == json.loads(first.content)["command_id"]
    assert len(routes.mounted.connections) == opened
    assert routes.kept() == [(mode, RUN)]


@BOTH
def test_a_fresh_key_for_the_same_request_is_served_the_recorded_run(
    routes, operation, mode
) -> None:
    first = routes.accepted(operation)
    second = routes.accepted(operation)
    assert second["result_refs"] == first["result_refs"]
    assert routes.kept() == [(mode, RUN)]


@BOTH
def test_a_run_served_again_is_read_by_the_use_it_was_served_under(routes, operation, mode) -> None:
    routes.accepted(operation)
    body = routes.request
    body["execution_request"]["current_policy_binding"]["f1_evaluation"]["id"] = "renewed-use"
    routes.world.use.denied.add("semantic-execution-use")
    (named,) = routes.accepted(operation, refingerprinted(body))["result_refs"]
    assert routes.json(f"/{RUN}")["state"]["ref"] == named
    assert len(routes.json(f"/{RUN}/history")["items"]) == 1  # one record, served twice


def _whole(routes) -> None:
    """Nothing left unmapped and no abstention: the program states an equivalence everywhere."""
    world, status = routes.world, routes.world.chain.ref("predicate.source_permit_status")
    world.program(lambda b: b.update(unmapped_selectors=[]), "mapping-proposal-1")
    world.program(
        lambda b: b["mapping_edges"][0].update(
            target_predicate_ref=status, relation="equivalent_in_scope"
        )
    )
    routes.mounted.admit(refingerprinted(world.request))


def _all_withheld(routes) -> None:
    ids = routes.world.execution["observation_ids"]
    routes.world.facts.outside |= set(ids)


@BOTH
@pytest.mark.parametrize(
    ("change", "status", "state"),
    [
        (_whole, "success", "succeeded"),
        (lambda routes: None, "partial", "partial"),
        (_all_withheld, "blocked", "blocked"),
    ],
    ids=["whole", "as-it-is", "all-withheld"],
)
def test_a_receipt_says_what_came_of_the_run(
    routes, operation, mode, change, status, state
) -> None:
    change(routes)
    receipt = routes.accepted(operation)
    assert wire_valid(receipt, "Operation") == []
    result = routes.recorded()
    batch = result["emission_batch"]
    assert (batch["status"], receipt["state"], receipt["producer_state"]) == (status, state, state)
    assert (receipt["progress"]["completed"], receipt["progress"]["total"]) == (
        batch["processed_observations"], result["input_count"],
    )  # fmt: skip
    assert (receipt["progress"]["completed"] == 0) == (state == "blocked")


def test_each_state_of_a_batch_has_its_word_in_a_receipt() -> None:
    """Exactly C202's four; the shared receipt has a word for each."""
    batch: Any = schema_registry().lookup_uri(C202.uri, "/$defs/EmissionBatch").body()
    states = batch["properties"]["status"]["enum"]
    words = {s: producer_state({"emission_batch": {"status": s}}) for s in states}
    assert {s: presentation_state(w) for s, w in words.items()} == {
        "success": "succeeded", "partial": "partial", "quarantined": "blocked",
        "blocked": "blocked",
    }  # fmt: skip


def test_a_key_used_for_another_body_conflicts(routes) -> None:
    _, if_match, key = routes.command(PREVIEW)
    body = another_run(routes.request, "another")
    response, _, _ = routes.command(PREVIEW, body, key=key, if_match=if_match)
    assert response.status_code == 409


def test_an_effect_recorded_for_another_request_conflicts(routes) -> None:
    routes.accepted(EXECUTE)
    body = routes.request
    body["run_id"] = "another"
    routes.mounted.admit(refingerprinted(body))
    response, _, _ = routes.command(EXECUTE, body)
    assert routes.problem(response) == (409, "conflict")
    assert routes.kept() == [("execution", RUN)]


def test_a_run_id_names_one_request(routes) -> None:
    routes.accepted(PREVIEW)
    body = routes.mounted.admit(another_run(routes.request, RUN))
    response, _, _ = routes.command(PREVIEW, body)
    assert routes.problem(response) == (409, "conflict")
    assert json.loads(response.content)["field_errors"] == [
        {"pointer": "/input/run_id", "code": "run_id_used"}
    ]


# --- admission -----------------------------------------------------------------------------------


@BOTH
def test_a_command_needs_its_admission(routes, operation, mode) -> None:
    session, _ = routes.sessions["author"]
    sent = {"context": context_body(routes.tenant), "input": routes.request}
    missing = session.post(PATHS[operation], sent, HTTP_IDEMPOTENCY_KEY="k")
    assert routes.problem(missing)[0] == 428
    wrong, _, _ = routes.command(operation, if_match='"no-such-admission"')
    assert routes.problem(wrong)[0] == 412
    assert routes.kept() == []


def test_an_admission_of_one_command_admits_no_other(routes) -> None:
    response, _, _ = routes.command(EXECUTE, if_match=routes.admission(PREVIEW))
    assert routes.problem(response)[0] == 412
    assert routes.kept() == []


@pytest.mark.parametrize(
    ("guard", "status"),
    [
        ({"expected_policy_epoch": "4"}, 412),
        ({"expected_control_generation": 1}, 412),
        ({"budget_root_id": "another-root"}, 422),
    ],
)
def test_a_guard_that_is_not_current_runs_nothing(routes, guard, status) -> None:
    response, _, _ = routes.command(EXECUTE, **guard)
    assert response.status_code == status
    assert routes.mounted.connections == []


@pytest.mark.parametrize(
    ("removed", "operation"),
    [("engine.knowledge.preview", PREVIEW), ("engine.meaning.execute", EXECUTE)],
)
def test_each_command_needs_its_own_permission(routes, removed, operation) -> None:
    if_match = routes.admission(operation)
    routes.provider.removed = frozenset({removed})
    response, _, _ = routes.command(operation, if_match=if_match)
    assert response.status_code == 403
    assert routes.mounted.connections == []


def test_the_request_must_name_the_guards_own_root(routes) -> None:
    body = routes.request
    body["root_budget_id"] = body["execution_request"]["budget_root_id"] = "another-root"
    response, _, _ = routes.command(EXECUTE, refingerprinted(body))
    assert routes.problem(response) == (422, "invalid_semantics")
    assert json.loads(response.content)["field_errors"][0]["code"] == "budget_root_differs"
    assert routes.mounted.connections == []


@pytest.mark.parametrize("member", ["run_id", "job_id"])
def test_an_identifier_no_reference_could_name_is_refused_before_it_runs(routes, member) -> None:
    body = routes.request
    body[member] = "x" * 257
    response, _, _ = routes.command(EXECUTE, refingerprinted(body))
    assert json.loads(response.content)["field_errors"] == [
        {"pointer": f"/input/{member}", "code": "identifier_too_long"}
    ]
    assert routes.mounted.connections == []


@BOTH
@pytest.mark.parametrize("name", ["a/b", "a.b", "run 1", "caf\u00e9", "run\n", "preview"])
def test_a_run_nobody_could_read_is_refused_before_it_runs(routes, operation, mode, name) -> None:
    """Its result would be named by a receipt and served by no route."""
    body = routes.mounted.admit(another_run(routes.request, name))
    response, _, _ = routes.command(operation, body)
    assert routes.problem(response) == (422, "invalid_semantics")
    assert json.loads(response.content)["field_errors"] == [
        {"pointer": "/input/run_id", "code": "identifier_not_addressable"}
    ]
    assert routes.mounted.connections == []


def _nul_scope(body) -> None:
    body["base_snapshot"][1]["scope_id"] = "B\x00"


def _nul_effect(body) -> None:
    body["execution_request"]["effect_key"] = "effect\x00"


@pytest.mark.parametrize("change", [_nul_scope, _nul_effect])
def test_a_text_no_store_can_keep_is_refused_before_it_runs(routes, change) -> None:
    body = routes.request
    change(body)
    response, _, _ = routes.command(EXECUTE, refingerprinted(body))
    assert routes.problem(response) == (400, "invalid_request")
    assert routes.mounted.connections == []


def test_the_cut_zero_request_is_schema_only(routes) -> None:
    """D202 schema example 8 is a legal request whose job and records were never registered."""
    body = copy.deepcopy(_d202()["schema_examples"][8]["instance"])
    response, _, _ = routes.command(EXECUTE, body, budget_root_id=ROOT)
    assert routes.problem(response) == (404, "absent")
    assert routes.kept() == []


def test_a_request_the_contract_refuses_is_named_without_running(routes) -> None:
    body = routes.request
    del body["limits"]
    response, _, _ = routes.command(PREVIEW, body)
    assert routes.problem(response) == (400, "invalid_request")
    assert routes.mounted.connections == []


# --- the job, the head and the use at the act ----------------------------------------------------


def test_another_tenants_job_is_no_job(routes) -> None:
    theirs, _, _ = routes.command(EXECUTE, who="other")
    body = routes.request
    body["job_id"] = "no-such-job"
    never, _, _ = routes.command(EXECUTE, refingerprinted(body))
    assert routes.problem(theirs) == routes.problem(never) == (404, "absent")
    assert json.loads(theirs.content)["field_errors"] == json.loads(never.content)["field_errors"]
    assert routes.kept() == []


def _moved_head(routes) -> None:
    routes.world.facts.head[0] = ("A", 2)


def _cancelled(routes) -> None:
    routes.world.jobs.generation = 4


def _reclaimed(routes) -> None:
    routes.world.jobs.fence = 2


def _admitted_for_another(routes) -> None:
    routes.world.jobs.payload_digest = "0" * 64


@BOTH
@pytest.mark.parametrize("change", [_moved_head, _cancelled, _reclaimed, _admitted_for_another])
def test_what_changed_since_the_job_was_claimed_conflicts(routes, change, operation, mode) -> None:
    change(routes)
    response, _, _ = routes.command(operation)
    assert routes.problem(response) == (409, "conflict")
    assert routes.kept() == []


def test_a_replay_is_judged_under_the_current_job_and_use(routes) -> None:
    routes.accepted(EXECUTE)
    routes.world.use.denied.add("semantic-execution-use")
    response, _, _ = routes.command(EXECUTE)
    assert routes.problem(response) == (403, "forbidden")


def test_a_repeated_key_is_judged_under_the_current_grant_and_tells_no_result(routes) -> None:
    """The receipt names the caller's own run and never carries its result; the result itself is
    read under the use that stands now."""
    first, if_match, key = routes.command(EXECUTE)
    routes.world.use.denied.add("semantic-execution-use")
    again, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert again.content == first.content
    assert b"emission_batch" not in again.content
    assert routes.get(f"/{RUN}").status_code == 404
    routes.provider.removed = frozenset({"engine.meaning.execute"})
    refused_now, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert refused_now.status_code == 403


def test_a_use_nobody_can_judge_is_unknown_authority(routes) -> None:
    routes.world.use.unknown.add("semantic-execution-use")
    response, _, _ = routes.command(PREVIEW)
    assert routes.problem(response) == (503, "current_authority_unknown")
    assert routes.kept() == []


def test_a_grant_without_a_tenant_runs_nothing(routes) -> None:
    with pytest.raises(CommandRefusal) as told:
        routes.owner.read("res_c01_1", _platform_grant(routes), "", {})
    assert (told.value.status, told.value.guard) == (403, "platform_scope_required")
    assert routes.mounted.connections == []


def _platform_grant(routes):
    context = routes.sessions["author"][1]
    routes.provider.platform = True
    return routes.provider.current(context, "synthetic", "native normalization", routes.mount.now())


# --- the transaction -----------------------------------------------------------------------------


def test_an_act_is_one_read_committed_transaction_of_the_callers_tenant(routes) -> None:
    routes.accepted(EXECUTE)
    (conn,) = routes.mounted.connections
    assert conn.settings[0] == "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
    assert conn.settings[2] == "SELECT set_config('lock_timeout', '5s', true)"
    assert conn.settings[1].endswith(f"'app.tenant_id', %s, true) {routes.tenant}")
    assert conn.ended == ["commit", "rollback", "close"]


def test_a_refused_act_commits_nothing(routes) -> None:
    _moved_head(routes)
    routes.command(EXECUTE)
    (conn,) = routes.mounted.connections
    assert conn.ended == ["rollback", "close"]


@pytest.mark.parametrize("kept", [True, False])
def test_a_lost_commit_answer_is_unknown_until_the_request_is_sent_again(routes, kept) -> None:
    """Whether or not the commit happened, the same request ends in exactly one recorded run."""
    routes.mounted.commits = [(psycopg.OperationalError("synthetic: connection lost"), kept)]
    response, if_match, key = routes.command(EXECUTE)
    assert routes.problem(response) == (503, "outcome_unknown")
    again, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert routes.problem(again) == (503, "outcome_unknown")
    routes.accepted(EXECUTE)
    assert routes.kept() == [("execution", RUN)]


@pytest.mark.parametrize(
    ("error", "breaks", "code"),
    [
        (psycopg.errors.UniqueViolation("synthetic"), False, "dependency_unavailable"),
        (psycopg.errors.UniqueViolation("synthetic"), True, "outcome_unknown"),
        (psycopg.errors.AdminShutdown("synthetic"), False, "outcome_unknown"),
        (psycopg.DatabaseError("synthetic: no SQLSTATE"), False, "outcome_unknown"),
    ],
    ids=["refused", "broken", "operator", "no-answer"],
)
def test_only_the_servers_own_refusal_of_a_commit_is_definite(routes, error, breaks, code) -> None:
    routes.mounted.commits = [(error, False)]
    routes.mounted.breaks = breaks
    response, _, _ = routes.command(EXECUTE)
    assert routes.problem(response) == (503, code)


def test_a_serialization_failure_runs_the_transaction_again(routes) -> None:
    failed = (psycopg.errors.SerializationFailure("synthetic"), False)
    routes.mounted.commits = [failed, failed]
    routes.accepted(EXECUTE)
    assert len(routes.mounted.connections) == 3
    assert routes.kept() == [("execution", RUN)]


def test_serialization_failures_end_in_a_refusal_that_recorded_nothing(routes) -> None:
    failed = (psycopg.errors.DeadlockDetected("synthetic"), False)
    routes.mounted.commits = [failed] * 3
    response, if_match, key = routes.command(EXECUTE)
    assert routes.problem(response) == (503, "dependency_unavailable")
    assert len(routes.mounted.connections) == 3
    again, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert again.status_code == 202  # the key was released: nothing had happened


def test_a_database_that_does_not_answer_is_unavailable(routes) -> None:
    routes.mounted.refuses_connections = True
    response, _, _ = routes.command(EXECUTE)
    assert routes.problem(response) == (503, "dependency_unavailable")
    assert routes.mounted.connections[0].ended == ["rollback", "close"]
    assert routes.problem(routes.get()) == (503, "dependency_unavailable")


def test_a_job_owner_that_fails_before_anything_was_sent_is_a_definite_refusal(routes) -> None:
    routes.world.jobs.fails.add("scope_of")
    response, if_match, key = routes.command(EXECUTE)
    assert routes.problem(response) == (503, "dependency_unavailable")
    routes.world.jobs.fails.clear()
    again, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert again.status_code == 202


def test_a_failure_before_the_commit_recorded_nothing_and_releases_the_key(routes) -> None:
    routes.records.fails.add("keep")
    response, if_match, key = routes.command(EXECUTE)
    assert routes.problem(response) == (503, "current_authority_unknown")
    routes.records.fails.clear()
    again, _, _ = routes.command(EXECUTE, key=key, if_match=if_match)
    assert again.status_code == 202
    assert routes.kept() == [("execution", RUN)]


# --- how a refusal is stated ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "code", "status"),
    [
        ("absent", "job_absent", 404),
        ("conflict", "run_id_used", 409),
        ("exhausted", "run_timeout", 429),
        ("forbidden", "use_denied", 403),
        ("invalid", "inference_in_future", 422),
        ("invalid", "request_malformed", 400),
        ("stale", "knowledge_head_differs", 409),
        ("stale", "policy_epoch_changed", 412),
        ("stale", "control_generation_changed", 412),
        ("unavailable", "current_use_unknown", 503),
        ("unavailable", "mode_unavailable", 503),
    ],
)
def test_each_kind_of_refusal_has_its_status(kind, code, status) -> None:
    assert refused(NormalizationRefusal(kind, code, "/")).status == status


def test_a_refusal_names_only_what_the_caller_sent(routes) -> None:
    """A pointer below the request, and what an owner appended to a reason, may name a record the
    caller did not: neither is repeated."""
    request = routes.request
    secret = "observation-of-someone-else"
    told = refused(
        NormalizationRefusal(
            "stale", f"evaluation_against:{secret}",
            f"/execution_request/observation_ids/{secret}",
        ), request,
    )  # fmt: skip
    (named,) = told.field_errors
    assert (named.pointer, named.code) == (
        "/input/execution_request/observation_ids", "evaluation_against",
    )  # fmt: skip
    assert secret not in str(told)
