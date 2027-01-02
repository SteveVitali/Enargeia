"""PARITY-RES-C02, HISTORY-RES-C02 and the refusals of the three reads."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.resolution_candidates import READS
from engine.workbench.resolution_candidates.owner import JUDGE_MAX, LATEST, UNREAD
from engine.workbench.resolution_candidates.projection import (
    ALWAYS,
    BLOCKED,
    KEYLESS,
    KEYS_LEFT,
    LEFT,
    NO_OUTCOME,
    NOBODY,
    SPENT,
    UNSEEN,
    WAITING,
)
from engine.workbench.routes import RESOLUTION_CANDIDATE_ROUTES, addressable
from engine.workbench.runtime import Runtime
from tests.support.resolution_candidate_routes import CANDIDATES
from tests.support.resolution_candidates import LINK, feature, one_pass, pairs_of

NEAR = "pass near is unavailable: no_rule_that_normalizes_a_geometry_is_registered"


def said(found: Any) -> list[str]:
    """What the state says beside what it always says: how much there was, and the words."""
    first, *omissions = found["state"]["omissions"]
    assert first.startswith("eligible entities: ") and ", eligible pairs: " in first
    assert omissions[-len(ALWAYS) :] == list(ALWAYS)
    return omissions[: -len(ALWAYS)]


def test_a_run_is_told_with_what_was_not_searched(routes) -> None:
    routes.records.begin()
    run = routes.records.finish()
    found = routes.json(f"{CANDIDATES}/{run.run_id}")
    assert found["document"] == run.outcome["run"]
    assert pairs_of(found["document"]) == [("permit-a", "permit-b")]
    assert found["state"]["lifecycle"] == found["document"]["outcome"] == "incomplete_search"
    assert said(found) == [NEAR]
    assert found["state"]["omissions"][0] == "eligible entities: 3, eligible pairs: 3"
    assert found["state"]["ref"]["digest"] == run.outcome_ref.digest
    (action,) = found["state"]["actions"]
    assert (action["operation_id"], action["state"]) == ("res_c02_5", "available")
    assert addressable("/v1/engine/resolution-candidates/{id}", run.run_id)


def test_a_run_whose_job_did_not_end_is_told_as_waiting(routes) -> None:
    run = routes.records.begin()
    found = routes.json(f"{CANDIDATES}/{run.run_id}")
    assert found["state"]["lifecycle"] == "ready" and said(found) == [NEAR, WAITING]
    assert "digest" not in found["state"]["ref"]
    etag = found["state"]["etag"]
    routes.records.finish()
    assert routes.json(f"{CANDIDATES}/{run.run_id}")["state"]["etag"] != etag


def test_a_run_that_ended_without_an_outcome_never_says_what_it_found(routes) -> None:
    routes.records.passes = [one_pass()]
    routes.records.begin()
    run = routes.records.lose()
    found = routes.json(f"{CANDIDATES}/{run.run_id}")
    assert found["state"]["lifecycle"] == "quarantined" and said(found) == [NO_OUTCOME]
    document = found["document"]
    assert (document["outcome"], document["algorithm_complete"]) == ("incomplete_search", False)
    assert len(routes.json(f"{CANDIDATES}/{run.run_id}/history")["items"]) == 1


TWO = [feature("a", "7"), feature("b", "7")]
NONE = {"max_candidate_pairs": 0}


@pytest.mark.parametrize(
    ("features", "passes", "limits", "options", "words"),
    [
        ([], [one_pass()], {}, {}, [NOBODY["population"]]),
        (TWO, [one_pass()], {}, {"rows": 1}, [LEFT]),
        (TWO[:1], [one_pass()], {}, {"rows": 0, "rest": "blocked"}, [BLOCKED]),
        ([feature(e, "7") for e in "abc"], [one_pass(max_key_records=2)], {}, {}, [KEYS_LEFT]),
        (TWO, [one_pass()], NONE, {}, [KEYS_LEFT, SPENT]),
        ([feature("a", "7", held=False)], [one_pass()], {}, {}, [UNSEEN]),
        (TWO, [one_pass(qualifiers=["epoch"])], {}, {}, [UNSEEN]),
        ([*(feature(e, "7") for e in "abc"), feature("a", "9", held=False),
          feature("d", "7", asserts=False)], [one_pass(max_key_records=2, partitions=1)], {}, {},
         [UNSEEN, KEYS_LEFT, KEYLESS]),  # no row of it is partial
        ([*TWO, feature("c", "7", asserts=False)], [one_pass()], {}, {}, [KEYLESS]),
        ([feature("c", "7", asserts=False)], [one_pass()], {}, {}, [KEYLESS]),
        ([feature("a", target="r")], [one_pass("by-link", LINK)], {}, {"rows": 0}, [
            "pass by-link finds only entities that link to one same record", LEFT]),
    ],
)  # fmt: skip
def test_each_reason_for_an_open_search_has_its_word(
    routes, features: Any, passes: Any, limits: Any, options: Any, words: list[str]
) -> None:
    routes.records.features, routes.records.passes = features, passes
    routes.records.limits = limits
    run = routes.records.begin() and routes.records.finish(**options)
    found = routes.json(f"{CANDIDATES}/{run.run_id}")
    assert said(found) == words and not found["document"]["algorithm_complete"]
    assert found["document"]["outcome"] in ("incomplete_search", "deferred_budget")


def test_a_complete_search_says_nothing_more_than_every_one(routes) -> None:
    routes.records.passes = [one_pass()]
    run = routes.records.begin() and routes.records.finish()
    found = routes.json(f"{CANDIDATES}/{run.run_id}")
    assert said(found) == [] and found["state"]["lifecycle"] == "candidates"
    assert "a_pair_that_is_not_here_may_still_be_one_entity" in found["state"]["omissions"]


def test_the_list_has_the_newest_first_and_finds_by_run_task_and_outcome(routes) -> None:
    for task in ("task-1", "task-2"):
        routes.records.begin(task)
        routes.records.finish()
    routes.records.begin("task-2")
    page = routes.json()
    assert [r["run_id"] for r in page["items"]] == [f"candidate-run-{n}" for n in (3, 2, 1)]
    assert page["completeness"] == "complete_in_frame"
    assert set(page["omission_codes"]) == {*ALWAYS, LATEST}

    def found(text: str) -> list[str]:
        return [r["run_id"] for r in routes.json(f"{CANDIDATES}?filter_ref={text}")["items"]]

    assert found("task-2") == ["candidate-run-3", "candidate-run-2"]
    assert found("candidate-run-1") == ["candidate-run-1"]
    assert found("incomplete_search") == [f"candidate-run-{n}" for n in (3, 2, 1)]
    assert found("candidates") == []


def test_the_list_looks_at_the_latest_runs_only_and_says_so(routes) -> None:
    for _ in range(JUDGE_MAX + 1):
        routes.records.begin()
    page = routes.json(f"{CANDIDATES}?limit=5")
    assert len(page["items"]) == 5 and page["next_cursor"]
    assert len(routes.records.composed) == 5  # of a page only, and not of each run it looked at
    names = [r["run_id"] for r in page["items"]]
    while page["next_cursor"]:
        page = routes.json(f"{CANDIDATES}?limit=5&cursor={page['next_cursor']}")
        names += [r["run_id"] for r in page["items"]]
    assert len(names) == JUDGE_MAX and "candidate-run-1" not in names


def test_the_history_says_who_asked_and_what_it_came_to(routes) -> None:
    routes.records.begin()
    routes.records.finish(rows=1)
    run = routes.records.begin()
    path = f"{CANDIDATES}/{run.run_id}/history"
    (asked,) = routes.json(path)["items"]
    assert asked["action"] == "the search was continued: run 2 of its task"
    assert "someone" not in json.dumps(asked)  # a display name of the actor, not who it is
    kinds = [r["kind"] for r in asked["evidence_refs"]]
    assert kinds == ["CandidateRunPlan", "ResolutionTask", "ResolutionFrame",
                     "EligiblePopulation", "BlockingPolicy", "GenerationManifest"]  # fmt: skip
    routes.records.finish()
    _, ended = routes.json(path)["items"]
    assert ended["action"] == "the run ended: incomplete_search"
    assert ended["after_ref"]["id"] == run.run_id
    assert len(routes.json(f"{path}?filter_ref={run.run_id}")["items"]) == 2


@pytest.mark.parametrize("verdicts", [(False, True), (True, False)])
def test_a_run_that_may_not_be_told_never_was(routes, verdicts: tuple[bool, bool]) -> None:
    """In all three reads, whether it is withheld when it is found or when it is released."""
    routes.records.begin()
    run = routes.records.finish()
    routes.records.verdicts[run.run_id] = verdicts
    for part in ("", "/history"):
        held = json.loads(routes.get(f"{CANDIDATES}/{run.run_id}{part}").content)
        never = json.loads(routes.get(f"{CANDIDATES}/no-run{part}").content)
        assert {**held, "request_id": ""} == {**never, "request_id": ""}
        assert held["status"] == 404
    page = routes.json()
    assert run.run_id not in json.dumps(page) and page["items"] == []


@pytest.mark.parametrize("verdicts", [(None, True), (True, None)])
def test_where_nobody_can_say_it_nothing_is_told(routes, verdicts: Any) -> None:
    routes.records.begin()
    run = routes.records.finish()
    routes.records.verdicts[run.run_id] = verdicts
    answer = routes.get(f"{CANDIDATES}/{run.run_id}")
    assert routes.problem(answer) == (503, "current_authority_unknown")
    page = routes.json()
    assert page["completeness"] == "unknown" and UNREAD in page["omission_codes"]
    assert page["items"] == []


def test_another_tenant_sees_nothing_and_no_tenant_is_refused(routes) -> None:
    run = routes.records.begin()
    path = f"{CANDIDATES}/{run.run_id}"
    assert routes.json(who="other")["items"] == []
    assert routes.problem(routes.get(path, "other")) == (404, "absent")
    context = routes.sessions["author"][1]
    grant = routes.provider.current(context, "synthetic", "reading", routes.mount.now())
    for asked in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(asked, replace(grant, tenant_id=None), run.run_id, {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(asked, grant, "\x00", {})
        assert (told.value.status, told.value.guard) == (400, "nul_character")


@pytest.mark.parametrize("part", ["unreadable", "torn"])
def test_records_that_disagree_are_not_half_told_and_hide_no_other_run(routes, part: str) -> None:
    whole, run = routes.records.begin(), routes.records.begin()
    setattr(routes.records, part, {run.run_id})
    response = routes.get(f"{CANDIDATES}/{run.run_id}")
    assert routes.problem(response) == (503, "dependency_unavailable")
    assert b"secret" not in response.content
    page = routes.json()
    assert [r["run_id"] for r in page["items"]] == [whole.run_id]
    assert page["completeness"] == "unknown" and UNREAD in page["omission_codes"]
    assert "secret" not in json.dumps(page)


def test_a_question_that_is_none_is_refused(routes) -> None:
    run = routes.records.begin()
    path = f"{CANDIDATES}/{run.run_id}"
    for asked in (f"{path}?limit=5", f"{CANDIDATES}?limit=0", f"{CANDIDATES}?cursor=made-up",
                  f"{CANDIDATES}?other=1", f"{CANDIDATES}?filter_ref=%00"):  # fmt: skip
        assert routes.problem(routes.get(asked)) == (400, "invalid_request"), asked


def test_an_epoch_that_moves_during_a_read_refuses_it(routes) -> None:
    routes.records.begin()
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get()) == (412, "stale_version")


def test_nothing_is_connected_in_the_shipped_runtime(routes) -> None:
    assert Runtime.__dataclass_fields__["resolution_candidates"].default is None
    assert {op for _, _, op in RESOLUTION_CANDIDATE_ROUTES} == {*READS, "res_c02_5"}
    routes.mount.resolution_candidates = None
    for path in (CANDIDATES, f"{CANDIDATES}/one", f"{CANDIDATES}/one/history"):
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")
