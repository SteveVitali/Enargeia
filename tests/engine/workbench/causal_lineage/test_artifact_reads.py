"""The three artifact reads: complete, bounded, paged, and saying nothing of what is withheld."""

from __future__ import annotations

import base64
import json
from typing import Any

import pytest

from engine.schemas import C202
from engine.workbench.causal_lineage import READS, projection
from engine.workbench.commands import CommandRefusal
from engine.workbench.runtime import Runtime
from tests.support.causal_lineage import assertion
from tests.support.lineage_routes import ARTIFACTS, path_id

from .support import wire_valid

ALWAYS = [
    "only_what_this_reader_may_be_told",
    "a_record_only_the_lineage_manifest_names_is_told_only_if_it_is_a_told_assertion",
    "first_200_records_it_rests_on",
]


def names(page: Any) -> list[str]:
    return [item["state"]["ref"]["id"] for item in page["items"]]


def test_the_list_says_what_it_covers_and_leads_to_each_artifact(routes) -> None:
    page = routes.json()
    assert wire_valid(page, "Wire_res_c10_1") == []
    assert names(page) == ["e", "d", "c", "b", "a"]
    assert page["completeness"] == "complete_in_frame"
    assert page["omission_codes"] == sorted(["latest_1000_accepted_assertions", *ALWAYS])
    for item in page["items"]:
        (own, history) = item["state"]["links"]
        found = routes.json(f"{ARTIFACTS}/{own['resource_id']}")
        assert found["document"]["state"]["ref"] == item["state"]["ref"]
        assert routes.get(f"{ARTIFACTS}/{history['resource_id']}/history").status_code == 200


def test_an_inspection_names_what_the_assertion_rests_on(routes) -> None:
    found = routes.json(f"{ARTIFACTS}/{path_id('b')}")
    assert wire_valid(found, "Wire_res_c10_2") == []
    shown, state = found["document"], found["state"]
    assert shown["state"] == state
    assert (state["lifecycle"], state["availability"]) == ("accepted", "partial")
    assert state["omissions"] == ALWAYS
    assert {a["operation_id"]: a["state"] for a in state["actions"]} == {
        "res_c10_4": "available", "res_c10_5": "available"}  # fmt: skip
    cut, *related = shown["related_refs"]
    assert (cut["kind"], cut["id"]) == ("CommitGroupReceipt", "receipt:group-b")
    uris = {r["kind"]: r["schema_uri"] for r in related}
    assert uris["ActivationBinding"] == C202.uri
    assert uris["UseEvaluation"] == "urn:enargeia:schema:F1:1.0.0"
    assert [r["id"] for r in related if r["kind"] == "AssertionVersion"] == ["a"]
    evidence = shown["evidence_refs"]
    assert {r["kind"] for r in evidence} == {"NativeObservationV2"}
    assert "observation-b" in {r["id"] for r in evidence}
    assert shown["progress"]["total"] is None
    assert shown["progress"]["completed"] == len(related) + len(evidence)


def test_a_document_names_at_most_what_its_wire_holds(routes, monkeypatch) -> None:
    whole = routes.document("b")
    monkeypatch.setattr(projection, "NAMED_MAX", 3)
    short = routes.document("b")
    assert whole["progress"]["completed"] > 3 == short["progress"]["completed"]
    assert len(short["related_refs"]) - 1 + len(short["evidence_refs"]) == 3


def test_the_history_has_the_acceptance_and_the_closing(routes) -> None:
    routes.mounted.accept("gone", closed="superseded")
    page = routes.json(f"{ARTIFACTS}/{path_id('gone')}/history")
    assert wire_valid(page, "Wire_res_c10_3") == []
    first, last = page["items"]
    assert (first["action"], first["before_ref"]) == ("assertion accepted", None)
    assert (last["action"], last["after_ref"]) == ("assertion closed: superseded", None)
    assert first["after_ref"] == last["before_ref"] and first["at"] < last["at"]
    assert routes.document("gone")["state"]["lifecycle"] == "closed"
    only = routes.json(f"{ARTIFACTS}/{path_id('gone')}/history?filter_ref=observation-gone")
    assert [e["sequence"] for e in only["items"]] == [0]


def test_a_new_tenant_has_a_complete_and_empty_collection(routes) -> None:
    page = routes.json(who="other")
    assert (page["items"], page["completeness"]) == ([], "complete_in_frame")


def test_pages_continue_and_reset(routes) -> None:
    first = routes.json(f"{ARTIFACTS}?limit=2")
    second = routes.json(f"{ARTIFACTS}?limit=2&cursor={first['next_cursor']}")
    assert names(first) + names(second) == ["e", "d", "c", "b"]
    routes.mounted.accept("f")
    moved = routes.get(f"{ARTIFACTS}?limit=2&cursor={first['next_cursor']}")
    assert routes.problem(moved) == (410, "expired")
    routes.mounted.begun.clear()
    other = routes.get(f"{ARTIFACTS}?limit=2&cursor={first['next_cursor']}x")
    assert routes.problem(other) == (400, "invalid_request")
    assert routes.mounted.begun == []  # refused before anything is read


def test_the_filter_finds_an_assertion_its_group_and_its_subject(routes) -> None:
    subject = routes.records.held[0].body["subject"]["id"]
    assert names(routes.json(f"{ARTIFACTS}?filter_ref=b")) == ["b"]
    assert names(routes.json(f"{ARTIFACTS}?filter_ref=group-c")) == ["c"]
    assert len(names(routes.json(f"{ARTIFACTS}?filter_ref={subject}"))) == 5
    assert names(routes.json(f"{ARTIFACTS}?filter_ref=nothing")) == []


def test_withheld_another_tenants_malformed_and_unknown_are_one_404(routes) -> None:
    routes.records.accept("theirs", tenant="t2")
    routes.world.use.denied.add("use-a")
    named = [path_id(n) for n in ("a", "theirs", "never")] + ["x", "AAAA", "x" * 257]
    bodies = set()
    for identifier in named:
        for part in ("", "/history"):
            response = routes.get(f"{ARTIFACTS}/{identifier}{part}")
            assert routes.problem(response) == (404, "absent")
            body = json.loads(response.content)
            assert identifier not in response.content.decode() or identifier == "x"
            bodies.add((body["type"], body["detail"], str(body["field_errors"])))
    assert len(bodies) == 1
    assert routes.problem(routes.get(f"{ARTIFACTS}/{path_id('b')}", "other")) == (404, "absent")


def test_an_identifier_is_read_only_as_it_is_written(routes) -> None:
    exact = path_id("b")
    assert routes.get(f"{ARTIFACTS}/{exact}").status_code == 200
    spelled = [b'["AssertionVersion", "b", "1"]', b'["ActivationBinding","b","1"]']
    encoded = [base64.urlsafe_b64encode(one).decode().rstrip("=") for one in spelled]
    for other in (exact + "A", exact[:-1], exact.swapcase(), *encoded):
        assert routes.problem(routes.get(f"{ARTIFACTS}/{other}")) == (404, "absent")


@pytest.mark.parametrize("kind", ["ContentManifest", "AssertionVersion"])
def test_a_name_whose_exact_spelling_no_path_could_carry_names_nothing(routes, kind) -> None:
    """It is short as it is written here, and the codec would write it longer than any path."""
    written = f'["{kind}","' + "\\n" * 80 + '","1"]'
    identifier = base64.urlsafe_b64encode(written.encode()).decode().rstrip("=")
    assert len(identifier) <= 256
    for part in ("", "/history"):
        found = routes.problem(routes.get(f"{ARTIFACTS}/{identifier}{part}"))
        assert found == (404, "absent")


def test_every_read_with_a_withheld_record_equals_the_one_without_it(routes) -> None:
    """Below the stated bounds: list, inspections and histories, whole bodies."""

    def everything() -> list[Any]:
        found = [routes.json()]
        for name in ("a", "b", "last"):
            path = f"{ARTIFACTS}/{path_id(name)}"
            found += [routes.json(path), routes.json(f"{path}/history")]
        return found

    routes.mounted.accept("last", assertion("a"))
    before = everything()
    held = routes.records.held.pop()
    routes.mounted.accept("hidden", assertion("a"), scope="Z")
    routes.world.use.denied.add("use-hidden")
    routes.mounted.accept("last", assertion("a"), assertion("hidden"))
    assert held.row == routes.records.held[-1].row
    assert everything() == before


def test_what_cannot_be_read_makes_the_list_unknown_and_the_artifact_503(routes) -> None:
    routes.records.unreadable.add("group-c")
    page = routes.json()
    assert "c" not in names(page) and page["completeness"] == "unknown"
    assert "artifact_unknown" in page["omission_codes"]
    response = routes.get(f"{ARTIFACTS}/{path_id('c')}")
    assert routes.problem(response) == (503, "current_authority_unknown")
    assert b"accepted_index_differs" not in response.content
    routes.records.unreadable.clear()
    routes.world.use.unknown.add("use-c")
    page = routes.json()
    assert page["completeness"] == "unknown" and "current_use_unknown" in page["omission_codes"]


def test_a_use_that_ends_between_the_two_judgements_is_not_told(routes) -> None:
    def ends(transaction: int) -> None:
        if transaction == 2:
            routes.world.use.denied.add("use-c")

    routes.mounted.begun.clear()
    routes.mounted.at_begin = ends
    page = routes.json()
    assert names(page) == ["e", "d", "b", "a"]
    assert page["completeness"] == "complete_in_frame"
    assert routes.mounted.begun == ["REPEATABLE READ, READ ONLY", "READ COMMITTED"]
    routes.world.use.denied.clear()
    routes.mounted.begun.clear()
    one = routes.get(f"{ARTIFACTS}/{path_id('c')}")
    assert routes.problem(one) == (404, "absent")


def test_a_policy_epoch_that_moves_during_a_read_releases_nothing(routes) -> None:
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get()) == (412, "stale_version")


def test_a_wrong_query_and_a_tenantless_grant_are_refused(routes) -> None:
    path = f"{ARTIFACTS}/{path_id('a')}"
    assert routes.problem(routes.get(f"{path}?limit=1")) == (400, "invalid_request")
    assert routes.problem(routes.get(f"{ARTIFACTS}?filter_ref=%00")) == (400, "invalid_request")
    assert routes.problem(routes.get(f"{ARTIFACTS}?other=1")) == (400, "invalid_request")
    context = routes.sessions["author"][1]
    routes.provider.platform = True
    grant = routes.provider.current(context, "synthetic", "reading", routes.mount.now())
    for operation in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(operation, grant, path_id("a"), {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")


def test_without_its_permission_a_read_is_refused_and_a_question_is_shown_disabled(routes) -> None:
    routes.provider.removed = frozenset({"engine.knowledge.inspect"})
    actions = routes.document("a")["state"]["actions"]
    assert {a["state"] for a in actions} == {"disabled"}
    routes.provider.removed = frozenset({"engine.knowledge.read"})
    assert routes.get().status_code == 403


def test_a_store_that_cannot_be_reached_is_503(routes) -> None:
    routes.mounted.refuses_connections = True
    assert routes.problem(routes.get()) == (503, "dependency_unavailable")


def test_nothing_is_connected_in_the_shipped_runtime(routes) -> None:
    assert Runtime.__dataclass_fields__["causal_lineage"].default is None
    routes.mount.causal_lineage = None
    for path in ("", f"/{path_id('a')}", f"/{path_id('a')}/history"):
        assert routes.problem(routes.get(ARTIFACTS + path)) == (503, "dependency_unavailable")


@pytest.mark.parametrize("name", ["é" * 40, "a/b?c#d", " ", "a" * 150])
def test_any_stored_identifier_has_one_path_segment(routes, name) -> None:
    identifier = routes.mounted.accept(name)
    assert routes.json(f"{ARTIFACTS}/{identifier}")["state"]["ref"]["id"] == name


def test_one_too_long_for_a_path_is_said_and_never_cut(routes) -> None:
    routes.records.accept("n" * 200, tenant=routes.tenant)
    page = routes.json()
    assert len(page["items"]) == 5 and page["completeness"] == "unknown"
    assert "artifact_unknown" in page["omission_codes"]
