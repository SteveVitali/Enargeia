"""``res_c01_1`` … ``res_c01_3``: a run is told only while its use stands and the grant is current,
what is withheld is never named, and what is unknown is never called empty."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.normalization import kept
from engine.workbench.runtime import Runtime
from tests.support.normalization_routes import EXECUTIONS, PREVIEWS, another_run, context_body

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
        [], "complete_in_frame", [],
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


def test_a_read_is_one_read_only_snapshot_of_the_callers_tenant(routes) -> None:
    routes.json()
    (conn,) = routes.mounted.connections
    assert conn.settings[0] == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
    assert conn.settings[1].endswith(routes.tenant)
    assert conn.ended == ["rollback", "close"]


def test_another_tenant_sees_what_it_would_see_had_the_run_never_been(routes) -> None:
    routes.accepted(EXECUTE)
    for part in ("", "/history"):
        theirs = routes.get(f"/{RUN}{part}", "other")
        never = routes.get(f"/never{part}", "other")
        assert routes.problem(theirs) == routes.problem(never) == (404, "absent")
        assert _less_ids(theirs) == _less_ids(never)
    page = routes.json(who="other")
    assert (page["items"], page["omission_codes"]) == ([], [])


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
    assert (page["completeness"], page["omission_codes"]) == ("complete_in_frame", [])
    for part in ("", "/history"):
        withdrawn, never = routes.get(f"/one{part}"), routes.get(f"/never{part}")
        assert routes.problem(withdrawn) == (404, "absent")
        assert _less_ids(withdrawn) == _less_ids(never)


def test_a_use_nobody_can_judge_is_never_an_empty_answer(routes) -> None:
    _runs(routes, "one", "two")
    routes.world.use.unknown.add("use-one")
    page = routes.json()
    assert _listed(page) == ["two"]
    assert (page["completeness"], page["omission_codes"]) == ("unknown", ["current_use_unknown"])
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


def test_older_runs_that_are_not_listed_are_said_to_exist(routes, monkeypatch) -> None:
    monkeypatch.setattr(kept, "LISTED_MAX", 1)
    _runs(routes, "one", "two")
    page = routes.json()
    assert _listed(page) == ["two"]
    assert (page["completeness"], page["omission_codes"]) == ("partial", ["older_runs_not_listed"])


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
    assert entry["evidence_refs"][0]["id"] == "program-1"


def test_the_state_repeats_only_kinds_of_limitation(routes) -> None:
    """The kernel's own count of withheld observations stays in the producer's document."""
    routes.world.facts.outside.add("native-licence-v2-1")
    routes.accepted(PREVIEW)
    one = routes.json(f"/{RUN}")
    assert one["document"]["emission_batch"]["withheld_observations"] == 1
    assert one["state"]["availability"] == "partial"
    assert "observations_withheld" in one["state"]["omissions"]
    assert "native-licence-v2-1" not in json.dumps(one["state"])
