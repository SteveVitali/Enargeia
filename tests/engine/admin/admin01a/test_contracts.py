"""The typed E201 contracts and the Problem emitter (AC1 typed interface; oracles)."""

from __future__ import annotations

import pytest

from engine.admin.admin01a import (
    ActionAvailability,
    ContractError,
    Operation,
    ProblemError,
    Progress,
    problem,
    problem_violations,
    ref_from_json,
)
from engine.admin.admin01a.problems import PROBLEM_CODES, FieldError

REF = {"schema_uri": "urn:x", "kind": "component", "id": "c1", "version": "1.0.0",
       "digest": "a" * 64}  # fmt: skip


def test_ref_union_exact() -> None:
    versioned = ref_from_json(REF)
    assert versioned.version == "1.0.0"  # type: ignore[union-attr]
    unversioned = ref_from_json({"schema_uri": "urn:x", "kind": "k", "id": "i"})
    for bad in (
        {},
        dict(REF, extra=1),
        dict(REF, digest="z" * 64),
        {"schema_uri": "u", "kind": "k", "id": "i", "version": "1"},
    ):
        with pytest.raises(ContractError):
            ref_from_json(bad)
    assert unversioned.to_json() == {"schema_uri": "urn:x", "kind": "k", "id": "i"}


def test_progress_roundtrip_and_bounds() -> None:
    p = Progress(completed=2, total=9, unit="items", basis_ref=ref_from_json(REF))
    assert Progress.from_json(p.to_json()) == p
    for bad in (
        {"completed": -1},
        {"completed": 0, "total": -1},
    ):
        with pytest.raises(ContractError):
            Progress(completed=bad["completed"], total=bad.get("total"), unit="u",
                     basis_ref=None)  # fmt: skip
    with pytest.raises(ContractError):
        Progress.from_json({"completed": 0, "total": None, "unit": "u"})


def test_action_availability_closed_state_and_precondition() -> None:
    a = ActionAvailability("op", "blocked", "owner X has not landed", (), "admin", None)
    assert a.state == "blocked"
    assert ActionAvailability.from_json(a.to_json()) == a
    ActionAvailability("op", "available", None, (), "admin", "e201_precondition_read")
    with pytest.raises(ContractError):
        ActionAvailability("op", "unavailable", None, (), "admin", None)
    with pytest.raises(ContractError):
        ActionAvailability("op", "blocked", None, (), "admin", "other_op")


def _operation_json() -> dict:
    return {
        "operation_id": "op1", "command_id": "cmd1", "target_ref": REF, "job_id": None,
        "state": "running", "producer_state": "working",
        "progress": {"completed": 1, "total": 3, "unit": "items", "basis_ref": None},
        "budget_root_id": "bud1", "result_refs": [REF], "failure": None,
        "next_actions": [ActionAvailability("x", "available", None, (), "admin",
                                            None).to_json()],
        "status_url": "/v1/engine/ops/op1", "audit_ref": REF, "etag": "e1",
    }  # fmt: skip


def test_operation_status_document_roundtrip() -> None:
    op = Operation.from_json(_operation_json())
    assert op.state == "running"
    assert Operation.from_json(op.to_json()) == op
    bad = _operation_json()
    bad["state"] = "pending"  # not in the closed state enum
    with pytest.raises(ContractError):
        Operation.from_json(bad)
    bad = _operation_json()
    bad["phantom"] = 1
    with pytest.raises(ContractError):
        Operation.from_json(bad)


def test_problem_emitter_is_schema_closed() -> None:
    p = problem("dependency_unavailable", "owner OPS01 has not landed",
                operation_id="op9")  # fmt: skip
    body = p.to_json()
    assert body["type"] == "urn:enargeia:engine:error"
    assert body["status"] == 503 and body["retryable"] is True
    assert problem_violations(body) == []
    for code in PROBLEM_CODES:
        assert problem_violations(problem(code, "d").to_json()) == []
    with pytest.raises(ProblemError):
        problem("not_a_code", "x")
    with pytest.raises(ProblemError):
        problem("absent", "")
    with pytest.raises(ProblemError):
        problem("absent", "x", status=200)


def test_problem_mutants_fail_conformance() -> None:
    body = problem("forbidden", "denied", field_errors=(FieldError("/a", "required"),))
    good = body.to_json()
    for mutate in (
        lambda b: b.update(type="urn:wrong"),
        lambda b: b.update(status=399),
        lambda b: b.update(code="unknown_code"),
        lambda b: b.pop("detail"),
        lambda b: b.update(extra=1),
        lambda b: b.update(operation_id=""),
        lambda b: b["field_errors"].append({"pointer": "/x"}),
    ):
        candidate = {k: (list(v) if isinstance(v, list) else v) for k, v in good.items()}
        mutate(candidate)
        assert problem_violations(candidate), mutate
