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


def _bound_to(world: ContractWorld, connector: Any) -> str:
    """A stream bound to ``connector`` and its native schema, claiming ``bulk`` qualified with an
    actual observation of that connector version; its identifier."""
    stream = world.create_stream(connector_ref=connector.ref.document())
    schema = world.contracts.create_native_schema(
        REALM, world.native_schema(stream.ref.id), "engineer", "c-schema", world.now,
        tenant_id=TENANT,
    )  # fmt: skip
    observation = world.observe(stream, connector)
    claim = world.capability("bulk", "qualified", observations=[observation],
                             expires_at=wire_time(world.now + timedelta(days=7)))  # fmt: skip
    body = stream.body() | {"schema_ref": schema.ref.document(), "capabilities": [claim]}
    world.contracts.revise_stream(REALM, stream.ref.id, body, "engineer", "c-q", world.now,
                                  tenant_id=TENANT)  # fmt: skip
    return stream.ref.id


@pytest.mark.parametrize("status", ["unsupported", "unknown", "withdrawn"])
def test_a_connector_stating_the_capability_absent_does_not_claim_it(
    contracts_world: ContractWorld, status: str
) -> None:
    """Review F2, audit L6: only ``documented_only`` claims a capability; the connector's own
    ``unsupported``, ``unknown`` or ``withdrawn`` says it does not provide it."""
    world = contracts_world
    connector = world.create_connector(claimed_capabilities=[world.capability("bulk", status)])
    assert _refusal(world, _bound_to(world, connector)) == "connector_claim_missing"


def test_a_connector_claim_counts_only_for_the_streams_deployment(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    elsewhere = world.capability() | {"deployment_ref": world.distribution.body()["ref"]}
    connector = world.create_connector(claimed_capabilities=[elsewhere])
    assert _refusal(world, _bound_to(world, connector)) == "connector_claim_missing"
    both = world.create_connector(claimed_capabilities=[elsewhere, world.capability()])
    found = world.contracts.qualify(REALM, _bound_to(world, both), "bulk", world.now,
                                    tenant_id=TENANT)  # fmt: skip
    assert found.connector == both.ref


@pytest.mark.parametrize(
    ("which", "change", "code"),
    [
        pytest.param("distribution", "retire", "distribution_not_current", id="retired-dist"),
        pytest.param("distribution", "revise", "distribution_not_current", id="revised-dist"),
        pytest.param("dataset", "revise", "dataset_not_current", id="revised-dataset"),
        pytest.param("publisher", "revise", "publisher_not_current", id="revised-publisher"),
        pytest.param("publisher", "retire", "publisher_not_current", id="retired-publisher"),
    ],
)
def test_every_listed_catalog_object_is_current_at_qualification(
    contracts_world: ContractWorld, which: str, change: str, code: str
) -> None:
    """Review F3, audit L5: an object superseded or retired after authoring qualifies nothing,
    not only the publishing system."""
    world = contracts_world
    head, _ = world.qualified_stream()
    target = getattr(world, which)
    if change == "retire":
        world.catalog.retire_object(
            REALM, target.ref.id, target.ref,
            ({"kind": "evidence_object", "id": "x", "locator_id": None},), "fixture-discovery",
            "r", world.now, tenant_id=TENANT,
        )  # fmt: skip
    else:
        body = target.body()
        world.catalog.revise_object(
            REALM, target.ref.id, body | {"expected_prior_ref": body["ref"], "names": ["New"]},
            "fixture-discovery", "c", world.now, tenant_id=TENANT,
        )  # fmt: skip
    assert _refusal(world, head.ref.id) == code


def test_the_caller_tenant_is_passed_to_every_catalog_currency_check(
    contracts_world: ContractWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review N4: every catalog read of the qualification asks for the caller's own tenant."""
    world = contracts_world
    head, _ = world.qualified_stream()
    asked: list[object] = []
    original = world.catalog.member_state

    def member_state(realm: str, ref: Any, *, tenant_id: str | None) -> str:
        asked.append(tenant_id)
        return original(realm, ref, tenant_id=tenant_id)

    monkeypatch.setattr(world.catalog, "member_state", member_state)
    world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert len(asked) == 4 and set(asked) == {TENANT}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param({"observation_id": "some-other-id"}, "capability_observation_unresolved",
                     id="another-observation"),
        pytest.param({"observed_at": "future"}, "capability_observation_in_future",
                     id="future-dated"),
    ],
)  # fmt: skip
def test_the_seams_answer_is_exactly_the_cited_observation_and_not_in_the_future(
    contracts_world: ContractWorld, change: dict[str, Any], code: str
) -> None:
    """Audit L7, review N1: the owner's answer must be the cited observation, recorded no later
    than now; at qualification and at authoring alike."""
    world = contracts_world
    head, _ = world.qualified_stream()
    observation = next(iter(world.observations.found))
    if change.get("observed_at") == "future":
        change = {"observed_at": world.now + timedelta(days=3)}
    world.observations.found[observation] = replace(world.observations.found[observation], **change)
    assert _refusal(world, head.ref.id) == code
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, head.ref.id, head.body(), "engineer", "c", world.now,
                                      tenant_id=TENANT)  # fmt: skip
    assert ("/capabilities/0/evidence_refs", code) in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_an_observation_of_another_connector_version_is_refused(
    contracts_world: ContractWorld,
) -> None:
    """Review r9: a stream bound to connector version 2 citing an observation of version 1 is
    refused at authoring, and an observation re-read as another version's refuses qualification."""
    world = contracts_world
    head, connector = world.qualified_stream()
    revised = world.contracts.author_connector(
        REALM, connector.ref.id, world.connector(), connector.ref, "engineer", "c2", world.now,
        tenant_id=TENANT,
    )  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(
            REALM, head.ref.id, head.body() | {"connector_ref": revised.ref.document()},
            "engineer", "c3", world.now, tenant_id=TENANT,
        )  # fmt: skip
    assert ("/capabilities/0/evidence_refs", "observation_connector_mismatch") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
    other, again = world.qualified_stream()
    observation = other.body()["capabilities"][0]["evidence_refs"][-1]["id"]
    world.observations.found[observation] = replace(
        world.observations.found[observation], connector_ref=revised.ref.document()
    )
    assert again.ref != revised.ref
    assert _refusal(world, other.ref.id) == "observation_connector_mismatch"


def test_a_qualification_ends_no_later_than_its_observations(
    contracts_world: ContractWorld,
) -> None:
    """Review r10: the qualification's ``valid_until`` is the earliest of the claim's expiry, the
    evaluation's validity and every observation's ``valid_until``."""
    world = contracts_world
    head, _ = world.qualified_stream()
    observation = next(iter(world.observations.found))
    soon = world.now + timedelta(days=1)
    world.observations.found[observation] = replace(
        world.observations.found[observation], valid_until=soon
    )
    found = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert found.valid_until == soon


def test_the_library_acts_for_one_tenant_only(contracts_world: ContractWorld) -> None:
    """Audit D1: a write with no tenant would act platform-wide; the library refuses it (the
    route refuses it as 403 before the library, D-OPS03-10)."""
    world = contracts_world
    stream = world.create_stream()
    calls = [
        lambda: world.contracts.author_connector(REALM, None, world.connector(), None, "e", "c",
                                                 world.now, tenant_id=None),  # type: ignore[arg-type]
        lambda: world.contracts.create_stream(REALM, world.stream_contract(), "e", "c",
                                              world.now, tenant_id=None),  # type: ignore[arg-type]
        lambda: world.contracts.create_native_schema(REALM, world.native_schema(stream.ref.id),
                                                     "e", "c", world.now, tenant_id=None),  # type: ignore[arg-type]
        lambda: world.contracts.retire_stream(REALM, stream.ref.id, stream.ref, ({"id": "d"},),
                                              "e", "r", world.now, tenant_id=None),  # type: ignore[arg-type]
    ]  # fmt: skip
    for call in calls:
        with pytest.raises(ContractRefusal) as raised:
            call()
        assert (raised.value.kind, raised.value.code) == ("forbidden", "platform_scope_required")
    assert world.contracts.records(REALM, "ConnectorDraft", tenant_id=TENANT) == ()
