"""``arch_c10_4`` (rebuild) and ``arch_c10_5`` (validate): what a receipt says, what is refused, and
how a lost or repeated command is answered."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.execution import ExecutionRefusal
from engine.schemas import D201
from engine.workbench.indexes import IndexOperationReconciler
from tests.support.canonical_projections import head_ref

from .support import REBUILD, VALIDATE, wire_valid


def test_a_receipt_names_the_job_and_never_says_that_it_was_done(routes) -> None:
    response, _, _ = routes.send()
    receipt = json.loads(response.content)
    assert response.status_code == 202 and wire_valid(receipt, "Operation") == []
    assert (receipt["state"], receipt["producer_state"]) == ("waiting", "ready")
    assert receipt["progress"]["completed"] == 0 and receipt["job_id"] == "index-operation-1"
    assert receipt["target_ref"]["id"] == "key" and "version" not in receipt["target_ref"]
    (plan,) = receipt["result_refs"]  # without the digest: the record holds more than is told
    assert plan["kind"] == "IndexOperationPlan" and not {"version", "digest"} & set(plan)
    (asked,) = routes.records.asked
    assert (asked.action, asked.index, asked.expected) == ("rebuild", "key", None)
    assert asked.root_id == "fixture-root"


def test_a_command_is_for_the_generation_it_was_given(routes) -> None:
    """What the caller saw goes to the admission, whatever the index has by then."""
    routes.operated()
    old = routes.body()
    routes.operated(VALIDATE)
    first = routes.records.generations[0].ref
    assert routes.records.asked[-1].expected == first
    routes.operated()
    assert routes.records.generations[-1].ref != first
    routes.send(body=old)
    assert routes.records.asked[-1].expected == first


def test_the_same_key_records_one_operation(routes) -> None:
    body = routes.body()
    first, if_match, key = routes.send(body=body)
    again, _, _ = routes.send(body=body, key=key, if_match=if_match)
    assert json.loads(first.content)["job_id"] == json.loads(again.content)["job_id"]
    assert len(routes.records.asked) == len(routes.records.operations) == 1
    changed = body | {"basis_refs": [body["target_ref"]]}
    other, _, _ = routes.send(body=changed, key=key, if_match=if_match)
    assert routes.problem(other) == (409, "conflict")


@pytest.mark.parametrize("kept", [True, False])
def test_a_commit_that_did_not_answer_is_an_unknown_outcome(routes, kept: bool) -> None:
    """Nobody says that it failed, and the same key never records a second one. What became of it
    is seen in the history."""
    body = routes.body()
    routes.mounted.commits.append((kept, False))
    first, if_match, key = routes.send(body=body)
    again, _, _ = routes.send(body=body, key=key, if_match=if_match)
    assert [routes.problem(r) for r in (first, again)] == [(503, "outcome_unknown")] * 2
    assert len(routes.records.asked) == 1
    assert len(routes.json("/v1/engine/indexes/key/history")["items"]) == int(kept)


def test_an_admission_of_an_earlier_state_is_stale(routes) -> None:
    admitted = json.loads(routes.admission(REBUILD).content)["admission_etag"]
    body = routes.body()
    routes.operated()
    response, _, _ = routes.send(body=body, if_match=admitted)
    assert routes.problem(response) == (412, "stale_version")
    assert len(routes.records.asked) == 1


WRONG = {
    "another index": (lambda b: b | {"target_ref": b["target_ref"] | {"id": "lineage"}},
                      "/input/target_ref"),
    "another kind": (lambda b: b | {"target_ref": b["target_ref"] | {"kind": "Generation"}},
                     "/input/target_ref"),
    "a checkpoint": (lambda b: b | {"checkpoint_ref": b["target_ref"]}, "/input/checkpoint_ref"),
    "a basis": (lambda b: b | {"basis_refs": [b["target_ref"]]}, "/input/basis_refs"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG)
def test_what_the_command_has_no_use_for_is_refused(routes, case: str) -> None:
    change, pointer = WRONG[case]
    response, _, _ = routes.send(body=change(routes.body()))
    assert routes.problem(response) == (422, "invalid_semantics")
    assert [e["pointer"] for e in json.loads(response.content)["field_errors"]] == [pointer]
    assert routes.records.asked == []


def test_a_rebuild_names_the_release_that_gives_way_and_a_validation_names_none(routes) -> None:
    """The rows that a served release rests on are kept unless the caller names it (ADR-323 §3)."""
    named = {"schema_uri": D201.uri, "kind": "EngineReleaseManifest", "id": "release-1"}
    release = named | {"version": "1", "digest": "d" * 64}
    for bases in ([release, release], [release | {"kind": "GenerationManifest"}], [named]):
        response, _, _ = routes.send(body=routes.body(basis_refs=bases))
        assert routes.problem(response) == (422, "invalid_semantics")
    response, _, _ = routes.send(VALIDATE, body=routes.body(basis_refs=[release]))
    assert routes.problem(response) == (422, "invalid_semantics")
    assert routes.records.asked == []
    response, _, _ = routes.send(body=routes.body(basis_refs=[release]))
    assert response.status_code == 202 and routes.records.asked[-1].yields == head_ref("release-1")
    routes.records.finish("release_rests_on_rows")
    routes.send()
    assert routes.records.asked[-1].yields is None
    found = routes.json("/v1/engine/indexes/key/history")
    # that a release is served is not said here: the reader may not be told of it
    assert "rebuild failed: refused" in [e["action"] for e in found["items"]]


def test_an_index_that_nobody_can_build_says_who_is_to(routes) -> None:
    for operation in (REBUILD, VALIDATE):
        response, _, _ = routes.send(operation, "vector")
        assert routes.problem(response) == (503, "dependency_unavailable")
        assert "owner" in json.loads(response.content)["detail"]
    assert routes.records.asked == []
    assert routes.problem(routes.admission(REBUILD, "parquet")) == (404, "absent")


REFUSED = [
    (CommitRefusal("index_operation_open", "conflict", "secret"), 409, "conflict"),
    (CommitRefusal("generation_changed", "stale", "secret"), 412, "stale_version"),
    (CommitRefusal("generation_absent", "invalid", "secret"), 422, "invalid_semantics"),
    (CommitRefusal("budget_root_differs", "conflict", "secret"), 409, "conflict"),
    (CommitRefusal("knowledge_vector_unavailable", "unavailable", "secret"), 503,
     "dependency_unavailable"),
    (ExecutionRefusal("budget_exhausted", "secret"), 429, "budget_exhausted"),
    (ExecutionRefusal("policy_epoch_changed", "secret"), 412, "stale_version"),
    (ExecutionRefusal("control_unavailable", "secret"), 503, "current_authority_unknown"),
]  # fmt: skip


@pytest.mark.parametrize(("error", "status", "code"), REFUSED)
def test_each_refusal_is_its_closed_problem(
    routes, error: Exception, status: int, code: str
) -> None:
    routes.records.refuses = error
    response, _, _ = routes.send()
    assert routes.problem(response) == (status, code)
    assert b"secret" not in response.content
    assert routes.records.operations == []


@pytest.mark.parametrize(
    ("code", "said"),
    [
        ("vector_unbuildable", "Nothing was accepted yet"),
        ("vector_too_wide", "More control scopes"),
    ],
)
def test_too_many_scopes_and_none_are_two_answers(routes, code: str, said: str) -> None:
    routes.records.refuses = CommitRefusal(code, "invalid", "257 scopes")
    response, _, _ = routes.send()
    assert routes.problem(response) == (422, "invalid_semantics")
    detail = json.loads(response.content)["detail"]
    assert detail.startswith(said) and "257" not in detail


@pytest.mark.parametrize(("root", "expected"), [("exhausted", 429), ("absent", 422), (None, 503)])
def test_a_command_needs_a_budget_root(routes, root: Any, expected: int) -> None:
    routes.operated()
    routes.provider.root = root
    for operation in (REBUILD, VALIDATE):
        assert routes.problem(routes.send(operation)[0])[0] == expected
    assert len(routes.records.asked) == 1


def test_a_changed_epoch_or_a_missing_permission_refuses(routes) -> None:
    response, _, _ = routes.send(expected_policy_epoch="4")
    assert routes.problem(response) == (412, "stale_version")
    routes.mounted.no_scope = True
    assert routes.problem(routes.send()[0]) == (503, "current_authority_unknown")
    routes.provider.operations -= {VALIDATE}
    assert routes.problem(routes.admission(VALIDATE)) == (403, "forbidden")
    found = {a["operation_id"]: a["state"] for a in routes.index()["state"]["actions"]}
    assert found == {REBUILD: "available", VALIDATE: "disabled"}
    assert routes.records.asked == []


def test_an_unsure_attempt_is_settled_from_what_was_recorded() -> None:
    """Only a finding gives the reservation back; nobody says what an unreadable one used."""
    job: Any = object()
    for finding in ("absent", "completed", "unknown"):
        handler: Any = SimpleNamespace(recorded=lambda asked, said=finding: said)
        found = IndexOperationReconciler(handler).lookup(job)
        assert found.finding == finding
        assert (found.actual is None) == (finding == "unknown")
