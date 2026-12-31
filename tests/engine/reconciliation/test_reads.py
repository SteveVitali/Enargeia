"""A reader is told of a question by the accepted assertions whose use stands now, and one that is
withheld never makes the answer look surer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import Reconciled, reads
from tests.support.accepted_questions import CAUSE, QuestionWorld
from tests.support.canonical_commits import available_witness
from tests.support.normalization import AT, later
from tests.support.reconciliation import MANY, UNDATED, YEAR, Answers, copied, names, text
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
    assert found.cut == {"A": 9, "B": 1}  # the last commit of each scope it rests on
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
    assert refusal(lambda: reading(world).read(question, {"B": 0})) == ABSENT


def test_a_cut_that_was_never_reached_is_refused(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    assert refusal(lambda: reading(world).read(question, {"A": 2})) == (
        "invalid", "inconsistent_knowledge_vector",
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


def test_a_withheld_assertion_that_was_closed_changes_the_history_only(
    world: QuestionWorld,
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.accept("b", "Final")
    world.records.close("b")
    world.use.denied.add("use-b")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("supported_single", False)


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
    world.records.accept("b", "Final", scope="B", valid_extent=YEAR | {"upper": "2030"})
    found = answered(world, question)
    assert (found.judgement.state, names(found.assertions)) == ("unknown", ["a"])
    assert found.judgement.reasons[0] == "other_valid_extent_undecided"
    world.use.denied.add("use-b")  # it still counts, and cannot be looked at
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("unavailable", True)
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
    assert (asked.question_id, cut) == (question, {"A": 2})


def test_evidence_that_was_corrected_supports_no_answer(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.corrections.add("observation-a")
    found = answered(world, question).judgement
    assert (found.state, found.reasons[0]) == ("unknown", "evidence_corrected")


@pytest.mark.parametrize("case", ["denied", "unknown", "unreadable", "no use"])
def test_a_missing_attachment_changes_no_answer_and_is_not_named(
    world: QuestionWorld, case: str
) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "observation-again")
    world.records.attach("later", "a", "observation-later")
    if case == "unreadable":

        def differ(name: str) -> None:
            if name == "attached":
                raise CommitRefusal("attachment_rows_differ", "unavailable", "x")

        world.records.before = differ
    elif case == "no use":
        tenant, attached = world.records.attachments[1]
        world.records.attachments[1] = tenant, replace(attached, uses=())
    else:
        getattr(world.use, case).add("use-later")
    found = answered(world, question)
    assert (found.judgement.state, found.whole) == ("supported_single", False)
    assert names(found.attachments) == ([] if case == "unreadable" else ["again"])
    assert "later" not in [e.after and e.after.id for e in found.events]


def test_an_attachment_is_judged_again_before_it_is_told(world: QuestionWorld) -> None:
    question = world.records.accept("a", "Issued")
    world.records.attach("again", "a", "observation-again")
    found = reading(world).read(question)
    assert found.answer().whole
    world.use.denied.add("use-again")
    (now,), _ = world.reader().released(world.conn, TENANT, [found], lambda conn: AT)
    assert not isinstance(now, CommitRefusal)
    assert (now.answer().attachments, now.answer().whole) == ((), False)


def test_a_predicate_nobody_registered_has_no_answer(world: QuestionWorld) -> None:
    question = world.records.accept("a")
    world.records.known = None
    assert refusal(lambda: reading(world).read(question)) == UNKNOWN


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
    assert (answer.attachments, answer.whole) == ((), False)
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


def test_one_attachment_too_many_is_not_left_out_in_silence(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "READ_MAX", 1)
    question = world.records.accept("a")
    world.records.attach("one", "a", "observation-1")
    assert answered(world, question).whole
    world.records.attach("two", "a", "observation-2")
    found = answered(world, question)
    assert (names(found.attachments), found.whole) == (["one"], False)


def test_more_evidence_than_one_pass_reads_leaves_the_origin_unknown(
    world: QuestionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reads, "OBSERVATIONS_MAX", 1)
    question = world.records.accept("a")
    world.records.accept("b")
    told = [s for _, s in reading(world).read(question).told]
    assert [s.origins is None for s in told] == [False, True]
    assert [s.resources is None for s in told] == [False, True]


def test_a_series_over_many_times_is_read_once(world: QuestionWorld) -> None:
    """Each month is a question, and each stands beside all the others."""
    world.records.known = replace(MANY)
    questions = [
        world.records.accept(f"m{n:02}", "Issued", group="series",
                             valid_extent=YEAR | {"lower": f"2026-{n:02}"})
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
