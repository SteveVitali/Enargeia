"""A connector capability is qualified only against one exact stream, deployment and epoch, and
documentation alone never enables it (AC1).

A ``qualified`` claim cited by an actual observation of exactly this capability, deployment, API
version, stream, source epoch and connector version, on a stream bound to its current native
schema at the same epoch and to its current connector profile, under a use review that permits
the acquisition now, is qualified; every other state is a typed refusal naming why (never an
empty answer). A ``Qualification`` exists only as the registry issued it. ADR-150 §3.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.native_contracts import (
    ContractRef,
    ContractRefusal,
    Qualification,
    QualificationRefused,
)
from engine.use_policy import SourceHold
from tests.support.native_contracts import (
    REALM,
    TENANT,
    ContractWorld,
    wire_time,
)
from tests.support.use_policy import R1


def _refusal(world: ContractWorld, stream_id: str, capability: str = "bulk", **kw: Any) -> str:
    with pytest.raises(QualificationRefused) as raised:
        world.contracts.qualify(REALM, stream_id, capability, world.now, tenant_id=TENANT, **kw)
    return raised.value.code


def test_a_qualified_claim_with_its_observation_is_qualified(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, connector = world.qualified_stream()
    found = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert (found.stream, found.connector, found.source_epoch) == (
        head.ref, connector.ref, "2030-portal-v2",
    )  # fmt: skip
    assert found.deployment_ref == world.system.body()["ref"] and found.api_version == "v2"
    assert found.valid_until == world.now + timedelta(days=7)
    assert found.plan_ref.startswith(f"qualified-stream:{head.ref.id}@{head.ref.version}:bulk:")


@pytest.mark.parametrize(
    "status", ["documented_only", "observed", "unknown", "unsupported", "withdrawn"]
)
def test_documentation_or_any_unqualified_status_never_enables(
    contracts_world: ContractWorld, status: str
) -> None:
    """Each non-qualified status refuses with its own code; documentation alone never qualifies
    even with every binding in place."""
    world = contracts_world
    head, connector = world.qualified_stream()
    observation = world.observe(head, connector, status="observed")
    claim = world.capability("bulk", status, observations=[observation]
                             if status == "observed" else ())  # fmt: skip
    revised = world.contracts.revise_stream(
        REALM, head.ref.id, head.body() | {"capabilities": [claim]}, "engineer", "c", world.now,
        tenant_id=TENANT,
    )  # fmt: skip
    assert _refusal(world, revised.ref.id) == f"capability_{status}"


def test_an_unclaimed_or_unknown_capability_is_a_typed_failure(
    contracts_world: ContractWorld,
) -> None:
    head, _ = contracts_world.qualified_stream()
    assert _refusal(contracts_world, head.ref.id, "delta") == "capability_unsupported"
    assert _refusal(contracts_world, head.ref.id, "crawl") == "capability_unknown"


def test_only_the_exact_head_of_a_live_own_stream_qualifies(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    older = world.contracts.record(REALM, head.ref.id, tenant_id=TENANT).versions[0]  # type: ignore[union-attr]
    assert _refusal(world, head.ref.id, expected=older.ref) == "stream_not_head"
    with pytest.raises(QualificationRefused, match="stream_absent"):
        world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id="tenant-b")
    world.contracts.retire_stream(REALM, head.ref.id, head.ref, ({"id": "d"},), "engineer", "r",
                                  world.now, tenant_id=TENANT)  # fmt: skip
    assert _refusal(world, head.ref.id) == "stream_retired"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param({"api_version": "v3"}, "observation_api_version_mismatch", id="api-version"),
        pytest.param({"source_epoch": "2029-portal-v1"}, "observation_epoch_mismatch", id="epoch"),
        pytest.param({"stream_id": "another-stream"}, "observation_stream_mismatch", id="stream"),
        pytest.param({"capability": "delta"}, "observation_capability_mismatch", id="capability"),
        pytest.param({"status": "observed"}, "observation_not_qualified", id="observed-only"),
    ],
)
def test_an_observation_qualifies_only_its_exact_stream_deployment_and_epoch(
    contracts_world: ContractWorld, change: dict[str, Any], code: str
) -> None:
    """The owner's observation is re-read at qualification: once it no longer matches the claim
    exactly, the capability is no longer qualified."""
    world = contracts_world
    head, _ = world.qualified_stream()
    observation = next(iter(world.observations.found))
    world.observations.found[observation] = replace(world.observations.found[observation], **change)
    assert _refusal(world, head.ref.id) == code


def test_a_deployment_mismatch_or_a_superseded_deployment_refuses(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    observation = next(iter(world.observations.found))
    other = world.distribution.body()["ref"]
    world.observations.found[observation] = replace(
        world.observations.found[observation], deployment_ref=other
    )
    assert _refusal(world, head.ref.id) == "observation_deployment_mismatch"
    system = world.system.body()
    world.catalog.revise_object(
        REALM, world.system.ref.id, system | {"expected_prior_ref": system["ref"],
                                              "names": ["Portal v3"]},
        "fixture-discovery", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert _refusal(world, head.ref.id) == "deployment_not_current"


def test_expiry_of_the_claim_or_of_its_observation_ends_qualification(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    later = replace(world, now=world.now + timedelta(days=8))
    assert _refusal(later, head.ref.id) == "capability_expired"
    observation = next(iter(world.observations.found))
    world.observations.found[observation] = replace(
        world.observations.found[observation], valid_until=world.now
    )
    assert _refusal(world, head.ref.id) == "capability_observation_expired"


def test_an_unanswered_observation_owner_is_unknown_never_qualified(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    world.observations.unanswered = True
    with pytest.raises(QualificationRefused) as raised:
        world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert (raised.value.kind, raised.value.code) == (
        "unavailable", "capability_observations_unavailable",
    )  # fmt: skip
    del world.observations.found[next(iter(world.observations.found))]
    world.observations.unanswered = False
    assert _refusal(world, head.ref.id) == "capability_observation_unresolved"


def test_an_unbound_schema_qualifies_nothing(contracts_world: ContractWorld) -> None:
    """A stream whose schema reference names no native schema of this stream is recorded as
    cited and unbound: its capability is not qualified."""
    world = contracts_world
    head, _ = world.qualified_stream()
    unbound = world.contracts.revise_stream(
        REALM, head.ref.id,
        head.body() | {"schema_ref": world.stream_contract()["schema_ref"], "key_selectors": []},
        "engineer", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert "schema" not in unbound.bindings and _refusal(world, head.ref.id) == "schema_unbound"


def test_a_superseded_connector_or_a_schema_at_another_epoch_refuses(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, connector = world.qualified_stream()
    world.contracts.author_connector(
        REALM, connector.ref.id, world.connector(expected_previous=None), connector.ref,
        "engineer", "c2", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert _refusal(world, head.ref.id) == "connector_superseded"


def test_a_schema_revision_at_another_epoch_refuses(contracts_world: ContractWorld) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    schema_id = head.bindings["schema"].id
    record = world.contracts.record(REALM, schema_id, tenant_id=TENANT)
    assert record is not None
    world.contracts.revise_native_schema(
        REALM, schema_id, record.head.body() | {"source_epoch": "2031-portal-v3"}, "engineer",
        "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    # The stream still binds the earlier revision, which is no longer the schema's head.
    assert _refusal(world, head.ref.id) == "schema_superseded"


def test_the_connector_must_claim_the_capability(contracts_world: ContractWorld) -> None:
    world = contracts_world
    head, connector = world.qualified_stream()
    revised = world.contracts.author_connector(
        REALM, connector.ref.id,
        world.connector(claimed_capabilities=[world.capability("delta")]), connector.ref,
        "engineer", "c2", world.now, tenant_id=TENANT,
    )  # fmt: skip
    observation = world.observe(head, revised)
    body = head.body()
    body["connector_ref"] = revised.ref.document()
    body["capabilities"][0]["evidence_refs"] = [
        {"kind": "capability_observation", "id": observation, "locator_id": None}
    ]
    world.contracts.revise_stream(REALM, head.ref.id, body, "engineer", "c3", world.now,
                                  tenant_id=TENANT)  # fmt: skip
    assert _refusal(world, head.ref.id) == "connector_claim_missing"


def test_the_use_review_is_judged_again_now(contracts_world: ContractWorld) -> None:
    """A source hold recorded after authoring makes the acquisition deny: no longer qualified."""
    world = contracts_world
    head, _ = world.qualified_stream()
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector",
                      world.now)  # fmt: skip
    world.registry.install_hold(hold, now=world.now)
    assert _refusal(world, head.ref.id).startswith("use_")


def test_a_qualification_cannot_be_built_outside_the_registry(
    contracts_world: ContractWorld,
) -> None:
    head, connector = contracts_world.qualified_stream()
    with pytest.raises(TypeError):
        Qualification(
            head.ref, "bulk", {}, "v2", "e", head.ref, connector.ref, {}, 1, (), "r",
            contracts_world.now, contracts_world.now,
        )  # fmt: skip
    forged = ContractRef("acquisition_stream", "x", "1", "0" * 64)
    assert forged != head.ref and isinstance(ContractRefusal("invalid", "x"), Exception)


def test_qualification_states_say_why_each_claim_is_or_is_not_usable(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    claims = [head.body()["capabilities"][0], world.capability("delta")]
    revised = world.contracts.revise_stream(
        REALM, head.ref.id, head.body() | {"capabilities": claims},
        "engineer", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    states = world.contracts.qualification_states(REALM, revised.ref.id, world.now,
                                                  tenant_id=TENANT)  # fmt: skip
    assert states == (("bulk", None), ("delta", "capability_documented_only"))
    assert wire_time(world.now).endswith("Z")


def test_a_bound_schema_at_another_epoch_qualifies_nothing(contracts_world: ContractWorld) -> None:
    """The stream's native schema revision must describe the stream's own source epoch."""
    world = contracts_world
    connector = world.create_connector()
    stream = world.create_stream(connector_ref=connector.ref.document())
    schema = world.contracts.create_native_schema(
        REALM, world.native_schema(stream.ref.id, source_epoch="2029-portal-v1"), "e", "c",
        world.now, tenant_id=TENANT,
    )  # fmt: skip
    observation = world.observe(stream, connector)
    claim = world.capability("bulk", "qualified", observations=[observation],
                             expires_at=wire_time(world.now + timedelta(days=7)))  # fmt: skip
    body = stream.body() | {"schema_ref": schema.ref.document(), "capabilities": [claim]}
    world.contracts.revise_stream(REALM, stream.ref.id, body, "e", "c", world.now,
                                  tenant_id=TENANT)  # fmt: skip
    assert _refusal(world, stream.ref.id) == "schema_epoch_mismatch"


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(lambda o: replace(o, tenant_id="tenant-b"), id="another-tenants"),
        pytest.param(lambda o: {"observation_id": o.observation_id}, id="not-an-observation"),
    ],
)
def test_an_observation_the_seam_answers_for_another_tenant_is_refused(
    contracts_world: ContractWorld, answer: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owner's answer is checked, never trusted: only an observation of the caller's own
    tenant supports its claim."""
    world = contracts_world
    head, _ = world.qualified_stream()
    found = dict(world.observations.found)
    monkeypatch.setattr(world.observations, "observation",
                        lambda realm, tenant, identifier: answer(found[identifier]))  # fmt: skip
    assert _refusal(world, head.ref.id) == "capability_observation_unresolved"
