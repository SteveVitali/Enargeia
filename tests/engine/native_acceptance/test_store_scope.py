"""The ``store`` gate covers what the batch stores (C201 ``acceptance_sidecar_join``, AC2;
ADR-172 §1): a permitting ``store`` evaluation of another resource, one that lacks a field policy
of the batch, or one recorded for another tenant never authorizes accepting it. The same check
runs at the proposal and again in the acceptance transaction (``check_store_binding``)."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.native_acceptance import AcceptanceRefusal, IntakeSpec
from tests.support.native_acceptance import FIELDS, IntakeWorld, permits
from tests.support.native_contracts import REALM
from tests.support.use_policy import FP_ID, FP_R2, R1, R2


def test_a_store_evaluation_of_another_resource_is_refused(comparable_world: IntakeWorld) -> None:
    """A permitting ``store`` review over R2 only cannot store a batch of R1 observations."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1, 2)))
    other = world.use_review((R2,), (FP_R2,), act="store")
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged, binding=world.binding(staged, evaluation_id=other))
    assert (refused.value.kind, refused.value.code) == ("invalid", "resource_not_in_store_scope")
    assert world.admitted == []
    assert staged.state == "staged"


def test_a_store_evaluation_without_a_field_policy_of_the_batch_is_refused(
    comparable_world: IntakeWorld,
) -> None:
    """The batch projects ``STATUS`` under FP-r2 (inside the ``extract`` scope); a permitting
    ``store`` review of R1 under FP-id alone does not cover that field."""
    world = comparable_world
    spec = IntakeSpec("/rows", FIELDS | {"STATUS": FP_R2.to_json()}, R1.to_json())
    staged = world.stage(world.staged_run(permits(1)), spec=spec)
    narrow = world.use_review((R1,), (FP_ID,), act="store")
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged, binding=world.binding(staged, evaluation_id=narrow))
    assert (refused.value.kind, refused.value.code) == (
        "invalid",
        "field_policy_not_in_store_scope:STATUS",
    )
    # the world's own store review covers both field policies
    assert world.propose(staged).state == "pending"


def test_a_store_evaluation_recorded_for_another_tenant_is_refused(
    comparable_world: IntakeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The review's tenant is the only tenant guard of the store gate (the evaluator, the
    canonical comparison and the rebuilt binding are tenant-blind): the world's own store review,
    as if recorded for another tenant, is refused (audit E2b; coordinator mutant m4)."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1)))
    desk = world.acquisition.contracts.desk
    real = desk.review
    store = world.store_review

    def review(realm: str, evaluation_id: str) -> Any:
        found = real(realm, evaluation_id)
        if evaluation_id == store and found is not None:
            return dataclasses.replace(found, tenant_id="tenant-other")
        return found

    monkeypatch.setattr(desk, "review", review)
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged)
    assert (refused.value.kind, refused.value.code) == ("invalid", "store_evaluation_unknown")


def test_the_extract_evaluation_cited_as_the_store_one_is_refused_by_name(
    comparable_world: IntakeWorld,
) -> None:
    """The observations' ``extract`` evaluation is never the batch's ``store`` evaluation, even
    in a sidecar whose act names were rewritten to ``store`` (review N1: the code is pinned)."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1)))
    binding = world.binding(staged, evaluation_id=world.extract_review)
    binding["policy_binding"]["gate_act"] = "store"
    binding["policy_binding"]["f1_evaluation"]["request_scope"]["act"] = "store"
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged, binding=binding)
    assert refused.value.code == "store_evaluation_is_extract"


def test_a_retired_stream_accepts_nothing(comparable_world: IntakeWorld) -> None:
    """Once the stream's contract is retired, a batch of it is not proposed (and the acceptance
    transaction runs the same check)."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1)))
    contracts = world.acquisition.contracts.contracts
    head = contracts.record(REALM, world.acquisition.stream.ref.id, tenant_id=world.tenant)
    assert head is not None
    contracts.retire_stream(
        REALM, head.record_id, head.head.ref, ({"id": "decision"},), "engineer", "retire",
        world.tick(), tenant_id=world.tenant,
    )  # fmt: skip
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged)
    assert (refused.value.kind, refused.value.code) == ("conflict", "stream_retired")
