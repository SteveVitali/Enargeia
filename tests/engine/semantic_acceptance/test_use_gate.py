"""The real current-use gate over the one evaluator, for the two uses D201 binds (AC1, AC2;
D-DATA02A-2). The policy records are synthetic."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.semantic_acceptance import PolicyUseGate, RecordedUse, ReviewedUses, use_gate
from engine.use_policy import (
    Evaluation,
    RecordVersion,
    SourceHold,
    UseScope,
    evaluate_use,
    format_time,
)
from tests.support.admission import REALM, AdmissionWorld
from tests.support.admission import TENANT as DESK_TENANT
from tests.support.bound_uses import ACTS, JUDGED, KEPT_UNDER, BoundUses, bound_case
from tests.support.canonical_commits import TENANT
from tests.support.use_policy import resource_json

LATER = JUDGED + timedelta(minutes=5)


@pytest.fixture
def uses() -> BoundUses:
    return BoundUses()


def judged(uses: Any, binding: Any, *, now: Any = LATER, tenant: str = TENANT) -> bool | None:
    answer: bool | None = uses.gate().judge(binding, "A", tenant, now)
    return answer


@pytest.mark.parametrize("act", ACTS)
def test_a_current_permit_passes_for_exactly_the_bound_request(uses: BoundUses, act: str) -> None:
    binding = uses.record(act)
    stated = bound_case(act)["f1_evaluation"]
    recorded = binding["f1_evaluation"]
    for member in ("request_scope", "result", "valid_until"):
        assert recorded[member] == stated[member]
    assert judged(uses, binding) is True


@pytest.mark.parametrize("act", ACTS)
def test_an_expired_permit_is_refused(uses: BoundUses, act: str) -> None:
    binding = uses.record(act)
    until = uses.held[binding["f1_evaluation"]["id"]].evaluation.valid_until
    assert judged(uses, binding, now=until - timedelta(seconds=1)) is True
    assert judged(uses, binding, now=until) is False


def test_a_permit_counts_only_inside_its_own_window(uses: BoundUses) -> None:
    """Two decisions permit the store use and the shorter one bounds the recorded permit. After
    it the longer one still permits the same request, at the same epoch: another permit."""
    end = JUDGED + timedelta(minutes=2)
    uses.decide("store", name="decision-store-short", scope={"valid_until": format_time(end)})
    binding = uses.record("store")
    assert datetime.fromisoformat(binding["f1_evaluation"]["valid_until"]) == end
    assert judged(uses, binding, now=end - timedelta(microseconds=1)) is True
    assert judged(uses, binding, now=end) is False
    assert judged(uses, binding, now=JUDGED) is True
    assert judged(uses, binding, now=JUDGED - timedelta(microseconds=1)) is False
    assert judged(uses, uses.record("store", now=LATER)) is True  # the longer one's own


def test_the_window_is_judged_whatever_the_new_evaluation_says(
    monkeypatch: pytest.MonkeyPatch, uses: BoundUses
) -> None:
    """With the landed evaluator, whatever ends a permit also changes its answer. The recorded end
    holds without that."""
    binding = uses.record("store")
    kept = uses.held[binding["f1_evaluation"]["id"]].evaluation
    monkeypatch.setattr(use_gate, "evaluate_use", lambda *_: kept)
    assert judged(uses, binding, now=kept.valid_until - timedelta(microseconds=1)) is True
    assert judged(uses, binding, now=kept.valid_until) is False


def test_the_same_refusal_twice_is_no_permit(uses: BoundUses) -> None:
    """An evaluation recorded as refused answers the same today."""
    binding = uses.record("store", lineage_complete=False)
    assert binding["f1_evaluation"]["result"] != "permit"
    assert judged(uses, binding, now=JUDGED) is False


def test_a_permit_that_now_rests_on_other_decisions_is_refused(uses: BoundUses) -> None:
    """A further decision takes effect by time alone: nothing recorded, no other epoch."""
    begins = JUDGED + timedelta(minutes=2)
    uses.decide("store", name="decision-store-late", scope={"valid_from": format_time(begins)})
    binding = uses.record("store")
    assert judged(uses, binding, now=begins - timedelta(microseconds=1)) is True
    assert judged(uses, binding, now=begins) is False


@pytest.mark.parametrize("act", ACTS)
def test_content_is_kept_only_under_the_policy_the_decisions_name(
    uses: BoundUses, act: str
) -> None:
    binding = uses.record(act)
    for changes in ({"id": "keep-forever-policy"}, {"version": "7"}):
        another = binding | {"retention_ref": binding["retention_ref"] | changes}
        assert judged(uses, another) is False


def test_a_field_policy_that_names_another_retention_is_refused() -> None:
    uses = BoundUses(field_retention="keep-for-a-day")
    assert judged(uses, uses.record("store")) is False


def test_decisions_that_name_two_retention_policies_permit_neither(uses: BoundUses) -> None:
    uses.decide("store", name="decision-store-2", retention="keep-for-a-day")
    binding = uses.record("store")
    assert judged(uses, binding) is False
    other = binding | {"retention_ref": {"id": "keep-for-a-day", "version": "1"}}
    assert judged(uses, other) is False


def test_a_retention_version_nobody_stated_is_unknown(uses: BoundUses) -> None:
    """F1 names a policy by ID only, so only the recorded use can say which version."""
    for act, answer in (("store", None), ("derive", True)):
        binding = uses.record(act)
        name = binding["f1_evaluation"]["id"]
        uses.held[name] = dataclasses.replace(uses.held[name], retention=None)
        assert judged(uses, binding) is answer
        uses.held[name] = dataclasses.replace(uses.held[name], retention=RecordVersion("x", "1"))
        assert judged(uses, binding) is False
        uses.held[name] = dataclasses.replace(uses.held[name], retention=KEPT_UNDER)
        assert judged(uses, binding) is True


def test_a_policy_that_moves_while_it_is_judged_is_unknown(uses: BoundUses) -> None:
    """The evaluation and the retention are read from one epoch or not at all."""
    binding = uses.record("store")
    before = uses.registry.snapshot()
    uses.registry.record_resource(resource_json("unrelated"), actor="agent", now=JUDGED)
    for after in (uses.registry.snapshot(), None):
        given = iter((before, after))
        source: Any = SimpleNamespace(snapshot=lambda given=given: next(given))
        gate = PolicyUseGate(source, uses.control, uses)
        assert gate.judge(binding, "A", TENANT, LATER) is None


def test_a_request_with_another_lineage_is_not_the_recorded_one(uses: BoundUses) -> None:
    binding = uses.record("derive")
    name = binding["f1_evaluation"]["id"]
    kept = uses.held[name]
    first, *rest = kept.request.inputs
    another = dataclasses.replace(first, lineage_ref=RecordVersion("another-lineage", "1"))
    request = dataclasses.replace(kept.request, inputs=(another, *rest))
    uses.held[name] = dataclasses.replace(kept, request=request)
    assert judged(uses, binding) is False


@pytest.mark.parametrize("act", ACTS)
def test_a_withdrawn_term_is_refused(uses: BoundUses, act: str) -> None:
    binding = uses.record(act)
    held = frozenset(uses.request(act).scope.resource_versions)
    hold = SourceHold("hold-1", held, frozenset({act}), "synthetic", False, "collector", JUDGED)
    uses.registry.install_hold(hold, now=JUDGED)
    assert judged(uses, binding) is False


def test_a_permit_of_an_earlier_epoch_is_refused(uses: BoundUses) -> None:
    """Something unrelated changed: the same request is permitted, at another epoch."""
    binding = uses.record("store")
    other = uses.record("derive")
    uses.registry.record_resource(resource_json("unrelated"), actor="agent", now=JUDGED)
    assert judged(uses, binding) is False and judged(uses, other) is False


def test_a_binding_states_its_own_act_and_epoch(uses: BoundUses) -> None:
    binding = uses.record("derive")
    assert judged(uses, binding | {"gate_act": "store"}) is False
    epoch = binding["current_policy_epoch_at_gate"]
    assert judged(uses, binding | {"current_policy_epoch_at_gate": epoch + 1}) is False


@pytest.mark.parametrize(
    ("member", "value"),
    [("act", "store"), ("purpose", "another purpose"), ("recipients", ["somebody-else"]),
     ("source_jurisdictions", []), ("valid_until", "2099-01-01T00:00:00Z")],
)  # fmt: skip
def test_a_binding_that_misquotes_its_evaluation_is_refused(
    uses: BoundUses, member: str, value: Any
) -> None:
    binding = uses.record("derive")
    binding["f1_evaluation"]["request_scope"][member] = value
    assert judged(uses, binding) is False


def test_a_quote_that_is_no_canonical_json_is_refused(uses: BoundUses) -> None:
    binding = uses.record("derive")
    binding["f1_evaluation"]["policy_epoch"] = 0.5
    assert judged(uses, binding) is False


def test_an_unrecorded_use_is_unknown_whoever_holds_it(uses: BoundUses) -> None:
    assert judged(uses, bound_case("store")) is None  # the fixture's own evaluation
    binding = uses.record("store")
    assert judged(uses, binding, tenant="t2") is None


def test_an_answer_that_is_no_recorded_use_is_unknown(uses: BoundUses) -> None:
    binding = uses.record("store")
    name = binding["f1_evaluation"]["id"]
    kept = uses.held[name]
    uses.held[name] = object()  # type: ignore[assignment]
    assert judged(uses, binding) is None
    forged = dataclasses.replace(kept.evaluation)
    uses.held[name] = RecordedUse(forged, kept.request, KEPT_UNDER)
    assert judged(uses, binding) is None
    foreign = dataclasses.replace(kept.request, tenant_id="t2")
    uses.held[name] = RecordedUse(kept.evaluation, foreign, KEPT_UNDER)
    assert judged(uses, binding) is None
    for other in (uses.request("derive"), uses.request("store", lineage_complete=False)):
        uses.held[name] = RecordedUse(kept.evaluation, other, KEPT_UNDER)
        assert judged(uses, binding) is False


@pytest.mark.parametrize("member", ["purpose", "recipients", "actors"])
def test_a_request_kept_beside_another_evaluation_is_refused(uses: BoundUses, member: str) -> None:
    """The evaluation permits one request; the store kept it with a different one."""
    binding = uses.record("store")
    name = binding["f1_evaluation"]["id"]
    scope = bound_case("store")["f1_evaluation"]["request_scope"]
    scope[member] = ["another"] if isinstance(scope[member], list) else "another"
    other = uses.request("store", scope=UseScope.from_json(scope))
    uses.held[name] = RecordedUse(uses.held[name].evaluation, other)
    assert judged(uses, binding) is False


@pytest.mark.parametrize(
    "other", [{"roles": frozenset({"selection"})}, {"fields": frozenset({"status", "unlisted"})}]
)
def test_a_request_for_another_projection_is_not_the_recorded_one(
    uses: BoundUses, other: Any
) -> None:
    """The new evaluation permits it with the same members. Only the projection tells: a field
    whose value is not asked for is not in it, and one that no policy lists is left out."""
    binding = uses.record("store")
    name = binding["f1_evaluation"]["id"]
    kept = uses.held[name]
    first, *rest = kept.request.inputs
    inputs = (dataclasses.replace(first, **other), *rest)
    request = dataclasses.replace(kept.request, inputs=inputs)
    current = evaluate_use(request, uses.registry, uses.control, LATER)
    assert isinstance(current, Evaluation) and current.result == "permit"
    uses.held[name] = dataclasses.replace(kept, request=request)
    assert judged(uses, binding) is False


@pytest.mark.parametrize(("notices", "expected"), [(None, True), (["another-notice"], False)])
def test_a_permit_that_now_requires_another_notice_is_refused(
    monkeypatch: pytest.MonkeyPatch, uses: BoundUses, notices: Any, expected: bool
) -> None:
    """Nothing else of the answer differs."""
    binding, evaluate = uses.record("store"), evaluate_use

    def now(*given: Any) -> Any:
        current: Any = evaluate(*given)
        changed = {} if notices is None else {"required_notice_refs": notices}
        return dataclasses.replace(current, record=dict(current.record) | changed)

    monkeypatch.setattr(use_gate, "evaluate_use", now)
    assert judged(uses, binding) is expected


def test_a_recorded_denial_never_becomes_a_permit(uses: BoundUses) -> None:
    denied = uses.record("store", lineage_complete=False)
    assert denied["f1_evaluation"]["result"] != "permit"
    name = denied["f1_evaluation"]["id"]
    uses.held[name] = RecordedUse(uses.held[name].evaluation, uses.request("store"))
    assert judged(uses, denied) is False
    assert judged(uses, denied, now=JUDGED - timedelta(minutes=1)) is False


def test_an_unavailable_policy_or_control_is_unknown(uses: BoundUses) -> None:
    binding = uses.record("store")
    without = PolicyUseGate(uses.registry, CONTROL_UNAVAILABLE, uses)
    assert without.judge(binding, "A", TENANT, LATER) is None


def test_a_permit_of_another_policy_authority_is_refused(uses: BoundUses) -> None:
    """Another registry at the same epoch permits the same request."""
    binding = uses.record("store")
    another = PolicyUseGate(BoundUses().registry, uses.control, uses)
    assert another.judge(binding, "A", TENANT, LATER) is False


def test_the_gate_reads_the_desks_reviews() -> None:
    admission_world = AdmissionWorld()
    admission_world.walk("provenance_checked")
    admission_world.bind()
    admission_world.triage()
    admission_world.decide()
    admission_world.walk("active", decision="D-use")
    review = admission_world.review()
    uses = ReviewedUses(admission_world.desk, REALM)
    assert uses.recorded(DESK_TENANT, review.evaluation.id) == RecordedUse(
        review.evaluation, review.request
    )
    assert uses.recorded("another-tenant", review.evaluation.id) is None
    assert uses.recorded(DESK_TENANT, "use-eval-none") is None
    gate = PolicyUseGate(admission_world.registry, admission_world.policy.control, uses)
    binding = {"f1_evaluation": review.evaluation.to_json(), "gate_act": review.evaluation.act,
               "current_policy_epoch_at_gate": review.evaluation.epoch,
               "retention_ref": {"id": "retention-synthetic", "version": "1"}}  # fmt: skip
    assert gate.judge(binding, "A", DESK_TENANT, admission_world.tick()) is True
