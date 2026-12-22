"""The closed C201 ``Campaign`` decoder and the discovery document builders against the pinned
contract: every vocabulary enum equals its C201 ``enum``; the decoder accepts exactly what the one
schema validator (over a registry extended with the C201 discovery definitions) accepts, for the
valid proposal and each single mutation; every recorded campaign, frontier entry and metadata
observation document is valid C201."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from engine.discovery import (
    CAMPAIGN_STATES,
    FRONTIER_STATES,
    SEED_KINDS,
    decode_campaign,
)
from engine.source_catalog import ShapeError
from engine.discovery.vocabulary import (
    BUDGET_DIMENSION_NAMES,
    FRESHNESS,
    HTTP_RESULTS,
    VALUE_STATES,
)
from tests.engine.discovery.support import c201_defs, oracle_valid
from tests.support.admission import REALM, TENANT
from tests.support.discovery import DiscoveryWorld
from tests.support.paths import REPO_ROOT


def _enum(definition: str, member: str) -> tuple[str, ...]:
    return tuple(c201_defs()[definition]["properties"][member]["enum"])


def test_the_vocabulary_is_the_contracts() -> None:
    assert CAMPAIGN_STATES == _enum("Campaign", "state")
    assert FRONTIER_STATES == _enum("FrontierEntry", "state")
    assert HTTP_RESULTS == _enum("MetadataObservation", "http_result")
    assert VALUE_STATES == _enum("FieldObservation", "value_state")
    assert FRESHNESS == _enum("FieldObservation", "freshness")
    assert BUDGET_DIMENSION_NAMES == _enum("BudgetDimension", "name")
    e201 = (REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json").read_text()
    seed = json.loads(e201)["$defs"]["SeedDraft"]["properties"]["kind"]["enum"]
    assert tuple(seed) == SEED_KINDS


def _valid() -> dict[str, Any]:
    world = DiscoveryWorld()
    return world.document([world.seed().seed_id])


def _mutations() -> list[Any]:
    base = _valid()
    cases: list[Any] = [pytest.param(base, id="valid")]

    def mutate(label: str, change) -> None:
        body = copy.deepcopy(base)
        change(body)
        cases.append(pytest.param(body, id=label))

    for name in list(base):
        mutate(f"missing-{name}", lambda b, n=name: b.pop(n))
    mutate("extra", lambda b: b.update(extra=1))
    mutate("depth-negative", lambda b: b.update(max_depth=-1))
    mutate("depth-bool", lambda b: b.update(max_depth=True))
    mutate("depth-fraction", lambda b: b.update(max_depth=1.5))
    mutate("share-above-one", lambda b: b.update(exploration_share=1.5))
    mutate("share-string", lambda b: b.update(exploration_share="0.5"))
    mutate("state-unknown", lambda b: b.update(state="done"))
    mutate("purpose-empty", lambda b: b.update(purpose=""))
    mutate("disabled-null", lambda b: b.update(discovery_disabled=None))
    mutate("admission-owner", lambda b: b["metadata_admission"].update(contract_owner="F2"))
    mutate("admission-extra", lambda b: b["metadata_admission"].update(x=1))
    mutate("seed-kind", lambda b: b["seed_refs"][0].update(kind="seed"))
    mutate("route-digest", lambda b: b["allowed_route_refs"][0]["digest"].update(hex="ABC"))
    mutate("budget-extra", lambda b: b["budget"].update(extra=True))
    mutate("budget-enabled-text", lambda b: b["budget"].update(execution_enabled="yes"))
    mutate("dimension-name", lambda b: b["budget"]["dimensions"][0].update(name="bytes"))
    mutate("dimension-limit-null", lambda b: b["budget"]["dimensions"][0].update(limit=None))
    mutate("dimension-spent-negative", lambda b: b["budget"]["dimensions"][0].update(spent=-1))
    mutate("schedule-ref", lambda b: b.update(schedule_ref={"kind": "Schedule"}))
    mutate("envelope-input", lambda b: b["envelope"]["input_refs"].append({"kind": "x"}))
    mutate("not-object", lambda b: b.clear())
    return cases


@pytest.mark.parametrize("body", _mutations())
def test_the_decoder_accepts_exactly_what_the_validator_accepts(body: dict[str, Any]) -> None:
    expected = oracle_valid(body, "Campaign")
    try:
        decode_campaign(body)
        accepted = True
    except ShapeError as error:
        accepted = False
        assert error.problems
    assert accepted == expected


def test_recorded_documents_are_valid_c201() -> None:
    world = DiscoveryWorld()
    version = world.create()
    assert oracle_valid(copy.deepcopy(dict(version.document)), "Campaign")
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    frontier = world.campaigns.frontier(REALM, iteration.iteration_id)
    assert frontier is not None
    for view in world.entries(iteration.iteration_id):
        document = frontier.document(view, version.ref, version.document["ranking_policy_ref"],
                                     version.document["envelope"]["retention_ref"], "p")  # fmt: skip
        assert oracle_valid(document, "FrontierEntry"), document
    for state in world.base.catalog.objects(REALM):
        for observation in world.campaigns.freshness.chain(REALM, TENANT, state.record_id):
            assert oracle_valid(copy.deepcopy(dict(observation.document)), "MetadataObservation")
