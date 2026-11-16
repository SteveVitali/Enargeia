"""F2 PolicyBinding / F3 PolicyGateFailure recheck seam, FUND03 adapter and exact identities."""

from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest

from engine.foundation.fund02.refs import NativeRef
from engine.foundation.fund03.authorization import ReleaseRequest
from engine.foundation.fund04 import Binding, Evaluation, GateFailure, evaluate_use, gate
from engine.foundation.fund04.evaluate import (
    POLICY_BINDING,
    artifact_ref,
    evaluation_ref,
    release_policy,
    storage_identity,
)
from engine.foundation.fund04.schemas import validate

from .conftest import DAY, R1, T0, T1, World, dim, ref, resource_json

RETENTION = ref("RD-1")


@pytest.fixture
def ready(world: World) -> World:
    world.decide()
    world.entitle()
    return world


def _evaluate(world: World, **kw: Any) -> Evaluation:
    outcome = evaluate_use(world.request(**kw), world.registry, world.control, T1)
    assert isinstance(outcome, Evaluation)
    return outcome


def _gate(world: World, evaluation: Evaluation | None, **kw: Any) -> Binding | GateFailure:
    args: dict[str, Any] = {
        "act": "serve", "stage": "serve", "current_epoch": world.registry.epoch,
        "retention_ref": RETENTION, "retention_allowed": True,
        "evidence_locator": "fund04:evaluation", "now": T1,
    }  # fmt: skip
    args.update(kw)
    return gate(evaluation, **args)


def test_current_permit_binds_and_executes(ready: World) -> None:
    evaluation = _evaluate(ready)
    result = _gate(ready, evaluation)
    assert isinstance(result, Binding) and result.sealed and result.executable
    record = result.record
    validate(POLICY_BINDING, record)
    assert record["f1_evaluation"] is evaluation.record
    assert record["gate_act"] == record["f1_evaluation"]["request_scope"]["act"] == "serve"
    assert record["current_policy_epoch_at_gate"] == evaluation.record["policy_epoch"]
    assert record["evaluation_evidence_sha256"] is None
    assert release_policy(result) == "allowed"
    assert ReleaseRequest(object_tenant_id="tenant-a", current_policy=release_policy(result))


def _failure(result: Binding | GateFailure, reason: str) -> None:
    assert isinstance(result, GateFailure), result
    assert result.reason_code == reason
    assert result.record["current_policy_binding"] is None
    assert result.record["execution_eligible"] is False
    assert release_policy(result) == "unknown"


def test_policy_change_after_evaluation_makes_it_stale(ready: World) -> None:
    evaluation = _evaluate(ready)
    ready.registry.record_resource(resource_json("R7"), actor="agent", now=T0)  # epoch moves
    _failure(_gate(ready, evaluation), "evaluation_unavailable")


def test_restriction_after_evaluation_blocks_publication(ready: World) -> None:
    evaluation = _evaluate(ready)
    withheld = {"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    ready.decide("D1", version="2", supersedes=ref("D1"), dims=withheld)
    _failure(_gate(ready, evaluation, stage="publication"), "evaluation_unavailable")
    fresh = _evaluate(ready)
    result = _gate(ready, fresh)
    assert isinstance(result, Binding) and not result.executable
    assert release_policy(result) == "denied"


def test_unknown_current_epoch(ready: World) -> None:
    _failure(_gate(ready, _evaluate(ready), current_epoch=None), "current_epoch_unavailable")


def test_missing_or_fabricated_evaluation(ready: World) -> None:
    _failure(_gate(ready, None), "evaluation_unavailable")
    forged = dataclasses.replace(_evaluate(ready))
    assert not forged.sealed
    _failure(_gate(ready, forged), "evaluation_unavailable")


def test_a_prior_check_is_not_authority_for_another_act(ready: World) -> None:
    _failure(_gate(ready, _evaluate(ready), act="download"), "evaluation_unavailable")


def test_expired_permit_is_not_current(ready: World) -> None:
    evaluation = _evaluate(ready)
    late = evaluation.valid_until + timedelta(seconds=1)
    _failure(_gate(ready, evaluation, now=late), "evaluation_unavailable")


def test_real_denial_is_recordable_but_never_executes(world: World) -> None:
    world.decide(dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")})
    evaluation = _evaluate(world, entitlement=None)
    result = _gate(world, evaluation)
    assert isinstance(result, Binding) and not result.executable
    assert result.record["f1_evaluation"]["allowed_projection_ref"] is None


def test_retention_not_current_blocks_execution(ready: World) -> None:
    result = _gate(ready, _evaluate(ready), retention_allowed=False)
    assert isinstance(result, Binding) and not result.executable


def test_unknown_stage_is_a_coding_error(ready: World) -> None:
    with pytest.raises(ValueError):
        _gate(ready, _evaluate(ready), stage="cache")


def test_exact_unversioned_identity(ready: World) -> None:
    evaluation = _evaluate(ready)
    assert evaluation_ref(evaluation) == NativeRef("F1.UseEvaluation", evaluation.id)
    assert artifact_ref(evaluation) == {
        "kind": "unversioned_owned_record", "owner_type": "F1.UseEvaluation",
        "id": evaluation.id,
    }  # fmt: skip
    assert storage_identity(evaluation) == ("F1.UseEvaluation", evaluation.id, "")
    other = _evaluate(ready)
    assert other.id != evaluation.id


def test_validity_is_the_earliest_contributor(world: World) -> None:
    name = "attribution_branding_currentness"
    world.decide(review_by=T0 + 60 * DAY, dims={name: dim(name, review_by=T0 + 10 * DAY)})
    world.entitle(valid_until=T0 + 20 * DAY)
    evaluation = _evaluate(world)
    assert evaluation.valid_until == T0 + 10 * DAY
    _failure(_gate(world, evaluation, now=T0 + 11 * DAY), "evaluation_unavailable")


def test_fixture_resources_are_unrelated_to_toronto(world: World) -> None:
    assert R1.id == "R1"  # synthetic identities only; no held or source data in fixtures
