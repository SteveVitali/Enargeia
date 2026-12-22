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


def _candidate(world: CatalogWorld) -> dict[str, Any]:
    return world.target.add("profile-1", "2", "d" * 64, world.principal("author"))


def test_an_independent_reviewer_records_a_decision(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    candidate = _candidate(world)
    response, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert response.status_code == 202, response.content
    receipt = _body(response)
    assert receipt["state"] == "succeeded" and receipt["target_ref"] == candidate
    (decision,) = receipt["result_refs"]
    assert (decision["schema_uri"], decision["kind"], decision["version"]) == (
        DECISION_SCHEMA, DECISION_KIND, "1",
    )  # fmt: skip
    (record,) = world.reviews.book.decisions("synthetic")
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
    catalog_world: CatalogWorld, change: dict[str, Any], who: str, expected: tuple[int, str]
) -> None:
    world = catalog_world
    candidate = _candidate(world)
    response, _, _ = world.command(COMMAND, review_input(candidate, **change), who=who)
    assert (response.status_code, _body(response)["code"]) == expected, response.content
    assert world.reviews.book.decisions("synthetic") == ()


def test_a_missing_kind_permission_is_refused(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    candidate = _candidate(world)
    world.provider.removed = frozenset({FIXTURE_KIND_PERMISSION})
    response, _, _ = world.command(COMMAND, review_input(candidate), who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_a_malformed_review_input_is_400(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    response, _, _ = world.command(COMMAND, {"decision": "approve"}, who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (400, "invalid_request")


def test_another_purpose_is_refused_before_any_grant(catalog_world: CatalogWorld) -> None:
    session, context = catalog_world.sessions["reviewer"]
    target = {**command_target(context.tenant_id, COMMAND, None), "purpose": "source catalog"}
    pre = session.precondition(target)
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden")


def test_without_the_review_owner_the_route_is_a_typed_503(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    world.mount.review_decisions = None
    world.mount.command_registry = world.owner.install(CommandRegistry(catalog()))
    session, context = world.sessions["reviewer"]
    pre = session.precondition(command_target(context.tenant_id, COMMAND, None))
    assert pre.status_code == 503, pre.content
