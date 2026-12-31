"""``res_c01_1`` … ``res_c01_3``: a run is told only while its use stands and the grant is current,
what is withheld is never named, and what is unknown is never called empty."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.normalization import kept
from engine.workbench.normalization.owner import COVERS
from engine.workbench.runtime import Runtime
from tests.support.normalization import refingerprinted
from tests.support.normalization_routes import EXECUTIONS, PREVIEWS, another_run, context_body
from tests.support.semantic_eligibility import EPOCH

from .support import EXECUTE, PREVIEW, RUN, wire_valid

READS = ("", f"/{RUN}", f"/{RUN}/history")


def _runs(routes, *names: str) -> None:
    """Preview one run per name, in order; each has a use of its own (``use-<name>``)."""
    for name in names:
        routes.accepted(PREVIEW, routes.mounted.admit(another_run(routes.request, name)))


def _listed(page) -> list[str]:
    return [d["run_id"] for d in page["items"]]


def test_the_shipped_runtime_connects_nothing(routes) -> None:
    """Every route is a typed 503 and its capability says so."""
    assert Runtime.normalization is None
    routes.mount.normalization = None
    for path in READS:
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")
    session, _ = routes.sessions["author"]
    for operation in (PREVIEW, EXECUTE):
        assert not routes.mount.installed(operation)
    sent = {"context": context_body(routes.tenant), "input": routes.request}
    routes.mount.command_registry = type(routes.mount.command_registry)(
        routes.mount.command_registry.catalog
    )
    for path in (PREVIEWS, EXECUTIONS):
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH='"e"')
        assert response.status_code == 503


def test_first_use_is_an_empty_collection(routes) -> None:
    page = routes.json()
    assert wire_valid(page, "Wire_res_c01_1") == []
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        [], "complete_in_frame", [COVERS],
    )  # fmt: skip


def test_every_read_is_the_wire_the_contract_closes(routes) -> None:
    routes.accepted(PREVIEW)
    routes.accepted(EXECUTE)
    page, one, history = (routes.json(path) for path in READS)
    assert wire_valid(page, "Wire_res_c01_1") == []
    assert wire_valid(one, "Wire_res_c01_2") == []
    assert wire_valid(history, "Wire_res_c01_3") == []
    assert page["items"] == [one["document"]] == [routes.recorded()]
    assert [(e["sequence"], e["operation_id"]) for e in history["items"]] == [
        (0, PREVIEW), (1, EXECUTE),
    ]  # fmt: skip
    assert one["state"]["ref"] == history["items"][1]["after_ref"]
    assert history["items"][0]["after_ref"]["version"] == "preview"


@pytest.mark.parametrize("path", READS)
def test_a_read_finds_in_one_snapshot_and_releases_by_another(routes, path) -> None:
    """Both of the caller's tenant, and neither commits."""
    routes.accepted(EXECUTE)
    routes.mounted.connections.clear()
    routes.json(path)
    (conn,) = routes.mounted.connections
    assert conn.settings[0] == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
    assert conn.settings[3] == "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
    assert conn.settings[1].endswith(routes.tenant) and conn.settings[4].endswith(routes.tenant)
    assert conn.ended == ["rollback", "rollback", "close"]


@pytest.mark.parametrize("path", READS)
@pytest.mark.parametrize("change", ["use", "epoch", "barrier"])
def test_a_run_whose_use_ends_while_the_answer_is_built_is_not_told(routes, path, change) -> None:
    routes.accepted(EXECUTE)
    routes.mounted.begun.clear()

    def end(transaction: int) -> None:
        if transaction == 2 and change == "use":
            routes.world.use.denied.add("semantic-execution-use")
        elif transaction == 2:
            ended = (EPOCH + 1, True, False) if change == "epoch" else (EPOCH, True, True)
            routes.mounted.control = {"A": (EPOCH, True, False), "B": ended}

    routes.mounted.at_begin = end
    response = routes.get(path)
    if path == "":
        page = json.loads(response.content)
        assert (page["items"], page["omission_codes"]) == ([], [COVERS])
        assert page["completeness"] == "complete_in_frame"
    else:
        assert routes.problem(response) == (404, "absent")


@pytest.mark.parametrize("path", READS)
def test_a_scope_nobody_can_read_when_the_answer_is_released_leaves_it_unknown(
    routes, path
) -> None:
    routes.accepted(EXECUTE)
    routes.mounted.begun.clear()

    def lose(transaction: int) -> None:
        if transaction == 2:
            routes.mounted.control = {"A": (EPOCH, True, False)}

    routes.mounted.at_begin = lose
    response = routes.get(path)
    if path == "":
        page = json.loads(response.content)
        assert (page["items"], page["completeness"]) == ([], "unknown")
        assert "run_record_unknown" in page["omission_codes"]
    else:
        assert routes.problem(response) == (503, "current_authority_unknown")


def test_a_server_lost_between_the_two_transactions_is_unavailable(routes) -> None:
    routes.accepted(EXECUTE)
    routes.mounted.begun.clear()

    def lose(transaction: int) -> None:
        routes.mounted.refuses_connections = transaction == 1  # the next begin fails

    routes.mounted.at_begin = lose
    assert routes.problem(routes.get(f"/{RUN}")) == (503, "dependency_unavailable")


def test_a_preview_stays_readable_by_its_exact_result(routes) -> None:
    """The run is told by its execution; the digest its preview's receipt or history names finds
    the preview's own document."""
    (named,) = routes.accepted(PREVIEW)["result_refs"]
    preview = routes.recorded()
    routes.world.facts.outside.add("native-licence-v2-1")
    routes.accepted(EXECUTE)
    execution = routes.recorded()
    assert preview != execution
    assert routes.json(f"/{RUN}")["document"] == execution
    assert routes.json(f"/{RUN}/history")["items"][0]["after_ref"] == named
    found = routes.json(f"?filter_ref={named['digest']}")
    assert wire_valid(found, "Wire_res_c01_1") == []
    assert found["items"] == [preview]
    assert routes.json(f"?filter_ref={RUN}")["items"] == routes.json()["items"] == [execution]


def test_an_execution_is_told_without_its_withdrawn_preview(routes) -> None:
    routes.accepted(PREVIEW)
    body = routes.request
    renew(body, "renewed-use")
    (executed,) = routes.accepted(EXECUTE, body)["result_refs"]
    routes.world.use.denied.add("semantic-execution-use")
    assert routes.json(f"/{RUN}")["state"]["lifecycle"] == "executed"
    history = routes.json(f"/{RUN}/history")
    assert [(e["sequence"], e["after_ref"]) for e in history["items"]] == [(0, executed)]
    assert (history["completeness"], history["omission_codes"]) == ("complete_in_frame", [])
    routes.world.use.denied.clear()
    routes.world.use.unknown.add("semantic-execution-use")
    history = routes.json(f"/{RUN}/history")
    assert (history["completeness"], history["omission_codes"]) == (
        "unknown", ["current_use_unknown"],
    )  # fmt: skip


def test_an_execution_is_told_as_one_whichever_record_came_last(routes) -> None:
    routes.accepted(EXECUTE)
    routes.accepted(PREVIEW)
    assert routes.json(f"/{RUN}")["state"]["lifecycle"] == "executed"
    assert [e["operation_id"] for e in routes.json(f"/{RUN}/history")["items"]] == [
        EXECUTE, PREVIEW,
    ]  # fmt: skip


def renew(body, use: str) -> None:
    """The same request under another current use."""
    body["execution_request"]["current_policy_binding"]["f1_evaluation"]["id"] = use
    refingerprinted(body)


def test_another_tenant_sees_what_it_would_see_had_the_run_never_been(routes) -> None:
    routes.accepted(EXECUTE)
    for part in ("", "/history"):
        theirs = routes.get(f"/{RUN}{part}", "other")
        never = routes.get(f"/never{part}", "other")
        assert routes.problem(theirs) == routes.problem(never) == (404, "absent")
        assert _less_ids(theirs) == _less_ids(never)
    page = routes.json(who="other")
    assert (page["items"], page["omission_codes"]) == ([], [COVERS])


def _less_ids(response):
    body = json.loads(response.content)
    return {k: v for k, v in body.items() if k not in ("operation_id", "instance", "request_id")}


def test_a_withdrawn_run_is_absent_without_a_word(routes) -> None:
    _runs(routes, "one", "two")
    before = routes.json()
    assert _listed(before) == ["two", "one"]
    routes.world.use.denied.add("use-one")
    page = routes.json()
    assert _listed(page) == ["two"]
    assert (page["completeness"], page["omission_codes"]) == ("complete_in_frame", [COVERS])
    for part in ("", "/history"):
        withdrawn, never = routes.get(f"/one{part}"), routes.get(f"/never{part}")
        assert routes.problem(withdrawn) == (404, "absent")
        assert _less_ids(withdrawn) == _less_ids(never)


def test_a_use_nobody_can_judge_is_never_an_empty_answer(routes) -> None:
    _runs(routes, "one", "two")
    routes.world.use.unknown.add("use-one")
    page = routes.json()
    assert _listed(page) == ["two"]
    assert (page["completeness"], page["omission_codes"]) == (
        "unknown", ["current_use_unknown", COVERS],
    )  # fmt: skip
    assert "use-one" not in json.dumps(page)
    assert routes.problem(routes.get("/one")) == (503, "current_authority_unknown")
    routes.world.use.unknown.add("use-two")
    alone = routes.json()
    assert (alone["items"], alone["completeness"]) == ([], "unknown")


@pytest.mark.parametrize(
    ("fails", "paths"), [("listed", READS[:1]), ("run", READS[1:])], ids=["listing", "record"]
)
def test_records_nobody_can_read_are_unavailable(routes, fails, paths) -> None:
    routes.accepted(EXECUTE)
    routes.records.fails.add(fails)
    for path in paths:
        assert routes.problem(routes.get(path)) == (503, "current_authority_unknown")


def test_a_listed_run_whose_record_cannot_be_read_leaves_the_page_unknown(routes) -> None:
    _runs(routes, "one")
    routes.records.fails.add("run")
    page = routes.json()
    assert (page["items"], page["completeness"]) == ([], "unknown")
    assert "run_record_unknown" in page["omission_codes"]


def test_a_clock_nobody_can_read_is_unavailable(routes) -> None:
    def broken(conn: object) -> None:
        raise RuntimeError("synthetic: no clock")

    routes.owner.store.kernel = replace(routes.owner.store.kernel, clock=broken)
    for path in READS:
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")


def test_an_identifier_no_reference_could_name_is_refused(routes) -> None:
    assert routes.problem(routes.get("/" + "x" * 257)) == (400, "invalid_request")


def test_a_list_says_what_it_covers_whether_or_not_there_is_more(routes, monkeypatch) -> None:
    """Said only when older runs exist, it would tell of runs the reader may not know of."""
    monkeypatch.setattr(kept, "LISTED_MAX", 1)
    said = []
    for names in ((), ("one",), ("two",)):
        _runs(routes, *names)
        page = routes.json()
        assert _listed(page) == list(names)
        said.append((page["completeness"], page["omission_codes"], page["next_cursor"]))
    assert said == [("complete_in_frame", [COVERS], None)] * 3
    assert COVERS == "latest_1000_kept_runs"


@pytest.mark.parametrize(
    "path",
    ["?cursor=forged", "?limit=0", f"/{RUN}/history?cursor=x", f"/{RUN}/history?limit=0",
     f"/{RUN}/history?other=1"],
)  # fmt: skip
def test_a_query_is_refused_before_anything_is_read(routes, path) -> None:
    assert routes.problem(routes.get(path)) == (400, "invalid_request")
    assert routes.mounted.connections == []


def test_a_cursor_of_a_past_policy_epoch_is_reset_before_anything_is_read(routes) -> None:
    _runs(routes, "one", "two")
    cursor = routes.json("?limit=1")["next_cursor"]
    opened = len(routes.mounted.connections)
    routes.provider.epoch = "6"
    assert routes.problem(routes.get(f"?limit=1&cursor={cursor}")) == (410, "expired")
    assert len(routes.mounted.connections) == opened


def test_a_run_withdrawn_while_the_page_is_built_is_left_out_without_a_word(routes) -> None:
    _runs(routes, "one", "two")

    def withdraw(name: str) -> None:
        if name == "run":
            routes.world.use.denied.add("use-one")

    routes.records.before = withdraw
    page = routes.json()
    assert _listed(page) == ["two"]
    assert "run_record_unknown" not in page["omission_codes"]


@pytest.mark.parametrize("path", READS)
def test_a_grant_that_moved_during_the_read_releases_nothing(routes, path) -> None:
    routes.accepted(EXECUTE)
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get(path)) == (412, "stale_version")


@pytest.mark.parametrize("path", READS)
def test_a_reader_without_the_permission_reads_nothing(routes, path) -> None:
    routes.accepted(EXECUTE)
    opened = len(routes.mounted.connections)
    routes.provider.removed = frozenset({"engine.knowledge.read"})
    assert routes.get(path).status_code in (403, 404)
    routes.provider.unknown = True
    assert routes.get(path).status_code in (403, 503)
    assert len(routes.mounted.connections) == opened


def test_pages_are_bounded_and_continue_from_a_signed_cursor(routes) -> None:
    _runs(routes, "one", "two", "three")
    first = routes.json("?limit=2")
    assert _listed(first) == ["three", "two"]
    rest = routes.json(f"?limit=2&cursor={first['next_cursor']}")
    assert (_listed(rest), rest["next_cursor"]) == (["one"], None)
    assert _listed(routes.json("?filter_ref=two")) == ["two"]
    forged = routes.get("?cursor=forged")
    assert routes.problem(forged) == (400, "invalid_request")


def test_the_filter_says_nothing_of_a_run_it_may_not_name(routes) -> None:
    _runs(routes, "one", "two")
    routes.world.use.denied.add("use-one")
    withheld, never = routes.json("?filter_ref=one"), routes.json("?filter_ref=never")
    assert withheld["items"] == never["items"] == []
    assert withheld["omission_codes"] == never["omission_codes"]


@pytest.mark.parametrize(
    "path", ["?limit=0", "?limit=201", "?other=1", f"/{RUN}?limit=1", "?filter_ref=a%00"]
)
def test_a_query_the_contract_does_not_name_is_refused(routes, path) -> None:
    assert routes.problem(routes.get(path))[0] == 400


def test_history_never_names_the_actor(routes) -> None:
    routes.accepted(EXECUTE)
    (entry,) = routes.json(f"/{RUN}/history")["items"]
    actor = routes.sessions["author"][1].principal_id
    assert actor not in json.dumps(entry)
    stated = routes.request["execution_request"]
    assert [(r["id"], r["digest"]) for r in entry["evidence_refs"]] == [
        (stated[m]["id"], stated[m]["digest"]) for m in ("program_ref", "activation_ref")
    ]


def test_the_state_repeats_only_kinds_of_limitation(routes) -> None:
    """The kernel's own count of withheld observations stays in the producer's document."""
    routes.world.facts.outside.add("native-licence-v2-1")
    routes.accepted(PREVIEW)
    one = routes.json(f"/{RUN}")
    assert one["document"]["emission_batch"]["withheld_observations"] == 1
    assert one["state"]["availability"] == "partial"
    assert "observations_withheld" in one["state"]["omissions"]
    assert "native-licence-v2-1" not in json.dumps(one["state"])
