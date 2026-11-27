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
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    registry = journey_fixture.registry
    assert len(registry) == journey_fixture.report.distinct_identities
    assert len({r.identity.id for r in registry}) == len(registry)
    for record in registry:
        assert registry.resolve(record.identity) is record
        assert record.pointer.startswith(review_journey.JOURNEY_SELECTOR + "/")
        assert record.body() == review_journey.source.resolve_pointer(
            journey_fixture.parsed.fixture_view, record.pointer
        )


def test_bodies_are_fresh_copies(journey_fixture: review_journey.PopulatedFixture) -> None:
    record = next(iter(journey_fixture.registry))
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
    journey_fixture: review_journey.PopulatedFixture, change: dict[str, str]
) -> None:
    request = journey_fixture.value("/execution_request/activation_ref")
    good = C202ArtifactRef.from_json(request)
    assert journey_fixture.registry.resolve(good).identity == good
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.resolve(dataclasses.replace(good, **change))


def test_each_typed_ref_form_resolves_through_the_codec(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    c201 = journey_fixture.value("/primary_native_observation/native_preservation_profile_ref")
    d201 = journey_fixture.value("/expected_emission/proposals/0/native_preservation_refs/0")
    c202 = journey_fixture.value("/execution_request/program_ref")
    for value in (c201, d201, c202):
        assert journey_fixture.registry.resolve_json(value).identity.id == value["id"]
    ref = C201Ref.from_json(c201)
    wrong = dataclasses.replace(ref, digest=C201Digest("sha256", "1" * 64, "manifest"))
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.resolve(wrong)
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.resolve(VersionRef(c202["kind"], c202["id"], "2", c202["digest"]))
    with pytest.raises(RefError):  # id-only or kind/id-only lookup does not exist
        journey_fixture.registry.resolve_json({"id": c202["id"], "kind": c202["kind"]})


def test_a_lookup_may_only_use_a_form_the_journey_uses(
    journey_fixture: review_journey.PopulatedFixture, journey_copy: Any
) -> None:
    wrapper = C201Ref.from_json(
        journey_fixture.value("/primary_native_observation/native_preservation_profile_ref")
    )
    invented = dataclasses.replace(
        wrapper, digest=C201Digest("sha256", wrapper.digest.hex, "original_bytes")
    )
    with pytest.raises(FixtureResolutionError) as exc:  # a digest subject the source never uses
        journey_fixture.registry.resolve(invented)
    assert exc.value.code == "ref-form"
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.c201_native_preservation_profile(invented)
    program = C202ArtifactRef.from_json(journey_fixture.value("/execution_request/program_ref"))
    for other_form in (
        VersionRef(program.kind, program.id, program.version, program.digest),
        C201Ref(program.kind, program.id, program.version,
                C201Digest("sha256", program.digest, "manifest")),
    ):  # fmt: skip
        with pytest.raises(FixtureResolutionError) as exc:
            journey_fixture.registry.resolve(other_form)
        assert exc.value.code == "ref-form"


def test_the_registry_is_built_only_over_a_valid_journey(journey_copy: Any) -> None:
    journey_copy["execution_request"]["current_control_generation"] = 2
    with pytest.raises(review_journey.FixtureIntegrityError):
        review_journey.FixtureRegistry.build(journey_copy)


def test_native_refs_resolve_to_their_exact_kind(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    observation = journey_fixture.value("/expected_emission/proposals/0/support/0/observation_ref")
    assert journey_fixture.registry.resolve_native(observation).identity.kind == observation["kind"]
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.resolve_native(
            {**observation, "kind": "C201.NativeAcceptedBatchV2"}
        )
    with pytest.raises(RefError):  # the D201 V2 handle is outside the C202 port union
        journey_fixture.registry.resolve_native(
            {**observation, "kind": "D201.SourceRecordHandleV2"}
        )
    versioned = journey_fixture.value("/execution_request/budget_ref")
    with pytest.raises(FixtureResolutionError):
        journey_fixture.registry.resolve_native(
            {k: versioned[k] for k in ("kind", "id", "version")} | {
            "digest": versioned["digest"]})  # fmt: skip


def test_schema_source_assignments_are_complete_and_owned(
    journey_fixture: review_journey.PopulatedFixture,
    journey_interface_audit: Any,
    journey_document: Any,
) -> None:
    assignments = journey_fixture.registry.schema_assignments()
    expected = [
        (e["id"], e["schema_def"], e["semantic_body_owner"], e["schema_validation_owner"])
        for e in journey_interface_audit["fixture_schema_and_body_edges"]
        if "schema_def" in e
    ]
    got = [
        (a.artifact_id, a.schema_def, a.semantic_body_provenance, a.schema_validation_provenance)
        for a in assignments
    ]
    assert got == expected
    assert len(got) == journey_fixture.report.local_artifacts
    for a in assignments:
        path, _, pointer = a.schema_source.partition("#")
        assert path == review_journey.C202_SOURCE.path
        assert review_journey.source.resolve_pointer(
            journey_document, pointer
        )  # recorded, not interpreted
    assert all(
        r.schema is None for r in journey_fixture.registry if r.origin == "scenario_registry"
    )


def test_c201_native_preservation_profile_is_reconstructed_exactly(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    c201 = json.loads((REPO_ROOT / "docs/design/engine-phase2/C201-contracts.json").read_bytes())
    properties = list(c201["$defs"]["NativePreservationProfile"]["properties"])
    for pointer in (
        "/primary_native_observation/native_preservation_profile_ref",
        "/complementary_native_observation/native_preservation_profile_ref",
    ):
        wrapper = journey_fixture.value(pointer)
        rebuilt = journey_fixture.registry.c201_native_preservation_profile(
            C201Ref.from_json(wrapper)
        )
        body = journey_fixture.registry.resolve_json(wrapper).body()
        assert rebuilt == {"ref": wrapper, **body}
        assert list(rebuilt) == ["ref", *body]
        assert sorted(rebuilt) == sorted(properties)  # no semantic field omitted or added


def test_c201_reconstruction_refuses_other_kinds(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    retention = C201Ref.from_json(
        journey_fixture.value("/native_ready_packet/envelope/retention_ref")
    )
    with pytest.raises(FixtureResolutionError) as exc:
        journey_fixture.registry.c201_native_preservation_profile(retention)
    assert exc.value.code == "kind"
