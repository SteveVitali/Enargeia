"""Support attachments on PostgreSQL: accepted in the one act, read at a cut, refused whole
(D202 checks 13 and scenario R01; D201 designed fixture 21). Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import Attached, Unread, support_at
from engine.semantic_acceptance import AcceptedAssertion, read_accepted_assertion
from tests.support.canonical_commits import (
    TENANT,
    CommitWorld,
    d201_designed_fixture,
    d202_scenario,
)
from tests.support.reconciliation import Answers
from tests.support.semantic_acceptance import STATUS_ID
from tests.support.semantic_eligibility import AssertionWorld
from tests.support.support_attachments import FIRST, attach, attachment, support_act

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection]
ROWS = ("assertion_version", "support_attachment", "support_observation", "accepted_artifact")


def status(conn: Any) -> AcceptedAssertion:
    found = read_accepted_assertion(conn, TENANT, STATUS_ID)
    conn.rollback()
    assert found is not None
    return found


def rows(conn: Any) -> dict[str, int]:
    found = {t: CommitWorld(conn).count(f"engine_p2.{t}") for t in ROWS}
    conn.rollback()
    return found


def supported_by(conn: Any, cut: int) -> list[tuple[str, ...]]:
    found = support_at(conn, TENANT, [status(conn)], {"A": cut}, 10)
    conn.rollback()
    return [a.observations for a in found if isinstance(a, Attached)]


def test_a_later_observation_supports_the_assertion_from_its_own_commit(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    """R01: O2 repeats O1's occurrence and makes no new fact. Designed fixture 21: support at K1
    excludes the attachment of K2."""
    assert d202_scenario(0)["expected"]["new_semantic_fact_on_O2"] is False
    assert "knownK1 support excludesK2attachment" in d201_designed_fixture(21)["expected"]
    conn = support_scopes()
    before, counted = status(conn), rows(conn)
    act = support_act(assertions)
    proposal = attach(conn, assertions, before, "again")
    accepted = act.commit(conn, proposal, {}, tenant_id=TENANT)
    assert accepted.assertions == () and accepted.acceptance.members == (("A", 3),)
    assert supported_by(conn, 2) == [] and supported_by(conn, 3) == [("again",)]
    assert status(conn) == before  # neither the body nor its interval
    assert rows(conn) == counted | {
        "support_attachment": 1, "support_observation": 1,
        "accepted_artifact": counted["accepted_artifact"] + 2,
    }  # fmt: skip
    replayed = act.commit(conn, proposal, {}, tenant_id=TENANT)
    assert replayed.acceptance.replayed and supported_by(conn, 9) == [("again",)]
    again = attach(conn, assertions, before, "again", base=3, name="twice")
    assert refused(conn, act, again) == ("conflict", "observation_already_cited")
    further = attach(conn, assertions, before, "once-more", base=3, name="further")
    act.commit(conn, further, {}, tenant_id=TENANT)
    assert supported_by(conn, 9) == [("again",), ("once-more",)]


def refused(conn: Any, act: Any, proposal: Any) -> tuple[str, str]:
    """The refusal, once nothing was written."""
    before = rows(conn)
    with pytest.raises(CommitRefusal) as caught:
        act.commit(conn, proposal, {}, tenant_id=TENANT)
    assert rows(conn) == before
    return caught.value.disposition, caught.value.code


@pytest.mark.parametrize(
    ("name", "refusal"),
    [
        ("other-epoch", ("invalid", "observation_of_another_record")),  # R01: O3
        ("unbound", ("invalid", "reference_unresolved")),
        ("nowhere", ("invalid", "reference_unresolved")),
        ("changed", ("unavailable", "restatement_unknown")),
        (FIRST, ("conflict", "observation_already_cited")),
    ],
)
def test_what_does_not_repeat_the_assertion_is_no_support(
    support_scopes: Connect, assertions: AssertionWorld, name: str, refusal: tuple[str, str]
) -> None:
    conn = support_scopes()
    proposal = attach(conn, assertions, status(conn), name)
    assert refused(conn, support_act(assertions), proposal) == refusal


def test_an_owner_says_whether_another_record_states_the_same(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    proposal = attach(conn, assertions, status(conn), "changed")
    for answer, refusal in (
        (False, ("invalid", "meaning_not_restated")),
        (None, ("unavailable", "restatement_unknown")),
        ("yes", ("unavailable", "restatement_unknown")),
    ):
        assert refused(conn, support_act(assertions, Restating(answer)), proposal) == refusal
    support_act(assertions, Restating(True)).commit(conn, proposal, {}, tenant_id=TENANT)
    assert supported_by(conn, 3) == [("changed",)]


class Restating(Answers):
    def restates(self, conn: Any, tenant: str, assertion: Any, observation: Any) -> Any:
        return self._give(assertion["assertion_id"], observation["id"])


def test_a_corrected_observation_and_a_closed_assertion_get_no_support(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    world = CommitWorld(conn)
    proposal = attach(conn, assertions, status(conn), "again")
    world.x("UPDATE engine_p2.native_observation SET supersedes_observation_id = 'again'"
            " WHERE observation_id = 'once-more'")  # fmt: skip
    conn.commit()
    act = support_act(assertions)
    assert refused(conn, act, proposal) == ("stale", "observation_corrected")
    act.commit(conn, attach(conn, assertions, status(conn), "once-more", name="other"), {},
               tenant_id=TENANT)  # fmt: skip
    world.x("INSERT INTO engine_p2.assertion_closure VALUES"
            " ('fixture-assertion-1', '1', 'A', 2, 3, 'superseded', 'decision')")  # fmt: skip
    conn.commit()
    late = attach(conn, assertions, status(conn), "again", base=3, name="late")
    assert refused(conn, act, late) == ("stale", "assertion_closed")


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ({"digest": "0" * 64}, ("invalid", "reference_unresolved")),
        ({"version": "2"}, ("invalid", "reference_unresolved")),
        ({"kind": "Assertion"}, ("invalid", "reference_unresolved")),
    ],
)
def test_the_assertion_is_named_by_its_exact_record(
    support_scopes: Connect, assertions: AssertionWorld, change: dict[str, str], refusal: Any
) -> None:
    conn = support_scopes()
    ref = status(conn).ref.to_json() | change
    proposal = attach(conn, assertions, status(conn),
                      items=lambda lineage: [attachment(ref, ["again"], lineage)])  # fmt: skip
    assert refused(conn, support_act(assertions), proposal) == refusal


@pytest.mark.parametrize(
    "harm",
    [
        "DELETE FROM engine_p2.support_observation",
        "INSERT INTO engine_p2.support_observation SELECT scope_id, attachment_id, version,"
        " 'once-more' FROM engine_p2.support_attachment",
        'UPDATE engine_p2.artifact_version SET body = body || \'{"produced_at":'
        " \"2026-11-12T12:18:00Z\"}' WHERE kind = 'SupportAttachment'",
        "UPDATE engine_p2.support_attachment SET assertion_id = 'fixture-assertion-2'",
        "WITH o AS (DELETE FROM engine_p2.support_observation)"
        " DELETE FROM engine_p2.support_attachment",
    ],
)
def test_rows_that_differ_from_the_accepted_body_are_no_answer(
    support_scopes: Connect, assertions: AssertionWorld, harm: str
) -> None:
    conn = support_scopes()
    before = status(conn)
    act = support_act(assertions)
    proposal = attach(conn, assertions, before, "again")
    act.commit(conn, proposal, {}, tenant_id=TENANT)
    conn.execute(harm.encode())
    conn.commit()
    with pytest.raises(CommitRefusal) as replayed:
        act.commit(conn, proposal, {}, tenant_id=TENANT)
    assert replayed.value.disposition == "unavailable"
    conn.rollback()
    (found,) = support_at(conn, TENANT, [before], {"A": 3}, 10)  # moved or gone, it is missed
    assert isinstance(found, Unread) and len(found.uses) == 1
    assert (found.name, found.scope_id) == ("attachment-attach", "A")
