"""Caller inputs are checked before any database work, and derived references are injective
(ADR-107). These run without PostgreSQL: the connection given is one that fails on any use, so a
check that passed would surface as ``UnusedConnection``."""

from __future__ import annotations

from typing import Any

import pytest

from engine import execution as ex
from engine.execution import AttemptOutcome, ExecutionRefusal, Usage
from tests.support.execution import AUTHORITY, attempt, context, plan


class Text(str):
    """A ``str`` subclass: identifiers are exact strings, never a subclass."""


BAD_IDS = [
    pytest.param("", id="empty"),
    pytest.param("x" * 257, id="oversize"),
    pytest.param(7, id="not-a-string"),
    pytest.param(Text("a1"), id="str-subclass"),
]


class UnusedConnection:
    """A connection that must never be reached: every attribute access fails."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the database was reached ({name}) before the input check")


CONN: Any = UnusedConnection()


def refused(code: str):  # type: ignore[no-untyped-def]
    return pytest.raises(ExecutionRefusal, match=f"^{code}")


@pytest.mark.parametrize("attempts", [0, 2])
def test_a_claim_reserves_exactly_one_attempt(attempts: int) -> None:
    """A claim's reservation names exactly one attempt (G4: one attempt per dispatch)."""
    with refused("invalid_budget"):
        ex.claim(CONN, "job-a", "a1", Usage.of(attempts=attempts), context())


@pytest.mark.parametrize("bad", BAD_IDS)
def test_an_attempt_identifier_is_bounded(bad: str) -> None:
    """``attempt_id`` is 1-256 characters (G4 Attempt ``attempt_id``), at claim and outcome."""
    with refused("invalid_identifier"):
        ex.claim(CONN, "job-a", bad, attempt(), context())
    with refused("invalid_identifier"):
        AttemptOutcome(bad, "known_no_effect", "transient", attempt())


@pytest.mark.parametrize("bad", BAD_IDS)
def test_lookup_and_cancellation_references_are_bounded(bad: str) -> None:
    """``lookup_id`` and a cancellation's ``authority_ref`` are 1-256 characters."""
    with refused("invalid_identifier"):
        ex.reconcile(
            CONN, "job-a", "unknown", lookup_id=bad, lookup=Usage.of(requests=1), actual=None,
            context=context(),
        )  # fmt: skip
    with refused("invalid_identifier"):
        ex.cancel(CONN, "cancel-job-a", bad, context())


@pytest.mark.parametrize(
    "lookup",
    [pytest.param(Usage.of(), id="zero"), pytest.param(Usage.of(attempts=1), id="no-request")],
)
def test_a_lookup_charges_at_least_one_request(lookup: Usage) -> None:
    """A reconciliation lookup is never free, so unknown findings cannot repeat without bound
    (G4-JOB-27)."""
    with refused("invalid_budget"):
        ex.reconcile(
            CONN, "job-a", "unknown", lookup_id="r1", lookup=lookup, actual=None,
            context=context(),
        )  # fmt: skip


def test_an_unknown_finding_value_is_refused() -> None:
    with refused("invalid_outcome"):
        ex.reconcile(
            CONN, "job-a", "maybe", lookup_id="r1", lookup=Usage.of(requests=1),  # type: ignore[arg-type]
            actual=None, context=context(),
        )  # fmt: skip


def test_a_tenantless_job_is_refused_before_any_database_work() -> None:
    with refused("tenant_required"):
        ex.register_job(CONN, plan(tenant_id=None), AUTHORITY, context())


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("effect_state", "done"),
        ("failure_class", "flaky"),
        ("result_ref", ""),
        ("result_ref", "r" * 257),
        ("observed_clock_basis", "wall"),
        ("retry_after_seconds", float("nan")),
        ("actual", {"attempts": 1}),
    ],
)
def test_an_attempt_outcome_holds_only_contract_values(field: str, value: object) -> None:
    """Every field of an outcome is a G4 Attempt value before it reaches a document."""
    fields: dict[str, Any] = {
        "attempt_id": "a1",
        "effect_state": "known_no_effect",
        "failure_class": "transient",
        "actual": attempt(),
        field: value,
    }
    with pytest.raises(ExecutionRefusal):
        AttemptOutcome(**fields)


def test_scoped_references_are_injective_where_joined_strings_collide() -> None:
    """``a:b`` + ``c`` and ``a`` + ``b:c`` (and the ``/`` form) joined by a separator collide;
    their scoped references do not, and every reference fits the 256-character bound."""
    pairs = [("a:b", "c"), ("a", "b:c"), ("a/b", "c"), ("a", "b/c"), ("a#b", "c"), ("a", "b#c")]
    refs = {ex.scoped_ref("attempt", job, att) for job, att in pairs}
    assert len(refs) == len(pairs)
    assert f"{'a:b'}:{'c'}" == f"{'a'}:{'b:c'}"  # the old document id form collided
    longest = ex.scoped_ref("attempt", "j" * 256, "a" * 256)
    assert len(longest) <= 256 and "#" not in longest
    assert ex.scoped_ref("attempt", "a", "b") != ex.scoped_ref("lookup", "a", "b")


def test_a_reservation_and_a_lookup_must_be_usage_values() -> None:
    """A mapping is not a ``Usage``: the claim and the lookup refuse it as an invalid budget."""
    with refused("invalid_budget"):
        ex.claim(CONN, "job-a", "a1", {"attempts": 1}, context())  # type: ignore[arg-type]
    with refused("invalid_budget"):
        ex.reconcile(
            CONN, "job-a", "unknown", lookup_id="r1", lookup={"requests": 1},  # type: ignore[arg-type]
            actual=None, context=context(),
        )  # fmt: skip


def test_a_cancellation_scope_and_a_ledger_identifier_are_bounded() -> None:
    """The cancellation scope a caller names and the ledger a budget-root read names are
    1-256-character identifiers, checked before any database work."""
    for bad in ("", "c" * 257):
        with refused("invalid_identifier"):
            ex.cancel(CONN, bad, "authority:cancel", context())
        with refused("invalid_identifier"):
            ex.root_budget_state(CONN, bad, context())
