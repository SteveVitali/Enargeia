"""NEG-RES-C02: what the receipt of a search says, what is refused, and how a repeated or lost
command is answered."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.execution import ExecutionRefusal
from engine.workbench.commands import CommandRefusal
from engine.workbench.resolution_candidates import CandidateRunReconciler
from tests.support.resolution_candidate_routes import CANDIDATES, task

from .support import wire_valid


def test_a_receipt_says_that_the_run_was_recorded_and_not_what_it_found(routes) -> None:
    body = task()
    response, _, _ = routes.send(body)
    receipt = json.loads(response.content)
    assert response.status_code == 202 and wire_valid(receipt, "Operation") == []
    assert (receipt["state"], receipt["producer_state"]) == ("waiting", "ready")
    assert receipt["job_id"] == receipt["target_ref"]["id"] == "candidate-run-1"
    assert receipt["progress"]["completed"] == 0
    (asked,) = routes.records.asked
    assert (asked.body, asked.root_id) == (body, "fixture-root")
    (context,) = routes.records.contexts
    assert (context.tenant_id, context.scope_id) == (routes.tenant, "A")
    assert asked.actor_ref == routes.sessions["author"][1].principal_id
    shown = routes.json(f"{CANDIDATES}/candidate-run-1")["document"]
    assert (shown["pairs"], shown["outcome"]) == ([], "incomplete_search")


def test_the_same_key_records_one_run_and_another_body_none(routes) -> None:
    first, if_match, key = routes.send()
    again, _, _ = routes.send(key=key, if_match=if_match)
    assert json.loads(first.content)["job_id"] == json.loads(again.content)["job_id"]
    other, _, _ = routes.send(task(task_id="another"), key=key, if_match=if_match)
    assert routes.problem(other) == (409, "conflict")
    assert len(routes.records.asked) == len(routes.records.operations) == 1


@pytest.mark.parametrize("kept", [True, False])
def test_a_commit_that_did_not_answer_is_an_unknown_outcome(routes, kept: bool) -> None:
    routes.mounted.commits.append((kept, False))
    first, if_match, key = routes.send()
    again, _, _ = routes.send(key=key, if_match=if_match)
    assert [routes.problem(r) for r in (first, again)] == [(503, "outcome_unknown")] * 2
    assert len(routes.records.asked) == 1
    assert len(routes.json()["items"]) == int(kept)


WRONG = {
    "a shape": (lambda: task() | {"limits": None}, 400, "invalid_request",
                "/input/limits"),
    "a member more": (lambda: task() | {"extra": 1}, 400, "invalid_request", "/input"),
    "a part of valid time": (
        lambda: task(valid_scope=task()["valid_scope"] | {"lower_state": "unknown"}),
        422, "invalid_semantics", "/input/valid_scope"),
    "another root": (lambda: task(root_budget_id="another"), 422, "invalid_semantics",
                     "/input/root_budget_id"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG)
def test_a_task_that_cannot_be_run_is_refused_at_its_place(routes, case: str) -> None:
    made, status, code, pointer = WRONG[case]
    response, _, _ = routes.send(made())
    assert routes.problem(response) == (status, code)
    errors = json.loads(response.content)["field_errors"]
    assert [e["pointer"] for e in errors] == [pointer]
    assert routes.records.operations == []


REFUSED = [
    (CommitRefusal("task_run_open", "conflict"), 409, "conflict"),
    (CommitRefusal("task_already_searched", "conflict"), 409, "conflict"),
    (CommitRefusal("population_absent", "invalid", "/eligible_population_manifest"), 422,
     "invalid_semantics"),
    (CommitRefusal("resolution_policy_not_active", "unavailable", "/policy_ref"), 503,
     "dependency_unavailable"),
    (CommitRefusal("candidate_records_differ", "unavailable", "secret"), 503,
     "dependency_unavailable"),
    (ExecutionRefusal("budget_exhausted", "secret"), 429, "budget_exhausted"),
    (ExecutionRefusal("control_unavailable", "secret"), 503, "current_authority_unknown"),
]  # fmt: skip


@pytest.mark.parametrize(("error", "status", "code"), REFUSED)
def test_each_refusal_is_its_closed_problem(
    routes, error: Exception, status: int, code: str
) -> None:
    routes.records.refuses = error
    response, _, _ = routes.send()
    assert routes.problem(response) == (status, code)
    assert b"secret" not in response.content and routes.records.operations == []


def test_a_grant_without_a_tenant_starts_nothing(routes) -> None:
    """D-OPS03-10. The owner is asked itself."""
    invocation: Any = SimpleNamespace(tenant_id=None)
    with pytest.raises(CommandRefusal) as told:
        routes.owner.search(invocation)
    assert (told.value.status, told.value.guard) == (403, "platform_scope_required")
    assert routes.records.asked == []


@pytest.mark.parametrize(
    ("finding", "counted"), [("completed", True), ("absent", True), ("unknown", False)]
)
def test_a_settled_attempt_is_counted_and_an_unsettled_one_waits(
    finding: str, counted: bool
) -> None:
    handler: Any = SimpleNamespace(recorded=lambda job: finding)
    found = CandidateRunReconciler(handler).lookup(SimpleNamespace())  # type: ignore[arg-type]
    assert found.finding == finding and (found.actual is not None) is counted
