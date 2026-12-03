"""A job or budget read selects exactly what its filter and cursor name, or refuses them.

A filter or cursor a read cannot honour is a typed 400, never an ignored parameter under a page
that calls itself complete; a page cursor is compared in the order the page is sorted in.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from engine.workbench.commands import CommandRefusal
from tests.engine.workbench.jobs.support import problem
from tests.support.jobs import jobs_grant

pytestmark = pytest.mark.pg


@pytest.mark.parametrize(
    ("operation_id", "prefix"),
    [
        pytest.param("arch_c11_2", "", id="job"),
        pytest.param("arch_c11_9", "", id="attempts"),
        pytest.param("arch_c11_10", "", id="effects"),
        pytest.param("arch_c12_2", "ledger-", id="budget"),
        pytest.param("arch_c12_4", "ledger-", id="ledger"),
        pytest.param("c201_ui10_2", None, id="capacity"),
        pytest.param("c201_ui16_4", None, id="costs"),
    ],
)
def test_a_filter_the_read_cannot_honour_is_refused(jobs_http, operation_id, prefix):
    """An unfiltered read answers; the same read with ``filter_ref`` is 400."""
    world = jobs_http.world
    job = f"job-sel-{world.uid}"
    world.admit(job)
    identifier = "" if prefix is None else prefix + job
    assert jobs_http.get(operation_id, identifier).status_code == 200
    refused = jobs_http.get(operation_id, identifier, "filter_ref=anything")
    assert problem(refused) == (400, "invalid_request")


@pytest.mark.parametrize(
    "operation_id",
    [
        pytest.param("arch_c12_4", id="ledger"),
        pytest.param("c201_ui10_2", id="capacity"),
        pytest.param("c201_ui16_4", id="costs"),
    ],
)
def test_a_cursor_on_a_read_without_pages_is_refused(jobs_http, operation_id):
    """The current-ledger read and the frames have no next page: a cursor is 400."""
    world = jobs_http.world
    job = f"job-cur-{world.uid}"
    world.admit(job)
    identifier = f"ledger-{job}" if operation_id == "arch_c12_4" else ""
    assert problem(jobs_http.get(operation_id, identifier, "cursor=x")) == (400, "invalid_request")


def test_pages_of_one_show_every_job_and_ledger_once_under_a_natural_collation(jobs_http):
    """Identifiers whose natural-language order differs from the byte order the page is sorted
    in: every page of one follows the last, skipping and repeating nothing. The database's own
    collation must order them differently, or this would prove nothing."""
    world = jobs_http.world
    assert world.value("SELECT 'job-a' < 'job-B'") is True, "the database collates bytewise"
    names = ["job-a", "job-B", "job-c", "job-D"]
    for name in names:
        world.admit(f"{name}-{world.uid}")
    for op, prefix in (("arch_c11_1", ""), ("arch_c12_1", "ledger-")):
        seen, cursor = [], ""
        for _ in range(len(names) + 1):
            page = jobs_http.json(op, query="limit=1" + (f"&cursor={cursor}" if cursor else ""))
            seen += [i["ledger_id"] if prefix else i["spec"]["job_id"] for i in page["items"]]
            cursor = page["next_cursor"]
            if cursor is None:
                break
        assert seen == sorted(f"{prefix}{n}-{world.uid}" for n in names)


def test_text_no_row_can_hold_is_the_requests_fault(jobs_http):
    """A NUL never names a row: 400, not an unknown authority."""
    refused = jobs_http.get("arch_c11_1", "", "filter_ref=a%00b")
    assert problem(refused) == (400, "invalid_request")


def test_an_identifier_no_row_can_hold_is_refused_before_any_statement(jobs_http, monkeypatch):
    """A NUL in the path identifier (the transport may already refuse one) is 400 in the read,
    before any connection is opened (declared seam: the store's ``connect``)."""
    world = jobs_http.world
    grant = jobs_grant("principal-nul", world.tenant_id, world.scope_id, datetime.now(UTC))
    opened: list[str] = []
    monkeypatch.setattr(world.owner.store, "_connect", lambda: opened.append("connect"))
    cases = (("arch_c11_2", "job\x00x", {}), ("arch_c11_1", "", {"filter_ref": "a\x00b"}))
    for operation_id, identifier, query in cases:
        with pytest.raises(CommandRefusal) as refused:
            world.owner.read(operation_id, grant, identifier, query, lambda ref: None)
        assert (refused.value.status, refused.value.guard) == (400, "text_unrepresentable")
    assert opened == []
