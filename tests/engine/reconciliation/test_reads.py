"""A reader is told of a question by the accepted assertions whose use stands now, and one that is
withheld never makes the answer look surer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from functools import partial
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import AUTHORITATIVE, Reconciled, ScopedAuthority, reads
from tests.support.accepted_questions import CAUSE, QuestionWorld
from tests.support.canonical_commits import available_witness
from tests.support.normalization import AT, later
from tests.support.reconciliation import MANY, UNDATED, YEAR, Answers, copied, names, period, text
from tests.support.semantic_eligibility import EPOCH, TENANT

ABSENT = ("absent", "reconciliation_absent")
UNKNOWN = ("unavailable", "reconciliation_unknown")


@pytest.fixture
def world() -> QuestionWorld:
    return QuestionWorld()


def reading(world: QuestionWorld, at: datetime = AT, tenant: str = TENANT) -> Any:
    return world.reader().reading(world.conn, tenant, at)


def answered(world: QuestionWorld, question: str, **options: Any) -> Reconciled:
    found = reading(world).read(question, **options)
    (told,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    assert not isinstance(told, CommitRefusal)
    return told.answer()  # type: ignore[no-any-return]


def refusal(read: Callable[[], Any]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        read()
    return caught.value.disposition, caught.value.code


def test_the_answer_names_what_counts_and_the_cut_it_holds_at(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Issued", scope="B")
    world.records.attach("again", "a", "observation-again")
    world.records.marks["A"] = 9
    found = answered(world, question)
    assert (found.judgement.state, names(found.assertions)) == ("supported_single", ["a", "b"])
    assert names(found.attachments) == ["again"]
    assert found.cut == {"A": 2, "B": 1}  # the last told commit of each scope, no other
    world.records.close("b")
    assert answered(world, question).cut == {"A": 2, "B": 2}
    assert answered(world, question, cut={"A": 9, "B": 1}).cut == {"A": 9, "B": 1}  # the caller's
    assert found.question.predicate["id"] == "predicate.source_permit_status"
    assert found.whole


def test_the_history_is_every_commit_about_the_question_in_order(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.attach("again", "a", "observation-again")
    world.records.accept("b")
    world.records.close("a")
    found = answered(world, question)
    told = [
        (e.sequence, e.action, e.before and e.before.id, e.after and e.after.id, e.evidence)
        for e in found.events
    ]
    assert told == [
        (1, "assertion accepted", None, "a", ("observation-a",)),
        (2, "support attached", None, "again", ("observation-again",)),
        (3, "assertion accepted", None, "b", ("observation-b",)),
        (4, f"assertion closed: {CAUSE}", "a", None, ()),
    ]
    assert [e.at for e in found.events] == [later(60 * n) for n in (1, 2, 3, 4)]
    assert names(found.assertions) == ["b"] and found.attachments == ()  # the closed one is out


def test_a_question_whose_every_assertion_was_closed_has_no_answer(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.close("a")
    found = answered(world, question)
    assert (found.judgement.state, found.judgement.reasons[0]) == ("unknown", "nothing_asserted")
    assert found.assertions == () and len(found.events) == 2


# --- an exact cut ---------------------------------------------------------------------------------


def test_what_came_after_the_cut_does_not_count(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")  # A:1
    world.records.attach("again", "a", "observation-again")  # A:2
    world.records.accept("b", "Final")  # A:3
    world.records.close("a")  # A:4
    states = [answered(world, question, cut={"A": n}) for n in (1, 2, 3, 4)]
    assert [s.judgement.state for s in states] == [
        "supported_single", "supported_single", "conflict", "supported_single",
    ]  # fmt: skip
    assert [names(s.attachments) for s in states] == [[], ["again"], ["again"], []]
    assert [names(s.assertions) for s in states] == [["a"], ["a"], ["a", "b"], ["b"]]
    assert [len(s.events) for s in states] == [1, 2, 3, 4]


def test_a_question_nobody_had_asked_by_the_cut_is_absent(world: QuestionWorld) -> None:
    world.records.accept("other", valid_extent=UNDATED)
    question = world.records.accept("a")
    assert refusal(lambda: reading(world).read(question, {"A": 1})) == ABSENT


@pytest.mark.parametrize("beside", [{}, {"valid_extent": UNDATED}], ids=["same", "another extent"])
def test_a_cut_that_does_not_name_a_scope_with_an_assertion_is_no_whole_answer(
    world: QuestionWorld, beside: dict[str, Any]
) -> None:
    """Nobody can say whether that assertion was known by the cut, told or withheld."""
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final", scope="B", **beside)
    whole = answered(world, question, cut={"A": 1, "B": 1})
    assert whole.judgement.state == ("unknown" if beside else "conflict")
    for closed in (False, True):
        if closed:
            world.records.close("b")
        for withheld in (set(), {"use-b"}):
            world.use.denied = withheld
            found = answered(world, question, cut={"A": 1})
            assert (found.judgement.state, found.whole) == ("unavailable", False)
            assert found.judgement.reasons[0] == "evidence_unavailable"
            assert (names(found.assertions), found.cut) == (["a"], {"A": 1})
    assert answered(world, question).judgement.state == "supported_single"  # it was closed
    assert answered(world, question, cut={"A": 1, "B": 2}).judgement.state == "supported_single"


def test_a_question_only_in_scopes_the_cut_does_not_name_is_unknown(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    assert refusal(lambda: reading(world).read(question, {"B": 0})) == UNKNOWN
    world.use.denied.add("use-a")  # and one that may not be told of is as one that never was
    assert refusal(lambda: reading(world).read(question, {"B": 0})) == ABSENT


def test_another_version_in_a_scope_the_cut_does_not_name_is_not_said(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a")
    world.records.accept("b", scope="B", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    for cut, said in (({"A": 1}, False), ({"A": 1, "B": 1}, True)):
        found = answered(world, question, cut=cut)
        assert (found.whole, "other_predicate_version" in found.judgement.reasons) == (True, said)


def test_a_cut_that_was_never_reached_is_refused(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    assert refusal(lambda: reading(world).read(question, {"A": 2})) == (
        "invalid", "inconsistent_knowledge_vector",
    )  # fmt: skip


def test_the_vector_is_judged_before_the_question_is_looked_up(world: QuestionWorld) -> None:
    world.records.accept("a")
    for name in ("never-was", world.records.held[0].row.question_id):
        assert refusal(lambda name=name: reading(world).read(name, {"A": 9})) == (
            "invalid", "inconsistent_knowledge_vector",
        )  # fmt: skip


def test_support_goes_with_its_assertion_when_that_is_withheld_at_the_release(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a")
    world.records.accept("b", scope="B")
    world.records.attach("for-b", "b", "observation-again")
    found = reading(world).read(question)
    world.use.denied.add("use-b")
    (told,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    answer = told.answer()
    assert [e.after and e.after.id for e in answer.events] == ["a"]
    assert (names(answer.attachments), answer.cut) == ([], {"A": 1})


def test_a_cut_that_tears_an_atomic_group_is_no_cut(world: QuestionWorld) -> None:
    """Judged before anything is said of a scope that the cut does not name (canonical §11.4)."""
    question = world.records.accept("a", group="both")
    world.records.accept("b", scope="B", group="both")
    torn = ("invalid", "inconsistent_knowledge_vector")
    for cut in ({"A": 1}, {"B": 1}, {"A": 1, "B": 0}):
        assert refusal(partial(reading(world).read, question, cut)) == torn
    assert answered(world, question, cut={"A": 1, "B": 1}).whole
    world.records.forgotten.add("B")
    assert refusal(lambda: reading(world).read(question, {"A": 1, "B": 1})) == (
        "unavailable", "knowledge_vector_unavailable",
    )  # fmt: skip


# --- who may be told ------------------------------------------------------------------------------

LOST: dict[str, Callable[[QuestionWorld], Any]] = {
    "withheld": lambda w: w.use.denied.add("use-b"),
    "not judged": lambda w: w.use.unknown.add("use-b"),
    "a gate that fails": lambda w: w.use.raising.update({"use-b": ConnectionError("synthetic")}),
    "not readable": lambda w: w.records.unreadable.add("group-b-1"),
    "in a scope nobody can read": lambda w: w.conn.rows.pop("B"),
    "behind a barrier": lambda w: w.conn.rows.update(B=(EPOCH, True, True)),
}


@pytest.mark.parametrize("case", LOST)
def test_a_missing_assertion_takes_the_answer_and_nothing_names_it(
    world: QuestionWorld, case: str
) -> None:
    """The same words whichever way it is missing, whatever it says."""
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final", scope="B")
    world.records.attach("for-b", "b", "observation-again")
    assert answered(world, question).judgement.state == "conflict"
    LOST[case](world)
    found = answered(world, question)
    assert (found.judgement.state, names(found.assertions)) == ("unavailable", ["a"])
    assert found.judgement.reasons == ("evidence_unavailable", "dependence_not_assessed")
    assert (found.attachments, set(found.cut), found.whole) == ((), {"A"}, False)
    assert [e.after and e.after.id for e in found.events] == ["a"]


def test_a_conflict_among_those_told_stays_one(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final")
    world.records.accept("c", "Withdrawn")
    world.use.denied.add("use-c")
    found = answered(world, question).judgement
    assert (found.state, found.reasons[:2]) == (
        "conflict",
        ("values_differ", "evidence_unavailable"),
    )


@pytest.mark.parametrize("lost", ["denied", "unknown", "unreadable"])
def test_what_cannot_change_the_answer_and_is_not_told_leaves_no_trace(
    world: QuestionWorld, lost: str
) -> None:
    """The answer is the one of a world in which it never was."""
    question = world.records.accept("a", "Issued")
    world.records.attach("mine", "a", "observation-mine")
    without = answered(world, question)
    world.records.accept("b", "Final")
    world.records.attach("of-b", "b", "observation-of-b")
    world.records.close("b")
    world.records.attach("later", "a", "observation-later")
    world.records.accept("tenants", "Final", tenant="t2")
    if lost == "unreadable":
        world.records.unreadable.add("group-b-1")
        world.use.denied.add("use-later")
    else:
        getattr(world.use, lost).update({"use-b", "use-later"})
    assert answered(world, question) == without
    assert without.whole and without.cut == {"A": 2}


def test_a_question_none_may_be_told_of_is_as_one_that_never_was(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.accept("b")
    never = refusal(lambda: reading(world).read("never-was"))
    world.use.denied |= {"use-a", "use-b"}
    assert refusal(lambda: reading(world).read(question)) == never == ABSENT
    assert refusal(lambda: reading(world).about("a")) == ABSENT
    assert refusal(lambda: reading(world).about("never-was")) == ABSENT
    listing = reading(world).listing()
    assert (listing.question_ids, listing.unknown) == ((), False)
    world.use.denied.remove("use-b")
    world.use.unknown.add("use-b")
    assert refusal(lambda: reading(world).read(question)) == UNKNOWN
    assert reading(world).listing().unknown


def test_one_that_may_be_told_and_cannot_be_read_is_unknown_not_absent(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a")
    world.records.unreadable.add("group-a-1")
    assert refusal(lambda: reading(world).read(question)) == UNKNOWN
    assert refusal(lambda: reading(world).about("a")) == UNKNOWN


def test_another_tenants_assertion_is_said_of_by_nothing(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    theirs = world.records.accept("b", "Final", tenant="t2")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("supported_single", True)
    assert refusal(lambda: reading(world).read(theirs)) == ABSENT
    assert refusal(lambda: reading(world, tenant="t2").read(question)) == ABSENT


# --- what stands beside the question --------------------------------------------------------------


def test_another_value_over_another_time_leaves_the_answer_unknown(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final", scope="B", valid_extent=period("2026-01-01", "2030-01-01"))
    found = answered(world, question)
    assert (found.judgement.state, names(found.assertions)) == ("unknown", ["a"])
    assert found.judgement.reasons[0] == "other_valid_extent_undecided"
    world.use.denied.add("use-b")  # it still counts, and cannot be looked at
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("unavailable", False)
    assert found.judgement.reasons[0] == "evidence_unavailable"


def test_another_predicate_version_is_said_of_only_while_it_is_told(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    found = answered(world, question).judgement
    assert (found.state, "other_predicate_version" in found.reasons) == ("supported_single", True)
    for withheld in (world.use.denied, world.use.unknown):
        withheld.add("use-b")
        found = answered(world, question).judgement
        assert (found.state, "other_predicate_version" in found.reasons) == (
            "supported_single", False,
        )  # fmt: skip
        withheld.clear()


def test_the_owners_are_asked_about_this_question_and_cut(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Issued")
    for name in "ab":
        world.records.observe(f"observation-{name}", origin=f"capture-{name}")
    assert len(answered(world, question).judgement.groups) == 2
    world.dependence = Answers((copied("b", "a"),))
    world.policies = Answers(None)
    found = answered(world, question).judgement
    assert [names(g) for g in found.groups] == [["a", "b"]]
    assert found.reasons[0] == "policy_unknown"
    ((asked, cut),) = world.policies.asked
    assert (asked.question_id, cut) == (question, None)  # the latest that the snapshot holds
    answered(world, question, cut={"A": 2})
    assert world.policies.asked[-1][1] == world.dependence.asked[-1][1] == {"A": 2}


def test_evidence_that_was_corrected_supports_no_answer(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.corrections.add("observation-a")
    found = answered(world, question).judgement
    assert (found.state, found.reasons[0]) == ("unknown", "evidence_corrected")


@pytest.mark.parametrize("case", ["denied", "unknown", "no use"])
def test_an_attachment_that_may_not_be_told_leaves_no_trace(
    world: QuestionWorld, case: str
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "observation-again")
    without = answered(world, question)
    world.records.attach("later", "a", "observation-later")
    world.records.corrections.add("observation-later")
    if case == "no use":
        tenant, attached = world.records.attachments[1]
        world.records.attachments[1] = tenant, replace(attached, uses=())
    else:
        getattr(world.use, case).add("use-later")
    assert answered(world, question) == without
    world.records.broken.add("later")  # nor when its rows do not agree either
    assert answered(world, question) == without


def test_an_attachment_whose_rows_do_not_agree_takes_the_wholeness_and_not_the_state(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "observation-again")
    world.records.attach("later", "a", "observation-later")
    world.records.broken.add("later")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("supported_single", False)
    assert found.judgement.reasons == ("dependence_not_assessed", "evidence_unavailable")
    assert names(found.attachments) == ["again"] and "later" not in repr(found)
    first = reading(world).read(question)
    world.use.denied.add("use-later")  # by the second judgement it may not be told of
    (now,), _ = world.reader().released(world.conn, TENANT, [first], lambda conn: AT)
    assert not isinstance(now, CommitRefusal) and now.answer().whole


def test_what_is_attached_joins_groups_and_moves_no_state(world: QuestionWorld) -> None:
    """Whatever later support cites, and whatever becomes of it, only what shares an origin
    changes."""
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Issued")
    world.dependence = Answers(())
    before = answered(world, question).judgement
    assert before.reasons == ("independence_unknown",)
    world.records.attach("again", "a", "observation-b")
    found = answered(world, question).judgement
    assert [names(g) for g in found.groups] == [["a", "b"]] and found.reasons == ()
    asked = {n.id for n in world.dependence.asked[-1][0]}
    assert asked == {"a", "b", "observation-a", "observation-b"}
    world.records.attach("further", "a", "observation-further")  # no assertion rests on it
    answered(world, question)
    assert {n.id for n in world.dependence.asked[-1][0]} == asked | {"observation-further"}
    world.records.attachments.pop()
    assert replace(found, groups=before.groups, reasons=before.reasons) == before
    world.use.denied.add("use-again")
    assert answered(world, question).judgement == before


def test_support_that_was_corrected_later_is_said_and_no_longer_counts(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Issued")
    world.records.attach("again", "a", "observation-again")
    world.records.observe("observation-later", origin="observation-b")
    world.records.attach("later", "a", "observation-later")
    assert len(answered(world, question).judgement.groups) == 1
    world.records.corrections.add("observation-later")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("supported_single", True)
    assert "support_corrected" in found.judgement.reasons
    assert (names(found.attachments), len(found.judgement.groups)) == (["again"], 2)
    assert "later" in [e.after and e.after.id for e in found.events]
    world.records.close("a")  # what it supported does not count any more
    assert "support_corrected" not in answered(world, question).judgement.reasons


def test_attached_support_that_cannot_be_read_leaves_the_dependence_open(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "one", "two")
    world.dependence = Answers(())
    assert answered(world, question).judgement.reasons == ()
    for lose in (lambda: monkeypatch.setattr(reads, "OBSERVATIONS_MAX", 1),
                 lambda: (monkeypatch.undo(), world.records.observations.pop("two"))):  # fmt: skip
        lose()
        found = answered(world, question)
        assert found.judgement.reasons == ("dependence_not_assessed",)
        assert (found.judgement.state, names(found.attachments)) == ("supported_single", ["again"])


def test_an_owner_known_in_a_scope_of_its_own_is_not_dropped_in_silence(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Issued")
    for name in "ab":
        world.records.observe(f"observation-{name}", origin=f"capture-{name}")
    own = replace(copied("b", "a"), known=("D", 1))
    world.dependence = Answers((own,))
    latest = answered(world, question).judgement
    assert "dependence_not_assessed" not in latest.reasons and len(latest.groups) == 1
    found = answered(world, question, cut={"A": 2}).judgement
    assert "dependence_not_assessed" in found.reasons and len(found.groups) == 2
    world.dependence = Answers(())
    assert "dependence_not_assessed" not in answered(world, question).judgement.reasons
    authority = ScopedAuthority(own.ref, ("predicate.source_permit_status", "1"), "Permit", YEAR,
                                frozenset({"r"}), own.evidence, ("D", 1))  # fmt: skip
    world.policies = Answers(authority)
    assert answered(world, question).judgement.policy == AUTHORITATIVE
    assert answered(world, question, cut={"A": 2}).judgement.reasons[0] == "policy_unknown"


@pytest.mark.parametrize("cut", [None, {"A": 2, "B": 2}])
@pytest.mark.parametrize("port", ["policies", "dependence"])
def test_the_owners_answer_does_not_hang_on_a_scope_only_a_withheld_assertion_has(
    port: str, cut: dict[str, int] | None
) -> None:
    """What was recorded at B:1 is known, whether or not a closed one in B is withheld."""
    replies = []
    for withheld in (False, True):
        world = QuestionWorld()
        question = world.records.accept("a", "Issued")
        world.records.accept("c", "Issued")
        copy = replace(copied("c", "a"), known=("B", 1))
        world.dependence = Answers((copy,))
        if port == "policies":
            world.policies = Answers(ScopedAuthority(
                copy.ref, ("predicate.source_permit_status", "1"), "Permit", YEAR,
                frozenset({"r"}), copy.evidence, ("B", 1),
            ))  # fmt: skip
        world.records.marks["B"] = 0 if withheld else 2  # B:2 in both
        if withheld:
            world.records.accept("b", "Final", scope="B")
            world.records.close("b")
            world.use.denied.add("use-b")
        replies.append(answered(world, question, cut=cut))
    assert replies[0] == replies[1]
    unsaid = "policy_unknown" if port == "policies" else "dependence_not_assessed"
    assert unsaid not in replies[0].judgement.reasons


def test_an_attachment_is_judged_again_before_it_is_told(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "observation-again")
    found = reading(world).read(question)
    assert found.answer().whole
    world.use.denied.add("use-again")
    (now,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    assert not isinstance(now, CommitRefusal)
    answer = now.answer()
    assert (answer.attachments, answer.whole, answer.cut) == ((), True, {"A": 1})
    assert [e.after and e.after.id for e in answer.events] == ["a"]


def test_a_predicate_nobody_registered_has_no_answer(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.known = None
    assert refusal(lambda: reading(world).read(question)) == UNKNOWN
    world.use.denied.add("use-a")  # that is said to nobody who may not be told of the question
    assert refusal(lambda: reading(world).read(question)) == ABSENT


# --- asked for by an assertion --------------------------------------------------------------------


def test_an_assertion_leads_to_its_question(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.accept("b")
    assert reading(world).about("b").question.question_id == question


def test_an_assertion_whose_versions_state_two_questions_leads_to_neither(
    world: QuestionWorld,
) -> None:
    world.records.accept("a")
    world.records.accept("a", version="2", use="use-2", valid_extent=UNDATED)
    assert refusal(lambda: reading(world).about("a")) == (
        "conflict", "assertion_questions_differ",
    )  # fmt: skip
    world.use.denied.add("use-2")  # withheld, it is no longer told of
    assert reading(world).about("a").question.valid_extent == YEAR


def test_it_is_not_told_by_the_rest_of_its_question(world: QuestionWorld) -> None:
    """``a`` was asked for. Its question is still told by ``b``, but not for ``a``."""
    world.records.accept("a")
    world.records.accept("b")
    found = reading(world).about("a")
    world.use.denied.add("use-a")
    (now,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    assert isinstance(now, CommitRefusal) and (now.disposition, now.code) == ABSENT


# --- the second judgement -------------------------------------------------------------------------


def test_everything_is_judged_again_before_it_is_told(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final", scope="B")
    world.records.accept("c", "Final", scope="B", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    found = reading(world).read(question)
    assert found.answer().judgement.state == "conflict"
    asked: list[str] = []

    def witness(conn: Any, scope_id: str) -> Any:
        asked.append(scope_id)
        if scope_id == "B":
            conn.rows["B"] = (EPOCH + 1, True, False)  # its policy moved while this one waited
        return available_witness(conn, scope_id)

    world.witness = witness
    (now,), at = world.reader().released(world.conn, TENANT, [found], lambda conn: later(5))
    assert not isinstance(now, CommitRefusal)
    answer = now.answer()
    assert (answer.judgement.state, answer.whole, at) == ("unavailable", False, later(5))
    assert (set(answer.cut), asked) == ({"A"}, ["A", "B"])  # each scope once, ascending
    assert "other_predicate_version" not in answer.judgement.reasons


def test_what_did_not_stand_when_it_was_found_is_not_told_later(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.attach("again", "a", "observation-again")
    world.records.accept("b", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    withheld = {"use-again", "use-b"}
    world.use.denied |= withheld
    found = reading(world).read(question)
    world.use.denied -= withheld
    (now,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    assert not isinstance(now, CommitRefusal)
    answer = now.answer()
    assert (answer.attachments, answer.whole) == ((), True)
    assert "other_predicate_version" not in answer.judgement.reasons


def test_the_clock_that_judges_is_read_after_the_last_wait(world: QuestionWorld) -> None:
    """The use ends at midnight, while the second scope's witness makes this one wait."""
    question = world.records.accept("a", scope="B")
    found = reading(world).read(question)
    ticks = [AT, later(86400 * 2)]
    (now,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: ticks.pop(0))
    assert isinstance(now, CommitRefusal) and (now.disposition, now.code) == ABSENT


@pytest.mark.parametrize(
    "error", [psycopg.errors.DeadlockDetected, psycopg.errors.SerializationFailure]
)
def test_a_lost_race_is_the_callers_to_repeat(world: QuestionWorld, error: Any) -> None:
    question = world.records.accept("a")
    found = reading(world).read(question)
    world.use.raising["use-a"] = error("synthetic")
    with pytest.raises(error):
        world.reader().released(world.conn, TENANT, [found], lambda conn: AT)


# --- lists and bounds -----------------------------------------------------------------------------


def test_a_list_has_each_question_once_the_latest_first(world: QuestionWorld) -> None:
    first = world.records.accept("a")
    second = world.records.accept("b", valid_extent=UNDATED)
    world.records.accept("c", "Final")
    assert reading(world).listing().question_ids == (first, second)
    for only, found in (
        ("b", (second,)), (first, (first,)), ("source-record-permit-0007", (first, second)),
        ("predicate.source_permit_status", (first, second)), ("nothing", ()),
    ):  # fmt: skip
        assert reading(world).listing(only).question_ids == found


def test_a_closed_assertion_nobody_can_judge_leaves_a_list_known_beside_a_told_one(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final")
    world.records.close("b")
    world.use.unknown.add("use-b")
    listing = reading(world).listing()
    assert (listing.question_ids, listing.unknown) == ((question,), False)
    world.records.accept("open", "Final")
    world.use.unknown.add("use-open")
    assert reading(world).listing().unknown
    # one closed alone may be told of: then its question is unknown, as ``read`` says of it
    alone = QuestionWorld()
    alone.records.accept("b")
    alone.records.close("b")
    alone.use.unknown.add("use-b")
    assert (reading(alone).listing().question_ids, reading(alone).listing().unknown) == ((), True)


def test_one_assertion_too_many_is_not_left_out_in_silence(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "READ_MAX", 2)
    question = world.records.accept("a")
    world.records.accept("b")
    assert answered(world, question).judgement.state == "supported_single"
    world.records.accept("c", "Final")
    world.records.accept("d", "Final")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("unavailable", False)
    world.use.denied |= {"use-c", "use-d"}  # what is told may be among those not read
    assert refusal(lambda: reading(world).read(question)) == UNKNOWN


def test_only_the_first_attachments_are_told_and_nothing_varies_by_it(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every answer says that it has at most so many: ``ALWAYS`` of the routes."""
    monkeypatch.setattr(reads, "READ_MAX", 1)
    question = world.records.accept("a")
    world.records.attach("one", "a", "observation-1")
    assert answered(world, question).whole
    world.records.attach("two", "a", "observation-2")
    found = answered(world, question)
    assert (names(found.attachments), found.whole) == (["one"], True)


def test_more_evidence_than_one_pass_reads_leaves_the_origin_unknown(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "OBSERVATIONS_MAX", 1)
    question = world.records.accept("a")
    world.records.accept("b")
    told = [s for _, s in reading(world).read(question).told]
    assert [s.origins is None for s in told] == [False, True]
    assert [s.resources is None for s in told] == [False, True]


@pytest.mark.parametrize("case", ["a bound", "one that is lost"])
def test_an_authority_with_evidence_that_was_not_read_is_no_whole_answer(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """What was not read may be the authority's own: it is not told as dissent."""
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final")
    evidence = copied("a", "b")
    world.policies = Answers(ScopedAuthority(
        evidence.ref, ("predicate.source_permit_status", "1"), "Permit", YEAR, frozenset({"r"}),
        evidence.evidence, ("A", 1),
    ))  # fmt: skip
    assert answered(world, question).judgement.state == "conflict"
    if case == "a bound":
        monkeypatch.setattr(reads, "OBSERVATIONS_MAX", 1)
    else:
        del world.records.observations["observation-b"]
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("unavailable", False)
    assert found.judgement.dissent == () and "dissent_kept" not in found.judgement.reasons


def test_what_is_attached_never_takes_the_place_of_what_an_assertion_rests_on(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "OBSERVATIONS_MAX", 2)
    first = world.records.accept("a")
    world.records.attach("again", "a", "one", "two", "three")
    second = world.records.accept("b", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    pass_ = reading(world)
    assert [s.resources is None for _, s in pass_.read(first).told] == [False]
    # read only now, after three attached observations: the pass still has room for its evidence
    assert [s.resources is None for _, s in pass_.read(second).told] == [False]


def test_without_a_stated_cut_the_owners_are_asked_for_the_latest_state(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a")
    world.records.accept("b", scope="B")
    world.records.close("b")
    world.records.accept("c", scope="C", predicate={
        "id": "predicate.source_permit_status", "version": "2",
    })  # fmt: skip
    world.dependence = Answers(())
    found = reading(world).read(question)
    ((asked, cut),) = world.dependence.asked
    assert cut is None
    assert found.cut == {"A": 1, "B": 2}  # its own: the scopes of this predicate version alone
    assert [n.id for n in asked] == ["a", "observation-a"]  # the closed one does not count


def test_a_series_over_many_times_is_read_once(world: QuestionWorld) -> None:
    """Each month is a question, and each stands beside all the others."""
    world.records.known = replace(MANY)
    questions = [
        world.records.accept(f"m{n:02}", "Issued", group="series",
                             valid_extent=period(f"2026-{n:02}-01", "2027-01-01"))
        for n in range(1, 13)
    ]  # fmt: skip
    pass_ = reading(world)
    states = {pass_.read(q).answer().judgement.state for q in questions}
    assert states == {"supported_set"}
    assert world.records.asked.count("group series") == world.records.asked.count("beside") == 1
    assert len(world.use.judged) == 12


def test_one_pass_reads_only_so_many_assertions(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "ROWS_MAX", 1)
    first = world.records.accept("a")
    second = world.records.accept("b", predicate={"id": "another", "version": "1"})
    pass_ = reading(world)
    assert pass_.read(first).question.question_id == first
    assert refusal(lambda: pass_.read(second)) == UNKNOWN  # not absent
    assert reading(world).read(second).question.question_id == second


def test_nothing_is_said_of_a_value_only_a_withheld_assertion_states(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final")
    world.use.denied.add("use-b")
    found = answered(world, question)
    assert [a.value for a in found.judgement.alternatives] == [text("Issued")]
    assert "Final" not in repr(found) and "use-b" not in repr(found)
