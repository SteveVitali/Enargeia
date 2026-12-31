"""A run is kept as a preview or an execution, never one as the other, and a reader is told of it
only while the use it ran under stands now."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.normalization import (
    Authority,
    KeptRun,
    KeptRuns,
    ListedRecord,
    ListedRun,
    NormalizationRefusal,
    RecordedAs,
    Told,
    kept,
)
from engine.normalization.ports import UNCONNECTED
from engine.semantic_rules import plain
from tests.support.canonical_commits import FixtureUse
from tests.support.normalization import (
    AT,
    NormalizationWorld,
    Records,
    later,
    narrowed,
    refingerprinted,
)
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.semantic_eligibility import EPOCH, TENANT, FakeConnection

RUN = "d202-normalize-AB"
USE = "semantic-execution-use"


class KeptWorld:
    """One store under the kernel in either mode, and its reader."""

    def __init__(self, world: NormalizationWorld) -> None:
        self.world, self.records = world, Records()
        self.controls = world.kernel().eligibility.controls
        self.conn = FakeConnection()
        self.reader = KeptRuns(self.records, world.use, self.controls, NO_HOLDS)

    def run(self, mode: Any = "execution", actor: str = "alice") -> Any:
        self.world.runs = RecordedAs(self.records, mode, actor, self.world.now)  # type: ignore[assignment]
        return self.world.run()

    def modes(self, run_id: str = RUN, at: Any = AT) -> list[str]:
        return [k.mode for k in self.told(run_id, at).records]

    def told(self, run_id: str = RUN, at: Any = AT) -> Told:
        return self.reader.read(self.conn, TENANT, run_id, at)

    def listed(self, at: Any = AT, only: str | None = None) -> tuple[tuple[str, ...], bool]:
        found = self.reader.listing(self.conn, TENANT, at, only)
        return found.run_ids, found.unknown

    def released(self, told: Told, at: Any = AT) -> Any:
        """The modes still told, or the refusal's code."""
        (now,), _ = self.reader.released(self.conn, TENANT, [told], lambda conn: at)
        return now.code if isinstance(now, NormalizationRefusal) else [k.mode for k in now.records]

    def refusal(self, run_id: str = RUN, tenant: str = TENANT, at: Any = AT) -> tuple[str, str]:
        with pytest.raises(NormalizationRefusal) as caught:
            self.reader.read(self.conn, tenant, run_id, at)
        return caught.value.kind, caught.value.code

    def another(self, run_id: str, use: str) -> None:
        """A copy of the first record as another run made under another use."""
        tenant, first = self.records.rows[0]
        request = plain(first.request)
        request["run_id"] = run_id
        request["execution_request"]["effect_key"] = f"effect-{run_id}"
        request["execution_request"]["current_policy_binding"]["f1_evaluation"]["id"] = use
        run = dataclasses.replace(first.run, effect_key=f"effect-{run_id}")
        self.records.rows.append((tenant, dataclasses.replace(first, request=request, run=run)))

    def renew(self, use: str) -> None:
        """The same request under another current use."""
        self.world.execution["current_policy_binding"]["f1_evaluation"]["id"] = use
        refingerprinted(self.world.request)


def stamp(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


@pytest.fixture
def runs(world: NormalizationWorld) -> KeptWorld:
    return KeptWorld(world)


ABSENT = ("absent", "normalization_absent")


def test_a_repair_is_asked_of_a_run_under_the_runs_own_name(runs: KeptWorld) -> None:
    """No dependency graph has a kept run in it: only a repair that holds nothing lets it be told,
    so it must never be asked for as something that a plan could call clear."""
    done, asked = runs.run(), list[Any]()
    clear = FixtureHolds(lambda node: bool(asked.append(node)))  # type: ignore[func-returns-value]
    runs.reader = dataclasses.replace(runs.reader, holds=clear)
    assert runs.modes() == ["execution"]
    digest = kept.result_digest(plain(done.result))
    assert set(asked) == {("NormalizationRun", digest, "1")}
    runs.reader = dataclasses.replace(runs.reader, holds=FixtureHolds(lambda node: True))
    assert runs.refusal() == ABSENT


def test_a_preview_is_no_execution_and_an_execution_no_preview(runs: KeptWorld) -> None:
    preview = runs.run("preview")
    assert not preview.replayed and runs.modes() == ["preview"]
    execution = runs.run("execution")
    assert not execution.replayed  # the effect was never run: a preview does not spend it
    assert plain(execution.result) == plain(preview.result)
    assert runs.modes() == ["preview", "execution"]
    assert runs.run("preview").replayed and runs.run("execution").replayed
    assert runs.modes() == ["preview", "execution"]
    assert runs.listed() == ((RUN,), False)  # one run, however many records


def test_a_record_says_who_asked_and_when_and_keeps_the_exact_request(runs: KeptWorld) -> None:
    runs.run(actor="alice")
    runs.run(actor="bob")  # a replay records nothing
    (found,) = runs.told().records
    assert (found.actor_id, found.recorded_at) == ("alice", AT)
    assert plain(found.request) == runs.world.request


@pytest.mark.parametrize("mode", ["preview", "execution"])
def test_one_run_id_names_one_request(runs: KeptWorld, mode: str) -> None:
    """Under another effect key, so the effect's own fingerprint check does not see it."""
    runs.run("preview")
    before = list(runs.records.rows)
    runs.world.jobs.effect_key = runs.world.execution["effect_key"] = "another-effect"
    with pytest.raises(NormalizationRefusal) as caught:
        runs.run(mode)
    assert (caught.value.kind, caught.value.code) == ("conflict", "run_id_used")
    assert caught.value.pointer == "/run_id"
    assert runs.records.rows == before


def test_a_run_whose_use_was_withdrawn_is_as_one_that_never_was(runs: KeptWorld) -> None:
    runs.run()
    never = runs.refusal("never-was")
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.refusal() == never == ABSENT
    assert runs.listed() == ((), False)  # no word that one is withheld


def test_a_use_that_stands_in_one_scope_only_does_not_stand(runs: KeptWorld) -> None:
    runs.run()
    runs.world.use.denied_in.add((USE, "B"))  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT
    assert runs.listed() == ((), False)


def test_another_tenants_run_is_as_one_that_never_was(runs: KeptWorld) -> None:
    runs.run()
    assert runs.refusal(tenant="another-tenant") == runs.refusal("never-was") == ABSENT


@pytest.mark.parametrize("which", ["evaluation", "scope"])
def test_a_use_that_ended_by_its_own_clock_does_not_stand(runs: KeptWorld, which: str) -> None:
    evaluation = runs.world.execution["current_policy_binding"]["f1_evaluation"]
    held = evaluation if which == "evaluation" else evaluation["request_scope"]
    held["valid_until"] = "2026-11-12T13:00:00Z"
    runs.run()
    assert runs.modes(at=later(60)) == ["execution"]
    assert runs.refusal(at=later(3600)) == ABSENT
    assert runs.listed(at=later(3600)) == ((), False)


UNKNOWN: dict[str, Callable[[FixtureUse], Any]] = {
    "no answer": lambda use: use.unknown.add(USE),
    "a failure": lambda use: use.raising.update({USE: ConnectionError("synthetic")}),
}


@pytest.mark.parametrize("case", UNKNOWN)
def test_a_use_nobody_can_judge_is_unknown_not_absent(runs: KeptWorld, case: str) -> None:
    runs.run()
    UNKNOWN[case](runs.world.use)  # type: ignore[arg-type]
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True)


def test_a_reader_without_a_gate_is_told_nothing(runs: KeptWorld) -> None:
    runs.run()
    runs.reader = KeptRuns(runs.records, None, runs.controls, NO_HOLDS)
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True)


def test_an_answer_that_is_only_like_yes_is_no_yes(runs: KeptWorld) -> None:
    runs.run()
    runs.reader = KeptRuns(
        runs.records,
        SimpleNamespace(judge=lambda *asked: 1),
        runs.controls,  # type: ignore[arg-type]
        NO_HOLDS,
    )
    assert runs.refusal() == ("unavailable", "current_use_unknown")


def test_an_execution_that_does_not_stand_takes_its_run_with_it(runs: KeptWorld) -> None:
    """Told by its preview, a run that was executed would look like one that was only previewed."""
    runs.run("preview")
    runs.renew("renewed-use")
    runs.run("execution")
    assert runs.modes() == ["preview", "execution"]
    runs.world.use.denied.add("renewed-use")  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT
    assert runs.listed() == ((), False)
    runs.world.use.denied.clear()  # type: ignore[union-attr]
    runs.world.use.unknown.add("renewed-use")  # type: ignore[union-attr]
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True)


@pytest.mark.parametrize("first", ["preview", "execution"])
def test_a_standing_execution_is_told_without_its_withheld_preview(
    runs: KeptWorld, first: str
) -> None:
    second = "execution" if first == "preview" else "preview"
    runs.run(first)
    runs.renew("renewed-use")
    runs.run(second)
    ended = USE if first == "preview" else "renewed-use"
    assert runs.told().shown.mode == "execution"
    runs.world.use.denied.add(ended)  # type: ignore[union-attr]
    assert (runs.modes(), runs.told().unknown) == (["execution"], False)  # not a word of it
    assert runs.listed() == ((RUN,), False)
    runs.world.use.denied.clear()  # type: ignore[union-attr]
    runs.world.use.unknown.add(ended)  # type: ignore[union-attr]
    assert (runs.modes(), runs.told().unknown) == (["execution"], True)


# --- the uses a record was served under ----------------------------------------------------------


@pytest.mark.parametrize("mode", ["preview", "execution"])
def test_a_run_served_again_is_told_by_the_use_it_was_served_under(
    runs: KeptWorld, mode: str
) -> None:
    runs.run(mode)
    first = runs.told().shown
    runs.renew("renewed-use")
    assert runs.run(mode, actor="bob").replayed
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.modes() == [mode] and runs.listed() == ((RUN,), False)
    now = runs.told().shown
    ((added),) = now.authorities
    assert (added.actor_id, added.at) == ("bob", AT)
    assert added.binding["f1_evaluation"]["id"] == "renewed-use"
    assert dataclasses.replace(now, authorities=()) == first  # nothing else in it changed
    runs.world.use.denied.add("renewed-use")  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT


def test_a_use_of_one_record_vouches_for_no_other(runs: KeptWorld) -> None:
    """The preview replayed under a new use does not make the execution readable by it."""
    runs.run("preview")
    runs.run("execution")
    runs.renew("renewed-use")
    runs.run("preview")
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT


def test_a_use_is_kept_once_and_only_so_many_are(
    runs: KeptWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(kept, "AUTHORITIES_MAX", 2)
    runs.run()
    for use in (USE, "second", "second", "third", USE):
        runs.renew(use)
        assert runs.run().replayed
    held = runs.told().shown.authorities
    assert [a.binding["f1_evaluation"]["id"] for a in held] == ["second", "third"]
    runs.renew("fourth")
    with pytest.raises(NormalizationRefusal) as caught:  # it could not read what it was served
        runs.run()
    assert (caught.value.kind, caught.value.code) == ("conflict", "run_authorities_exhausted")
    assert runs.told().shown.authorities == held


@pytest.mark.parametrize("which", ["evaluation", "scope"])
def test_a_use_that_has_ended_is_kept_and_takes_no_place(
    runs: KeptWorld, monkeypatch: pytest.MonkeyPatch, which: str
) -> None:
    """So the effect can be served again however many of its uses ended; and one that has ended
    is never put to its owner."""
    monkeypatch.setattr(kept, "AUTHORITIES_MAX", 1)
    evaluation = runs.world.execution["current_policy_binding"]["f1_evaluation"]
    held = evaluation if which == "evaluation" else evaluation["request_scope"]
    runs.run()
    for i, use in enumerate(("second", "third", "fourth")):
        runs.world.at = at = later(60 * i)
        runs.world.execution["inference_at"] = stamp(at)
        held["valid_until"] = stamp(at + timedelta(seconds=30))
        runs.renew(use)
        assert runs.run().replayed
    ((_, row),) = runs.records.rows
    assert [a.binding["f1_evaluation"]["id"] for a in row.authorities] == [
        "second", "third", "fourth",
    ]  # fmt: skip
    gate = runs.world.use
    assert gate is not None
    gate.denied.add(USE)
    gate.judged.clear()
    assert runs.modes(at=later(120)) == ["execution"]
    assert {use for use, _ in gate.judged} == {"fourth"}
    runs.renew("fifth")
    with pytest.raises(NormalizationRefusal) as caught:  # the fourth has not ended
        runs.run()
    assert caught.value.code == "run_authorities_exhausted"


def test_a_use_is_kept_on_the_record_it_was_served_for(runs: KeptWorld) -> None:
    """It is on the preview already; that does not make the execution readable by it."""
    runs.renew("second")
    runs.run("preview")
    runs.renew(USE)
    runs.run("execution")
    runs.renew("second")
    assert runs.run("execution").replayed
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.modes() == ["preview", "execution"]


@pytest.mark.parametrize("fails", ["run", "authorize"])
def test_a_use_that_cannot_be_kept_serves_nothing(runs: KeptWorld, fails: str) -> None:
    runs.run()
    runs.renew("renewed-use")
    runs.records.fails.add(fails)
    with pytest.raises(NormalizationRefusal) as caught:
        runs.run()
    assert caught.value.kind == "unavailable"


@pytest.mark.parametrize("answer", [None, "soon", AT.replace(tzinfo=None)])
@pytest.mark.parametrize("replayed", [False, True])
def test_nothing_is_kept_by_a_clock_nobody_can_read(
    runs: KeptWorld, answer: Any, replayed: bool
) -> None:
    if replayed:
        runs.run()
        runs.renew("renewed-use")
    before = list(runs.records.rows)
    runs.world.runs = RecordedAs(runs.records, "execution", "alice", lambda conn: answer)  # type: ignore[assignment]
    with pytest.raises(NormalizationRefusal) as caught:
        runs.world.run()
    assert (caught.value.kind, caught.value.code) == ("unavailable", "clock_unknown")
    assert runs.records.rows == before


# --- the scopes a use must be current in ---------------------------------------------------------


@pytest.mark.parametrize("scope", ["A", "B"])
@pytest.mark.parametrize("row", [(EPOCH + 1, True, False), (EPOCH, True, True)])
def test_a_moved_epoch_or_a_barrier_in_any_scope_ends_a_use(
    runs: KeptWorld, scope: str, row: tuple[Any, ...]
) -> None:
    runs.run()
    told = runs.told()
    runs.conn.rows[scope] = row
    assert runs.refusal() == ABSENT
    assert runs.listed() == ((), False)
    assert runs.released(told) == "normalization_absent"


@pytest.mark.parametrize(
    "row", [None, (None, True, False), (EPOCH, True, None), (EPOCH, False, False)]
)
def test_a_scope_nobody_can_read_leaves_a_use_unknown(runs: KeptWorld, row: Any) -> None:
    runs.run()
    if row is None:
        del runs.conn.rows["B"]
    else:
        runs.conn.rows["B"] = row
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True)
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT  # what is refused outweighs what is unknown


def test_a_scope_is_read_without_a_lock_until_it_is_released(runs: KeptWorld) -> None:
    """A read-only transaction may take none, and PostgreSQL refuses it one."""
    runs.run()
    runs.conn.statements.clear()
    runs.told()
    runs.listed()
    assert runs.conn.statements and not any(" FOR " in s for s in runs.conn.statements)


def test_a_scopes_row_is_read_after_its_witness_was_asked(runs: KeptWorld) -> None:
    """The landed witness holds the row: an epoch that moved until then is seen."""
    runs.run()
    told = runs.told()

    def witness(conn: Any, scope_id: str) -> Any:
        conn.rows[scope_id] = (EPOCH + 1, True, False)
        return runs.controls.witness(conn, scope_id)

    late = dataclasses.replace(runs.controls, witness=witness)
    runs.reader = dataclasses.replace(runs.reader, controls=late)
    assert runs.released(told) == "normalization_absent"


def test_every_scope_of_a_page_is_observed_once_and_ascending_before_any_run_is_judged(
    runs: KeptWorld,
) -> None:
    """The order in which every owner locks the scopes' rows, whatever the order of the runs."""
    runs.run()
    told = runs.told()
    asked: list[str] = []
    real, gate = runs.controls.witness, runs.world.use
    assert gate is not None

    def witness(conn: Any, scope_id: str) -> Any:
        asked.append(scope_id)
        return real(conn, scope_id)

    def judge(*question: Any) -> Any:
        asked.append("gate")
        return gate.judge(*question)

    runs.reader = dataclasses.replace(
        runs.reader,
        controls=dataclasses.replace(runs.controls, witness=witness),
        use=SimpleNamespace(judge=judge),  # type: ignore[arg-type]
    )
    page = [narrowed(told, "B"), told, narrowed(told, "A")]
    assert runs.reader.released(runs.conn, TENANT, page, runs.world.now) == (tuple(page), AT)
    assert asked[:2] == ["A", "B"] and set(asked[2:]) == {"gate"}


@pytest.mark.parametrize("which", ["evaluation", "scope"])
def test_a_use_that_ends_while_a_scope_is_waited_for_is_not_released(
    runs: KeptWorld, which: str
) -> None:
    """Each witness is asked at its own moment, and the uses are judged after the last of them."""
    use = runs.world.execution["current_policy_binding"]["f1_evaluation"]
    (use if which == "evaluation" else use["request_scope"])["valid_until"] = stamp(later(3))
    refingerprinted(runs.world.request)
    runs.run()
    told, clock = runs.told(), [AT]
    real, seen = runs.controls.witness, []

    def witness(conn: Any, scope_id: str) -> Any:
        """Holds the caller for two seconds, and is asked with the moment before that."""
        control = real(conn, scope_id)
        asked = clock[0]
        clock[0] += timedelta(seconds=2)

        def available(tenant_id: str, now: datetime) -> bool:
            seen.append((scope_id, now == asked))
            return bool(control.available(tenant_id, now))

        return SimpleNamespace(bound_to=control.bound_to, available=available)

    late = dataclasses.replace(runs.controls, witness=witness)
    runs.reader = dataclasses.replace(runs.reader, controls=late)
    (final,), judged = runs.reader.released(runs.conn, TENANT, [told], lambda conn: clock[0])
    assert isinstance(final, NormalizationRefusal) and final.code == "normalization_absent"
    assert judged == AT + timedelta(seconds=4)
    assert seen == [("A", True), ("B", True)]


AGAIN = [psycopg.errors.DeadlockDetected, psycopg.errors.SerializationFailure]


@pytest.mark.parametrize("error", AGAIN)
@pytest.mark.parametrize("who", ["witness", "gate"])
def test_an_answer_the_server_wants_asked_again_is_no_unknown(
    runs: KeptWorld, who: str, error: type[Exception]
) -> None:
    runs.run()
    told = runs.told()

    def fails(*question: Any) -> Any:
        raise error("synthetic")

    changed: dict[str, Any] = (
        {"controls": dataclasses.replace(runs.controls, witness=fails)}
        if who == "witness"
        else {"use": SimpleNamespace(judge=fails)}
    )
    runs.reader = dataclasses.replace(runs.reader, **changed)
    with pytest.raises(error):
        runs.released(told)


def test_what_is_released_is_judged_by_the_witness_and_the_clock_of_that_moment(
    runs: KeptWorld,
) -> None:
    runs.run("preview")
    runs.run("execution")
    told = runs.told()
    assert runs.released(told) == ["preview", "execution"]
    deny = dataclasses.replace(runs.controls, witness=lambda conn, scope: None)
    runs.reader = dataclasses.replace(runs.reader, controls=deny)
    assert runs.modes() == ["preview", "execution"]
    assert runs.released(told) == "current_use_unknown"
    runs.reader = dataclasses.replace(runs.reader, controls=runs.controls)
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.released(told) == "normalization_absent"


def test_a_list_names_what_stands_newest_first_and_says_what_it_could_not_judge(
    runs: KeptWorld,
) -> None:
    runs.run()
    for name, use in (("second", USE), ("withdrawn", "gone"), ("third", USE)):
        runs.another(name, use)
    runs.world.use.denied.add("gone")  # type: ignore[union-attr]
    assert runs.listed() == (("third", "second", RUN), False)
    runs.another("unjudged", "nobody-knows")
    runs.world.use.unknown.add("nobody-knows")  # type: ignore[union-attr]
    assert runs.listed() == (("third", "second", RUN), True)


def test_a_list_looks_at_the_latest_runs_and_no_other(
    runs: KeptWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """However many of them it may not name: it judges no more to fill their places."""
    monkeypatch.setattr(kept, "LISTED_MAX", 2)
    runs.run()
    runs.another("second", USE)
    runs.another("withdrawn", "gone")
    runs.world.use.denied.add("gone")  # type: ignore[union-attr]
    assert runs.listed() == (("second",), False)
    assert runs.listed(only=RUN) == ((), False)


def test_a_list_finds_a_run_by_its_name_or_by_one_exact_result(runs: KeptWorld) -> None:
    runs.run("preview")
    runs.world.facts.outside.add("native-licence-v2-1")
    runs.renew("renewed-use")
    runs.run("execution")
    told = runs.told()
    preview, execution = told.records
    before, after = preview.run.result_digest, execution.run.result_digest
    assert before != after

    def exactly(name: str) -> tuple[KeptRun, ...]:
        found = runs.reader.read(runs.conn, TENANT, RUN, AT, name)
        assert found.exact is (name != RUN)
        return found.records

    assert [exactly(name) for name in (RUN, before, after)] == [
        (preview, execution), (preview,), (execution,),
    ]  # fmt: skip
    with pytest.raises(NormalizationRefusal) as caught:
        exactly("0" * 64)
    assert (caught.value.kind, caught.value.code) == ABSENT
    for name in (RUN, before, after):
        assert runs.listed(only=name) == ((RUN,), False)
    assert runs.listed(only="0" * 64) == ((), False)
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.listed(only=after) == ((RUN,), False)
    assert runs.listed(only=before) == ((), False)
    runs.world.use.denied.clear()  # type: ignore[union-attr]
    runs.world.use.unknown.add(USE)  # type: ignore[union-attr]
    assert runs.listed(only=before) == ((), True)


@pytest.mark.parametrize("which", ["denied", "unknown"])
def test_an_exact_result_is_told_by_its_own_record_alone(runs: KeptWorld, which: str) -> None:
    """The preview's use stands; the execution's does not, or nobody can say. By its ID the run is
    not told, and what is said of the exact preview does not say so."""
    runs.run("preview")
    (preview,) = runs.told().records
    digest = preview.run.result_digest
    alone = runs.reader.read(runs.conn, TENANT, RUN, AT, digest)
    runs.renew("renewed-use")
    runs.run("execution")
    getattr(runs.world.use, which).add("renewed-use")
    assert runs.refusal()[0] == {"denied": "absent", "unknown": "unavailable"}[which]
    assert runs.listed(only=digest) == ((RUN,), False)
    beside = runs.reader.read(runs.conn, TENANT, RUN, AT, digest)
    assert beside == alone and beside.records == (preview,)
    assert runs.reader.released(runs.conn, TENANT, [beside], runs.world.now) == ((alone,), AT)
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    assert runs.listed(only=digest) == ((), False)
    assert runs.released(beside) == "normalization_absent"


def test_two_records_with_one_result_are_told_by_either(runs: KeptWorld) -> None:
    runs.run("preview")
    runs.run("execution")
    runs.renew("renewed-use")
    runs.run("preview")
    runs.world.use.denied.add(USE)  # type: ignore[union-attr]
    digest = runs.records.rows[0][1].run.result_digest
    assert runs.records.rows[1][1].run.result_digest == digest
    assert runs.refusal() == ABSENT  # by its execution, which does not stand
    told = runs.reader.read(runs.conn, TENANT, RUN, AT, digest)
    assert ([k.mode for k in told.records], told.unknown) == (["preview"], False)
    runs.world.use.denied.clear()  # type: ignore[union-attr]
    runs.world.use.unknown.add(USE)  # type: ignore[union-attr]
    told = runs.reader.read(runs.conn, TENANT, RUN, AT, digest)
    assert ([k.mode for k in told.records], told.unknown) == (["preview"], False)


def test_a_store_that_does_not_answer_is_unknown_never_empty(runs: KeptWorld) -> None:
    runs.run()
    for answer in ("fails", None):
        runs.records.fails = {"run", "listed"} if answer == "fails" else set()
        runs.records.answers = {} if answer == "fails" else {"run": None, "listed": None}
        assert runs.refusal() == ("unavailable", "run_records_unknown")
        with pytest.raises(NormalizationRefusal) as caught:
            runs.listed()
        assert (caught.value.kind, caught.value.code) == ("unavailable", "run_records_unknown")
    runs.reader = KeptRuns(UNCONNECTED, runs.world.use, runs.controls, NO_HOLDS)
    assert runs.refusal() == ("unavailable", "run_records_unknown")


def test_a_listed_row_that_states_no_use_is_unknown(runs: KeptWorld) -> None:
    def row(uses: Any, scopes: Any = ("A",), mode: Any = "preview") -> ListedRecord:
        return ListedRecord(mode, "0" * 64, scopes, uses)

    for told in (
        ListedRun(RUN, ()), (RUN, ()), ListedRun("", (row(({},)),)), ListedRun(RUN, (row(()),)),
        ListedRun(RUN, (row(({},), mode="guess"),)), ListedRun(RUN, (row(({},)), row(({},)))),
    ):  # fmt: skip
        runs.records.answers["listed"] = [told]
        with pytest.raises(NormalizationRefusal) as caught:
            runs.listed()
        assert caught.value.code == "run_records_unknown"
    runs.records.answers["listed"] = [ListedRun(RUN, (row(({},)),))]
    assert runs.listed() == ((), True)  # a use that says nothing cannot be judged
    binding = plain(runs.world.execution["current_policy_binding"])
    runs.records.answers["listed"] = [ListedRun(RUN, (row((binding,), ()),))]
    assert runs.listed() == ((), True)  # nor one that names no scope it stands in


def edited(row: KeptRun, **changes: Any) -> KeptRun:
    return dataclasses.replace(row, run=dataclasses.replace(row.run, **changes))


def another_result(row: KeptRun) -> KeptRun:
    result = plain(row.run.result)
    result["input_count"] = 9
    return edited(row, result=result)


def reworded(row: KeptRun) -> KeptRun:
    """A legal result of the same run that is not the one its digest names."""
    result = copy.deepcopy(plain(row.run.result))
    result["emission_batch"]["unmapped_selectors"] = ["/fields/made_up"]
    result["emission_batch"]["status"] = "partial"
    return edited(row, result=result)


def other_limits(row: KeptRun) -> Any:
    """A request that says it is the recorded one and is not."""
    request = plain(row.request)
    request["limits"]["max_output_assertions"] = 1
    return request


DIFFERS: dict[str, Callable[[KeptRun], Any]] = {
    "another result": another_result,
    "a reworded result": reworded,
    "another fingerprint": lambda r: edited(r, fingerprint="0" * 64),
    "another effect": lambda r: edited(r, effect_key="other"),
    "not completed": lambda r: edited(r, completed=False),
    "another mode": lambda r: dataclasses.replace(r, mode="guess"),
    "nobody asked": lambda r: dataclasses.replace(r, actor_id=""),
    "a local clock": lambda r: dataclasses.replace(r, recorded_at=AT.replace(tzinfo=None)),
    "another run": lambda r: dataclasses.replace(r, request=plain(r.request) | {"run_id": "x"}),
    "a mode like one": lambda r: dataclasses.replace(r, mode=type("Mode", (str,), {})(r.mode)),
    "another request": lambda r: dataclasses.replace(r, request=other_limits(r)),
    "authorities of no kind": lambda r: dataclasses.replace(r, authorities=({},)),
    "nobody's authority": lambda r: dataclasses.replace(r, authorities=(Authority({}, "", AT),)),
    "no record": lambda r: r.run,
}  # fmt: skip


@pytest.mark.parametrize("case", DIFFERS)
def test_a_record_that_is_not_exactly_what_was_kept_is_never_told(
    runs: KeptWorld, case: str
) -> None:
    runs.run()
    ((_, row),) = runs.records.rows
    runs.records.answers["run"] = [DIFFERS[case](row)]
    assert runs.refusal() == ("unavailable", "run_record_not_exact")
