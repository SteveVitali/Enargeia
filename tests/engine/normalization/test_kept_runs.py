"""A run is kept as a preview or an execution, never one as the other, and a reader is told of it
only while the use it ran under stands now."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from engine.normalization import (
    KeptRun,
    KeptRuns,
    ListedRun,
    NormalizationRefusal,
    RecordedAs,
    RunUse,
    kept,
)
from engine.normalization.ports import UNCONNECTED
from engine.semantic_rules import plain
from tests.support.canonical_commits import FixtureUse
from tests.support.normalization import AT, NormalizationWorld, Records, later
from tests.support.semantic_eligibility import TENANT

RUN = "d202-normalize-AB"
USE = "semantic-execution-use"
CONN = SimpleNamespace()


class KeptWorld:
    """One store under the kernel in either mode, and its reader."""

    def __init__(self, world: NormalizationWorld) -> None:
        self.world, self.records = world, Records()
        self.reader = KeptRuns(self.records, world.use)

    def run(self, mode: Any = "execution", actor: str = "alice") -> Any:
        self.world.runs = RecordedAs(self.records, mode, actor, self.world.now)  # type: ignore[assignment]
        return self.world.run()

    def modes(self, run_id: str = RUN, at: Any = AT) -> list[str]:
        return [k.mode for k in self.reader.read(CONN, TENANT, run_id, at)]  # type: ignore[arg-type]

    def listed(self, at: Any = AT) -> tuple[tuple[str, ...], bool, bool]:
        found = self.reader.listing(CONN, TENANT, at)  # type: ignore[arg-type]
        return found.run_ids, found.unknown, found.more

    def refusal(self, run_id: str = RUN, tenant: str = TENANT, at: Any = AT) -> tuple[str, str]:
        with pytest.raises(NormalizationRefusal) as caught:
            self.reader.read(CONN, tenant, run_id, at)  # type: ignore[arg-type]
        return caught.value.kind, caught.value.code

    def another(self, run_id: str, use: str) -> None:
        """A copy of the first record as another run made under another use."""
        tenant, first = self.records.rows[0]
        request = plain(first.request)
        request["run_id"] = run_id
        request["execution_request"]["current_policy_binding"]["f1_evaluation"]["id"] = use
        self.records.rows.append((tenant, dataclasses.replace(first, request=request)))


@pytest.fixture
def runs(world: NormalizationWorld) -> KeptWorld:
    return KeptWorld(world)


ABSENT = ("absent", "normalization_absent")


def test_a_preview_is_no_execution_and_an_execution_no_preview(runs: KeptWorld) -> None:
    preview = runs.run("preview")
    assert not preview.replayed and runs.modes() == ["preview"]
    execution = runs.run("execution")
    assert not execution.replayed  # the effect was never run: a preview does not spend it
    assert plain(execution.result) == plain(preview.result)
    assert runs.modes() == ["preview", "execution"]
    assert runs.run("preview").replayed and runs.run("execution").replayed
    assert runs.modes() == ["preview", "execution"]
    assert runs.listed() == ((RUN,), False, False)  # one run, however many records


def test_a_record_says_who_asked_and_when_and_keeps_the_exact_request(runs: KeptWorld) -> None:
    runs.run(actor="alice")
    runs.run(actor="bob")  # a replay records nothing
    (found,) = runs.reader.read(CONN, TENANT, RUN, AT)  # type: ignore[arg-type]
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
    assert runs.listed() == ((), False, False)  # no word that one is withheld


def test_a_use_that_stands_in_one_scope_only_does_not_stand(runs: KeptWorld) -> None:
    runs.run()
    runs.world.use.denied_in.add((USE, "B"))  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT
    assert runs.listed() == ((), False, False)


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
    assert runs.listed(at=later(3600)) == ((), False, False)


UNKNOWN: dict[str, Callable[[FixtureUse], Any]] = {
    "no answer": lambda use: use.unknown.add(USE),
    "a failure": lambda use: use.raising.update({USE: ConnectionError("synthetic")}),
}


@pytest.mark.parametrize("case", UNKNOWN)
def test_a_use_nobody_can_judge_is_unknown_not_absent(runs: KeptWorld, case: str) -> None:
    runs.run()
    UNKNOWN[case](runs.world.use)  # type: ignore[arg-type]
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True, False)


def test_a_reader_without_a_gate_is_told_nothing(runs: KeptWorld) -> None:
    runs.run()
    runs.reader = KeptRuns(runs.records, None)
    assert runs.refusal() == ("unavailable", "current_use_unknown")
    assert runs.listed() == ((), True, False)


def test_an_answer_that_is_only_like_yes_is_no_yes(runs: KeptWorld) -> None:
    runs.run()
    runs.reader = KeptRuns(runs.records, SimpleNamespace(judge=lambda *asked: 1))  # type: ignore[arg-type]
    assert runs.refusal() == ("unavailable", "current_use_unknown")


def test_one_withheld_record_withholds_its_run(runs: KeptWorld) -> None:
    """Told without it, a run that was executed would look like a preview."""
    runs.run("preview")
    renewed = runs.world.execution["current_policy_binding"]["f1_evaluation"]
    renewed["id"] = "renewed-use"
    runs.run("execution")
    assert runs.modes() == ["preview", "execution"]
    runs.world.use.denied.add("renewed-use")  # type: ignore[union-attr]
    assert runs.refusal() == ABSENT
    assert runs.listed() == ((), False, False)


def test_a_list_names_what_stands_newest_first_and_says_what_it_could_not_judge(
    runs: KeptWorld,
) -> None:
    runs.run()
    for name, use in (("second", USE), ("withdrawn", "gone"), ("third", USE)):
        runs.another(name, use)
    runs.world.use.denied.add("gone")  # type: ignore[union-attr]
    assert runs.listed() == (("third", "second", RUN), False, False)
    runs.another("unjudged", "nobody-knows")
    runs.world.use.unknown.add("nobody-knows")  # type: ignore[union-attr]
    assert runs.listed() == (("third", "second", RUN), True, False)


def test_a_list_is_bounded_by_what_its_reader_may_see(
    runs: KeptWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(kept, "LISTED_MAX", 2)
    runs.run()
    runs.another("second", USE)
    runs.another("withdrawn", "gone")
    runs.world.use.denied.add("gone")  # type: ignore[union-attr]
    assert runs.listed() == (("second", RUN), False, False)  # the withheld third is not told
    runs.another("third", USE)
    assert runs.listed() == (("third", "second"), False, True)


def test_a_store_that_does_not_answer_is_unknown_never_empty(runs: KeptWorld) -> None:
    runs.run()
    for answer in ("fails", None):
        runs.records.fails = {"run", "listed"} if answer == "fails" else set()
        runs.records.answers = {} if answer == "fails" else {"run": None, "listed": None}
        assert runs.refusal() == ("unavailable", "run_records_unknown")
        with pytest.raises(NormalizationRefusal) as caught:
            runs.listed()
        assert (caught.value.kind, caught.value.code) == ("unavailable", "run_records_unknown")
    runs.reader = KeptRuns(UNCONNECTED, runs.world.use)
    assert runs.refusal() == ("unavailable", "run_records_unknown")


def test_a_listed_row_that_states_no_use_is_unknown(runs: KeptWorld) -> None:
    for row in (ListedRun(RUN, ()), (RUN, ()), ListedRun("", (RunUse({}, ("A",)),))):
        runs.records.answers["listed"] = [row]
        with pytest.raises(NormalizationRefusal) as caught:
            runs.listed()
        assert caught.value.code == "run_records_unknown"
    runs.records.answers["listed"] = [ListedRun(RUN, (RunUse({}, ("A",)),))]
    assert runs.listed() == ((), True, False)  # a use that says nothing cannot be judged
    binding = plain(runs.world.execution["current_policy_binding"])
    runs.records.answers["listed"] = [ListedRun(RUN, (RunUse(binding, ()),))]
    assert runs.listed() == ((), True, False)  # nor one that names no scope it stands in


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
