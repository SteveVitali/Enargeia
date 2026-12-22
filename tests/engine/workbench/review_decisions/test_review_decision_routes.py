"""The shared review-decision route runs the one handler through the shared command protocol.

An independent reviewer records a decision on a registered kind's exact current candidate (202,
the decision's exact ref in ``result_refs``); the author's own review, an unlanded kind, a changed
candidate, an unrepresentable decision, a missing kind permission and another purpose are each
refused before any change, with the same answer for the browser and an API client. AC3, AC-UI
(handler leg); ADR-138.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.review_decisions import DECISION_KIND, DECISION_SCHEMA
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.workbench.source_catalog.support import CatalogWorld, command_target
from tests.support.source_catalog import FIXTURE_KIND_PERMISSION, fixture_locator, review_input

COMMAND = "sem_review_decisions_create"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _decisions(world: CatalogWorld) -> tuple[Any, ...]:
    """Every recorded decision, in either signed-in tenant."""
    tenants = [context.tenant_id for _, context in world.sessions.values()]
    return tuple(r for t in tenants for r in world.reviews.book.decisions("synthetic", t))


def _candidate(world: CatalogWorld) -> dict[str, Any]:
    return world.target.add("profile-1", "2", "d" * 64, world.principal("author"))


def test_an_independent_reviewer_records_a_decision(review_world: CatalogWorld) -> None:
    world = review_world
    candidate = _candidate(world)
    response, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert response.status_code == 202, response.content
    receipt = _body(response)
    assert receipt["state"] == "succeeded" and receipt["target_ref"] == candidate
    (decision,) = receipt["result_refs"]
    assert (decision["schema_uri"], decision["kind"], decision["version"]) == (
        DECISION_SCHEMA, DECISION_KIND, "1",
    )  # fmt: skip
    (record,) = _decisions(world)
    assert record.body()["artifact"]["digest"] == decision["digest"]
    assert record.body()["reviewer_id"] == world.principal("reviewer")
    authority = record.body()["reviewer_authority_ref"]
    assert authority["kind"] == "ReviewerGrant" and authority["version"] == "5"


@pytest.mark.parametrize(
    ("change", "who", "expected"),
    [
        pytest.param({}, "author", (403, "forbidden"), id="self-review"),
        pytest.param({"decision": "abstain"}, "reviewer", (422, "invalid_semantics"),
                     id="abstain"),
        pytest.param({"candidate_ref": fixture_locator("profile-1", "1", "d" * 64)}, "reviewer",
                     (409, "conflict"), id="changed"),
        pytest.param({"candidate_ref": fixture_locator("other", "1", "d" * 64, "OtherKind")},
                     "reviewer", (503, "dependency_unavailable"), id="unlanded-kind"),
        pytest.param({"candidate_ref": fixture_locator("absent", "1", "d" * 64)}, "reviewer",
                     (404, "absent"), id="absent"),
    ],
)  # fmt: skip
def test_each_refusal_is_typed_and_records_nothing(
    review_world: CatalogWorld, change: dict[str, Any], who: str, expected: tuple[int, str]
) -> None:
    world = review_world
    candidate = _candidate(world)
    response, _, _ = world.command(COMMAND, review_input(candidate, **change), who=who)
    assert (response.status_code, _body(response)["code"]) == expected, response.content
    assert _decisions(world) == ()


def test_a_missing_kind_permission_is_refused(review_world: CatalogWorld) -> None:
    world = review_world
    candidate = _candidate(world)
    world.provider.removed = frozenset({FIXTURE_KIND_PERMISSION})
    response, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_a_malformed_review_input_is_400(review_world: CatalogWorld) -> None:
    world = review_world
    response, _, _ = world.command(COMMAND, {"decision": "approve"}, who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (400, "invalid_request")


def test_another_purpose_is_refused_before_any_grant(review_world: CatalogWorld) -> None:
    session, context = review_world.sessions["reviewer"]
    target = {**command_target(context.tenant_id, COMMAND, None), "purpose": "source catalog"}
    pre = session.precondition(target)
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden")


def test_without_the_review_owner_the_route_is_a_typed_503(review_world: CatalogWorld) -> None:
    world = review_world
    world.mount.review_decisions = None
    world.mount.command_registry = world.owner.install(CommandRegistry(catalog()))
    session, context = world.sessions["reviewer"]
    pre = session.precondition(command_target(context.tenant_id, COMMAND, None))
    assert pre.status_code == 503, pre.content


def test_a_reviewer_decides_one_candidate_version_once(review_world: CatalogWorld) -> None:
    world = review_world
    candidate = _candidate(world)
    first, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert first.status_code == 202, first.content
    again, _, _ = world.command(COMMAND, review_input(candidate, "reject"), who="reviewer")
    assert (again.status_code, _body(again)["code"]) == (409, "conflict"), again.content
    assert len(_decisions(world)) == 1


def test_a_target_answering_another_artifact_is_a_typed_503(review_world: CatalogWorld) -> None:
    world = review_world
    candidate = _candidate(world)
    world.target.evidence_ids.add("impact")
    original = world.target.evidence

    def wrong(realm: str, tenant_id: str | None, cited: Any, role: Any) -> Any:
        found = original(realm, tenant_id, cited, role)
        return None if found is None else {**found, "digest": "0" * 64}

    world.target.evidence = wrong  # type: ignore[method-assign]
    response, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")
    assert _decisions(world) == ()
