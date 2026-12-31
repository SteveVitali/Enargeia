"""What this factory pins of the other two producers' members is what those members say."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import pytest

from engine.codec import fixture_python_json_ascii_sha256
from engine.synthetic.execution_journey import D203_JOURNEY_PATH
from engine.synthetic.native_starting_state import (
    NativeStartingState,
    build_native_starting_state,
)
from engine.synthetic.semantic_artifacts import OWNED_SELECTORS, SemanticArtifacts
from engine.synthetic.semantic_artifacts.other_producers import (
    ACCEPTED_ASSERTIONS,
    EMISSION_UNMAPPED,
    OTHER_PRODUCER_REFS,
    POLICY_EPOCH,
    POPULATIONS,
    PROPOSED_EFFECTS,
    RECEIVED_AT,
)
from tests.engine.synthetic.mutations import at
from tests.engine.synthetic.semantic_artifacts.support import place
from tests.support.paths import REPO_ROOT


@pytest.fixture(scope="module")
def native_state() -> NativeStartingState:
    built = build_native_starting_state()
    assert built.passed
    return built


@pytest.fixture(scope="module")
def journey() -> Any:
    return json.loads((REPO_ROOT / D203_JOURNEY_PATH).read_bytes())


def test_the_cited_native_bodies_are_the_native_factorys(
    native_state: NativeStartingState,
) -> None:
    """The source document, packet, receipt and batch the bodies cite without holding them are
    the sealed native starting state's own, by identity recomputed from its bodies."""
    packet_body = native_state.selection("/parent_packet")
    receipt = native_state.selection("/consumer_receipt_boundary")
    document, parent, received, batch = OTHER_PRODUCER_REFS
    assert document == native_state.selection("/source_document")
    assert (parent["id"], parent["kind"]) == (packet_body["envelope"]["id"], packet_body["kind"])
    assert parent["digest"] == packet_body["fingerprint"]
    assert received["id"] == receipt["envelope"]["id"]
    assert received["digest"]["hex"] == fixture_python_json_ascii_sha256(receipt)
    assert batch["id"] == native_state.selection("/accepted_batch")["id"]
    assert batch["id"] == packet_body["accepted_batch"]["id"]


def test_the_pinned_statements_are_the_native_factorys(native_state: NativeStartingState) -> None:
    kinds = Counter(h["record_kind"] for h in native_state.selection("/native_handles"))
    assert dict(POPULATIONS) == kinds
    assert native_state.selection("/accepted_batch")["policy_epoch"] == POLICY_EPOCH
    receipt = native_state.selection("/consumer_receipt_boundary")
    assert receipt["envelope"]["recorded_at"] == RECEIVED_AT


def test_the_pinned_statements_are_the_execution_members(journey: Any) -> None:
    batch = journey["emission_batch"]
    assert tuple(p["effect_id"] for p in batch["proposals"]) == PROPOSED_EFFECTS
    assert tuple(batch["unmapped_selectors"]) == EMISSION_UNMAPPED
    assert tuple(a["assertion_id"] for a in journey["accepted_assertions"]) == ACCEPTED_ASSERTIONS


def test_no_source_row_has_the_unmapped_selector(journey: Any) -> None:
    """The mapping leaves ``physical_operating_state`` unmapped; no observation has such a field."""
    assert "physical_operating_state" not in json.dumps(journey["native_observations"])


def test_the_place_the_descriptors_give_does_not_exist() -> None:
    """All 16 owned descriptors name a member that the file they name does not have."""
    path = "docs/design/engine-phase2/D203-fixtures.json"
    assert "x_execution_journey" not in json.loads((REPO_ROOT / path).read_bytes())


def test_the_views_state_the_native_members_binding_and_locator(
    semantic_artifacts: SemanticArtifacts, native_state: NativeStartingState
) -> None:
    registry = native_state.selection("/source_registry")
    binding = native_state.selection("/parent_packet")["workload_binding"]
    selection = {s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}
    for kind in POPULATIONS:
        view = at(selection, place(f"view-{kind}"))
        assert view["workload_binding"] == binding
        (item,) = view["evidence"]
        assert item["locator"].removeprefix("/") in registry[item["capture_ref"]["id"]]
