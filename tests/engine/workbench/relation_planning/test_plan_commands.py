"""``res_c07_4`` (create) and ``res_c07_5`` (apply): what a receipt says, what is refused, and how a
lost or repeated command is answered."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal
from engine.evaluation_design import E201
from engine.relation_planning import PlanApplication, Prepared
from engine.semantic_proposals import ProposalRefusal
from engine.workbench.commands import (
    CommandRefusal,
    PathParameter,
    command_fingerprint,
    read_body,
)
from tests.support.relation_plan_routes import PLANS, command_target, context_body
from tests.support.semantic_knowledge import REALM

from .support import APPLY, CREATE, RECEIPT, wire_valid


def test_a_created_plan_has_the_servers_identity_checks_and_decision(routes) -> None:
    response, _, _ = routes.send(CREATE, routes.body())
    receipt = json.loads(response.content)
    assert response.status_code == 202 and wire_valid(receipt, "Operation") == []
    assert receipt["state"] == "succeeded"
    assert receipt["progress"]["unit"] == "relation plan recorded as supported"
    named = receipt["target_ref"]
    document = routes.json(f"{PLANS}/{named['id']}")["document"]
    assert named["id"] != "mine" and receipt["result_refs"] == [named]
    assert document["checks"] != routes.body()["checks"]


def test_a_receipt_says_what_was_decided_and_not_that_it_is_supported(routes) -> None:
    routes.unsure()
    response, _, _ = routes.send(CREATE, routes.body())
    unit = json.loads(response.content)["progress"]["unit"]
    assert unit == "relation plan recorded as abstained"


def test_the_same_key_records_one_plan(routes) -> None:
    first, if_match, key = routes.send(CREATE, routes.body())
    again, _, _ = routes.send(CREATE, routes.body(), key=key, if_match=if_match)
    ids = {json.loads(r.content)["target_ref"]["id"] for r in (first, again)}
    assert len(ids) == 1 and len(routes.json()["items"]) == 1
    other, _, _ = routes.send(CREATE, routes.without_effect(), key=key, if_match=if_match)
    assert routes.problem(other) == (409, "conflict")


def test_a_creation_whose_answer_was_lost_is_never_made_twice(routes, monkeypatch) -> None:
    """The plan was recorded and its answer lost: the key keeps saying that nobody knows, and the
    list shows the one plan. A new command about the same question takes its place."""
    create = routes.owner.plans.create

    def lost(*args: Any, **named: Any) -> None:
        create(*args, **named)
        raise RuntimeError("synthetic")

    monkeypatch.setattr(routes.owner.plans, "create", lost)
    first, if_match, key = routes.send(CREATE, routes.body())
    again, _, _ = routes.send(CREATE, routes.body(), key=key, if_match=if_match)
    assert [routes.problem(r) for r in (first, again)] == [(503, "outcome_unknown")] * 2
    (kept,) = routes.json()["items"]
    monkeypatch.setattr(routes.owner.plans, "create", create)
    later = routes.created()
    standing = {i["artifact"]["id"]: routes.json(f"{PLANS}/{i['artifact']['id']}")["state"]
                for i in routes.json()["items"]}  # fmt: skip
    assert {name: state["lifecycle"] for name, state in standing.items()} == {
        kept["artifact"]["id"]: "superseded", later: "supported"
    }  # fmt: skip


CASES = {
    "another predicate": ({"predicate": {"id": "sites/states_site", "version": "1"}},
                          "/input/predicate"),
    "another cardinality": ({"cardinality": "many_many"}, "/input/cardinality"),
}  # fmt: skip


@pytest.mark.parametrize("case", CASES)
def test_a_plan_outside_its_contract_is_refused_where_it_differs(routes, case: str) -> None:
    change, pointer = CASES[case]
    response, _, _ = routes.send(CREATE, routes.world.body(routes.contract, **change))
    assert routes.problem(response) == (422, "invalid_semantics")
    assert [e["pointer"] for e in json.loads(response.content)["field_errors"]] == [pointer]
    assert routes.json()["items"] == []


def test_what_is_withheld_and_what_nobody_knows_are_one_answer(routes) -> None:
    """Otherwise a caller who names a subject learns whether there is a record of it."""

    def answer() -> tuple[Any, ...]:
        response, _, _ = routes.send(CREATE, routes.body())
        body = json.loads(response.content)
        assert routes.problem(response) == (503, "dependency_unavailable")
        return body["type"], body["detail"], str(body["field_errors"]), body["status"]

    answers = set()
    routes.use.denied.add(routes.facts.uses[0].binding["f1_evaluation"]["id"])
    answers.add(answer())
    routes.use.denied.clear()
    for said in (None, RuntimeError, "facts"):
        routes.world.pairs.answers = lambda said=said: _say(said)
        answers.add(answer())
    assert len(answers) == 1 and routes.json()["items"] == []


def _say(said: Any) -> Any:
    if said is RuntimeError:
        raise RuntimeError("synthetic")
    return said


def test_a_changed_epoch_or_a_missing_permission_refuses_a_creation(routes) -> None:
    response, _, _ = routes.send(CREATE, routes.body(), expected_policy_epoch="4")
    assert routes.problem(response) == (412, "stale_version")
    routes.provider.operations -= {CREATE}
    assert routes.problem(routes.admission(CREATE)) == (403, "forbidden")


@pytest.mark.parametrize(("root", "expected"), [("exhausted", 429), ("absent", 422), (None, 503)])
def test_a_command_needs_a_budget_root(routes, root: Any, expected: int) -> None:
    body = routes.body()
    plan = routes.created(body)
    asked = routes.request(plan)
    routes.provider.root = root
    for operation, sent, target in ((CREATE, body, None), (APPLY, asked, plan)):
        response, _, _ = routes.send(operation, sent, target)
        assert routes.problem(response)[0] == expected
    assert routes.application.asked == []


def test_an_applied_plan_names_the_accepted_group(routes) -> None:
    plan = routes.created()
    response, _, _ = routes.send(APPLY, routes.request(plan), plan)
    receipt = json.loads(response.content)
    assert response.status_code == 202 and wire_valid(receipt, "Operation") == []
    assert receipt["state"] == "succeeded" and receipt["target_ref"]["id"] == plan
    (_, accepted) = receipt["result_refs"]
    assert {m: accepted[m] for m in RECEIPT} == RECEIPT
    (asked,) = routes.application.asked
    assert asked.plan["id"] == plan and asked.reviews == () and len(asked.expected_heads) == 1
    found = routes.json(f"{PLANS}/{plan}")
    assert found["state"]["lifecycle"] == "applied"
    (action, _) = found["state"]["actions"]
    assert action["reason_code"] == "plan_applied"
    history = routes.json(f"{PLANS}/{plan}/history")
    assert wire_valid(history, "Wire_res_c07_3") == []
    assert history["items"][-1]["after_ref"]["id"] == RECEIPT["id"]


def test_the_plan_of_the_path_is_the_one_that_is_applied(routes) -> None:
    plan, other = routes.created(), routes.created(routes.without_effect())
    response, _, _ = routes.send(APPLY, routes.request(other), plan)
    assert routes.problem(response) == (422, "invalid_semantics")
    assert routes.application.asked == []


def _without(name: str) -> Any:
    return lambda body: {k: v for k, v in body.items() if k != name}


MALFORMED = {
    "no heads": lambda body: body | {"expected_heads": []},
    "no impact": _without("impact_ref"),
    "another member": lambda body: body | {"trusted": True},
    "a revision of another type": lambda body: body | {
        "expected_heads": [body["expected_heads"][0] | {"revision": True}]
    },
    "a negative revision": lambda body: body | {
        "expected_heads": [body["expected_heads"][0] | {"revision": -1}]
    },
    "a head without its scope": lambda body: body | {
        "expected_heads": [_without("scope_id")(body["expected_heads"][0])]
    },
    "reviews that are no list": lambda body: body | {"review_refs": {}},
}  # fmt: skip


@pytest.mark.parametrize("case", MALFORMED)
def test_a_malformed_apply_reaches_nobody(routes, case: str) -> None:
    plan = routes.created()
    response, _, _ = routes.send(APPLY, MALFORMED[case](routes.request(plan)), plan)
    assert routes.problem(response) == (400, "invalid_request")
    assert routes.application.asked == []


REFUSED = [
    (ProposalRefusal("unavailable", "impact_ref_unknown", "/impact_ref"), 503,
     "dependency_unavailable"),
    (ProposalRefusal("stale", "plan_no_longer_supported"), 412, "stale_version"),
    (ProposalRefusal("conflict", "plan_being_applied"), 409, "conflict"),
    (CommitRefusal("head_moved", "stale", "the head of scope B"), 412, "stale_version"),
    (CommitRefusal("effect_conflict", "conflict", "secret"), 409, "conflict"),
    (CommitRefusal("current_use_unknown", "unavailable", "secret"), 503,
     "dependency_unavailable"),
    (CommitRefusal("forbidden_writer", "forbidden", "secret"), 403, "forbidden"),
]  # fmt: skip


@pytest.mark.parametrize(("error", "status", "code"), REFUSED)
def test_each_refusal_has_its_problem_and_tells_no_detail(routes, error, status, code) -> None:
    plan = routes.created()
    routes.application.script.append(error)
    response, _, _ = routes.send(APPLY, routes.request(plan), plan)
    assert routes.problem(response) == (status, code)
    assert b"secret" not in response.content and b"scope B" not in response.content
    assert routes.json(f"{PLANS}/{plan}")["state"]["lifecycle"] == "supported"


def test_an_unknown_outcome_is_said_until_an_apply_settles_it(routes) -> None:
    plan = routes.created()
    body = routes.request(plan)
    routes.application.script.append(CommitOutcomeUnknown("synthetic"))
    response, _, _ = routes.send(APPLY, body, plan)
    assert response.status_code == 503
    found = routes.json(f"{PLANS}/{plan}")["state"]
    assert found["lifecycle"] == "outcome_unknown"
    assert [a["state"] for a in found["actions"]] == ["available"] * 2
    response, _, _ = routes.send(APPLY, body, plan)
    assert response.status_code == 202
    assert routes.json(f"{PLANS}/{plan}")["state"]["lifecycle"] == "applied"


class DiesAtCommit:
    """An act whose connection is lost when its COMMIT is sent."""

    def commit(self, conn: Any, *_: Any, **__: Any) -> Any:
        conn.broken = True
        raise CommitOutcomeUnknown("synthetic")


def test_a_lost_commit_is_an_unknown_outcome_and_its_key_is_kept(routes, monkeypatch) -> None:
    """Through the real ``PlanApplication``, whose connection cannot even be ended."""
    plan = routes.created()
    monkeypatch.setattr(type(routes.application), "apply", PlanApplication.apply)
    monkeypatch.setattr(routes.application, "act", DiesAtCommit())
    monkeypatch.setattr(routes.application, "clock", routes.mounted.now)
    nothing: Any = object()
    made = Prepared(nothing, {})
    monkeypatch.setattr(routes.application, "_prepared", lambda *_: made)
    body = routes.request(plan)
    first, if_match, key = routes.send(APPLY, body, plan)
    assert routes.problem(first) == (503, "outcome_unknown")
    assert routes.mounted.connections[-1].closed
    assert routes.json(f"{PLANS}/{plan}")["state"]["lifecycle"] == "outcome_unknown"
    again, _, _ = routes.send(APPLY, body, plan, key=key, if_match=if_match)
    assert routes.problem(again) == (503, "outcome_unknown")

    session, signed = routes.sessions["author"]
    sent = {"context": context_body(signed.tenant_id), "input": body}
    fingerprint = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm=REALM, method="POST",
        operation_id=APPLY, path_parameters=(PathParameter("id", plan),), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    found = session.lookup({
        "target": command_target(APPLY, plan, signed.tenant_id), "idempotency_key": key,
        "request_fingerprint": fingerprint,
    })  # fmt: skip
    assert found.status_code == 200, found.content
    assert json.loads(found.content)["state"] == "unknown"


def test_another_plan_of_an_open_or_accepted_relation_cannot_be_applied(routes) -> None:
    """The view says so, and names no other plan."""
    first = routes.created()
    routes.application.script.append(CommitOutcomeUnknown("synthetic"))
    routes.send(APPLY, routes.request(first), first)
    later = routes.created()

    def said(plan: str) -> tuple[str, str, str | None]:
        found = routes.json(f"{PLANS}/{plan}")
        (action, _) = found["state"]["actions"]
        assert plan == first or first not in json.dumps(found)
        return found["state"]["lifecycle"], action["state"], action["reason_code"]

    assert said(first) == ("outcome_unknown", "available", None)
    assert said(later) == ("supported", "blocked", "relation_unsettled")
    routes.send(APPLY, routes.request(first), first)
    assert said(first) == ("applied", "blocked", "plan_applied")
    assert said(later) == ("supported", "blocked", "relation_already_accepted")


def test_every_reference_is_read_with_its_schema(routes) -> None:
    """The plan's and the activation's are known here; the others are handed on with theirs."""
    plan = routes.created()
    body = routes.request(plan)
    for member in ("plan_ref", "activation_binding_ref"):
        other = body | {member: body[member] | {"schema_uri": "urn:another:schema"}}
        response, _, _ = routes.send(APPLY, other, plan)
        assert routes.problem(response) == (422, "invalid_semantics")
        (error,) = json.loads(response.content)["field_errors"]
        assert error["pointer"] == f"/input/{member}"
    assert routes.application.asked == []
    reviewed = body | {"review_refs": [body["impact_ref"]]}
    routes.send(APPLY, reviewed, plan)
    (asked,) = routes.application.asked
    handed = [ref for refs in asked.evidence().values() for ref in refs]
    assert [ref["schema_uri"] for ref in handed] == [E201] * 3


def test_a_plan_that_was_superseded_since_its_admission_is_a_stale_head(routes) -> None:
    plan = routes.created()
    body = routes.request(plan)
    admitted = json.loads(routes.admission(APPLY, plan).content)["admission_etag"]
    routes.created()
    response, _, _ = routes.send(APPLY, body, plan, if_match=admitted)
    assert routes.problem(response) == (412, "stale_version")
    assert routes.application.asked == []


def test_a_plan_that_may_not_be_told_is_not_admitted(routes) -> None:
    plan = routes.created()
    use = routes.facts.uses[0].binding["f1_evaluation"]["id"]
    assert routes.problem(routes.admission(APPLY, "never")) == (404, "absent")
    assert routes.problem(routes.admission(APPLY, plan, "other")) == (404, "absent")
    routes.use.denied.add(use)
    assert routes.problem(routes.admission(APPLY, plan)) == (404, "absent")
    routes.use.denied.clear()
    routes.use.unknown.add(use)
    assert routes.problem(routes.admission(APPLY, plan)) == (503, "current_authority_unknown")


def test_an_unreachable_store_records_no_plan(routes) -> None:
    admitted = json.loads(routes.admission(CREATE).content)["admission_etag"]
    routes.mounted.refuses_connections = True
    response, _, _ = routes.send(CREATE, routes.body(), if_match=admitted)
    assert routes.problem(response) == (503, "dependency_unavailable")
    routes.mounted.refuses_connections = False
    assert routes.json()["items"] == []


def test_no_plan_is_recorded_for_a_grant_without_a_tenant(routes) -> None:
    grant = routes.provider.current(
        routes.sessions["author"][1], "synthetic", "asking", routes.now()
    )
    with pytest.raises(CommandRefusal, match="platform_scope_required"):
        routes.owner.target_head(APPLY, (), replace(grant, tenant_id=None))
    assert routes.owner.target_head(CREATE, (), grant) is None
