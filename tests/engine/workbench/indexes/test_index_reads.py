"""The three index reads and the components of a generation: all six kinds always, why one cannot
be built, and the same answer whatever an index holds of the assertions."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import BUILT, INDEXES, UNBUILT
from engine.workbench.commands import CommandRefusal
from engine.workbench.indexes import READS
from engine.workbench.indexes import owner as indexes_owner
from engine.workbench.indexes.projection import ALWAYS, unbuilt
from engine.workbench.runtime import Runtime
from tests.support.index_routes import GENERATIONS
from tests.support.index_routes import INDEXES as PATH

from .support import REBUILD, VALIDATE, wire_valid

MADE = sorted(i for i, kind in INDEXES.items() if kind in BUILT)
DISABLED = sorted(i for i, kind in INDEXES.items() if kind in UNBUILT)


def actions(found: Any) -> dict[str, tuple[str, str | None]]:
    return {a["operation_id"]: (a["state"], a["reason_code"]) for a in found["state"]["actions"]}


def test_the_list_has_all_six_kinds_and_says_who_builds_the_rest(routes) -> None:
    page = routes.json()
    assert wire_valid(page, "Wire_arch_c10_1") == []
    states = {row["id"]: row["state"] for row in page["items"]}
    assert states == dict.fromkeys(MADE, "stale") | dict.fromkeys(DISABLED, "disabled")
    assert len(states) == 6 and page["completeness"] == "complete_in_frame"
    assert set(page["omission_codes"]) == {*ALWAYS, *(unbuilt(INDEXES[i]) for i in DISABLED)}
    for kind in UNBUILT:
        assert UNBUILT[kind].owner in unbuilt(kind)


def test_an_index_that_was_never_built_says_so(routes) -> None:
    found = routes.index()
    shown = found["document"]
    assert (found["state"]["lifecycle"], found["state"]["omissions"][0]) == ("stale", "never_built")
    assert shown["generation_ref"]["id"] == "none" and "version" not in shown["generation_ref"]
    assert shown["indexed_vector"] == [{"scope_id": "A", "sequence": 0}]
    assert shown["rebuild_operation_ref"] is None and shown["validation_refs"] == []
    assert actions(found) == {
        REBUILD: ("available", None), VALIDATE: ("blocked", "generation_absent")
    }  # fmt: skip


def test_a_built_index_names_its_generation_receipt_and_rebuild(routes) -> None:
    routes.operated()
    found, (held,) = routes.index(), routes.records.generations
    shown, component = found["document"], held.components[1]
    assert found["state"]["lifecycle"] == "valid" and found["state"]["omissions"] == list(ALWAYS)
    assert shown["generation_ref"]["id"] == held.generation_id
    assert shown["generation_ref"]["digest"] == held.digest
    assert component["kind"] == INDEXES["key"]
    assert [r["id"] for r in shown["validation_refs"]] == [component["validation_receipt"]["id"]]
    assert shown["rebuild_operation_ref"]["id"] == "index-operation:1"
    assert found["state"]["ref"]["version"] == held.generation_id
    assert {link["rel"] for link in found["state"]["links"]} == {"history", "components", "job"}
    routes.operated(VALIDATE)
    checked = routes.index()["document"]["validation_refs"]
    assert [r["id"] for r in checked][1:] == ["index-operation:2"]


def test_an_index_behind_the_last_commit_is_stale_and_a_failed_one_says_why(routes) -> None:
    routes.operated()
    etag = routes.index()["state"]["etag"]
    routes.records.vector = (("A", 2),)
    found = routes.index()
    assert found["state"]["omissions"][0] == "behind_the_last_commit"
    assert found["document"]["state"] == "stale"
    assert found["state"]["etag"] == etag  # a commit elsewhere refuses no command
    routes.operated(VALIDATE, code="components_differ")
    found = routes.index()
    assert (found["document"]["state"], found["state"]["omissions"][0]) == (
        "failed", "components_differ"
    )  # fmt: skip
    assert found["state"]["etag"] != etag


def test_while_an_operation_is_open_no_other_is_offered(routes) -> None:
    routes.send()
    for name in MADE:
        found = routes.index(name)
        assert found["document"]["state"] == "staging"
        assert set(actions(found).values()) == {("blocked", "index_operation_open")}


@pytest.mark.parametrize("name", DISABLED)
def test_an_index_that_nobody_can_build_is_never_valid(routes, name: str) -> None:
    routes.operated()
    found = routes.index(name)
    assert (found["document"]["state"], found["state"]["availability"]) == (
        "disabled", "unavailable"
    )  # fmt: skip
    assert found["document"]["generation_ref"]["id"] == "none"
    assert set(actions(found).values()) == {("blocked", "index_disabled")}
    assert found["state"]["omissions"][0] == unbuilt(INDEXES[name])
    assert routes.json(f"{PATH}/{name}/history")["items"] == []


def test_the_history_says_who_asked_and_what_became_of_it(routes) -> None:
    routes.operated()
    routes.operated(VALIDATE, code="components_differ")
    routes.send()
    page = routes.json(f"{PATH}/key/history")
    assert wire_valid(page, "Wire_arch_c10_3") == []
    assert [(e["sequence"], e["action"]) for e in page["items"]] == [
        (1, "rebuild asked for the key index"), (2, "rebuild completed"),
        (3, "validate asked for the key index"), (4, "validate failed: components_differ"),
        (5, "rebuild asked for the key index"),
    ]  # fmt: skip
    asked, built = page["items"][:2]
    assert (asked["actor_display"], asked["before_ref"]) == ("you", None)
    assert built["before_ref"] is None and built["after_ref"]["version"] == "generation:1"
    assert page["items"][4]["before_ref"]["version"] == "generation:1"
    lineage = routes.json(f"{PATH}/lineage/history")["items"]  # one operation builds them all
    assert [e["sequence"] for e in lineage] == [1, 2, 3, 4, 5]
    only = routes.json(f"{PATH}/key/history?filter_ref=index-operation:2")["items"]
    assert [e["sequence"] for e in only] == [3, 4]


def test_another_principal_in_a_history_is_a_pseudonym(routes) -> None:
    last = routes.records.admitted("rebuild", "key", "principal-of-somebody")
    routes.records.operations.append(last)
    (entry,) = routes.json(f"{PATH}/key/history")["items"]
    assert entry["actor_display"].startswith("principal ")
    assert "somebody" not in json.dumps(entry)


def test_a_history_that_is_cut_off_is_partial(routes, monkeypatch) -> None:
    routes.operated()
    assert routes.json(f"{PATH}/key/history")["completeness"] == "complete_in_frame"
    monkeypatch.setattr(indexes_owner, "OPERATIONS_MAX", 1)
    assert routes.json(f"{PATH}/key/history")["completeness"] == "partial"


def test_the_components_name_every_kind_that_is_missing(routes) -> None:
    routes.operated()
    page = routes.json(f"{GENERATIONS}/generation:1/components")
    assert wire_valid(page, "Wire_arch_c04_7") == []
    assert [c["kind"] for c in page["items"]] == sorted(BUILT)
    assert all(c["required"] for c in page["items"])
    assert {unbuilt(kind) for kind in UNBUILT} <= set(page["omission_codes"])
    only = routes.json(f"{GENERATIONS}/generation:1/components?filter_ref=key_index")["items"]
    assert [c["component_id"] for c in only] == ["key_index"]


def test_no_answer_tells_how_many_assertions_an_index_holds_or_misses(routes) -> None:
    """Two tenants' worth of counts side by side: one body could not be projected in the second.
    Nothing here judges a use either, so an assertion that was withheld since changes no answer."""
    routes.operated()
    (held,) = routes.records.generations
    counts = {"held": 2, "native_only": 0, "unavailable": 0, "not_projected": 0}
    parts = f"{GENERATIONS}/generation:1/components"
    told = []
    for coverage in (counts, counts | {"held": 1, "unavailable": 1}):
        again = replace(held, _body=held.body() | {"coverage": coverage})
        routes.records.generations[:] = [again]
        answers = [routes.json(p) for p in (PATH, f"{PATH}/key", f"{PATH}/key/history", parts)]
        assert "native_only" not in json.dumps(answers)
        told.append(answers)
    assert told[0] == told[1]


def test_pages_continue_and_a_forged_cursor_reads_nothing(routes) -> None:
    first = routes.json(f"{PATH}?limit=4")
    second = routes.json(f"{PATH}?limit=4&cursor={first['next_cursor']}")
    assert [r["id"] for r in (*first["items"], *second["items"])] == sorted(INDEXES)
    assert second["next_cursor"] is None
    opened = len(routes.mounted.connections)
    forged = routes.get(f"{PATH}?limit=4&cursor={first['next_cursor']}x")
    assert routes.problem(forged) == (400, "invalid_request")
    assert len(routes.mounted.connections) == opened


def test_the_list_is_found_by_an_index_or_by_a_generation(routes) -> None:
    routes.operated()
    kept = {only: [r["id"] for r in routes.json(f"{PATH}?filter_ref={only}")["items"]]
            for only in ("key", "generation:1", "nothing")}  # fmt: skip
    assert kept == {"key": ["key"], "generation:1": MADE, "nothing": []}


def test_another_tenants_generation_and_none_are_one_answer(routes) -> None:
    routes.operated()
    answers = set()
    for who, name in (("other", "generation:1"), ("author", "never"), ("other", "never")):
        response = routes.get(f"{GENERATIONS}/{name}/components", who)
        assert routes.problem(response) == (404, "absent")
        body = json.loads(response.content)
        answers.add((body["type"], body["detail"], str(body["field_errors"])))
    assert len(answers) == 1
    theirs = routes.index("key", "other")
    assert (theirs["document"]["state"], theirs["state"]["omissions"][0]) == (
        "stale", "never_built"
    )  # fmt: skip
    assert routes.json(f"{PATH}/key/history", "other")["items"] == []


def test_a_wrong_query_and_a_tenantless_grant_are_refused(routes) -> None:
    for path in (f"{PATH}/key?limit=1", f"{PATH}?filter_ref=%00", f"{PATH}?other=1",
                 f"{GENERATIONS}/%00/components"):  # fmt: skip
        assert routes.problem(routes.get(path)) == (400, "invalid_request")
    for path in (f"{PATH}/keys", f"{PATH}/keys/history"):
        assert routes.problem(routes.get(path)) == (404, "absent")
    context = routes.sessions["author"][1]
    grant = routes.provider.current(context, "synthetic", "reading", routes.mount.now())
    for operation in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(operation, replace(grant, tenant_id=None), "key", {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")


def test_a_read_is_one_snapshot_released_under_one_epoch(routes) -> None:
    routes.mounted.begun.clear()
    routes.index()
    assert routes.mounted.begun == ["REPEATABLE READ, READ ONLY"]
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get()) == (412, "stale_version")


def test_records_that_disagree_or_cannot_be_reached_are_503(routes) -> None:
    routes.records.unreadable = CommitRefusal("generation_records_differ", "unavailable", "secret")
    for path in (PATH, f"{PATH}/key", f"{PATH}/key/history", f"{GENERATIONS}/g/components"):
        response = routes.get(path)
        assert routes.problem(response) == (503, "dependency_unavailable")
        assert b"secret" not in response.content
    routes.mounted.refuses_connections = True
    assert routes.problem(routes.get()) == (503, "current_authority_unknown")


def test_nothing_is_connected_in_the_shipped_runtime(routes) -> None:
    assert Runtime.__dataclass_fields__["indexes"].default is None
    routes.mount.indexes = None
    for path in (PATH, f"{PATH}/key", f"{PATH}/key/history", f"{GENERATIONS}/g/components"):
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")
