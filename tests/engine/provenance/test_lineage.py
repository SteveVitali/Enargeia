"""Lineage manifests: invariants, immutability, completeness to admitted roots, bounded impact."""

from __future__ import annotations

from typing import Any

import pytest

from engine.provenance import LineageBook, RecordRejected, artifact_key, manifest_problems
from tests.support.provenance import assertion, derived, lineage_input, manifest, native, rv


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(
            {"source_resource_refs": []},
            "source_native_needs_source_resource_refs",
            id="native-root-without-resources",
        ),
        pytest.param(
            {"governing_decision_refs": []},
            "source_native_needs_governing_decision_refs",
            id="native-root-no-decision",
        ),
        pytest.param(
            {"origin": "tenant_private"},
            "tenant_private_needs_tenant",
            id="private-root-without-tenant",
        ),
        pytest.param(
            {"state": "accepted", "lineage_complete": False},
            "accepted_manifest_must_be_complete",
            id="accepted-but-incomplete",
        ),
    ],
)
def test_a_root_manifest_states_its_actual_basis(change: dict[str, Any], problem: str) -> None:
    """A root names its admitted resources, policies and decisions; accepted means complete."""
    assert problem in manifest_problems(manifest("LM-A") | change)


def test_every_derived_input_names_its_parent_manifest() -> None:
    """A derived output's every input points at an actual parent manifest (F6 §2)."""
    record = derived("LM-O", "LM-A")
    record["inputs"].append(lineage_input(native("loose")))
    assert "derived_input_needs_parent_manifest" in manifest_problems(record)


def test_a_manifest_never_depends_on_itself() -> None:
    record = derived("LM-O", "LM-O")
    assert "manifest_depends_on_itself" in manifest_problems(record)
    looped = manifest("LM-A", output=assertion("x"), inputs=[lineage_input(assertion("x"))])
    assert "output_is_its_own_input" in manifest_problems(looped)


def test_a_recorded_manifest_is_immutable() -> None:
    """The same ref with another body is refused; the identical body is idempotent."""
    book = LineageBook()
    first = book.record(manifest("LM-A"))
    assert book.record(manifest("LM-A")) is first
    with pytest.raises(RecordRejected) as refused:
        book.record(manifest("LM-A", resources=("R2",)))
    assert refused.value.code == "immutable"
    assert book.get(rv("LM-A")) is first


def test_a_caller_mutating_its_value_changes_nothing_recorded() -> None:
    book = LineageBook()
    raw = manifest("LM-A")
    book.record(raw)
    raw["source_resource_refs"].append({"id": "R9", "version": "1"})
    found = book.get(rv("LM-A"))
    assert found is not None and rv("R9", "1") not in found.resources


def test_complete_lineage_reaches_admitted_roots() -> None:
    book = LineageBook()
    book.record(manifest("LM-A"))
    book.record(manifest("LM-B", resources=("R2",)))
    book.record(derived("LM-O", "LM-A", "LM-B"))
    found = book.completeness(rv("LM-O"))
    assert found.complete and found.reasons == ()
    assert found.resources == {rv("R1"), rv("R2")}
    assert ("unversioned_owned_record", "F2.NativeObservation", "obs-LM-A") in found.artifacts


@pytest.mark.parametrize(
    ("records", "reason"),
    [
        pytest.param([derived("LM-O", "LM-A")], "parent_missing", id="missing-parent"),
        pytest.param([derived("LM-O", "LM-A"), derived("LM-A", "LM-O")], "cycle", id="cycle"),
        pytest.param(
            [manifest("LM-A", state="staged", complete=False), derived("LM-O", "LM-A")],
            "ancestor_staged",
            id="staged-ancestor",
        ),
        pytest.param(
            [manifest("LM-A", state="restricted"), derived("LM-O", "LM-A")],
            "ancestor_restricted",
            id="restricted-ancestor",
        ),
        pytest.param(
            [
                manifest("LM-A", origin="tenant_private", tenant_id="tenant-b"),
                derived("LM-O", "LM-A"),
            ],
            "private_parent_outside_tenant",
            id="private-parent-in-shared-output",
        ),
    ],
)
def test_incomplete_lineage_withholds(records: list[dict[str, Any]], reason: str) -> None:
    """A missing parent, a cycle, a staged/restricted ancestor or another tenant's private parent
    makes the output's lineage incomplete (F6: missing material lineage withholds)."""
    book = LineageBook()
    for record in records:
        book.record(record)
    found = book.completeness(rv("LM-O"))
    assert not found.complete and reason in found.reasons


def test_impact_reaches_dependents_within_its_bounds() -> None:
    book = LineageBook()
    book.record(manifest("LM-A"))
    book.record(derived("LM-O", "LM-A"))
    book.record(derived("LM-P", "LM-O"))
    full = book.impact([rv("LM-A")], "outbound", 3, 200, 500)
    assert full.complete and full.nodes == (rv("LM-A"), rv("LM-O"), rv("LM-P"))
    assert full.edges == ((rv("LM-A"), rv("LM-O")), (rv("LM-O"), rv("LM-P")))
    observation = artifact_key(native("obs-LM-A"))
    by_artifact = book.impact([observation], "outbound", 3, 200, 500)
    assert by_artifact.nodes == full.nodes


@pytest.mark.parametrize(
    ("bounds", "omission"),
    [
        pytest.param((1, 200, 500), "depth_bound", id="depth"),
        pytest.param((3, 2, 500), "node_bound", id="nodes"),
        pytest.param((3, 200, 1), "edge_bound", id="edges"),
    ],
)
def test_a_bounded_impact_never_claims_completeness(
    bounds: tuple[int, int, int], omission: str
) -> None:
    """A scan limited by its bounds is incomplete; it cannot report zero further dependents."""
    book = LineageBook()
    book.record(manifest("LM-A"))
    book.record(derived("LM-O", "LM-A"))
    book.record(derived("LM-P", "LM-O"))
    found = book.impact([rv("LM-A")], "outbound", *bounds)
    assert not found.complete and omission in found.omissions


def test_an_unknown_root_is_an_omission_not_an_empty_impact() -> None:
    found = LineageBook().impact([rv("LM-nowhere")], "both", 3, 200, 500)
    assert found.nodes == () and found.omissions == ("root_unknown",)


def test_inbound_impact_walks_to_the_roots() -> None:
    book = LineageBook()
    book.record(manifest("LM-A"))
    book.record(derived("LM-O", "LM-A"))
    found = book.impact([rv("LM-O")], "inbound", 3, 200, 500)
    assert found.complete and found.nodes == (rv("LM-A"), rv("LM-O"))
