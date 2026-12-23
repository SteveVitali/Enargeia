"""A stream's use review covers every catalog object the stream acquires from.

The stream's ``policy_evaluation`` is a desk use review whose candidates are the catalog objects
its resources are bound to. A stream lists a publisher, a dataset, distributions and data
services; each one must be a candidate of the review (a stream never broadens a member's
authority, 06 §3), so a distribution or service no review covered, or the publisher left out,
refuses the stream at authoring, with the uncovered objects named. ADR-151 §1.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import UseReviewInput
from engine.native_contracts import ContractRefusal
from engine.source_catalog import CatalogVersion
from tests.support.admission import cited, use_scope
from tests.support.native_contracts import OTHER, REALM, TENANT, ContractWorld
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import ref


def _new(world: ContractWorld, kind: str, name: str, tenant: str = TENANT) -> CatalogVersion:
    return world.catalog.create_object(
        REALM, catalog_object(kind, (name,)), "fixture-discovery", f"fixture-{name}", world.now,
        tenant_id=tenant,
    )  # fmt: skip


def _problems(world: ContractWorld, head: Any, **changes: Any) -> set[tuple[str, str]]:
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, head.ref.id, head.body() | changes, "engineer",
                                      "c-wide", world.now, tenant_id=TENANT)  # fmt: skip
    return {(p.pointer, p.code) for p in raised.value.problems}


def test_the_fixture_review_covers_every_listed_object(contracts_world: ContractWorld) -> None:
    world = contracts_world
    review = world.desk.review(REALM, world.acquisition_review)
    assert review is not None
    listed = {world.publisher.ref.id, world.dataset.ref.id, world.distribution.ref.id}
    assert listed <= set(review.candidates)
    head, _ = world.qualified_stream()
    assert world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)


@pytest.mark.parametrize("tenant", [TENANT, OTHER], ids=["own-tenant", "another-tenant"])
def test_an_uncovered_distribution_refuses_the_stream(
    contracts_world: ContractWorld, tenant: str
) -> None:
    """The review probe P1 and audit L3: an unrelated distribution no review covers joins the
    stream, and the revision is refused instead of qualifying."""
    world = contracts_world
    stranger = _new(world, "distribution", "Unrelated export of another body", tenant)
    head, _ = world.qualified_stream()
    found = _problems(world, head, distribution_refs=[world.distribution.body()["ref"],
                                                     stranger.body()["ref"]])  # fmt: skip
    assert found == {
        ("/policy_evaluation/id", "policy_evaluation_not_covering"),
        ("/distribution_refs/1", "catalog_object_not_covered"),
    }


def test_an_uncovered_data_service_refuses_the_stream(contracts_world: ContractWorld) -> None:
    world = contracts_world
    service = _new(world, "data_service", "Some unrelated internal API")
    head, _ = world.qualified_stream()
    assert ("/service_refs/0", "catalog_object_not_covered") in _problems(
        world, head, service_refs=[service.body()["ref"]]
    )


@pytest.mark.parametrize(("member", "kind"), [("publisher_ref", "publisher"),
                                               ("dataset_ref", "dataset")])  # fmt: skip
def test_an_uncovered_publisher_or_dataset_refuses_the_stream(
    contracts_world: ContractWorld, member: str, kind: str
) -> None:
    world = contracts_world
    other = _new(world, kind, f"Another {kind}")
    head, _ = world.qualified_stream()
    assert (f"/{member}", "catalog_object_not_covered") in _problems(
        world, head, **{member: other.body()["ref"]}
    )


def test_an_acquisition_review_of_the_dataset_alone_covers_no_wider_stream(
    contracts_world: ContractWorld,
) -> None:
    """Before this repair one covered object was enough (any overlap): a review of the dataset
    alone now leaves the stream's publisher and distribution uncovered."""
    world = contracts_world
    snapshot = world.registry.snapshot()
    assert snapshot is not None
    given = UseReviewInput(use_scope(valid_from=world.now), (cited("Instrument", "terms"),),
                           (ref("LM-R1"),), snapshot.epoch)  # fmt: skip
    narrow = world.desk.review_use(REALM, given, "evaluator", "narrow", world.now,
                                   tenant_id=TENANT)  # fmt: skip
    assert narrow.candidates == (world.dataset.ref.id,)
    policy = world.stream_contract()["policy_evaluation"] | {"id": narrow.ref.id}
    with pytest.raises(ContractRefusal) as raised:
        world.create_stream(policy_evaluation=policy)
    assert {(p.pointer, p.code) for p in raised.value.problems} == {
        ("/policy_evaluation/id", "policy_evaluation_not_covering"),
        ("/publisher_ref", "catalog_object_not_covered"),
        ("/distribution_refs/0", "catalog_object_not_covered"),
    }
