"""Preservation profiles and native intakes staged from finished runs (C201 R2 ``parseNativeV2``;
I19, I24, I29; D-DISC03A-5)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.native_acceptance import AcceptanceRefusal, IntakeSpec
from tests.support.acquisition import ok
from tests.support.native_acceptance import (
    SPEC,
    IntakeWorld,
    permits,
    problems,
    profile_document,
    rows_page,
)
from tests.support.native_contracts import REALM
from tests.support.use_policy import FP_ID, FP_R3


def test_every_projected_field_is_preserved_as_the_source_stated_it(
    comparable_world: IntakeWorld,
) -> None:
    """A row's projected strings, numbers, booleans, nulls, empty strings, absent and nested
    members become native cells with their literal, type and state; a number keeps its exact
    canonical text; a nested value is never coerced (an anomaly names it); members outside the
    projection are withheld; no canonical semantics is asserted."""
    world = comparable_world
    spec = IntakeSpec(
        "/rows",
        {name: FP_ID.to_json() for name in ("PERMIT_NUM", "N", "F", "B", "Z", "E", "A", "O")},
        SPEC.resource,
    )
    row = {"PERMIT_NUM": "0007", "N": 12, "F": 1.50, "B": True, "Z": None, "E": "",
           "O": {"x": 1}, "SECRET": "withheld"}  # fmt: skip
    staged = world.stage(world.run(ok(rows_page([row]))), spec=spec)
    (observation,) = staged.observations
    cells = observation["fields"]
    assert set(cells) == set(spec.fields) and "SECRET" not in cells
    shown = {n: (c["state"], c["native_type"], c["native_value"]) for n, c in cells.items()}
    assert shown == {
        "PERMIT_NUM": ("present", "string", "0007"),
        "N": ("present", "integer", "1.2e1"),  # the codec's canonical number text
        "F": ("present", "number", "1.5e0"),
        "B": ("present", "boolean", True),
        "Z": ("explicit_null", "null", None),
        "E": ("empty_string", "string", ""),
        "A": ("source_omitted", "absent", None),
        "O": ("unavailable", "absent", None),
    }
    assert observation["anomaly_refs"] == ["nested_value:O"]
    assert observation["native_key_values"] == ["0007"]
    assert observation["canonical_semantics_status"] == "not_asserted_by_native_layer"
    assert "semantic_mapping_ref" not in observation
    assert observation["policy_binding"]["gate_act"] == "extract"
    assert problems(observation, "NativeObservationV2") == []


def test_a_row_without_its_native_key_is_kept_with_a_missing_key(
    comparable_world: IntakeWorld,
) -> None:
    """An absent or null key field leaves the observation addressable with key status
    ``missing``: never an invented key, never a dropped row."""
    world = comparable_world
    staged = world.stage(world.staged_run([{"STATUS": "P"}, {"PERMIT_NUM": None}]))
    assert [o["key_status"] for o in staged.observations] == ["missing", "missing"]
    assert [o["native_key_values"] for o in staged.observations] == [[], []]


def test_the_intake_records_its_coverage_and_parse_manifest(
    comparable_world: IntakeWorld,
) -> None:
    """Staging records the run's independent coverage verdicts (an unknown denominator stays
    unknown) and the parse manifest every observation's extraction reference names."""
    world = comparable_world
    run = world.staged_run(permits(1, 2))
    staged = world.stage(run)
    coverage = staged.coverage
    assert problems(coverage, "CoverageAssessment") == []
    assert coverage["run_id"] == run.run_id
    assert coverage["frame"]["required_partition_ids"] == list(run.plan["partition_refs"])
    assert coverage["semantic_population"]["denominator"] is None
    assert coverage["semantic_population"]["denominator_basis"] == "unknown"
    assert coverage["transport"]["status"] == "complete_response"
    ref = staged.extraction["ref"]
    assert all(o["extraction_ref"] == ref for o in staged.observations)
    assert staged.extraction["observation_ids"] == [o["id"] for o in staged.observations]
    assert all(problems(a, "NativeIntakeAdapterRecord") == [] for a in staged.adapters)
    assert {a["target_native_observation_id"] for a in staged.adapters} == {
        o["id"] for o in staged.observations
    }


def test_a_repeated_staging_command_returns_the_intake_it_staged(
    comparable_world: IntakeWorld,
) -> None:
    """Staging is idempotent by command: the same command returns the same observation
    identities, never a second intake."""
    world = comparable_world
    run = world.staged_run(permits(1))
    first = world.stage(run, command_id="stage-once")
    again = world.stage(run, command_id="stage-once")
    assert again.batch_id == first.batch_id
    assert [o["id"] for o in again.observations] == [o["id"] for o in first.observations]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(
            {"extract_evaluation_id": "store"}, "wrong_act:extract", id="store-as-extract"
        ),
        pytest.param(
            {"extract_evaluation_id": "unknown"},
            "extract_evaluation_unknown",
            id="unknown-evaluation",
        ),
        pytest.param(
            {"spec": replace(SPEC, resource={"id": "R9", "version": "1"})},
            "resource_not_in_extract_scope",
            id="resource-outside-scope",
        ),
        pytest.param(
            {"spec": replace(SPEC, fields={"PERMIT_NUM": FP_R3.to_json()})},
            "field_policy_not_in_extract_scope:PERMIT_NUM",
            id="field-policy-outside-scope",
        ),
        pytest.param(
            {"spec": replace(SPEC, fields={"STATUS": FP_ID.to_json()})},
            "key_field_not_projected",
            id="key-not-projected",
        ),
        pytest.param({"spec": replace(SPEC, rows="/missing")}, "rows_absent", id="rows-absent"),
        pytest.param(
            {"profile_ref": {"kind": "NativePreservationProfile", "id": "other", "version": "1"}},
            "profile_unknown",
            id="profile-unknown",
        ),
    ],
)
def test_staging_refuses_an_intake_outside_its_admitted_shape(
    comparable_world: IntakeWorld, change: dict[str, object], code: str
) -> None:
    """The extraction is judged as an ``extract`` act of exactly the reviewed resources and field
    policies; the key fields must be projected; the page shape must hold rows; the profile must
    be recorded. Nothing is staged on a refusal."""
    world = comparable_world
    run = world.staged_run(permits(1))
    values = dict(change)
    if values.get("extract_evaluation_id") == "store":
        values["extract_evaluation_id"] = world.store_review
    with pytest.raises(AcceptanceRefusal) as refused:
        world.stage(run, **values)
    assert refused.value.code == code
    assert world.intake.staged_list(REALM, tenant_id=world.tenant) == ()


def test_a_run_still_fetching_cannot_be_staged(comparable_world: IntakeWorld) -> None:
    """Only a finished run is assessed: a planned run is refused (``run_not_finished``)."""
    world = comparable_world
    planned = world.acquisition.plan(trigger="manual:unfinished")
    with pytest.raises(AcceptanceRefusal) as refused:
        world.stage(planned)
    assert refused.value.code == "run_not_finished"


@pytest.mark.parametrize(
    ("member", "value", "code"),
    [
        pytest.param(
            "parser_ref",
            {
                "kind": "Parser",
                "id": "p",
                "version": "9",
                "digest": {"algorithm": "sha256", "hex": "9" * 64, "subject": "contract"},
            },
            "profile_parser_ref_differs",
            id="parser-differs",
        ),
        pytest.param(
            "canonical_predicates",
            ["status_code"],
            "preservation_profile_shape",
            id="canonical-predicate",
        ),
        pytest.param(
            "identity_resolution_allowed",
            True,
            "preservation_profile_shape",
            id="identity-resolution",
        ),
    ],
)
def test_a_preservation_profile_binds_its_stream_versions_and_asserts_no_meaning(
    comparable_world: IntakeWorld, member: str, value: object, code: str
) -> None:
    """D-DISC03A-5: a profile's source schema, projection and parser references are its stream
    version's; a canonical predicate, identity resolution or code coercion is refused."""
    world = comparable_world
    document = profile_document(world.acquisition, version="7") | {member: value}
    with pytest.raises(AcceptanceRefusal) as refused:
        world.intake.record_profile(REALM, document, tenant_id=world.tenant, now=world.tick())
    assert refused.value.code == code


def test_a_profile_version_is_recorded_once(comparable_world: IntakeWorld) -> None:
    """The same profile version is idempotent; another body under it is refused."""
    world = comparable_world
    document = profile_document(world.acquisition)
    again = world.intake.record_profile(REALM, document, tenant_id=world.tenant, now=world.tick())
    assert again == world.profile
    assert problems(again, "NativePreservationProfile") == []
    with pytest.raises(AcceptanceRefusal) as refused:
        world.intake.record_profile(
            REALM, document | {"key_semantics": "unknown"}, tenant_id=world.tenant,
            now=world.tick(),
        )  # fmt: skip
    assert refused.value.code == "profile_version_held"


def test_a_profile_identity_is_its_tenants_own(
    comparable_world: IntakeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another tenant recording a profile under the same identity and version records its own
    (no ``profile_version_held`` that would block it and disclose the first tenant's record);
    each tenant reads only its own (review MINOR-5). The other tenant's stream is the same
    fixture stream, answered for it by the stream lookup."""
    world = comparable_world
    intake = world.intake
    lookup = intake._stream_naming

    def theirs_too(realm: str, profile: Any, tenant: str) -> Any:
        return lookup(realm, profile, world.tenant)

    monkeypatch.setattr(intake, "_stream_naming", theirs_too)
    theirs = profile_document(world.acquisition) | {"native_grain_statement": "their own grain"}
    recorded = intake.record_profile(REALM, theirs, tenant_id="tenant-other", now=world.tick())
    assert recorded["native_grain_statement"] == "their own grain"
    ref = world.profile["ref"]
    assert intake.profile(REALM, ref, tenant_id=world.tenant) == world.profile
    held = intake.profile(REALM, ref, tenant_id="tenant-other")
    assert held is not None and held["native_grain_statement"] == "their own grain"
