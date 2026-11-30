"""The F2 PolicyBinding / F3 PolicyGateFailure recheck, the release-check adapter, identities."""

from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest

from engine.codec.refs import NativeRef
from engine.control import CONTROL_UNAVAILABLE
from engine.security import ReleaseRequest
from engine.use_policy import (
    POLICY_BINDING,
    UNAVAILABLE_POLICY,
    Binding,
    Evaluation,
    GateFailure,
    ReleaseAudience,
    SourceHold,
    artifact_ref,
    evaluate_use,
    evaluation_ref,
    gate,
    release_policy,
    storage_identity,
    thaw,
)
from engine.use_policy.record_schemas import validate
from tests.support.use_policy import DAY, R1, T0, T1, World, dim, ref, resource_json, value_input

RETENTION = ref("RD-1")


@pytest.fixture
def ready(policy_world: World) -> World:
    policy_world.decide()
    policy_world.entitle()
    return policy_world


def _evaluate(policy_world: World, **kw: Any) -> Evaluation:
    outcome = evaluate_use(
        policy_world.request(**kw), policy_world.registry, policy_world.control, T1
    )
    assert isinstance(outcome, Evaluation)
    return outcome


def _gate(policy_world: World, evaluation: Evaluation | None, **kw: Any) -> Binding | GateFailure:
    args: dict[str, Any] = {
        "act": "serve", "stage": "serve", "policy": policy_world.registry,
        "control": policy_world.control, "retention_ref": RETENTION, "retention_allowed": True,
        "evidence_locator": "fund04:evaluation", "now": T1,
    }  # fmt: skip
    if evaluation is not None:  # the actual release is the evaluated one unless a test says not
        scope = evaluation.record["request_scope"]
        args["release"] = ReleaseAudience(
            evaluation.tenant_id, frozenset(scope["recipients"]), frozenset(scope["channels"])
        )
    else:
        args["release"] = ReleaseAudience(None, frozenset(), frozenset())
    args.update(kw)
    return gate(evaluation, **args)


def test_current_permit_binds_and_executes(ready: World) -> None:
    evaluation = _evaluate(ready)
    result = _gate(ready, evaluation)
    assert isinstance(result, Binding) and result.sealed and result.executable
    record = result.to_json()
    validate(POLICY_BINDING, record)
    assert result.record["f1_evaluation"] == evaluation.record
    assert record["f1_evaluation"] == evaluation.to_json()
    assert record["gate_act"] == record["f1_evaluation"]["request_scope"]["act"] == "serve"
    assert record["current_policy_epoch_at_gate"] == evaluation.to_json()["policy_epoch"]
    assert record["evaluation_evidence_sha256"] is None
    assert release_policy(result) == "allowed"
    assert ReleaseRequest(object_tenant_id="tenant-a", current_policy=release_policy(result))


def _failure(result: Binding | GateFailure, reason: str) -> None:
    assert isinstance(result, GateFailure), result
    assert result.reason_code == reason
    assert result.to_json()["current_policy_binding"] is None
    assert result.to_json()["execution_eligible"] is False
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


def test_gate_reads_current_state_itself(ready: World) -> None:
    evaluation = _evaluate(ready)
    _failure(_gate(ready, evaluation, control=CONTROL_UNAVAILABLE), "current_epoch_unavailable")
    _failure(_gate(ready, evaluation, policy=UNAVAILABLE_POLICY), "policy_service_unavailable")
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector", T0)
    ready.registry.install_hold(hold, now=T0)  # no caller-supplied epoch can hide this
    _failure(_gate(ready, evaluation), "evaluation_unavailable")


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


def test_real_denial_is_recordable_but_never_executes(policy_world: World) -> None:
    policy_world.decide(
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    )
    evaluation = _evaluate(policy_world, entitlement=None)
    result = _gate(policy_world, evaluation)
    assert isinstance(result, Binding) and not result.executable
    assert result.to_json()["f1_evaluation"]["allowed_projection_ref"] is None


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


def test_validity_is_the_earliest_contributor(policy_world: World) -> None:
    # The contact dimension of a shared personal field bounds the evaluation, and no entitlement
    # bound covers it; a mandatory serve dimension now bounds the entitlement too (ADR-108 §5).
    name = "contact_personal"
    policy_world.decide(review_by=T0 + 60 * DAY, dims={name: dim(name, review_by=T0 + 10 * DAY)})
    policy_world.entitle(valid_until=T0 + 20 * DAY)
    evaluation = _evaluate(policy_world, inputs=[value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])])
    assert evaluation.valid_until == T0 + 10 * DAY
    _failure(_gate(policy_world, evaluation, now=T0 + 11 * DAY), "evaluation_unavailable")


def test_fixture_resources_are_unrelated_to_toronto(policy_world: World) -> None:
    """Every fixture resource is a synthetic identity with synthetic provenance; no held or
    source data reaches the fixtures."""
    resources = policy_world.registry.snapshot().resources
    assert resources, "the fixture world recorded no resource"
    for resource in resources.values():
        assert resource.raw["host"] == "synthetic.example"
        assert resource.raw["issuer"] == "Synthetic Issuer"
        assert [p["path_or_url"] for p in resource.raw["provenance_refs"]] == [
            "synthetic://fixture"
        ]
        assert "toronto" not in repr(thaw(resource.raw)).lower()


def test_sealed_records_are_read_only_and_copies_are_unsealed(ready: World) -> None:
    import copy

    request = ready.request()
    evaluation = evaluate_use(request, ready.registry, ready.control, T1)
    assert isinstance(evaluation, Evaluation) and evaluation.sealed
    with pytest.raises(TypeError):
        request.scope.raw["channels"] += ("csv_download",)  # type: ignore[index]
    with pytest.raises(TypeError):
        evaluation.record["decision_versions"] = []  # type: ignore[index]
    widened = evaluation.to_json()
    widened["request_scope"]["channels"].append("csv_download")  # a copy: nothing sealed moves
    assert evaluation.record["request_scope"]["channels"] == ("pull_api",)
    assert not copy.copy(evaluation).sealed
    object.__setattr__(evaluation, "result", "permit")
    assert evaluation.sealed  # unchanged value
    forged = evaluate_use(
        ready.request([value_input(R1, ["PERMIT_NUM"])], recipients=["tenant-b"]),
        ready.registry, ready.control, T1,
    )  # fmt: skip
    assert isinstance(forged, Evaluation) and forged.result == "deny"
    object.__setattr__(forged, "result", "permit")
    assert not forged.sealed
    _failure(_gate(ready, forged), "evaluation_unavailable")
    binding = _gate(ready, evaluation)
    assert isinstance(binding, Binding)
    object.__setattr__(binding, "executable", False)
    assert not binding.sealed and release_policy(binding) == "unknown"


def test_personal_field_validity_bounded_by_contact_dimension(policy_world: World) -> None:
    policy_world.decide(dims={"contact_personal": dim("contact_personal", review_by=T0 + 2 * DAY)})
    policy_world.entitle()
    personal = _evaluate(policy_world, inputs=[value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])])
    assert personal.valid_until == T0 + 2 * DAY
    assert _evaluate(policy_world).valid_until == T0 + 30 * DAY  # no personal field: not bounded


def test_seal_covers_projection_tenant_and_registry(ready: World) -> None:
    evaluation = _evaluate(ready, inputs=[value_input(R1, ["PERMIT_NUM"])])
    assert evaluation.projection is not None
    widened = dataclasses.replace(
        evaluation.projection, included=(*evaluation.projection.included, (R1, "OWNER_NAME", R1))
    )
    object.__setattr__(evaluation, "projection", widened)
    assert not evaluation.sealed
    other = _evaluate(ready)
    object.__setattr__(other, "tenant_id", "tenant-b")
    assert not other.sealed
    # An evaluation from one registry is not current in another at the same epoch number.
    twin = World()
    twin.decide()
    twin.entitle()
    third = _evaluate(ready)
    while twin.registry.epoch < ready.registry.epoch:
        twin.registry.record_resource(
            resource_json(f"T{twin.registry.epoch}"), actor="agent", now=T0
        )
    assert twin.registry.epoch == ready.registry.epoch
    _failure(_gate(twin, third), "evaluation_unavailable")


# --- D-REPAIR01A-1: the gate binds only the actual release it was evaluated for (ADR-110 §6) ---


@pytest.mark.parametrize(
    ("tenant", "recipients", "channels"),
    [
        ("tenant-b", {"tenant-a"}, {"pull_api"}),  # another tenant
        ("tenant-a", {"tenant-a", "tenant-c"}, {"pull_api"}),  # another recipient
        ("tenant-a", {"tenant-c"}, {"pull_api"}),  # a different recipient set
        ("tenant-a", {"tenant-a"}, {"pull_api", "email"}),  # another channel
        ("tenant-a", {"tenant-a"}, {"email"}),  # a different channel set
        (None, {"tenant-a"}, {"pull_api"}),  # a tenantless release
    ],
)
def test_permit_presented_for_another_release_is_refused(
    ready: World, tenant: str | None, recipients: set[str], channels: set[str]
) -> None:
    evaluation = _evaluate(ready)
    assert isinstance(_gate(ready, evaluation), Binding)  # the evaluated release binds
    other = ReleaseAudience(tenant, frozenset(recipients), frozenset(channels))
    _failure(_gate(ready, evaluation, release=other), "evaluation_unavailable")


def test_release_audience_must_be_the_typed_value(ready: World) -> None:
    evaluation = _evaluate(ready)
    scope = evaluation.record["request_scope"]
    lookalike = dataclasses.make_dataclass("Lookalike", ["tenant_id", "recipients", "channels"])(
        evaluation.tenant_id, frozenset(scope["recipients"]), frozenset(scope["channels"])
    )
    _failure(_gate(ready, evaluation, release=lookalike), "evaluation_unavailable")
    with pytest.raises(TypeError):
        ReleaseAudience("tenant-a", {"tenant-a"}, frozenset({"pull_api"}))  # type: ignore[arg-type]


class _Answer:
    def __init__(self, answer: object) -> None:
        self.answer = answer

    def available(self, tenant_id: str, now: object) -> object:
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


@pytest.mark.parametrize("answer", ["yes", 1, None, TimeoutError("witness timed out")])
def test_gate_fails_closed_on_any_answer_but_true(ready: World, answer: object) -> None:
    _failure(_gate(ready, _evaluate(ready), control=_Answer(answer)), "current_epoch_unavailable")
