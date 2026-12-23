"""Connector profiles and capability probe plans are drafts under ``expected_previous``
compare-and-set whose capability claims are documentation only; a probe plan contacts nothing.

A connector claiming ``observed`` or ``qualified`` is refused (documentation may propose, never
activate); a revision names the exact head. A probe plan names an exact current catalog object
and the tenant's current connector version, probes only capabilities that connector claims, and
cites a use review of the tenant for its class's own act over that object. ADR-150 §§4, 7.
"""

from __future__ import annotations

import pytest

from engine.native_contracts import ContractRefusal, ContractVersion
from tests.support.native_contracts import (
    OTHER,
    REALM,
    TENANT,
    ContractWorld,
    e201,
    exact_e201,
)


def _probe(world: ContractWorld, connector: ContractVersion, **changes: object) -> ContractVersion:
    body = world.probe(exact_e201(connector), **changes)
    return world.contracts.author_probe(
        REALM, body, None, world.dataset.ref, connector.ref, str(body["use_evaluation_ref"]["id"]),  # type: ignore[index]
        "engineer", "c-probe", world.now, tenant_id=TENANT,
    )  # fmt: skip


@pytest.mark.parametrize("status", ["observed", "qualified"])
def test_a_connector_claim_is_documentation_only(
    contracts_world: ContractWorld, status: str
) -> None:
    world = contracts_world
    claim = world.capability("bulk", status, observations=["o-1"])
    with pytest.raises(ContractRefusal) as raised:
        world.create_connector(claimed_capabilities=[claim])
    assert ("/claimed_capabilities/0/status", "claim_beyond_documentation") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_connector_revision_names_its_exact_head(contracts_world: ContractWorld) -> None:
    world = contracts_world
    first = world.create_connector()
    with pytest.raises(ContractRefusal, match="expected_previous_missing"):
        world.contracts.author_connector(REALM, first.ref.id, world.connector(), None, "e", "c",
                                         world.now, tenant_id=TENANT)  # fmt: skip
    second = world.contracts.author_connector(REALM, first.ref.id, world.connector(), first.ref,
                                              "e", "c", world.now, tenant_id=TENANT)  # fmt: skip
    assert (second.ref.version, second.previous) == ("2", first.ref)
    with pytest.raises(ContractRefusal, match="expected_previous_stale"):
        world.contracts.author_connector(REALM, first.ref.id, world.connector(), first.ref, "e",
                                         "c", world.now, tenant_id=TENANT)  # fmt: skip
    with pytest.raises(ContractRefusal, match="expected_previous_on_create"):
        world.contracts.author_connector(REALM, None, world.connector(), first.ref, "e", "c",
                                         world.now, tenant_id=TENANT)  # fmt: skip
    with pytest.raises(ContractRefusal, match="ConnectorDraft_absent"):
        world.contracts.author_connector(REALM, first.ref.id, world.connector(), second.ref,
                                         "e", "c", world.now, tenant_id=OTHER)  # fmt: skip


def test_a_connector_cites_no_placeholder(contracts_world: ContractWorld) -> None:
    placeholder = e201("OriginPolicy", "p") | {"digest": "0" * 64}
    with pytest.raises(ContractRefusal) as raised:
        contracts_world.create_connector(origin_policy_ref=placeholder)
    assert ("/origin_policy_ref", "reference_digest_placeholder") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_probe_plan_is_recorded_and_contacts_nothing(contracts_world: ContractWorld) -> None:
    world = contracts_world
    connector = world.create_connector()
    plan = _probe(world, connector)
    assert plan.ref.kind == "CapabilityProbeDraft" and plan.bindings["connector"] == connector.ref
    assert world.observations.found == {}  # nothing observed, nothing fetched
    again = world.contracts.author_probe(
        REALM, world.probe(exact_e201(connector)), plan.ref, world.dataset.ref, connector.ref,
        world.metadata_review, "e", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert (again.ref.id, again.ref.version) == (plan.ref.id, "2")


def test_a_probe_plan_names_current_targets_and_claimed_capabilities(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    connector = world.create_connector()
    world.contracts.author_connector(REALM, connector.ref.id, world.connector(), connector.ref,
                                     "e", "c", world.now, tenant_id=TENANT)  # fmt: skip
    body = world.probe(exact_e201(connector), claimed_capabilities=[world.capability("delta")])
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, body, None, world.dataset.ref, connector.ref,
                                     world.metadata_review, "e", "c", world.now,
                                     tenant_id=TENANT)  # fmt: skip
    codes = {(p.pointer, p.code) for p in raised.value.problems}
    assert ("/connector_ref", "connector_not_current") in codes
    head = world.contracts.record(REALM, connector.ref.id, tenant_id=TENANT)
    assert head is not None
    current = head.head
    body = world.probe(exact_e201(current), claimed_capabilities=[world.capability("delta")])
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, body, None, world.dataset.ref, current.ref,
                                     world.metadata_review, "e", "c", world.now,
                                     tenant_id=TENANT)  # fmt: skip
    assert {(p.pointer, p.code) for p in raised.value.problems} == {
        ("/claimed_capabilities/0/name", "claim_not_in_connector")
    }
    retired = world.dataset.body()
    world.catalog.retire_object(REALM, world.dataset.ref.id, world.dataset.ref, ({"id": "d"},),
                                "fixture-discovery", "r", world.now, tenant_id=TENANT)  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, world.probe(exact_e201(current)), None,
                                     world.dataset.ref, current.ref, world.metadata_review, "e",
                                     "c", world.now, tenant_id=TENANT)  # fmt: skip
    assert ("/catalog_object_ref", "catalog_object_not_current") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
    assert retired["kind"] == "dataset"


@pytest.mark.parametrize(
    ("review", "probe_class", "code"),
    [
        pytest.param("acquisition", "metadata_only", "use_evaluation_not_the_probe_act",
                     id="acquisition-for-metadata"),
        pytest.param("metadata", "admitted_bounded_sample", "use_evaluation_not_the_probe_act",
                     id="metadata-for-sample"),
        pytest.param("unknown", "metadata_only", "use_evaluation_unknown", id="unknown"),
    ],
)  # fmt: skip
def test_a_probe_cites_a_use_review_for_its_own_act(
    contracts_world: ContractWorld, review: str, probe_class: str, code: str
) -> None:
    world = contracts_world
    connector = world.create_connector()
    review_id = {"acquisition": world.acquisition_review, "metadata": world.metadata_review,
                 "unknown": "no-such-review"}[review]  # fmt: skip
    body = world.probe(exact_e201(connector), probe_class=probe_class)
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, body, None, world.dataset.ref, connector.ref,
                                     review_id, "e", "c", world.now, tenant_id=TENANT)  # fmt: skip
    assert ("/use_evaluation_ref", code) in {(p.pointer, p.code) for p in raised.value.problems}


def test_a_probe_covers_its_catalog_object(contracts_world: ContractWorld) -> None:
    world = contracts_world
    connector = world.create_connector()
    body = world.probe(exact_e201(connector))
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, body, None, world.system.ref, connector.ref,
                                     world.metadata_review, "e", "c", world.now,
                                     tenant_id=TENANT)  # fmt: skip
    assert ("/use_evaluation_ref", "use_evaluation_not_covering") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_probe_cases_are_distinct(contracts_world: ContractWorld) -> None:
    world = contracts_world
    connector = world.create_connector()
    body = world.probe(exact_e201(connector))
    case = body["test_manifest"]["cases"][0]  # type: ignore[index]
    body["test_manifest"]["cases"] = [case, case]  # type: ignore[index]
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.author_probe(REALM, body, None, world.dataset.ref, connector.ref,
                                     world.metadata_review, "e", "c", world.now,
                                     tenant_id=TENANT)  # fmt: skip
    assert ("/test_manifest/cases/1/case_id", "case_duplicate") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
