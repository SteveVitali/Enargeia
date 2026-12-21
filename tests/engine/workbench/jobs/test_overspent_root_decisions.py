"""A budget decision is not offered on an overspent root (ADR-128 §2): a decision restates the
approved limits with the root's spent and reserved, and G6 refuses ``spent + reserved > limit``,
so no decision could adopt it; the action says so instead of being refused after review."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

from engine.execution import Appointment, LedgerView, RootLedger, Usage
from engine.workbench.jobs import budget_decisions
from tests.support.execution import T0, limits

NOW = T0 + timedelta(hours=1)
GRANT = SimpleNamespace(tenant_id="t1", principal_id="owner-1")
OWNERS = frozenset({Appointment("t1", "owner-1")})


def _blocked(ledger: RootLedger) -> str | None:
    view = LedgerView(ledger, "limits:ledger-1", "s1", "t1", NOW)
    adoption = SimpleNamespace(revision=None, body_sha256=None)
    return budget_decisions.blocked(
        GRANT, view, adoption, OWNERS, object(), NOW, member=True  # type: ignore[arg-type]
    )


def test_a_decision_is_offered_within_the_limits_and_blocked_once_overspent() -> None:
    approved = limits(requests=1, cash_minor_units=0, cash_currency="USD")
    book = RootLedger("ledger-1", "job-1", approved, opened_at=NOW)
    book = book.reserve("a1", Usage.of(attempts=1, requests=1), NOW)
    assert _blocked(book) is None
    over = book.reserve_past_limit("l1", Usage.of(requests=1), NOW)
    assert _blocked(over) == "budget_overspent"
