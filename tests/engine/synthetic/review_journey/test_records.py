"""Exact handles: complete-identity lookup, schema-source assignments, C201 reconstruction."""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from engine.codec.refs import (
    C201Digest,
    C201Ref,
    C202ArtifactRef,
    RefError,
    VersionRef,
)
from engine.synthetic import review_journey
from engine.synthetic.review_journey import FixtureResolutionError
from tests.support.paths import REPO_ROOT


def test_every_body_resolves_by_its_own_complete_identity(
    loaded: review_journey.PopulatedFixture,
) -> None:
    registry = loaded.registry
    assert len(registry) == loaded.report.distinct_identities
    assert len({r.identity.id for r in registry}) == len(registry)
    for record in registry:
        assert registry.resolve(record.identity) is record
        assert record.pointer.startswith(review_journey.JOURNEY_SELECTOR + "/")
        assert record.body() == review_journey.source.resolve_pointer(
            loaded.parsed.fixture_view, record.pointer
        )


def test_bodies_are_fresh_copies(loaded: review_journey.PopulatedFixture) -> None:
    record = next(iter(loaded.registry))
    body = record.body()
    body["artifact"]["digest"] = "0" * 64
    assert record.body() != body


@pytest.mark.parametrize(
    "change",
    [
        {"digest": "0" * 64},
        {"kind": "PromotionDecision"},
        {"version": "2"},
        {"schema_version": "2"},
        {"id": "activation-2"},
    ],
)
def test_any_differing_identity_field_is_refused(
    loaded: review_journey.PopulatedFixture, change: dict[str, str]
) -> None:
    request = loaded.value("/execution_request/activation_ref")
    good = C202ArtifactRef.from_json(request)
    assert loaded.registry.resolve(good).identity == good
    with pytest.raises(FixtureResolutionError):
        loaded.registry.resolve(dataclasses.replace(good, **change))


def test_each_typed_ref_form_resolves_through_fund02(
    loaded: review_journey.PopulatedFixture,
) -> None:
    c201 = loaded.value("/primary_native_observation/native_preservation_profile_ref")
    d201 = loaded.value("/expected_emission/proposals/0/native_preservation_refs/0")
    c202 = loaded.value("/execution_request/program_ref")
    for value in (c201, d201, c202):
        assert loaded.registry.resolve_json(value).identity.id == value["id"]
    ref = C201Ref.from_json(c201)
    wrong = dataclasses.replace(ref, digest=C201Digest("sha256", "1" * 64, "manifest"))
    with pytest.raises(FixtureResolutionError):
        loaded.registry.resolve(wrong)
    with pytest.raises(FixtureResolutionError):
        loaded.registry.resolve(VersionRef(c202["kind"], c202["id"], "2", c202["digest"]))
    with pytest.raises(RefError):  # id-only or kind/id-only lookup does not exist
        loaded.registry.resolve_json({"id": c202["id"], "kind": c202["kind"]})


def test_a_lookup_may_only_use_a_form_the_journey_uses(
    loaded: review_journey.PopulatedFixture, journey: Any
) -> None:
    wrapper = C201Ref.from_json(
        loaded.value("/primary_native_observation/native_preservation_profile_ref")
    )
    invented = dataclasses.replace(
        wrapper, digest=C201Digest("sha256", wrapper.digest.hex, "original_bytes")
    )
    with pytest.raises(FixtureResolutionError) as exc:  # a digest subject the source never uses
        loaded.registry.resolve(invented)
    assert exc.value.code == "ref-form"
    with pytest.raises(FixtureResolutionError):
        loaded.registry.c201_native_preservation_profile(invented)
    program = C202ArtifactRef.from_json(loaded.value("/execution_request/program_ref"))
    for other_form in (
        VersionRef(program.kind, program.id, program.version, program.digest),
        C201Ref(program.kind, program.id, program.version,
                C201Digest("sha256", program.digest, "manifest")),
    ):  # fmt: skip
        with pytest.raises(FixtureResolutionError) as exc:
            loaded.registry.resolve(other_form)
        assert exc.value.code == "ref-form"


def test_the_registry_is_built_only_over_a_valid_journey(journey: Any) -> None:
    journey["execution_request"]["current_control_generation"] = 2
    with pytest.raises(review_journey.FixtureIntegrityError):
        review_journey.FixtureRegistry.build(journey)


def test_native_refs_resolve_to_their_exact_kind(loaded: review_journey.PopulatedFixture) -> None:
    observation = loaded.value("/expected_emission/proposals/0/support/0/observation_ref")
    assert loaded.registry.resolve_native(observation).identity.kind == observation["kind"]
    with pytest.raises(FixtureResolutionError):
        loaded.registry.resolve_native({**observation, "kind": "C201.NativeAcceptedBatchV2"})
    with pytest.raises(RefError):  # the D201 V2 handle is outside the C202 port union
        loaded.registry.resolve_native({**observation, "kind": "D201.SourceRecordHandleV2"})
    versioned = loaded.value("/execution_request/budget_ref")
    with pytest.raises(FixtureResolutionError):
        loaded.registry.resolve_native({k: versioned[k] for k in ("kind", "id", "version")} | {
            "digest": versioned["digest"]})  # fmt: skip


def test_schema_source_assignments_are_complete_and_owned(
    loaded: review_journey.PopulatedFixture, interface_audit: Any, document: Any
) -> None:
    assignments = loaded.registry.schema_assignments()
    expected = [
        (e["id"], e["schema_def"], e["semantic_body_owner"], e["schema_validation_owner"])
        for e in interface_audit["fixture_schema_and_body_edges"]
        if "schema_def" in e
    ]
    got = [
        (a.artifact_id, a.schema_def, a.semantic_body_provenance, a.schema_validation_provenance)
        for a in assignments
    ]
    assert got == expected
    assert len(got) == loaded.report.local_artifacts
    for a in assignments:
        path, _, pointer = a.schema_source.partition("#")
        assert path == review_journey.C202_SOURCE.path
        assert review_journey.source.resolve_pointer(document, pointer)  # recorded, not interpreted
    assert all(r.schema is None for r in loaded.registry if r.origin == "scenario_registry")


def test_c201_native_preservation_profile_is_reconstructed_exactly(
    loaded: review_journey.PopulatedFixture,
) -> None:
    c201 = json.loads((REPO_ROOT / "docs/design/engine-phase2/C201-contracts.json").read_bytes())
    properties = list(c201["$defs"]["NativePreservationProfile"]["properties"])
    for pointer in (
        "/primary_native_observation/native_preservation_profile_ref",
        "/complementary_native_observation/native_preservation_profile_ref",
    ):
        wrapper = loaded.value(pointer)
        rebuilt = loaded.registry.c201_native_preservation_profile(C201Ref.from_json(wrapper))
        body = loaded.registry.resolve_json(wrapper).body()
        assert rebuilt == {"ref": wrapper, **body}
        assert list(rebuilt) == ["ref", *body]
        assert sorted(rebuilt) == sorted(properties)  # no semantic field omitted or added


def test_c201_reconstruction_refuses_other_kinds(loaded: review_journey.PopulatedFixture) -> None:
    retention = C201Ref.from_json(loaded.value("/native_ready_packet/envelope/retention_ref"))
    with pytest.raises(FixtureResolutionError) as exc:
        loaded.registry.c201_native_preservation_profile(retention)
    assert exc.value.code == "kind"
