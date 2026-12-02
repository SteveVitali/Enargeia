"""Paged job, budget and work reads: signed cursors over one query manifest, and the page bound.

A cursor continues only the list it was issued for, for the same caller, at the same policy epoch
and while the list selects the same identifiers; otherwise it is a typed 400 (it does not verify)
or the explicit 410 reset. A history keeps the frame of its first page. No page exceeds 1 MiB.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import list_pages, projection
from engine.workbench.jobs.list_pages import ListQuery, PageCursors
from tests.engine.workbench.jobs.support import problem
from tests.engine.workbench.support import T0
from tests.support.jobs import jobs_grant

INVALID = (400, "invalid_request")
RESET = (410, "expired")


def _ids(page):
    return [item["spec"]["job_id"] for item in page["items"]]


def _admit(http, *names):
    for name in names:
        http.world.admit(name)


def _first(http, op, identifier="", query="limit=1"):
    cursor = http.json(op, identifier, query)["next_cursor"]
    assert cursor is not None
    return cursor


def _pages(http, op, identifier="", query="limit=1"):
    cursor, pages = None, []
    while True:
        pages.append(http.json(op, identifier, query + (f"&cursor={cursor}" if cursor else "")))
        cursor = pages[-1]["next_cursor"]
        if cursor is None:
            return pages


# --- the cursor itself -----------------------------------------------------------------------


def _query(**changes):
    grant = jobs_grant("principal-a", "t1", "scope-a", T0)
    return ListQuery("arch_c11_1", replace(grant, **changes), "", None, None, 1)


@pytest.mark.parametrize(
    "changed",
    [
        pytest.param({"principal_id": "principal-b"}, id="principal"),
        pytest.param({"tenant_id": "t2"}, id="tenant"),
        pytest.param({"realm": "production"}, id="realm"),
        pytest.param({"purpose": "another purpose"}, id="purpose"),
    ],
)
def test_a_cursor_is_one_callers(changed):
    """The same identifiers for another principal, tenant, realm or purpose: 400."""
    cursors, ids = PageCursors(), ["a", "b"]
    cursor = cursors.cursor(cursors.frame(_query(), ids), 1)
    same = cursors.frame(replace(_query(), cursor=cursor), ids)
    assert same.window == ("b",) and same.after == "a"
    with pytest.raises(CommandRefusal) as refused:
        cursors.frame(replace(_query(**changed), cursor=cursor), ids)
    assert (refused.value.status, refused.value.guard) == (400, "cursor_parameter")


@pytest.mark.parametrize(
    "changed",
    [
        pytest.param({"operation_id": "arch_c11_10"}, id="operation"),
        pytest.param({"resource_id": "job-b"}, id="resource"),
        pytest.param({"filter_ref": "ledger-a"}, id="filter"),
    ],
)
def test_a_cursor_is_one_querys(changed):
    """The same identifiers for another operation, resource or filter: 400."""
    cursors, ids = PageCursors(), ["a", "b"]
    cursor = cursors.cursor(cursors.frame(_query(), ids), 1)
    with pytest.raises(CommandRefusal) as refused:
        cursors.frame(replace(_query(), cursor=cursor, **changed), ids)
    assert refused.value.status == 400


@pytest.mark.parametrize("part", range(5))
def test_an_altered_cursor_does_not_verify(part):
    """The position, frame size, epoch, manifest and MAC are all authenticated, and a cursor of
    another process (another key) is unknown here."""
    cursors, ids = PageCursors(), ["a", "b", "c"]
    cursor = cursors.cursor(cursors.frame(_query(), ids), 1)
    parts = cursor.split(".")
    parts[part] = "2" if part < 2 else "0" * len(parts[part])
    for wrong, book in ((".".join(parts), cursors), (cursor, PageCursors()), ("a", cursors)):
        with pytest.raises(CommandRefusal) as refused:
            book.frame(replace(_query(), cursor=wrong), ids)
        assert (refused.value.status, refused.value.guard) == (400, "cursor_parameter")


def test_the_longest_cursor_fits_its_wire_bound():
    """E201 bounds a cursor to 256 characters."""
    cursors, ids = PageCursors(), [str(n) for n in range(1000)]
    frame = cursors.frame(_query(), ids, append_only=True)
    assert len(cursors.cursor(frame, 999_999_999)) <= 256


# --- over the mounted routes -----------------------------------------------------------------


@pytest.mark.pg
def test_every_page_names_the_one_manifest_and_shows_each_job_once(jobs_http):
    """The pages of one list share their snapshot reference, and no cursor spells an
    identifier; a list read is private and never stored."""
    _admit(jobs_http, "job-k1", "job-k2", "job-k3")
    pages = _pages(jobs_http, "arch_c11_1")
    assert [job for page in pages for job in _ids(page)] == ["job-k1", "job-k2", "job-k3"]
    assert len({json.dumps(page["snapshot_ref"]) for page in pages}) == 1
    assert "job-k" not in pages[0]["next_cursor"]
    response = jobs_http.get("arch_c11_1")
    assert response["Cache-Control"] == "no-store, private"


@pytest.mark.pg
def test_a_cursor_never_continues_another_list(jobs_http):
    """The jobs cursor is refused by the budget list, by another filter, and by the effects
    list of a job."""
    _admit(jobs_http, "job-o1", "job-o2")
    cursor = _first(jobs_http, "arch_c11_1")
    for op, identifier, query in (
        ("arch_c12_1", "", ""),
        ("arch_c11_1", "", "&filter_ref=ledger-job-o1"),
        ("arch_c11_10", "job-o1", ""),
    ):
        refused = jobs_http.get(op, identifier, f"cursor={cursor}{query}")
        assert problem(refused) == INVALID


@pytest.mark.pg
@pytest.mark.parametrize("op", ["arch_c11_1", "arch_c12_1", "c201_ui16_1"])
def test_a_changed_list_is_an_explicit_reset(jobs_http, op):
    """A job admitted between two pages: the next page is never filled from the new selection.
    The refusal names the list to read again."""
    uid = jobs_http.world.uid
    _admit(jobs_http, f"job-m1-{uid}", f"job-m3-{uid}")
    cursor = _first(jobs_http, op)
    assert jobs_http.get(op, "", f"limit=1&cursor={cursor}").status_code == 200
    _admit(jobs_http, f"job-m2-{uid}")
    refused = jobs_http.get(op, "", f"limit=1&cursor={cursor}")
    assert problem(refused) == RESET
    body = json.loads(refused.content)
    assert body["next_operation_ids"] == [op] and body["detail"] == list_pages.CURSOR_RESET


@pytest.mark.pg
def test_a_changed_policy_epoch_resets_every_cursor(jobs_http):
    """The same list at another policy epoch: 410, whatever it still selects."""
    _admit(jobs_http, "job-e1", "job-e2")
    cursor = _first(jobs_http, "arch_c11_1")
    jobs_http.regrant(policy_epoch="8")
    assert problem(jobs_http.get("arch_c11_1", "", f"cursor={cursor}")) == RESET


@pytest.mark.pg
def test_a_hidden_row_resets_the_list_instead_of_refilling_its_page(jobs_http):
    """A scope hidden between two pages changes the selection: the reader starts again."""
    _admit(jobs_http, "job-h1", "job-h2")
    cursor = _first(jobs_http, "arch_c11_1")
    jobs_http.world.owner.store._visible = lambda grant: frozenset({"s-other"})
    assert problem(jobs_http.get("arch_c11_1", "", f"cursor={cursor}")) == RESET


@pytest.mark.pg
def test_a_list_goes_on_while_its_jobs_change_state(jobs_http):
    """The manifest is the membership: a page reports its jobs' state when it was read."""
    _admit(jobs_http, "job-s1", "job-s2")
    cursor = _first(jobs_http, "arch_c11_1")
    jobs_http.world.adopt("ledger-job-s2")
    jobs_http.world.worker.run_once()
    page = jobs_http.json("arch_c11_1", "", f"limit=1&cursor={cursor}")
    assert [(i["spec"]["job_id"], i["spec"]["state"]) for i in page["items"]] == [
        ("job-s2", "succeeded")
    ]


@pytest.mark.pg
def test_a_history_keeps_the_frame_of_its_first_page(jobs_http):
    """Entries written after the first page are not in its frame; a new read shows them. The
    pages of the frame follow its sequence without a gap."""
    world = jobs_http.world
    _admit(jobs_http, "job-hf")
    world.adopt("ledger-job-hf")
    before = jobs_http.json("arch_c11_3", "job-hf")["items"]
    first = jobs_http.json("arch_c11_3", "job-hf", "limit=1")
    world.worker.run_once()
    seen, cursor = [*first["items"]], first["next_cursor"]
    while cursor is not None:
        page = jobs_http.json("arch_c11_3", "job-hf", f"limit=1&cursor={cursor}")
        seen, cursor = [*seen, *page["items"]], page["next_cursor"]
    assert seen == before and len(before) == 2
    assert len(jobs_http.json("arch_c11_3", "job-hf")["items"]) == 4


@pytest.mark.pg
def test_attempts_page_by_attempt_and_keep_their_first_frame(jobs_http):
    """Two attempts, pages of one: a third attempt is not in the frame."""
    world = jobs_http.world
    _admit(jobs_http, "job-at")
    world.adopt("ledger-job-at")
    world.handler.script["job-at"] = ["unknown", "unknown", "complete"]
    for _ in range(2):
        with world.admin() as conn:
            conn.execute("UPDATE g2_contract.worker_lease SET next_attempt_at=NULL"
                         " WHERE job_id='job-at'")  # fmt: skip
        world.worker.run_once()
        jobs_http.command(
            "arch_c11_8", jobs_http.target("job-at"), "job-at", budget_root="ledger-job-at"
        )
    cursor = _first(jobs_http, "arch_c11_9", "job-at")
    with world.admin() as conn:
        conn.execute("UPDATE g2_contract.worker_lease SET next_attempt_at=NULL"
                     " WHERE job_id='job-at'")  # fmt: skip
    world.worker.run_once()
    page = jobs_http.json("arch_c11_9", "job-at", f"limit=1&cursor={cursor}")
    assert [a["ordinal"] for a in page["items"]] == [2] and page["next_cursor"] is None
    assert len(jobs_http.json("arch_c11_9", "job-at")["items"]) == 3


# --- the response bound ----------------------------------------------------------------------


def _frame(count, limit=200):
    cursors = PageCursors()
    return cursors.frame(replace(_query(), limit=limit), [str(n) for n in range(count)])


def test_a_full_page_never_exceeds_one_mebibyte():
    """200 large rows: the page stops at the bound and its cursor continues with the first row
    it did not show; nothing is omitted."""
    assert list_pages.RESPONSE_BYTES == 1024 * 1024
    frame = _frame(200)
    rows = [{"id": i, "text": "€" * 2000} for i in frame.window]  # escaped: 6 bytes each
    page = list_pages.serve(frame, rows, ["code"] * 3, "JobPage")
    assert len(json.dumps(page)) <= list_pages.RESPONSE_BYTES
    shown = len(page["items"])
    assert 80 < shown < 100 and page["omission_codes"] == ["code"]
    following = frame.cursors.frame(
        replace(frame.query, cursor=page["next_cursor"]), list(frame.ids)
    )
    assert following.start == shown


def test_an_item_too_large_for_any_page_is_withheld_and_said_so():
    """It is neither sent nor an endless retry: the page names the omission and goes on."""
    frame = _frame(3)
    rows = [{"id": "0"}, {"text": "x" * list_pages.RESPONSE_BYTES}, {"id": "2"}]
    page = list_pages.serve(frame, rows, [], "JobPage")
    assert page["items"] == [{"id": "0"}, {"id": "2"}] and page["next_cursor"] is None
    assert page["omission_codes"] == ["item_exceeds_response_bound"]
    assert page["completeness"] == "partial"


@pytest.mark.pg
def test_a_bounded_response_is_the_one_sent(jobs_http, monkeypatch):
    """Over the mounted route with a smaller bound, each response is within it and the pages
    still show every job once."""
    _admit(jobs_http, "job-b1", "job-b2", "job-b3", "job-b4")
    size = len(jobs_http.get("arch_c11_1", "", "limit=1").content)
    monkeypatch.setattr(list_pages, "ENVELOPE_BYTES", 1024)
    monkeypatch.setattr(list_pages, "RESPONSE_BYTES", 1024 + 2 * size)
    pages = _pages(jobs_http, "arch_c11_1", query="limit=200")
    assert [job for page in pages for job in _ids(page)] == [f"job-b{n}" for n in range(1, 5)]
    assert len(pages) == 2
    response = jobs_http.get("arch_c11_1", "", "limit=200")
    assert len(response.content) <= 1024 + 2 * size


@pytest.mark.pg
def test_truncated_attempts_and_receipts_are_named(jobs_http, monkeypatch):
    """An inspection that cannot show every attempt or receipt says so, in the item's state and
    in the list page, and keeps the latest ones; the attempts route still pages them all."""
    world = jobs_http.world
    _admit(jobs_http, "job-tr")
    world.adopt("ledger-job-tr")
    world.handler.script["job-tr"] = ["transient", "complete"]
    world.worker.run_once()
    with world.admin() as conn:
        conn.execute("UPDATE g2_contract.worker_lease SET next_attempt_at=NULL"
                     " WHERE job_id='job-tr'")  # fmt: skip
    world.worker.run_once()
    whole = jobs_http.job("job-tr")
    assert whole["state"]["omissions"] == [] and whole["state"]["availability"] == "available"
    receipts = whole["document"]["effects"][0]["receipt_refs"]
    assert (len(whole["document"]["attempts"]), len(receipts)) == (2, 2)  # claims are none
    assert all(ref["id"].endswith("#outcome") for ref in receipts)
    monkeypatch.setattr(projection, "SHOWN_MAX", 1)
    codes = ["attempts_truncated", "effect_receipts_truncated"]
    item = jobs_http.job("job-tr")
    assert item["state"]["omissions"] == codes and item["state"]["availability"] == "partial"
    assert [a["ordinal"] for a in item["document"]["attempts"]] == [2]
    assert item["document"]["effects"][0]["receipt_refs"] == receipts[-1:]
    page = jobs_http.json("arch_c11_1")
    assert (page["omission_codes"], page["completeness"]) == (codes, "partial")
    assert [a["ordinal"] for a in jobs_http.json("arch_c11_9", "job-tr")["items"]] == [1, 2]
