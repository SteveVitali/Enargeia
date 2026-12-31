"""``res_c10_4`` (impact) and ``res_c10_5`` (lineage): how each is admitted, answered, replayed and
recovered, and that no answer says more than its reader may be told."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any

import pytest

from engine.causal_lineage import DOMAINS, Limits
from engine.workbench.commands import (
    CommandRefusal,
    PathParameter,
    Ref,
    command_fingerprint,
    read_body,
)
from tests.support.causal_lineage import assertion
from tests.support.lineage_routes import ARTIFACTS, command_target, context_body, path_id

from .support import IMPACT, LINEAGE, PARTS, ids, wire_valid

REALM = "synthetic"
BOTH = pytest.mark.parametrize("operation", [IMPACT, LINEAGE])


def test_an_impact_names_every_told_assertion_that_rests_on_the_artifact(routes) -> None:
    receipt = routes.answered(IMPACT, "a")
    assert wire_valid(receipt, "Operation") == []
    assert ids(receipt) == ["b", "c", "d"]
    assert receipt["target_ref"] == routes.ref("a")
    assert receipt["result_refs"][0] == routes.ref("b")
    assert (receipt["state"], receipt["job_id"]) == ("partial", None)
    assert receipt["progress"] == {
        "completed": 3, "total": None, "basis_ref": routes.cut(),
        "unit": "accepted assertions told of that rested on it at the cut, others may",
    }  # fmt: skip


def test_an_impact_that_names_nothing_never_says_that_there_is_nothing(routes) -> None:
    receipt = routes.answered(IMPACT, "e")
    assert ids(receipt) == [] and receipt["state"] == "partial"
    assert receipt["progress"]["total"] is None
    connected = routes.world.graph(domains={}).impact(routes.world.conn, routes.tenant,
                                                      [assertion("e")])  # fmt: skip
    assert connected.uncovered == DOMAINS and not connected.none  # why it cannot


def test_a_lineage_names_what_the_artifact_rests_on(routes) -> None:
    question = routes.question("c", "inbound", max_depth=3)
    receipt = routes.answered(LINEAGE, "c", question)
    assert wire_valid(receipt, "Operation") == []
    assert {"a", "b", "observation-c", "observation-a"} <= set(ids(receipt))
    selected = routes.answered(LINEAGE, "c", question | {"edge_kinds": ["selection"]})
    assert {"a", "b"} <= set(ids(selected)) and "observation-c" not in ids(selected)
    both = routes.answered(LINEAGE, "c", question | {"direction": "both"})
    assert {"b", "d"} <= set(ids(both))


@pytest.mark.parametrize("limits", [{"max_depth": 2}, {"max_nodes": 3}, {"max_edges": 3}])
def test_a_lineage_that_does_not_fit_is_refused_and_never_cut(routes, limits) -> None:
    question = routes.question("c", "inbound") | limits
    for direction in ("inbound", "both"):
        response, _, _ = routes.ask(LINEAGE, "c", question | {"direction": direction})
        assert routes.problem(response) == (422, "invalid_semantics")


def test_a_lineage_deeper_than_the_wire_allows_is_asked_by_role_or_higher_up(routes) -> None:
    """E201's ``GraphInput`` goes no deeper than three."""
    response, _, _ = routes.ask(LINEAGE, "d", routes.question("d", "inbound"))
    assert routes.problem(response) == (422, "invalid_semantics")
    selected = routes.question("d", "inbound", edge_kinds=["selection"])
    assert {"a", "b", "c"} <= set(ids(routes.answered(LINEAGE, "d", selected)))


def test_a_question_may_name_a_record_the_artifact_rests_on(routes) -> None:
    activation = next(r for r in routes.document("a")["related_refs"]
                      if r["kind"] == "ActivationBinding")  # fmt: skip
    question = routes.question("a")
    question["root_refs"].append(activation)
    assert set(ids(routes.answered(IMPACT, "a", question))) == {"b", "c", "d", "e"}
    # the document of c names b, which only the manifest states
    question = routes.question("c")
    question["root_refs"].append(routes.ref("b"))
    assert routes.ref("b") in routes.document("c")["related_refs"]
    assert ids(routes.answered(IMPACT, "c", question)) == ["d"]


def test_a_question_stands_at_the_cut_it_names(routes) -> None:
    question = routes.question("a")
    for cut, found in (("a", []), ("b", ["b"]), ("e", ["b", "c", "d"])):
        assert ids(routes.answered(IMPACT, "a", question | {"cut_ref": routes.cut(cut)})) == found


def _digest(ref: dict[str, Any]) -> dict[str, Any]:
    return ref | {"digest": "0" * 63 + "1"}


REFUSED = {
    "impact-inbound": (IMPACT, lambda q: q | {"direction": "inbound"}, 422, "invalid_semantics"),
    "impact-narrowed": (IMPACT, lambda q: q | {"edge_kinds": ["selection"]}, 422,
                        "invalid_semantics"),
    "unknown-kind": (LINEAGE, lambda q: q | {"direction": "inbound", "edge_kinds": ["semantic"]},
                     422, "invalid_semantics"),
    "changed-root-digest": (IMPACT, lambda q: q | {"root_refs": [_digest(q["root_refs"][0])]},
                            422, "invalid_semantics"),
    "another-root": (IMPACT, lambda q: q | {"root_refs": [q["root_refs"][0] | {"id": "e"}]}, 422,
                     "invalid_semantics"),
    "cut-of-another-kind": (IMPACT, lambda q: q | {"cut_ref": q["root_refs"][0]}, 422,
                            "invalid_semantics"),
    "changed-cut-digest": (IMPACT, lambda q: q | {"cut_ref": _digest(q["cut_ref"])}, 404,
                           "absent"),
    "absent-cut": (IMPACT, lambda q: q | {"cut_ref": q["cut_ref"] | {"id": "receipt:x"}}, 404,
                   "absent"),
    "too-few-nodes": (IMPACT, lambda q: q | {"max_nodes": 3}, 422, "invalid_semantics"),
    "too-few-edges": (IMPACT, lambda q: q | {"max_edges": 2}, 422, "invalid_semantics"),
    "too-shallow": (IMPACT, lambda q: q | {"max_depth": 2}, 422, "invalid_semantics"),
    "too-deep": (IMPACT, lambda q: q | {"max_depth": 4}, 400, "invalid_request"),
    "no-root": (IMPACT, lambda q: q | {"root_refs": []}, 400, "invalid_request"),
    "extra-member": (IMPACT, lambda q: q | {"also": 1}, 400, "invalid_request"),
}  # fmt: skip


@pytest.mark.parametrize("case", REFUSED)
def test_a_question_that_cannot_be_answered_whole_is_refused(routes, case) -> None:
    operation, change, status, code = REFUSED[case]
    response, _, _ = routes.ask(operation, "a", change(routes.question("a")))
    assert routes.problem(response) == (status, code)


def test_the_answer_with_a_withheld_record_equals_the_one_without_it(routes) -> None:
    """The whole receipts, but for the names and times each command has of its own."""

    def everything() -> list[Any]:
        found = []
        for name in ("a", "last"):
            for operation, direction in ((IMPACT, "outbound"), (LINEAGE, "both")):
                body = routes.question(name, direction) | {"cut_ref": routes.cut("last")}
                receipt = routes.answered(operation, name, body)
                for own in ("operation_id", "command_id", "status_url", "audit_ref", "etag"):
                    del receipt[own]
                found.append(receipt)
        return found

    routes.mounted.accept("last", assertion("a"))
    before = everything()
    routes.records.held.pop()
    routes.mounted.accept("hidden", assertion("a"), scope="Z")
    routes.world.use.denied.add("use-hidden")
    routes.mounted.accept("last", assertion("a"), assertion("hidden"))
    assert everything() == before


def test_a_cut_that_nobody_can_judge_is_unknown_and_not_absent(routes) -> None:
    question = routes.question("a")
    for uses, expected in (
        (routes.world.use.denied, (404, "absent")),
        (routes.world.use.unknown, (503, "current_authority_unknown")),
    ):
        uses.add("use-e")
        response, _, _ = routes.ask(IMPACT, "a", question)
        assert routes.problem(response) == expected
        uses.clear()


def test_what_rests_on_it_through_a_withheld_one_is_named(routes) -> None:
    question = routes.question("a")
    routes.world.use.denied.add("use-b")
    assert ids(routes.answered(IMPACT, "a", question)) == ["c", "d"]


def test_a_graph_that_was_not_read_whole_answers_the_same_word(routes) -> None:
    question = routes.question("a")
    whole = routes.answered(IMPACT, "a", question)
    routes.world.options["limits"] = Limits(groups=2)
    routes.owner.store.reader = routes.world.reader()
    part = routes.answered(IMPACT, "a", question)
    assert (part["state"], part["progress"]["total"]) == (whole["state"], None)
    assert set(ids(part)) <= set(ids(whole))


# --- admission, replay and recovery -------------------------------------------------------------
@BOTH
def test_the_same_key_answers_the_same_receipt_and_reads_nothing_again(routes, operation) -> None:
    question = routes.question("a")
    first, if_match, key = routes.ask(operation, "a", question)
    opened = len(routes.mounted.connections)
    again, _, _ = routes.ask(operation, "a", question, key=key, if_match=if_match)
    assert again.status_code == 202
    assert json.loads(again.content)["command_id"] == json.loads(first.content)["command_id"]
    assert len(routes.mounted.connections) == opened
    other = question | {"max_nodes": 199}
    changed, _, _ = routes.ask(operation, "a", other, key=key, if_match=if_match)
    assert routes.problem(changed) == (409, "conflict")


@BOTH
def test_an_artifact_that_changed_since_its_admission_is_a_stale_head(routes, operation) -> None:
    question = routes.question("b")
    admitted = json.loads(routes.admission(operation, "b").content)["admission_etag"]
    held = next(h for h in routes.records.held if h.row.identity.assertion_id == "b")
    held.row = replace(held.row, closed_at=9, cause="superseded", ended_at=held.row.accepted_at)
    response, _, _ = routes.ask(operation, "b", question, if_match=admitted)
    assert routes.problem(response) == (412, "stale_version")


@BOTH
def test_a_changed_epoch_generation_or_permission_refuses(routes, operation) -> None:
    question = routes.question("a")
    for guard in ({"expected_policy_epoch": "4"}, {"expected_control_generation": 1}):
        response, _, _ = routes.ask(operation, "a", question, **guard)
        assert routes.problem(response) == (412, "stale_version")
    routes.provider.removed = frozenset({"engine.knowledge.inspect"})
    assert routes.problem(routes.admission(operation, "a")) == (403, "forbidden")


@BOTH
def test_a_withheld_another_tenants_or_unknown_artifact_is_not_admitted(routes, operation) -> None:
    routes.records.accept("theirs", tenant="t2")
    routes.world.use.denied.add("use-a")
    for name in ("a", "theirs", "never"):
        assert routes.problem(routes.admission(operation, name)) == (404, "absent")
    routes.world.use.unknown.add("use-b")
    assert routes.problem(routes.admission(operation, "b")) == (503, "current_authority_unknown")


def test_an_artifact_withdrawn_after_its_admission_is_not_answered(routes) -> None:
    question = routes.question("a")
    admitted = json.loads(routes.admission(IMPACT, "a").content)["admission_etag"]
    routes.world.use.denied.add("use-a")
    response, _, _ = routes.ask(IMPACT, "a", question, if_match=admitted)
    assert routes.problem(response) == (404, "absent")


@BOTH
def test_a_question_without_its_key_or_admission_is_refused(routes, operation) -> None:
    session, context = routes.sessions["author"]
    path = f"{ARTIFACTS}/{path_id('a')}/{PARTS[operation]}"
    body = {"context": {}, "input": {}}
    assert session.post(path, body, HTTP_IF_MATCH='"x"').status_code == 400
    assert session.post(path, body, HTTP_IDEMPOTENCY_KEY="k").status_code in (400, 428)
    assert context.tenant_id == routes.tenant


def test_an_unreachable_store_leaves_no_answer_and_the_lookup_says_so(routes) -> None:
    question = routes.question("a")
    admitted = json.loads(routes.admission(IMPACT, "a").content)["admission_etag"]

    def refuses() -> None:  # the admission's own reads have passed
        if len(routes.mounted.connections) > opened:
            routes.mounted.refuses_connections = True

    opened = len(routes.mounted.connections)
    routes.mounted.before = refuses
    response, _, _ = routes.ask(IMPACT, "a", question, if_match=admitted)
    assert response.status_code == 503
    routes.mounted.before, routes.mounted.refuses_connections = None, False
    assert ids(routes.answered(IMPACT, "a", question)) == ["b", "c", "d"]


@pytest.mark.parametrize(
    ("change", "visibility"),
    [
        (lambda use: None, "available"),
        (lambda use: use.denied.add("use-c"), "restricted"),
        (lambda use: use.unknown.add("use-c"), "unavailable"),
        (lambda use: use.denied.add("use-a"), "restricted"),  # the artifact it is about
        (lambda use: use.unknown.add("use-a"), "unavailable"),
        (lambda use: use.unknown.add("use-b") or use.denied.add("use-c"), "restricted"),
        (lambda use: use.denied.add("use-e"), "available"),  # it is not named
    ],
)
def test_a_lost_answer_is_found_and_judged_again(routes, change, visibility) -> None:
    question = routes.question("a")
    sent, if_match, key = routes.ask(IMPACT, "a", question)
    change(routes.world.use)
    session, context = routes.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": question}
    asked = {
        "target": command_target(IMPACT, "a", context.tenant_id), "idempotency_key": key,
        "request_fingerprint": command_fingerprint(
            principal_id=context.principal_id, tenant_id=context.tenant_id, realm=REALM,
            method="POST", operation_id=IMPACT, if_match=if_match,
            path_parameters=(PathParameter("id", path_id("a")),),
            input_body=read_body(json.dumps(body).encode()).exact,
        ),
    }  # fmt: skip
    found = json.loads(session.lookup(asked).content)
    assert (found["state"], found["result_visibility"]) == ("found", visibility)
    assert found["operation"]["command_id"] == json.loads(sent.content)["command_id"]


def test_a_receipt_that_named_one_without_its_digest_stays_judged_by_its_uses(routes) -> None:
    """c could not be read when it was named, and still cannot: whether it may be told is known."""
    routes.mounted.accept("c", version="2")
    routes.records.unreadable.add("group-c")
    receipt = routes.answered(IMPACT, "a")
    named = next(ref for ref in receipt["result_refs"] if ref["id"] == "c")
    assert "digest" not in named and "version" not in named
    context = routes.sessions["author"][1]
    grant = routes.provider.current(context, REALM, "asking", routes.mount.now())
    refs = tuple(Ref(**{"version": None, "digest": None, **r}) for r in receipt["result_refs"])

    def seen() -> str:
        return routes.owner.result_visibility(grant, IMPACT, refs)

    assert seen() == "available"
    held = [h for h in routes.records.held if h.row.identity.assertion_id == "c"]
    uses = [h.body["current_policy_binding"]["f1_evaluation"] for h in held]
    assert [u["id"] for u in uses] == ["use-c", "use-c"]
    uses[1]["id"] = "use-c2"
    routes.world.use.denied.add("use-c")
    assert seen() == "available"  # another version of it may be told
    routes.world.use.unknown.add("use-c2")
    assert seen() == "unavailable"
    routes.world.use.denied.add("use-c2")
    routes.world.use.unknown.clear()
    assert seen() == "restricted"


def test_a_receipt_is_judged_last_with_the_current_witness(routes) -> None:
    grant = routes.provider.current(
        routes.sessions["author"][1], REALM, "asking", routes.mount.now()
    )
    ref = Ref(**routes.ref("a"))
    routes.world.witness = lambda *a: None
    routes.owner.store.reader = routes.world.reader()
    assert routes.owner.result_visibility(grant, IMPACT, (ref,)) == "unavailable"
    routes.mounted.refuses_connections = True
    assert routes.owner.result_visibility(grant, IMPACT, (ref,)) == "unavailable"
    assert routes.owner.result_visibility(replace(grant, tenant_id=None), IMPACT, ()) == (
        "unavailable")  # fmt: skip


def test_the_owner_answers_no_tenantless_question(routes) -> None:
    grant = routes.provider.current(
        routes.sessions["author"][1], "synthetic", "asking", routes.mount.now()
    )
    with pytest.raises(CommandRefusal, match="platform_scope_required"):
        routes.owner.target_head(IMPACT, (), replace(grant, tenant_id=None))
    assert routes.owner.target_head("res_c10_2", (), grant) is None


def test_a_question_changes_no_record(routes) -> None:
    before = copy.deepcopy([(h.row, h.body, h.stated) for h in routes.records.held])
    routes.answered(IMPACT, "a")
    routes.answered(LINEAGE, "c", routes.question("c", "inbound"))
    assert [(h.row, h.body, h.stated) for h in routes.records.held] == before
    assert not any("commit" in c.ended for c in routes.mounted.connections)
