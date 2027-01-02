"""The seven reads of generations, releases and serving heads (ADR-328 §§5-6): what is told, in
which words, and that what may not be told now answers as what never was."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.generation_releases import OPERATIONS_MAX
from engine.workbench.generation_releases import READS
from engine.workbench.generation_releases.projection import ALWAYS, OPEN_CODES, REFUSED, told
from engine.workbench.routes import GENERATION_RELEASE_ROUTES, addressable
from engine.workbench.runtime import Runtime
from tests.engine.workbench.support import T0

from .support import COMPARE, GENERATIONS, HEADS, PUBLISH, RELEASES, VALIDATE, entries, names


def actions(found: Any) -> dict[str, tuple[str, str | None]]:
    return {a["operation_id"]: (a["state"], a["reason_code"]) for a in found["state"]["actions"]}


def test_a_generation_is_listed_once_it_has_a_candidate(routes) -> None:
    path = f"{GENERATIONS}/{routes.generation}"
    before = routes.json(GENERATIONS, "arch_c04_1")
    assert before["items"] == [] and routes.problem(routes.get(path)) == (404, "absent")
    assert "only_generations_with_a_candidate_are_listed" in before["omission_codes"]
    routes.done(VALIDATE)
    shown = routes.json(path, "arch_c04_2")
    assert routes.json(GENERATIONS, "arch_c04_1")["items"] == [shown["document"]]
    assert shown["document"] == routes.records.validations[-1].candidate
    assert shown["state"]["ref"]["id"] == routes.generation
    assert shown["state"]["lifecycle"] == "validated"
    assert actions(shown) == {VALIDATE: ("available", None), PUBLISH: ("available", None)}
    assert routes.records.published == []


def test_a_release_is_the_serving_head_until_another_is(routes) -> None:
    assert routes.json(HEADS, "arch_c05_5")["items"] == []
    first = routes.publish()
    second = routes.publish_next()
    assert names(routes.json(RELEASES, "arch_c05_1")) == [second, first]
    assert names(routes.json(HEADS, "arch_c05_5")) == [second]
    found = {n: routes.json(f"{RELEASES}/{n}", "arch_c05_2") for n in (first, second)}
    assert found[first]["state"]["lifecycle"] == "superseded"
    assert found[second]["state"]["lifecycle"] == "serving, head revision 2"
    assert found[second]["document"]["expected_prior_release"] == first
    links = {link["rel"]: link["resource_id"] for link in found[second]["state"]["links"]}
    assert links == {"history": second, "generation": routes.generation}
    shown = routes.json(f"{GENERATIONS}/{routes.generation}", "arch_c04_2")
    assert shown["state"]["lifecycle"] == "published"
    assert actions(shown)[PUBLISH] == ("disabled", "release_published")


def test_no_answer_claims_a_delivery_or_rows_that_it_did_not_compare(routes) -> None:
    name = routes.publish()
    shown = routes.json(f"{RELEASES}/{name}", "arch_c05_2")["state"]["omissions"]
    heads = routes.json(HEADS, "arch_c05_5")["omission_codes"]
    for codes in (shown, heads):
        assert {*ALWAYS, "whether_the_rows_still_hold_is_not_compared_here"} <= {*codes}
    unseen = "no_later_transaction_was_recorded_to_see_it"
    assert unseen not in shown
    routes.records.published[-1] = replace(routes.records.published[-1], observed_at=None)
    assert unseen in routes.json(f"{RELEASES}/{name}", "arch_c05_2")["state"]["omissions"]


def test_the_history_of_a_generation_says_what_was_asked_and_what_became_of_it(routes) -> None:
    path = f"{GENERATIONS}/{routes.generation}/history"
    assert routes.json(path, "arch_c04_3")["items"] == []
    routes.done(VALIDATE, "scope_views_unstated")
    routes.done(VALIDATE)
    routes.done(PUBLISH, "assertion_quarantined")
    routes.done(PUBLISH)
    found = routes.json(path, "arch_c04_3")
    assert entries(found) == [
        "validate asked", "validate failed: scope_views_unstated", "validate asked",
        "validate completed", "publish asked", f"publish failed: {REFUSED}", "publish asked",
        "publish completed",
    ]  # fmt: skip
    assert [e["sequence"] for e in found["items"]] == list(range(1, 9))
    assert b"quarantined" not in routes.get(path).content
    asked, done = found["items"][-2:]
    assert asked["outstanding_obligation_refs"][0]["id"] == "human-acceptance"
    assert {r["kind"] for r in asked["evidence_refs"]} == {
        "ReleaseOperationPlan", "Rubric", "Readout", "ImpactPreview"
    }  # fmt: skip
    assert done["after_ref"]["id"] == routes.records.published[-1].release_id
    assert all(r["digest"] is None for r in done["evidence_refs"])


def test_an_actor_is_shown_by_a_pseudonym(routes) -> None:
    routes.publish()
    principal = routes.sessions["author"][1].principal_id
    for path in (f"{GENERATIONS}/{routes.generation}/history",
                 f"{RELEASES}/{routes.records.published[0].release_id}/history"):  # fmt: skip
        assert principal.encode() not in routes.get(path).content


def test_the_history_of_a_release_has_its_validation_and_its_comparisons(routes) -> None:
    first, second = routes.publish(), routes.publish_next()
    routes.done(COMPARE)
    found = routes.json(f"{RELEASES}/{second}/history", "arch_c05_3")
    said = entries(found)
    assert said[0] == "validate asked" and "publish completed" in said
    assert "a later transaction saw the release" in said
    assert said[-1].startswith("compared: ") and "/generation_id" in said[-1]
    assert len(said[-1]) <= 256
    assert found["items"][-1]["before_ref"]["id"] == first
    other = entries(routes.json(f"{RELEASES}/{first}/history", "arch_c05_3"))
    assert not any(action.startswith("compared") for action in other)


@pytest.mark.parametrize("read", ["list", "heads", "inspect", "history", "generation", "compared"])
def test_what_may_not_be_told_now_answers_as_what_never_was(routes, read: str) -> None:
    """Nothing in an answer says by itself that something was withheld (ADR-328 §5)."""
    first, second = routes.publish(), routes.publish_next()
    routes.done(COMPARE)
    routes.records.withheld = {second}
    if read in ("list", "heads"):
        path, wire = (RELEASES, "arch_c05_1") if read == "list" else (HEADS, "arch_c05_5")
        found = routes.json(path, wire)
        assert names(found) == ([first] if read == "list" else [])
        assert found["completeness"] == "complete_in_frame"
    elif read == "generation":
        gone = routes.get(f"{GENERATIONS}/{routes.generation}")
        never = routes.get(f"{GENERATIONS}/generation-never")
        assert _said(gone) == _said(never)
        history = routes.get(f"{GENERATIONS}/{routes.generation}/history")
        assert history.status_code == 200 and second.encode() not in history.content
    elif read == "compared":
        routes.records.withheld = {first}
        history = routes.get(f"{RELEASES}/{second}/history")
        assert b"compared" not in history.content and first.encode() not in history.content
    else:
        tail = "/history" if read == "history" else ""
        assert _said(routes.get(f"{RELEASES}/{second}{tail}")) == _said(
            routes.get(f"{RELEASES}/release-never{tail}")
        )


def _said(response: Any) -> Any:
    body = json.loads(response.content)
    return response.status_code, {k: v for k, v in body.items() if k != "correlation_id"}


def test_nobody_who_can_say_is_an_error_and_no_empty_answer(routes) -> None:
    name = routes.publish()
    routes.records.silent = True
    for path in (RELEASES, HEADS, GENERATIONS, f"{RELEASES}/{name}", f"{RELEASES}/{name}/history",
                 f"{GENERATIONS}/{routes.generation}"):  # fmt: skip
        response = routes.get(path)
        assert routes.problem(response) == (503, "dependency_unavailable"), path
        assert b"secret" not in response.content


def test_the_question_is_asked_last_and_in_a_snapshot_of_its_own(routes) -> None:
    """What a restriction withholds between the two is withheld."""
    name = routes.publish()
    routes.mounted.begun.clear()
    fired: list[int] = []

    def restrict(transaction: int) -> None:
        if transaction == 2:
            routes.records.withheld = {name}
            fired.append(transaction)

    routes.mounted.at_begin = restrict
    assert routes.problem(routes.get(f"{RELEASES}/{name}")) == (404, "absent")
    assert fired == [2]
    assert set(routes.mounted.begun) == {"REPEATABLE READ READ ONLY"}


def test_another_tenant_has_nothing_and_no_scope_is_refused(routes) -> None:
    name = routes.publish()
    for path, wire in ((RELEASES, "arch_c05_1"), (HEADS, "arch_c05_5"),
                       (GENERATIONS, "arch_c04_1")):  # fmt: skip
        assert routes.json(path, wire, "other")["items"] == []
    for path in (f"{RELEASES}/{name}", f"{GENERATIONS}/{routes.generation}",
                 f"{GENERATIONS}/{routes.generation}/history"):  # fmt: skip
        assert routes.problem(routes.get(path, "other")) == (404, "absent")
    routes.owner.homes.clear()
    assert routes.problem(routes.get(RELEASES)) == (503, "dependency_unavailable")
    routes.provider.platform = True
    assert routes.problem(routes.get(RELEASES)) == (403, "forbidden")


def test_a_list_is_paged_and_filtered_by_one_id(routes) -> None:
    first, second = routes.publish(), routes.publish_next()
    page = routes.json(f"{RELEASES}?limit=1", "arch_c05_1")
    assert names(page) == [second]
    rest = routes.json(f"{RELEASES}?limit=1&cursor={page['next_cursor']}", "arch_c05_1")
    assert names(rest) == [first] and rest["next_cursor"] is None
    assert names(routes.json(f"{RELEASES}?filter_ref={first}", "arch_c05_1")) == [first]
    assert routes.problem(routes.get(f"{RELEASES}?filter_ref=%00")) == (400, "invalid_request")
    assert routes.problem(routes.get(f"{RELEASES}/{first}?limit=1")) == (400, "invalid_request")
    path = f"{RELEASES}/{first}/history?filter_ref=nothing"
    assert routes.json(path, "arch_c05_3")["items"] == []


def test_a_history_that_reached_its_bound_is_partial(routes) -> None:
    routes.done(VALIDATE)
    last = routes.records.kept[-1]
    routes.records.kept = [
        replace(last, position=n, recorded_at=T0 + timedelta(minutes=n))
        for n in range(1, OPERATIONS_MAX + 2)
    ]
    path = f"{GENERATIONS}/{routes.generation}/history?limit=1"
    assert routes.json(path, "arch_c04_3")["completeness"] == "partial"


def test_every_failure_but_the_named_ones_has_one_general_code() -> None:
    assert told(None) is None
    assert {told(code) for code in OPEN_CODES} == OPEN_CODES
    for code in ("assertion_quarantined", "serve_use_denied", "scope_barrier", "release_held"):
        assert told(code) == REFUSED


def test_the_epoch_that_moves_while_an_answer_is_built_refuses_it(routes) -> None:
    routes.publish()
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get(RELEASES)) == (412, "stale_version")


def test_an_owner_that_is_not_connected_is_a_typed_503(routes) -> None:
    assert Runtime.__dataclass_fields__["generation_releases"].default is None
    routes.mount.generation_releases = None
    for path in (RELEASES, HEADS, GENERATIONS, f"{RELEASES}/x", f"{GENERATIONS}/x/history"):
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")
    assert len(READS) == 7


def test_every_route_has_its_operation_and_a_release_can_have_any_name_but_compare() -> None:
    assert len({op for _, _, op in GENERATION_RELEASE_ROUTES}) == 11
    assert addressable("/v1/engine/releases/{id}", "release-0")
    assert not addressable("/v1/engine/releases/{id}", "compare")
