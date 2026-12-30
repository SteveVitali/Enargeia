"""The semantic bodies are the exact owned slice of the pinned journey, and what they cite of the
other producers' members is what those producers hold."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import fixture_python_json_ascii_sha256, typed_problems
from engine.schemas import C202
from engine.synthetic.execution_journey import (
    D203_JOURNEY_PATH,
    D203_JOURNEY_SHA256,
    SHARED_SELECTORS,
)
from engine.synthetic.native_starting_state import (
    OTHER_PRODUCER_SELECTORS as NOT_THE_NATIVE_FACTORYS,
)
from engine.synthetic.native_starting_state import build_native_starting_state
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import (
    ARTIFACT_ROWS,
    IMPORT_ROWS,
    OTHER_PRODUCER_REFS,
    OWNED_SELECTORS,
    SemanticArtifacts,
)
from engine.synthetic.semantic_artifacts.source import SHARED_TEXTS
from tests.engine.synthetic.mutations import at
from tests.engine.synthetic.semantic_artifacts.support import place
from tests.engine.synthetic.support import decode_corpus_companion
from tests.support.paths import REPO_ROOT, packet


def _journey() -> Any:
    return json.loads((REPO_ROOT / D203_JOURNEY_PATH).read_bytes())


def _companion() -> dict[str, Any]:
    roots, _ = decode_corpus_companion(packet("DATA00J1") / "companion.json")
    return dict(roots)


def test_the_build_passes_with_no_problem(semantic_artifacts: SemanticArtifacts) -> None:
    assert semantic_artifacts.problems == ()
    assert semantic_artifacts.passed is True
    assert semantic_artifacts.schema_validated is True


def test_the_pin_is_the_packet_closures_source() -> None:
    closure = json.loads((packet("DATA00J1") / "closure.json").read_bytes())
    assert (closure["source"], closure["source_sha256"]) == (D203_JOURNEY_PATH, D203_JOURNEY_SHA256)


def test_owned_members_are_the_companion_bodies(semantic_artifacts: SemanticArtifacts) -> None:
    """The companion selects exactly the owned members, and each decoded companion body is the
    factory's member exactly: value, JSON type, member and array order, null."""
    selections = _companion()["selections"]
    assert {s["path"] for s in selections} == {D203_JOURNEY_PATH}
    assert sorted(s["selector"] for s in selections) == sorted(OWNED_SELECTORS)
    for selection in selections:
        body = semantic_artifacts.selection(selection["selector"])
        assert typed_problems(selection["body"], body) == []


def test_owned_members_are_the_journeys_in_its_order(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    journey = _journey()
    assert [f"/{n}" for n in journey if f"/{n}" in OWNED_SELECTORS] == list(OWNED_SELECTORS)
    for selector in OWNED_SELECTORS:
        assert typed_problems(journey[selector[1:]], semantic_artifacts.selection(selector)) == []
    assert {s: journey[s[1:]] for s in SHARED_SELECTORS} == SHARED_TEXTS


def test_the_native_factory_leaves_exactly_these_members() -> None:
    assert NOT_THE_NATIVE_FACTORYS["semantic fixture factory"] == ("/artifacts", "/imports")
    assert set(OWNED_SELECTORS) - set(SHARED_SELECTORS) == {"/artifacts", "/imports"}


def test_the_inventories_are_the_journeys_rows(semantic_artifacts: SemanticArtifacts) -> None:
    rows = semantic_artifacts.selection("/artifacts")
    assert len(ARTIFACT_ROWS) == 59
    assert [(r["id"], r["instance"]["artifact"]["kind"]) for r in rows] == list(ARTIFACT_ROWS)
    imports = semantic_artifacts.selection("/imports")
    assert len(IMPORT_ROWS) == 22
    assert [(r["ref"]["id"], r["ref"]["kind"]) for r in imports] == [r[:2] for r in IMPORT_ROWS]


def test_every_body_was_validated_under_its_own_kind(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    expected = [
        (f"/artifacts/{i}/instance", f"{C202.uri}#/$defs/{kind}")
        for i, (_, kind) in enumerate(ARTIFACT_ROWS)
    ]
    expected += [
        (f"/imports/{i}/body", f"{C202.uri}#/$defs/{kind}")
        for i, (_, kind, _) in enumerate(IMPORT_ROWS)
    ]
    assert [(o.pointer, o.schema_uri) for o in semantic_artifacts.schema_outcomes] == expected
    assert all(o.valid for o in semantic_artifacts.schema_outcomes)


def test_every_import_is_the_review_journeys_own_body(
    semantic_artifacts: SemanticArtifacts, journey_fixture: PopulatedFixture
) -> None:
    """The place each row names in the C202 journey holds the body of the cited identity."""
    for row, (name, _, index) in zip(
        semantic_artifacts.selection("/imports"), IMPORT_ROWS, strict=True
    ):
        body = journey_fixture.value(f"/artifacts/{index}/instance")
        assert body["artifact"] == row["ref"]
        assert body["artifact"]["id"] == name


def test_the_cited_native_bodies_are_the_native_factorys(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    """The source document, packet, receipt and batch the bodies cite without holding them are
    the sealed native starting state's own, by identity recomputed from its bodies."""
    native = build_native_starting_state()
    assert native.passed
    packet_body = native.selection("/parent_packet")
    receipt = native.selection("/consumer_receipt_boundary")
    document, parent, received, batch = OTHER_PRODUCER_REFS
    assert document == native.selection("/source_document")
    assert (parent["id"], parent["kind"]) == (packet_body["envelope"]["id"], packet_body["kind"])
    assert parent["digest"] == packet_body["fingerprint"]
    assert received["id"] == receipt["envelope"]["id"]
    assert received["digest"]["hex"] == fixture_python_json_ascii_sha256(receipt)
    assert batch["id"] == native.selection("/accepted_batch")["id"]
    assert batch["id"] == packet_body["accepted_batch"]["id"]


def test_the_views_count_the_native_factorys_handles(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    """Each view's population is the number of native handles of its source type; the workload
    binding, the policy epoch and the evidence locator are the native members' own."""
    native = build_native_starting_state()
    kinds = [h["record_kind"] for h in native.selection("/native_handles")]
    registry = native.selection("/source_registry")
    selection = {s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}
    for kind in ("NYCDOBPermitOccurrence", "NYCFootprintRecord", "NYCPLUTOContext",
                 "NYCDCWPPermission"):  # fmt: skip
        view = at(selection, place(f"view-{kind}"))
        assert view["sample"]["population_count"] == kinds.count(kind)
        assert view["workload_binding"] == native.selection("/parent_packet")["workload_binding"]
        (item,) = view["evidence"]
        assert item["locator"].removeprefix("/") in registry[item["capture_ref"]["id"]]
    epoch = at(selection, place("nyc-activation", "/policy_epoch"))
    assert epoch == native.selection("/accepted_batch")["policy_epoch"]


@pytest.mark.parametrize("selector", ["/native_handles", "/emission_batch", "/correction"])
def test_another_producers_member_is_never_held(
    semantic_artifacts: SemanticArtifacts, selector: str
) -> None:
    with pytest.raises(LookupError):
        semantic_artifacts.selection(selector)
