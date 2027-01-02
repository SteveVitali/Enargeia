"""The questions of accepted assertions on PostgreSQL: found by what the rows say, read complete, at
a cut, for one tenant. Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.normalization import database_clock
from engine.reconciliation import AcceptedQuestions, Reconciled, StoredQuestions
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_eligibility import StoredControls
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness
from tests.support.reconciliation import names
from tests.support.release_holds import NO_HOLDS
from tests.support.semantic_acceptance import PERMIT, RELATION_ID, STATUS_ID
from tests.support.semantic_eligibility import STATUS, AssertionWorld
from tests.support.support_attachments import (
    FIRST,
    attach,
    later_status,
    native_status,
    support_act,
)

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection]
ABSENT = "reconciliation_absent"


def reader(use: FixtureUse | None = None) -> AcceptedQuestions:
    generations: Any = SimpleNamespace()
    controls = StoredControls(available_witness, generations)
    return AcceptedQuestions(StoredQuestions(), use or FixtureUse(), controls, NO_HOLDS)


def reading(conn: Any, tenant: str = TENANT, use: FixtureUse | None = None) -> Any:
    return reader(use).reading(conn, tenant, database_clock(conn))


def answered(conn: Any, assertion: str, **options: Any) -> Reconciled:
    question = reading(conn).about(assertion).question.question_id
    found = reading(conn).read(question, **options)
    (told,), _ = reader().released(conn, TENANT, [found], database_clock)
    conn.rollback()
    assert not isinstance(told, CommitRefusal)
    return told.answer()


def say(conn: Any, assertions: AssertionWorld, name: str, base: int, **members: Any) -> None:
    """Accept another assertion about the permit's status."""
    proposal = later_status(conn, assertions, name, base, **members)
    identity = {f"effect-{name}": AssertionIdentity(name, "1")}
    support_act(assertions).commit(conn, proposal, identity, tenant_id=TENANT)


def one_value(conn: Any) -> None:
    CommitWorld(conn).x("UPDATE engine_p2.predicate_revision SET multiplicity = 'one'")
    conn.commit()


def code(read: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        read()
    return caught.value.code


def test_the_accepted_change_states_two_questions(support_scopes: Connect) -> None:
    conn = support_scopes()
    listing = reading(conn).listing()
    assert len(listing.question_ids) == 2 and not listing.unknown
    status, relation = (reading(conn).about(i.assertion_id) for i in (STATUS_ID, RELATION_ID))
    assert {status.question.question_id, relation.question.question_id} == set(listing.question_ids)
    assert status.question.subject["id"] == PERMIT
    assert set(reading(conn).listing(PERMIT).question_ids) == set(listing.question_ids)
    for found in (status, relation):
        question = found.question
        for only in (question.question_id, question.predicate["id"]):
            assert reading(conn).listing(only).question_ids == (question.question_id,)
    assert reading(conn).listing("nothing").question_ids == ()


def test_a_later_value_counts_from_its_own_commit(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    one_value(conn)
    say(conn, assertions, "later", 2, value=native_status("F"))
    found = answered(conn, "later")
    assert (names(found.assertions), found.cut) == (["fixture-assertion-1", "later"], {"A": 3})
    # the source says no time: nobody knows whether P and F held together
    assert (found.judgement.state, found.judgement.reasons[0]) == ("unknown", "valid_time_unknown")
    assert len(found.judgement.alternatives) == 2
    earlier = answered(conn, "later", cut={"A": 2, "B": 2})
    assert names(earlier.assertions) == ["fixture-assertion-1"]
    assert earlier.judgement.state == "supported_single"
    assert [e.sequence for e in found.events] == [2, 3]
    question = found.question.question_id
    for torn in ({"A": 2}, {"B": 2}):  # one atomic group over both: neither is a cut without it
        assert code(partial(reading(conn).read, question, torn)) == "inconsistent_knowledge_vector"
    # a whole cut that names no scope of the question does not say that nothing was asserted
    assert code(lambda: reading(conn).read(question, {"B": 1})) == "reconciliation_unknown"


def test_an_attachment_is_told_with_its_assertion(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    before = reading(conn).about(STATUS_ID.assertion_id)
    held = before.told[0][0]
    accepted = StoredQuestions().group(conn, TENANT, held.group_id)
    (status,) = [a for a in accepted if a.identity == STATUS_ID]
    support_act(assertions).commit(
        conn, attach(conn, assertions, status, "again"), {}, tenant_id=TENANT
    )
    found = answered(conn, STATUS_ID.assertion_id)
    assert names(found.attachments) == ["attachment-attach"]
    assert [e.action for e in found.events] == ["assertion accepted", "support attached"]
    assert found.assertions == (status.ref,)
    assert found.whole and found.cut == {"A": 3}
    conn.execute(b"UPDATE engine_p2.support_attachment SET assertion_id = 'fixture-assertion-2'")
    conn.commit()
    moved = answered(conn, STATUS_ID.assertion_id)
    assert (moved.judgement.state, moved.whole) == (found.judgement.state, False)
    assert moved.attachments == () and moved.cut == {"A": 2}


def test_evidence_corrected_since_is_read_from_the_store(support_scopes: Connect) -> None:
    """The observation it rests on is corrected by another, and not the other way round."""
    conn = support_scopes()
    one_value(conn)
    assert answered(conn, STATUS_ID.assertion_id).judgement.state == "supported_single"
    CommitWorld(conn).x(
        "UPDATE engine_p2.native_observation SET supersedes_observation_id = %s"
        " WHERE observation_id = 'again'", FIRST,
    )  # fmt: skip
    conn.commit()
    assert StoredQuestions().corrected(conn, TENANT, [FIRST, "again"]) == {FIRST}
    found = answered(conn, STATUS_ID.assertion_id).judgement
    assert (found.state, found.reasons[0]) == ("unknown", "evidence_corrected")


def test_a_group_whose_rows_are_not_whole_takes_the_answer(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    say(conn, assertions, "later", 2)
    assert answered(conn, "later").whole
    conn.execute(b"DELETE FROM engine_p2.assertion_index WHERE assertion_id = 'later'")
    conn.commit()
    found = answered(conn, STATUS_ID.assertion_id)
    assert (found.judgement.state, found.whole) == ("unavailable", False)
    assert names(found.assertions) == [STATUS_ID.assertion_id]


def test_a_closed_assertion_does_not_count_and_stays_in_the_history(
    support_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    say(conn, assertions, "later", 2)
    CommitWorld(conn).x(
        "INSERT INTO engine_p2.assertion_closure VALUES"
        " ('fixture-assertion-1', '1', 'A', 2, 3, 'superseded', 'decision')"
    )
    conn.commit()
    found = answered(conn, STATUS_ID.assertion_id)
    assert names(found.assertions) == ["later"]
    assert [e.action for e in found.events] == [
        "assertion accepted", "assertion accepted", "assertion closed: superseded",
    ]  # fmt: skip


def test_another_tenant_finds_none_of_it(support_scopes: Connect) -> None:
    conn = support_scopes()
    question = reading(conn).about(STATUS_ID.assertion_id).question.question_id
    assert reading(conn, "t2").listing().question_ids == ()
    assert code(lambda: reading(conn, "t2").read(question)) == ABSENT
    assert code(lambda: reading(conn, "t2").about(STATUS_ID.assertion_id)) == ABSENT


def test_a_withdrawn_use_and_an_impossible_cut_are_refused(support_scopes: Connect) -> None:
    conn = support_scopes()
    question = reading(conn).about(STATUS_ID.assertion_id).question.question_id
    binding = STATUS["current_policy_binding"]["f1_evaluation"]["id"]
    withdrawn = FixtureUse(denied={binding})
    assert code(lambda: reading(conn, use=withdrawn).read(question)) == ABSENT
    assert code(lambda: reading(conn).read(question, {"A": 9})) == "inconsistent_knowledge_vector"
    CommitWorld(conn).x("UPDATE g2_contract.control_scope SET barrier_installed = true"
                        " WHERE scope_id = 'A'")  # fmt: skip
    assert code(lambda: reading(conn).read(question)) == ABSENT
