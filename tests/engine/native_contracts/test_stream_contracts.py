"""A stream contract is a versioned recipe over exact current catalog objects, recorded with its
server-owned members replaced and every claim checked before any change.

Catalog references name exact current objects of the right kind (never a name or URL); a revision
names the exact head and keeps its native namespace; cited references are never all-zero
placeholders; the policy evaluation is a recorded acquisition use review of the tenant over the
stream's objects; each capability is the stream's own deployment's, and an ``observed`` or
``qualified`` claim needs actual observations that match it. Another tenant's stream is absent to
it. A retirement keeps every version. ADR-150 §§1, 4.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.native_contracts import ContractRefusal, ContractShapeError
from tests.support.native_contracts import (
    OTHER,
    REALM,
    TENANT,
    ContractWorld,
    c201,
    wire_time,
)


def _problems(world: ContractWorld, **changes: Any) -> set[tuple[str, str]]:
    with pytest.raises(ContractRefusal) as raised:
        world.create_stream(**changes)
    assert raised.value.code == "stream_contract_invalid"
    return {(p.pointer, p.code) for p in raised.value.problems}


def test_a_stream_is_recorded_with_its_server_owned_members(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    version = world.create_stream()
    body = version.body()
    assert body["ref"] == version.ref.document() and version.ref.version == "1"
    assert body["envelope"]["id"] == f"{version.ref.id}@1"
    assert body["envelope"]["producer_id"].startswith("producer-")
    assert body["owner_id"] == body["envelope"]["producer_id"]
    assert body["universe_statement"] == world.stream_contract()["universe_statement"]
    assert dict(version.bindings) == {}  # cited schema and connector: unbound
    # The identifier is opaque: two equal submissions are two streams.
    assert world.create_stream().ref.id != version.ref.id


@pytest.mark.parametrize(
    ("member", "code"),
    [
        pytest.param("publisher_ref", "catalog_object_kind", id="publisher-kind"),
        pytest.param("system_ref", "catalog_object_kind", id="system-kind"),
    ],
)
def test_catalog_references_name_objects_of_their_kind(
    contracts_world: ContractWorld, member: str, code: str
) -> None:
    wrong = contracts_world.dataset.body()["ref"]
    assert (f"/{member}", code) in _problems(contracts_world, **{member: wrong})


def test_catalog_references_name_exact_current_versions(contracts_world: ContractWorld) -> None:
    world = contracts_world
    unknown = c201("dataset", "no-such-dataset", subject="selected_projection")
    assert ("/dataset_ref", "catalog_object_absent") in _problems(world, dataset_ref=unknown)
    old = world.dataset.body()
    world.catalog.revise_object(
        REALM, world.dataset.ref.id, old | {"expected_prior_ref": old["ref"], "names": ["New"]},
        "fixture-discovery", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert ("/dataset_ref", "catalog_object_superseded") in _problems(world)
    dup = [world.distribution.body()["ref"]] * 2
    assert ("/distribution_refs/1", "reference_duplicate") in _problems(
        world, distribution_refs=dup
    )


@pytest.mark.parametrize("member", ["projection_ref", "parser_ref", "budget_ref", "retention_ref"])
def test_cited_references_are_never_placeholders(
    contracts_world: ContractWorld, member: str
) -> None:
    zero = {"kind": "X", "id": "x", "version": "1",
            "digest": {"algorithm": "sha256", "hex": "0" * 64, "subject": "contract"}}  # fmt: skip
    assert (f"/{member}", "reference_digest_placeholder") in _problems(
        contracts_world, **{member: zero}
    )


def test_the_policy_evaluation_is_a_recorded_acquisition_review_of_the_tenant(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    policy = world.stream_contract()["policy_evaluation"]
    assert ("/policy_evaluation/id", "policy_evaluation_unknown") in _problems(
        world, policy_evaluation=policy | {"id": "no-such-review"}
    )
    assert ("/policy_evaluation/id", "policy_evaluation_not_acquisition") in _problems(
        world, policy_evaluation=policy | {"id": world.metadata_review}
    )
    # Covering: the review's candidates must include one of the stream's own catalog objects.
    other = world.catalog.create_object(
        REALM, world.dataset.body() | {"expected_prior_ref": None}, "fixture-discovery", "c2",
        world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert ("/policy_evaluation/id", "policy_evaluation_not_covering") in _problems(
        world, dataset_ref=other.body()["ref"], distribution_refs=[]
    )


def test_capabilities_belong_to_the_streams_deployment(contracts_world: ContractWorld) -> None:
    world = contracts_world
    claim = world.capability() | {"deployment_ref": world.publisher.body()["ref"]}
    assert ("/capabilities/0/deployment_ref", "deployment_not_the_stream") in _problems(
        world, capabilities=[claim]
    )
    twice = [world.capability(), world.capability()]
    assert ("/capabilities/1/name", "capability_duplicate") in _problems(world, capabilities=twice)


def test_an_observed_or_qualified_claim_needs_matching_observations(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    assert ("/capabilities/0/evidence_refs", "capability_observation_missing") in _problems(
        world, capabilities=[world.capability("bulk", "observed")]
    )
    qualified = world.capability("bulk", "qualified", observations=["observation-x"])
    found = _problems(world, capabilities=[qualified])
    assert ("/capabilities/0/expires_at", "capability_expiry_missing") in found
    assert ("/capabilities/0/evidence_refs", "capability_observation_unresolved") in found
    # An observation can never name a stream not yet created: it must be revised in.
    stream = world.create_stream()
    connector = world.create_connector()
    observation = world.observe(stream, connector)
    later = world.capability("bulk", "qualified", observations=[observation],
                             expires_at=wire_time(world.now))  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, stream.ref.id, stream.body() | {"capabilities":
                                      [later]}, "e", "c", world.now, tenant_id=TENANT)  # fmt: skip
    assert ("/capabilities/0/evidence_refs", "observation_connector_mismatch") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_claim_cannot_outlive_its_evidence(contracts_world: ContractWorld) -> None:
    from datetime import timedelta

    world = contracts_world
    head, _ = world.qualified_stream()
    observation = next(iter(world.observations.found))
    claim = world.capability("bulk", "qualified", observations=[observation],
                             expires_at=wire_time(world.now + timedelta(days=60)))  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, head.ref.id, head.body() | {"capabilities": [claim]},
                                      "e", "c", world.now, tenant_id=TENANT)  # fmt: skip
    assert ("/capabilities/0/expires_at", "capability_expiry_beyond_evidence") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_an_unanswered_observation_owner_refuses_before_any_change(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    world.observations.unanswered = True
    claim = world.capability("bulk", "observed", observations=["o-1"])
    with pytest.raises(ContractRefusal) as raised:
        world.create_stream(capabilities=[claim])
    assert (raised.value.kind, raised.value.code) == (
        "unavailable", "capability_observations_unavailable",
    )  # fmt: skip
    assert world.contracts.records(REALM, "acquisition_stream", tenant_id=TENANT) == ()


def test_a_revision_names_the_exact_head_and_keeps_its_namespace(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    first = world.create_stream()
    second = world.contracts.revise_stream(
        REALM, first.ref.id, first.body() | {"grain_statement": "one permit revision row"},
        "engineer", "c2", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert second.ref.version == "2" and second.previous == first.ref
    with pytest.raises(ContractRefusal, match="expected_prior_stale"):
        world.contracts.revise_stream(REALM, first.ref.id, first.body(), "e", "c3", world.now,
                                      tenant_id=TENANT)  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(
            REALM, first.ref.id, second.body() | {"native_namespace": "another/namespace"}, "e",
            "c4", world.now, tenant_id=TENANT,
        )  # fmt: skip
    assert ("/native_namespace", "native_namespace_changed") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_another_tenants_stream_is_absent_to_it(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    assert world.contracts.record(REALM, stream.ref.id, tenant_id=OTHER) is None
    assert world.contracts.records(REALM, "acquisition_stream", tenant_id=OTHER) == ()
    with pytest.raises(ContractRefusal, match="acquisition_stream_absent"):
        world.contracts.revise_stream(REALM, stream.ref.id, stream.body(), "e", "c", world.now,
                                      tenant_id=OTHER)  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.create_stream(REALM, world.stream_contract(), "e", "c", world.now,
                                      tenant_id=OTHER)  # fmt: skip
    assert ("/policy_evaluation/id", "policy_evaluation_unknown") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_retirement_names_the_head_and_keeps_every_version(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    stream = world.create_stream()
    with pytest.raises(ContractRefusal, match="retirement_basis_missing"):
        world.contracts.retire_stream(REALM, stream.ref.id, stream.ref, (), "e", "r", world.now,
                                      tenant_id=TENANT)  # fmt: skip
    retired = world.contracts.retire_stream(
        REALM, stream.ref.id, stream.ref, ({"id": "disposition"},), "e", "r", world.now,
        tenant_id=TENANT,
    )  # fmt: skip
    assert retired.retired and [e.action for e in retired.events] == ["create", "retire"]
    assert retired.versions[0].ref == stream.ref
    with pytest.raises(ContractRefusal, match="record_retired"):
        world.contracts.revise_stream(REALM, stream.ref.id, stream.body(), "e", "c", world.now,
                                      tenant_id=TENANT)  # fmt: skip


def test_a_malformed_stream_is_a_shape_error_before_any_change(
    contracts_world: ContractWorld,
) -> None:
    with pytest.raises(ContractShapeError):
        contracts_world.create_stream(capabilities="bulk")
    assert contracts_world.contracts.records(REALM, "acquisition_stream", tenant_id=TENANT) == ()


@pytest.mark.parametrize("member", ["key_selectors", "allowed_claims"])
def test_selectors_and_claims_are_listed_once(contracts_world: ContractWorld, member: str) -> None:
    """Review r29: a repeated key selector or allowed claim is refused."""
    assert (f"/{member}", "value_duplicate") in _problems(
        contracts_world, **{member: ["complete_for_declared_frame"] * 2}
    )


def test_stored_stream_and_basis_text_never_holds_a_nul(contracts_world: ContractWorld) -> None:
    """Audit D1: a NUL in any stored string (or member name) is refused before any change."""
    world = contracts_world
    with pytest.raises(ContractShapeError) as raised:
        world.create_stream(grain_statement="one row\x00")
    assert [(p.pointer, p.code) for p in raised.value.problems] == [
        ("/grain_statement", "nul_character")
    ]
    stream = world.create_stream()
    with pytest.raises(ContractShapeError) as raised:
        world.contracts.retire_stream(REALM, stream.ref.id, stream.ref, ({"id": "d\x00"},), "e",
                                      "r", world.now, tenant_id=TENANT)  # fmt: skip
    assert [(p.pointer, p.code) for p in raised.value.problems] == [
        ("/basis_refs/0/id", "nul_character")
    ]
    record = world.contracts.record(REALM, stream.ref.id, tenant_id=TENANT)
    assert record is not None and not record.retired
    assert len(world.contracts.records(REALM, "acquisition_stream", tenant_id=TENANT)) == 1
