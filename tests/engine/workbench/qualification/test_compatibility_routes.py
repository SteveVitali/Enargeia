"""ARCH-C17 over the shared HTTP handler: empty creation, inspect, history, current rights,
stale/conflict/unknown outcomes and safe retries (OPS04 AC-UI, direct HTTP; the mounted panel is
D-OPS04-8)."""

from __future__ import annotations

import json

import pytest

from engine.workbench.commands import Ref
from tests.engine.workbench.operator_surfaces.support import shape_problems
from tests.engine.workbench.qualification.support import bundle, code, command_target, evaluation

LIST = "/v1/engine/compatibility"


def first(world):
    operation = world.accepted("arch_c17_4", evaluation())
    return operation["target_ref"]


def test_the_shipped_runtime_answers_every_route_with_a_typed_503(unconnected):
    world = unconnected
    for path in (LIST, f"{LIST}/x", f"{LIST}/x/history", "/v1/engine/metrics",
                 "/v1/engine/metrics/x", "/v1/engine/metrics/x/history", "/v1/engine/costs",
                 "/v1/engine/audit"):  # fmt: skip
        response = world.get(path)
        assert response.status_code == 503, (path, response.content)
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "arch_c17_4"))
    assert pre.status_code == 503


def test_an_empty_collection_then_the_first_evaluation_journey(qualification):
    world = qualification
    empty = world.json(LIST)
    assert empty["items"] == [] and empty["completeness"] == "complete_in_frame"
    assert shape_problems(empty, "Wire_arch_c17_1") == []
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "arch_c17_4"))
    assert pre.status_code == 200 and json.loads(pre.content)["target_etag"] is None
    operation = world.accepted("arch_c17_4", evaluation())
    target = operation["target_ref"]
    assert target["kind"] == "CompatibilityEvaluationDraft" and target["version"] == "1"
    listed = world.json(LIST)
    assert shape_problems(listed, "Wire_arch_c17_1") == []
    (item,) = listed["items"]
    assert (
        item["plan"] == evaluation()
        and item["operation"]["operation_id"] == operation["operation_id"]
    )
    one = world.json(f"{LIST}/{target['id']}")
    assert shape_problems(one, "Wire_arch_c17_2") == []
    assert one["state"]["ref"] == target and one["document"] == item
    (action,) = one["state"]["actions"]
    assert (action["operation_id"], action["state"]) == ("arch_c17_4", "available")


def test_cases_are_unexecuted_until_recorded_and_features_eligible_only_when_all_pass(
    qualification,
):
    world = qualification
    target = first(world)
    document = world.json(f"{LIST}/{target['id']}")["document"]
    assert [c["state"] for c in document["cases"]] == ["unexecuted", "unexecuted"]
    assert document["eligible_features"] == [] and document["ineligible_features"] == [
        "engine-cjson/1"
    ]
    evidence = Ref("urn:enargeia:test:1", "Readout", "r1")
    world.cases.results = {"positive-1": ("pass", (evidence,)), "negative-1": ("pass", ())}
    document = world.json(f"{LIST}/{target['id']}")["document"]
    assert document["eligible_features"] == ["engine-cjson/1"]
    assert document["cases"][0]["evidence_refs"] == [evidence.wire()]
    world.cases.results["negative-1"] = ("fail", ())
    assert world.json(f"{LIST}/{target['id']}")["document"]["eligible_features"] == []
    world.cases.results["negative-1"] = ("passed!", ())
    document = world.json(f"{LIST}/{target['id']}")["document"]
    assert document["cases"][1]["state"] == "unknown" and document["eligible_features"] == []
    world.cases.raising = True
    document = world.json(f"{LIST}/{target['id']}")["document"]
    assert {c["state"] for c in document["cases"]} == {"unknown"}


def test_an_evaluation_without_cases_is_never_eligible(qualification):
    world = qualification
    target = world.accepted("arch_c17_4", evaluation(positive_case_refs=[], negative_case_refs=[]))[
        "target_ref"
    ]
    document = world.json(f"{LIST}/{target['id']}")["document"]
    assert document["eligible_features"] == []


def test_a_new_version_needs_the_exact_head_and_history_keeps_both(qualification):
    world = qualification
    target = first(world)
    stale = world.command("arch_c17_4", evaluation(version="2"))
    assert code(stale) == (409, "conflict")
    again = world.command("arch_c17_4", evaluation(expected_previous=target))
    assert code(again) == (409, "conflict")  # the version is already recorded
    second = world.accepted("arch_c17_4", evaluation(version="2", expected_previous=target))
    assert second["target_ref"]["id"] == target["id"]
    history = world.json(f"{LIST}/{target['id']}/history")
    assert shape_problems(history, "Wire_arch_c17_3") == []
    first_entry, second_entry = history["items"]
    assert (first_entry["before_ref"], first_entry["after_ref"]) == (None, target)
    assert second_entry["before_ref"] == target and second_entry["actor_display"] == "you"
    assert world.json(f"{LIST}/{target['id']}")["document"]["plan"]["version"] == "2"


@pytest.mark.parametrize(
    "changes",
    [
        {"activation_allowed": True},
        {"max_elapsed_ms": 0},
        {"format_features": "engine-cjson/1"},
        {"writer_version_ref": {"kind": "Release"}},
        {"name": "x\x00y"},
        {"extra": 1},
    ],
)
def test_an_evaluation_draft_is_closed(qualification, changes):
    assert code(qualification.command("arch_c17_4", evaluation(**changes))) == (
        400, "invalid_request",
    )  # fmt: skip


def test_another_tenants_evaluation_is_absent_and_a_member_sees_no_receipt(qualification):
    world = qualification
    target = first(world)
    assert code(world.get(f"{LIST}/{target['id']}", who="other")) == (404, "absent")
    assert world.json(LIST, who="other")["items"] == []
    # A member of the same tenant reads only its own records (ADR-222 §6): the owner's record
    # is not in its namespace, so it is absent, never an omission naming it.
    listed = world.json(LIST, who="member")
    assert listed["items"] == [] and listed["omission_codes"] == []
    assert code(world.get(f"{LIST}/{target['id']}", who="member")) == (404, "absent")


def test_current_rights_are_checked_on_every_read_and_command(qualification):
    world = qualification
    target = first(world)
    world.provider.holds[world.principal("owner")] = frozenset({"engine.operations.read"})
    one = world.json(f"{LIST}/{target['id']}")
    (action,) = one["state"]["actions"]
    assert (action["state"], action["reason_code"]) == ("disabled", "permission_denied")
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "arch_c17_4"))
    assert pre.status_code == 403
    world.provider.holds[world.principal("owner")] = frozenset()
    assert world.get(f"{LIST}/{target['id']}/history").status_code == 403
    world.provider.holds.clear()
    world.provider.unknown = True
    assert world.get(LIST).status_code == 503


def test_a_stale_admission_is_refused_and_the_same_key_replays_the_same_operation(qualification):
    world = qualification
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "arch_c17_4"))
    etag = json.loads(pre.content)["admission_etag"]
    world.provider.epoch = "6"
    stale = world.command("arch_c17_4", evaluation(), if_match=etag, expected_policy_epoch="6")
    assert stale.status_code == 412, stale.content
    world.provider.epoch = "5"
    pre = session.precondition(command_target(signed.tenant_id, "arch_c17_4"))
    etag = json.loads(pre.content)["admission_etag"]
    once = world.accepted("arch_c17_4", evaluation(), key="retry-1", if_match=etag)
    twice = world.accepted("arch_c17_4", evaluation(), key="retry-1", if_match=etag)
    assert once["operation_id"] == twice["operation_id"]
    assert len(world.json(LIST)["items"]) == 1
    changed = world.command("arch_c17_4", evaluation(version="9"), key="retry-1", if_match=etag)
    assert changed.status_code == 409


def test_a_missing_precondition_is_428(qualification):
    world = qualification
    session, _signed = world.sessions["owner"]
    sent = {"context": {}, "input": evaluation()}
    response = session.post("/v1/engine/compatibility/evaluations", sent,
                            HTTP_IDEMPOTENCY_KEY="k-428")  # fmt: skip
    assert response.status_code == 428


def test_an_unknown_identifier_and_query_are_refused(qualification):
    world = qualification
    assert code(world.get(f"{LIST}/nothing")) == (404, "absent")
    assert world.get(f"{LIST}?limit=0").status_code == 400
    assert world.get(f"{LIST}?sort=name").status_code == 400
    target = first(world)
    assert world.get(f"{LIST}/{target['id']}?cursor=1").status_code == 400


def test_lists_page_by_identifier(qualification):
    world = qualification
    for name in ("a", "b", "c"):
        world.accepted("arch_c17_4", evaluation(name=name))
    page_one = world.json(f"{LIST}?limit=2")
    assert len(page_one["items"]) == 2 and page_one["next_cursor"] is not None
    page_two = world.json(f"{LIST}?limit=2&cursor={page_one['next_cursor']}")
    assert len(page_two["items"]) == 1 and page_two["next_cursor"] is None


def test_the_bundle_and_evaluation_kinds_keep_separate_heads(qualification):
    world = qualification
    first(world)
    world.accepted("arch_c18_6", bundle(name="pg18-runtime"))
    assert len(world.json(LIST)["items"]) == 1


def test_another_tenant_reads_no_history_and_shares_no_head(qualification):
    world = qualification
    target = first(world)
    assert code(world.get(f"{LIST}/{target['id']}/history", who="other")) == (404, "absent")
    theirs = world.accepted("arch_c17_4", evaluation(), who="other")["target_ref"]
    assert theirs["id"] != target["id"]
    assert len(world.json(f"{LIST}/{target['id']}/history")["items"]) == 1


def test_a_command_is_installed_only_with_its_owner_handler_and_owner(qualification):
    world = qualification
    assert all(world.mount.installed(op) for op in ("arch_c17_4", "arch_c18_6"))
    world.mount.qualification = None  # the handler stays registered, its owner is gone
    assert not any(world.mount.installed(op) for op in ("arch_c17_4", "arch_c18_6"))
