"""``res_c08_1`` to ``res_c08_4``: what accepted assertions say together is told as they stand now.
An answer says when something is missing, and never what."""

from __future__ import annotations

import json
from dataclasses import replace

import psycopg
import pytest

from engine.reconciliation import REASONS, ScopedAuthority
from engine.workbench.commands import CommandRefusal
from engine.workbench.reconciliation import READS, owner
from engine.workbench.reconciliation.owner import COVERS
from engine.workbench.reconciliation.projection import ALWAYS
from engine.workbench.runtime import Runtime
from tests.support.reconciliation import UNDATED, YEAR, Answers, copied
from tests.support.reconciliation_routes import QUESTIONS, assertion_path
from tests.support.semantic_eligibility import EPOCH

from .support import wire_valid

WIRE = {"list": "Wire_res_c08_1", "inspect": "Wire_res_c08_2", "history": "Wire_res_c08_3",
        "assertion": "Wire_res_c08_4"}  # fmt: skip
CONSTANT = sorted([COVERS, *ALWAYS])  # what every list says


def _codes(document) -> list[str]:
    return [reason.partition(":")[0] for reason in document["unresolved_reasons"]]


def test_the_shipped_runtime_connects_nothing(routes) -> None:
    routes.mounted.accept("a")
    assert Runtime.reconciliation is None
    routes.mount.reconciliation = None
    for path in routes.paths().values():
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")


def test_first_use_is_an_empty_collection(routes) -> None:
    page = routes.json()
    assert wire_valid(page, WIRE["list"]) == []
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        [], "complete_in_frame", CONSTANT,
    )  # fmt: skip


def test_every_read_is_the_wire_the_contract_closes(routes) -> None:
    question = routes.mounted.accept("a", "Issued")
    routes.mounted.accept("b", "Final", scope="B")
    routes.records.attach("again", "a", "observation-again")
    answers = {name: routes.json(path) for name, path in routes.paths().items()}
    for name, answer in answers.items():
        assert wire_valid(answer, WIRE[name]) == [], name
    one = answers["inspect"]
    document, state = one["document"], one["state"]
    assert answers["list"]["items"] == [document] == [answers["assertion"]["document"]]
    assert answers["assertion"]["state"]["ref"] == state["ref"]
    assert (state["ref"]["id"], state["lifecycle"]) == (question, "conflict")
    assert (state["availability"], state["omissions"], state["actions"]) == (
        "available", list(ALWAYS), [],
    )  # fmt: skip
    for page, constant in (("list", CONSTANT), ("history", sorted(ALWAYS))):
        assert (answers[page]["completeness"], answers[page]["omission_codes"]) == (
            "complete_in_frame", constant,
        )  # fmt: skip
    assert [(k["operation_id"], k["resource_id"]) for k in state["links"]] == [
        ("res_c08_2", question), ("res_c08_3", question),
    ]  # fmt: skip
    assert [r["id"] for r in document["assertion_refs"]] == ["a", "b"]
    assert [r["id"] for r in document["support_attachment_refs"]] == ["again"]
    assert document["base_vector"] == [
        {"scope_id": "A", "sequence": 2}, {"scope_id": "B", "sequence": 1},
    ]  # fmt: skip
    assert document["subject_ref"]["id"] == "source-record-permit-0007"
    for others in ("decisions", "proposed_membership_refs", "repair_refs"):
        assert document[others] == []
    assert document["unresolved_reasons"][0] == f"values_differ: {REASONS['values_differ']}"
    assert [(e["action"], e["after_ref"]["id"]) for e in answers["history"]["items"]] == [
        ("assertion accepted", "a"), ("assertion accepted", "b"), ("support attached", "again"),
    ]  # fmt: skip


def test_each_state_is_the_lifecycle_of_the_resource(routes) -> None:
    routes.mounted.accept("a")
    path = routes.paths()["inspect"]
    first = routes.json(path)["state"]
    assert first["lifecycle"] == "supported_single"
    routes.records.corrections.add("observation-a")
    second = routes.json(path)["state"]
    assert second["lifecycle"] == "unknown" and second["etag"] != first["etag"]


def test_a_withheld_side_makes_the_answer_unavailable_and_is_not_named(routes) -> None:
    routes.mounted.accept("a", "Issued")
    routes.mounted.accept("b", "Final", scope="B")
    routes.records.attach("for-b", "b", "observation-again")
    paths = routes.paths()
    routes.world.use.denied.add("use-b")
    withheld = {name: routes.json(path) for name, path in paths.items()}
    document, state = withheld["inspect"]["document"], withheld["inspect"]["state"]
    assert (state["lifecycle"], state["availability"], state["omissions"]) == (
        "unavailable", "partial", [*ALWAYS, "evidence_unavailable"],
    )  # fmt: skip
    assert _codes(document)[0] == "evidence_unavailable"
    history = withheld["history"]
    assert (len(history["items"]), history["completeness"], history["omission_codes"]) == (
        1, "partial", ["evidence_unavailable", *sorted(ALWAYS)],
    )  # fmt: skip
    text = json.dumps(withheld)
    for of_the_other in ('"b"', "for-b", "use-b", "Final", "observation-b", '"B"'):
        assert of_the_other not in text
    # whatever the way it is missing, the same answer
    routes.world.use.denied.clear()
    routes.world.use.unknown.add("use-b")
    unknown = {name: routes.json(path) for name, path in paths.items() if name != "list"}
    assert unknown == {name: withheld[name] for name in unknown}
    page = routes.json()  # whether another question has one is not known either
    assert (page["items"], page["completeness"]) == ([document], "unknown")


def test_what_is_withheld_and_changes_no_answer_leaves_every_byte_as_it_was(routes) -> None:
    """A closed assertion, an attachment, a use that ends, another tenant's commit in the scope."""
    routes.mounted.accept("a")
    paths = routes.paths()
    before = {name: routes.get(path).content for name, path in paths.items()}
    routes.world.use.denied |= {"use-b", "use-again", "use-of-b"}
    routes.mounted.accept("b", "Final", valid_extent=UNDATED)
    routes.records.attach("of-b", "b", "observation-of-b")
    routes.records.close("b")
    routes.records.attach("again", "a", "observation-again")
    routes.records.accept("theirs", "Final", tenant="t2")
    assert {name: routes.get(path).content for name, path in paths.items()} == before


@pytest.mark.parametrize("port", ["policies", "dependence"])
def test_what_an_owner_recorded_elsewhere_is_answered_alike_beside_a_withheld_one(
    routes, port
) -> None:
    """Known at B:1, where only a withheld closed assertion is: every byte stays, ETag included."""
    routes.mounted.accept("a")
    routes.mounted.accept("c")
    copy = replace(copied("c", "a"), known=("B", 1))
    ports = {"dependence": Answers((copy,))}
    if port == "policies":
        ports["policies"] = Answers(ScopedAuthority(
            copy.ref, ("predicate.source_permit_status", "1"), "Permit", YEAR, frozenset({"r"}),
            copy.evidence, ("B", 1),
        ))  # fmt: skip
    store = routes.mounted.owner.store
    store.reader = replace(store.reader, **ports)
    paths = routes.paths()
    before = {name: routes.get(path).content for name, path in paths.items()}
    said = _codes(json.loads(before["inspect"])["document"])
    assert "policy_unknown" not in said and "dependence_not_assessed" not in said
    routes.world.use.denied.add("use-b")
    routes.mounted.accept("b", "Final", scope="B")
    routes.records.close("b")
    assert {name: routes.get(path).content for name, path in paths.items()} == before


def test_the_etag_covers_the_document_and_not_the_state_alone(routes) -> None:
    routes.mounted.accept("a")
    path = routes.paths()["inspect"]
    first = routes.json(path)
    routes.records.attach("again", "a", "observation-again")
    second = routes.json(path)
    assert first["state"]["lifecycle"] == second["state"]["lifecycle"]
    assert first["document"] != second["document"]
    assert first["state"]["etag"] != second["state"]["etag"]


def test_how_much_is_withheld_is_not_said_either(routes) -> None:
    """One word and one cut, for one assertion or three, of whatever value and extent."""
    routes.mounted.accept("a")
    paths = {name: path for name, path in routes.paths().items() if name != "list"}
    routes.world.use.denied |= {"use-b", "use-c", "use-d"}
    routes.mounted.accept("b")
    one = {name: routes.get(path).content for name, path in paths.items()}
    assert b"evidence_unavailable" in one["inspect"]
    routes.mounted.accept("c", "Final", valid_extent=UNDATED)
    routes.mounted.accept("d", "Final")
    assert {name: routes.get(path).content for name, path in paths.items()} == one


def test_a_question_nobody_may_be_told_of_is_404_whatever_is_registered(routes) -> None:
    routes.mounted.accept("a")
    routes.world.use.denied.add("use-a")
    routes.records.known = None
    for name, path in routes.paths().items():
        assert name == "list" or routes.problem(routes.get(path)) == (404, "absent")


@pytest.mark.parametrize("name", ["inspect", "history", "assertion"])
def test_what_may_not_be_told_is_as_what_never_was(routes, name) -> None:
    routes.mounted.accept("a")
    path = routes.paths()[name]
    never = path.replace("/a/", "/never/") if name == "assertion" else path.replace(
        path.split("/")[4], "never"
    )  # fmt: skip
    theirs = routes.get(path, "other")
    assert routes.problem(theirs) == (404, "absent")
    routes.world.use.denied.add("use-a")
    withdrawn = routes.get(path)
    assert routes.problem(withdrawn) == (404, "absent")
    assert _less_ids(withdrawn) == _less_ids(routes.get(never)) == _less_ids(theirs)
    page = routes.json()
    assert (page["items"], page["completeness"]) == ([], "complete_in_frame")
    routes.world.use.denied.clear()
    routes.world.use.unknown.add("use-a")
    assert routes.problem(routes.get(path)) == (503, "current_authority_unknown")


def _less_ids(response):
    body = json.loads(response.content)
    return {k: v for k, v in body.items() if k not in ("operation_id", "instance", "request_id")}


@pytest.mark.parametrize("name", WIRE)
def test_a_read_finds_in_one_snapshot_and_releases_by_another(routes, name) -> None:
    routes.mounted.accept("a")
    routes.json(routes.paths()[name])
    (conn,) = routes.mounted.connections
    assert conn.settings[0] == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
    assert conn.settings[3] == "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
    assert conn.settings[1].endswith(routes.tenant) and conn.settings[4].endswith(routes.tenant)
    assert conn.ended == ["rollback", "rollback", "close"]


@pytest.mark.parametrize("name", WIRE)
@pytest.mark.parametrize("change", ["denied", "barrier", "unreadable"])
def test_a_use_that_ends_while_the_answer_is_built_is_not_told(routes, name, change) -> None:
    routes.mounted.accept("a")

    def end(transaction: int) -> None:
        if transaction == 2 and change == "denied":
            routes.world.use.denied.add("use-a")
        elif transaction == 2:
            routes.mounted.control = {"A": (EPOCH, True, True)} if change == "barrier" else {}

    routes.mounted.at_begin = end
    response = routes.get(routes.paths()[name])
    if name != "list":
        assert routes.problem(response) == (
            (503, "current_authority_unknown") if change == "unreadable" else (404, "absent")
        )
        return
    page = json.loads(response.content)
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        ([], "unknown", [*CONSTANT, "reconciliation_unknown"]) if change == "unreadable"
        else ([], "complete_in_frame", CONSTANT)
    )  # fmt: skip


@pytest.mark.parametrize("name", WIRE)
def test_an_answer_is_built_when_no_row_is_locked_any_more(routes, name, monkeypatch) -> None:
    routes.mounted.accept("a")
    ended = []
    for part in ("serve_page", "state", "history", "document"):
        made = getattr(owner, part)

        def built(*members, made=made):
            ended.append(routes.mounted.connections[-1].ended[-1])
            return made(*members)

        monkeypatch.setattr(owner, part, built)
    routes.json(routes.paths()[name])
    assert ended and set(ended) == {"close"}


@pytest.mark.parametrize("name", WIRE)
def test_a_release_the_server_wants_run_again_is_run_again(routes, name) -> None:
    routes.mounted.accept("a")
    path = routes.paths()[name]
    reader, left = routes.owner.store.reader, [2]

    def witness(conn, scope_id):
        if left[0]:
            left[0] -= 1
            raise psycopg.errors.DeadlockDetected("synthetic")
        return reader.controls.witness(conn, scope_id)

    controls = replace(reader.controls, witness=witness)
    routes.owner.store.reader = replace(reader, controls=controls)
    routes.json(path)
    assert routes.mounted.begun == ["REPEATABLE READ, READ ONLY", *["READ COMMITTED"] * 3]
    left[0] = 3
    assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")


def test_a_grant_that_moves_meanwhile_releases_nothing(routes) -> None:
    routes.mounted.accept("a")
    for path in routes.paths().values():
        routes.provider.asked, routes.provider.moves_after = 0, 1
        assert routes.problem(routes.get(path)) == (412, "stale_version")


def test_each_read_needs_its_own_permission_and_a_tenant(routes) -> None:
    routes.mounted.accept("a")
    context = routes.sessions["author"][1]
    routes.provider.platform = True
    grant = routes.provider.current(context, "synthetic", "reading", routes.mount.now())
    for operation in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(operation, grant, "a", {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")
    routes.provider.platform = False
    for operation, path in zip(READS, routes.paths().values(), strict=True):
        assert routes.get(path).status_code == 200
        routes.provider.operations = frozenset(READS) - {operation}
        assert routes.problem(routes.get(path)) == (403, "forbidden")
        routes.provider.operations = frozenset(READS)


@pytest.mark.parametrize(
    "path",
    [f"{QUESTIONS}/{'q' * 257}", f"{QUESTIONS}/q?limit=1", assertion_path("a" * 257),
     assertion_path("a") + "?filter_ref=x", f"{QUESTIONS}?other=1", f"{QUESTIONS}?limit=201",
     f"{QUESTIONS}?filter_ref=%00", f"{QUESTIONS}/q/history?limit=0", f"{QUESTIONS}?cursor=x"],
)  # fmt: skip
def test_a_malformed_request_opens_no_connection(routes, path) -> None:
    assert routes.problem(routes.get(path)) == (400, "invalid_request")
    assert routes.mounted.connections == []


def test_a_list_is_paged_and_filtered(routes) -> None:
    first = routes.mounted.accept("a")
    routes.mounted.accept("b", valid_extent=UNDATED)
    page = routes.json(f"{QUESTIONS}?limit=1")
    assert [d["assertion_refs"][0]["id"] for d in page["items"]] == ["b"]
    rest = routes.json(f"{QUESTIONS}?limit=1&cursor={page['next_cursor']}")
    assert [d["assertion_refs"][0]["id"] for d in rest["items"]] == ["a"]
    assert rest["next_cursor"] is None
    for only, found in (("a", ["a"]), (first, ["a"]), ("nothing", [])):
        filtered = routes.json(f"{QUESTIONS}?filter_ref={only}")
        assert [d["assertion_refs"][0]["id"] for d in filtered["items"]] == found
    routes.mounted.accept("c", predicate={"id": "another", "version": "1"})
    again = routes.get(f"{QUESTIONS}?limit=1&cursor={page['next_cursor']}")
    assert routes.problem(again) == (410, "expired")


def test_a_history_is_paged_and_filtered(routes) -> None:
    routes.mounted.accept("a")
    routes.records.attach("again", "a", "observation-again")
    routes.records.close("a")
    path = routes.paths()["history"]
    seen, cursor = [], ""
    while cursor is not None:
        page = routes.json(f"{path}?limit=1{cursor and f'&cursor={cursor}'}")
        assert wire_valid(page, WIRE["history"]) == []
        seen += [(e["sequence"], e["action"]) for e in page["items"]]
        cursor = page["next_cursor"]
    assert seen == [
        (0, "assertion accepted"), (1, "support attached"), (2, "assertion closed: superseded"),
    ]  # fmt: skip
    for only, found in (("a", [0, 2]), ("again", [1]), ("observation-again", [1]), ("never", [])):
        page = routes.json(f"{path}?filter_ref={only}")
        assert [e["sequence"] for e in page["items"]] == found


def test_an_identifier_the_wire_cannot_hold_is_said_and_never_cut(routes) -> None:
    routes.mounted.accept("a" * 257)
    page = routes.json()
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        [], "unknown", [*CONSTANT, "reconciliation_unknown"],
    )  # fmt: skip
    question = routes.records.held[0].row.question_id
    for part in ("", "/history"):
        refused = routes.get(f"{QUESTIONS}/{question}{part}")
        assert routes.problem(refused) == (503, "dependency_unavailable")


def test_versions_that_state_two_questions_are_a_conflict(routes) -> None:
    routes.mounted.accept("a")
    routes.mounted.accept("a", version="2", use="use-2", valid_extent=UNDATED)
    assert routes.problem(routes.get(assertion_path("a"))) == (409, "conflict")


@pytest.mark.parametrize("name", WIRE)
def test_a_clock_nobody_can_read_answers_nothing(routes, name) -> None:
    routes.mounted.accept("a")

    def clock(conn):
        raise ConnectionError("synthetic")

    routes.owner.store.clock = clock
    assert routes.problem(routes.get(routes.paths()[name])) == (503, "dependency_unavailable")
