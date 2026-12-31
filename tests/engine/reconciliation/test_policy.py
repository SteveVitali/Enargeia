"""Who says how a predicate is reconciled (09 §4.3: authority only by a policy with evidence)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.codec import VersionRef
from engine.reconciliation.policy import PRESERVE, ScopedAuthority, stated_policy
from tests.support.reconciliation import YEAR, Answers, question

REF = VersionRef("ReconciliationPolicy", "p", "1", "f" * 64)
AUTHORITY = ScopedAuthority(REF, ("p", "1"), "Permit", YEAR, frozenset({"r"}), (REF,), ("A", 1))
CONN: Any = None


def _ask(answer: Any, cut: int = 1) -> Any:
    return stated_policy(Answers(answer), CONN, "t", question(), {"A": cut})


def test_every_assertion_is_kept_by_default_and_where_an_owner_says_so() -> None:
    assert stated_policy(None, CONN, "t", question(), {}) == PRESERVE
    assert _ask(PRESERVE) == PRESERVE
    assert _ask(AUTHORITY) is AUTHORITY


@pytest.mark.parametrize(
    "answer",
    [
        None, "majority_vote", "latest", RuntimeError("lost"),
        replace(AUTHORITY, evidence=()),
        replace(AUTHORITY, resources=frozenset()),
        replace(AUTHORITY, resources=["r"]),  # type: ignore[arg-type]
        replace(AUTHORITY, evidence=("the registry is official",)),  # type: ignore[arg-type]
        replace(AUTHORITY, known=("A", 2)),
        replace(AUTHORITY, known=("B", 0)),
    ],
)  # fmt: skip
def test_another_strategy_or_an_authority_without_evidence_is_unknown(answer: Any) -> None:
    assert _ask(answer) is None


def test_without_a_cut_what_the_owner_states_is_known() -> None:
    own = replace(AUTHORITY, known=("registry", 7))
    assert stated_policy(Answers(own), CONN, "t", question(), None) is own
    assert _ask(own) is None
    assert stated_policy(Answers(replace(own, evidence=())), CONN, "t", question(), None) is None


def test_a_deadlock_stays_a_deadlock() -> None:
    with pytest.raises(psycopg.errors.DeadlockDetected):
        _ask(psycopg.errors.DeadlockDetected())
