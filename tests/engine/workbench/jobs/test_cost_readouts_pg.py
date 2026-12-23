"""Cost readouts over the installed attempt, work and cash rows of one original root.

Every attempt, work entry and payment is one line counted once; unknown cash stays null and keeps
the whole cost unknown; currencies are never mixed. Without the mount's exact allocation policy
the page stays an unknown frame (its other tests).
"""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest

from engine.codec import parse
from engine.schemas import json_instance
from engine.workbench.commands import Ref
from engine.workbench.jobs import JobsOwner, cost_readouts
from tests.engine.workbench.jobs.support import count_statements
from tests.support.paths import REPO_ROOT
from tests.support.work_items import WorkRows, job_ref

pytestmark = pytest.mark.pg
COSTS = "c201_ui16_4"
POLICY = Ref("urn:test:policies", "AllocationPolicy", "allocation-1", "1", "f" * 64)


class Costs:
    """A finished root with one work item, read under a connected allocation policy."""

    def __init__(self, http) -> None:
        self.http, self.world, self.rows = http, http.world, WorkRows(http.world)
        uid = self.world.uid
        self.job, self.item, self.root = f"job-{uid}", f"work-{uid}", f"ledger-job-{uid}"
        self.world.admit(self.job)
        self.world.adopt(self.root)
        self.world.worker.run_once()
        self.rows.item(self.item, self.job)
        self.ref = job_ref(self.world, self.job)
        self.world.owner.allocation_policy = POLICY

    def entry(self, **changes: Any) -> str:
        known = {"root": self.root, "budget_ref": self.root} | changes
        return self.rows.entry(self.item, self.ref, **known)["document_id"]

    def page(self):
        return self.http.json(COSTS, query=f"filter_ref={self.root}")

    def readout(self):
        (found,) = self.page()["items"]
        return found

    def only_other_roots_are_shown(self, *also: str) -> None:
        """The inconsistent root (and ``also``) is withheld whole and said so; another is shown."""
        sound = f"job-sound-{self.world.uid}"
        self.world.admit(sound)
        page = self.http.json(COSTS)
        roots = [item["root_refs"][0]["id"] for item in page["items"]]
        assert roots == [f"ledger-{sound}"]
        assert "cost_readout_inconsistent" in page["omission_codes"]
        assert page["completeness"] == "partial"
        assert not any(root in str(page["items"]) for root in (self.root, *also))

    def lines(self, stage: str):
        return [line for line in self.readout()["lines"] if line["stage"] == stage]


@pytest.fixture
def costs(jobs_http) -> Costs:
    return Costs(jobs_http)


def test_each_attempt_is_one_line_of_unknown_cost(costs):
    """An attempt is one line whatever its documents (claim and outcome); the cash and human time
    no row records stay null and the whole cost unknown."""
    readout = costs.readout()
    (line,) = costs.lines("acquire")
    assert line["effect_key"] == f"effect-{costs.job}" and line["attempt_id"]
    assert (line["cash"], line["currency"], line["active_seconds"], line["wait_seconds"]) == (
        (None,) * 4
    )
    assert line["basis"] == "unknown" and line["receipt_ref"]["id"].endswith("#outcome")
    assert readout["known_subtotals"] == [] and readout["unpriced_categories"] == ["acquire"]
    assert readout["whole_cost_known"] is False
    assert readout["correct_useful_count"] is readout["cost_per_correct_useful"] is None
    assert (readout["basis"], readout["allocation_policy_ref"]) == ("actual", POLICY.wire())
    assert [ref["id"] for ref in readout["root_refs"]] == [costs.root]
    fields = json_instance(
        parse((REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json").read_bytes())
    )["$defs"]["CostReadout"]
    assert set(readout) == set(fields["required"])
    assert set(line) == set(fields["properties"]["lines"]["items"]["required"])


def test_every_attempt_of_every_job_of_the_root_is_counted_once(costs):
    """A retried child's attempts are separate lines of the same root."""
    world, child = costs.world, f"child-{costs.world.uid}"
    root = f"job-again-{world.uid}"
    world.admit(root)
    world.admit(child, parent=root)
    world.adopt(f"ledger-{root}")
    world.handler.script[child] = ["unknown"]
    world.worker.run_once()
    (readout,) = costs.http.json(COSTS, query=f"filter_ref=ledger-{root}")["items"]
    attempts = [line["attempt_id"] for line in readout["lines"]]
    assert len(attempts) == len(set(attempts)) == 2


def test_human_time_is_recorded_once_and_never_waiting_time(costs):
    """One physical interval cited by two activity rows is one line; waiting is separate and an
    unknown active time stays null."""
    first = costs.entry()
    costs.entry(evidence=first)
    unknown = costs.entry(row_active=None, active_seconds=None, phase="OSS")
    (line,) = costs.lines("admin")
    assert (line["line_id"], line["active_seconds"], line["wait_seconds"]) == (first, 20, 1080)
    assert (line["cash"], line["basis"]) == (None, "actual")
    (other,) = costs.lines("OSS")
    assert (other["line_id"], other["active_seconds"]) == (unknown, None)


def test_paid_cash_is_totalled_per_currency_and_never_mixed(costs):
    """Paid entries are actual major-unit cash, a refund negative; each currency has its own
    subtotal; an unpaid entry's amount stays unknown and an inflow is no cost."""
    uid, rows = costs.world.uid, costs.rows
    rows.cash(f"cash-1-{uid}", costs.root)
    rows.cash(f"cash-2-{uid}", costs.root, status="reconciled", amount_minor=1001)
    rows.cash(f"cash-3-{uid}", costs.root, direction="refund", amount_minor=200,
              refund_of=f"cash-1-{uid}", category="refunds")  # fmt: skip
    rows.cash(f"cash-4-{uid}", costs.root, currency="CAD", amount_minor=500)
    rows.cash(f"cash-5-{uid}", costs.root, status="estimated", paid_at=None, category="tax")
    rows.cash(f"cash-6-{uid}", costs.root, direction="inflow", category="receipts")
    readout = costs.readout()
    assert readout["known_subtotals"] == [
        {"currency": "CAD", "amount": 5},
        {"currency": "USD", "amount": 20.35},
    ]
    assert [line["cash"] for line in costs.lines("source_fees")] == [12.34, 10.01, 5]
    assert [line["cash"] for line in costs.lines("refunds")] == [-2]
    (unpaid,) = costs.lines("tax")
    assert (unpaid["cash"], unpaid["basis"], unpaid["receipt_ref"]) == (None, "unknown", None)
    assert costs.lines("receipts") == []
    assert readout["unpriced_categories"] == ["acquire", "tax"]


def test_another_budgets_or_tenants_cash_is_not_this_roots(costs, monkeypatch):
    """Only entries of the tenant naming this root as their budget are lines (read by a
    superuser: the answer does not depend on row security)."""
    uid, rows = costs.world.uid, costs.rows
    rows.cash(f"cash-none-{uid}", None)
    rows.cash(f"cash-else-{uid}", "ledger-elsewhere")
    world = costs.world
    monkeypatch.setattr(world, "connect", lambda: world.cluster.connect(world.db.name))
    monkeypatch.setattr(world.owner.store, "_connect", world.connect)
    with world.admin() as conn:
        conn.execute("INSERT INTO g2_contract.tenant VALUES ('cost-tenant', 0, 0, 'active')"
                     " ON CONFLICT DO NOTHING")  # fmt: skip
    tenant, world.tenant_id = world.tenant_id, "cost-tenant"
    rows.cash(f"cash-other-{uid}", costs.root)
    world.tenant_id = tenant
    assert costs.readout()["known_subtotals"] == []


def test_a_work_entry_of_a_hidden_item_is_withheld_and_said_so(costs):
    """An entry whose work item is outside the visible scopes is an omission, not a line."""
    hidden = f"hidden-{costs.world.uid}"
    costs.rows.item(hidden, costs.job, manual_duty_id="M02", scope_ref="hidden-scope")
    costs.rows.entry(hidden, costs.ref, root=costs.root, budget_ref=costs.root)
    page = costs.page()
    assert costs.lines("admin") == []
    assert page["omission_codes"] == [
        "cost_lines_restricted",
        "reconciliation_lookups_not_journaled",
    ]
    assert page["completeness"] == "partial"


@pytest.mark.parametrize(
    "disagreement",
    [
        pytest.param({"row_active": 21}, id="active-time"),
        pytest.param({"budget_ref": "ledger-elsewhere"}, id="another-budget"),
    ],
)
def test_a_work_row_that_disagrees_with_its_entry_is_never_shown(costs, disagreement):
    costs.entry(**disagreement)
    costs.only_other_roots_are_shown()


def test_one_interval_charged_to_two_roots_is_never_shown(costs):
    """The same entry document under two roots would be counted twice: both are withheld."""
    other = f"job-two-{costs.world.uid}"
    costs.world.admit(other)
    first = costs.entry(budget_ref=None)
    costs.entry(evidence=first, root=f"ledger-{other}", budget_ref=None)
    costs.only_other_roots_are_shown(f"ledger-{other}")


@pytest.mark.parametrize(
    "row",
    [
        pytest.param({"amount_minor": 1}, id="amount"),
        pytest.param({"currency": "CAD"}, id="currency"),
        pytest.param({"paid_at": "2026-11-13T12:00:00Z"}, id="paid-at"),
    ],
)
def test_a_cash_row_that_disagrees_with_its_entry_is_never_shown(costs, row):
    costs.rows.cash(f"cash-{costs.world.uid}", costs.root, row=row)
    costs.only_other_roots_are_shown()


def test_the_period_is_the_roots_life_and_contains_every_line(costs):
    """From the root's opening to the observation, widened to an earlier recorded entry."""
    opened = costs.readout()["period_start"]
    assert opened <= costs.readout()["period_end"]
    costs.entry()  # 2026-11-12T12:19:00Z, before the root was opened
    assert costs.readout()["period_start"] == "2026-11-12T12:19:00Z"


def test_a_root_with_more_lines_than_a_readout_holds_is_withheld_whole(costs, monkeypatch):
    monkeypatch.setattr(cost_readouts, "LINES_MAX", 1)
    costs.entry()
    page = costs.page()
    assert page["items"] == [] and "cost_readout_too_large" in page["omission_codes"]


def test_cost_readouts_page_by_root_ledger(costs):
    """One readout per visible root, paged and filtered by its ledger."""
    other = f"job-zz-{costs.world.uid}"
    costs.world.admit(other)
    first = costs.http.json(COSTS, query="limit=1")
    second = costs.http.json(COSTS, query=f"limit=1&cursor={first['next_cursor']}")
    roots = [page["items"][0]["root_refs"][0]["id"] for page in (first, second)]
    assert roots == sorted([costs.root, f"ledger-{other}"]) and second["next_cursor"] is None


def test_a_cost_page_holds_few_roots_and_continues(costs, monkeypatch):
    """However many are asked for, one page reads at most ``PAGE_MAX`` roots; its cursor reads
    the next ones."""
    monkeypatch.setattr(cost_readouts, "PAGE_MAX", 2)
    for number in range(4):
        costs.world.admit(f"job-cap{number}-{costs.world.uid}")
    pages, query = [], "limit=200"
    while True:
        pages.append(costs.http.json(COSTS, query=query))
        if pages[-1]["next_cursor"] is None:
            break
        query = f"limit=200&cursor={pages[-1]['next_cursor']}"
    assert [len(page["items"]) for page in pages] == [2, 2, 1]


def test_a_readout_reads_its_root_together_however_many_jobs_it_has(costs):
    """The attempts and the work items of a root are each read in one statement: a root with
    three more jobs, attempts and work entries costs no statement more."""
    world, counts = costs.world, []
    for size in (1, 4):
        root = f"job-size{size}-{world.uid}"
        for number in range(size):
            job = root if number == 0 else f"{root}-{number}"
            world.admit(job, parent=None if number == 0 else root)
            costs.rows.item(f"work-{job}", job)
            costs.rows.entry(f"work-{job}", job_ref(world, job), root=f"ledger-{root}",
                             budget_ref=f"ledger-{root}")  # fmt: skip
        world.adopt(f"ledger-{root}")
        world.worker.run_once()
        page = partial(costs.http.json, COSTS, query=f"filter_ref=ledger-{root}")
        statements, shown = count_statements(costs.http, page)
        assert len(shown["items"][0]["lines"]) == 2 * size
        counts.append(statements)
    assert counts[0] == counts[1]


def test_the_allocation_policy_is_an_exact_reference():
    """An unversioned reference names no exact policy: the owner refuses to be built with it."""
    with pytest.raises(ValueError, match="exact versioned"):
        JobsOwner(None, None, allocation_policy=Ref("urn:test", "AllocationPolicy", "a"))  # type: ignore[arg-type]
