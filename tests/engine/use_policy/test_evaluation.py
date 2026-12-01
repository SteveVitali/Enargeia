"""The sole UseEvaluation: allowed/blocked matrix per dimension, composition and deny-by-default.

Each negative changes exactly one fact of the permitting baseline (``test_baseline_permits``),
so every test fails if the rule it names is removed.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.use_policy import (
    UNAVAILABLE_POLICY,
    AuthorityError,
    Delegation,
    Evaluation,
    GateFailure,
    SourceHold,
    evaluate_use,
)
from engine.use_policy.record_schemas import validate
from engine.use_policy.records import USE_EVALUATION
from tests.support.use_policy import (
    DAY,
    FP_EXCLUDED,
    FP_ID,
    FP_INTERNAL,
    FP_PERSON,
    FP_R2,
    FP_R3,
    R1,
    R2,
    R3,
    T0,
    T1,
    World,
    condition,
    decision_json,
    dim,
    kv,
    ref,
    scope_json,
    unknown,
    value_input,
)


def run(policy_world: World, request: Any = None, now: Any = T1) -> Evaluation:
    outcome = evaluate_use(
        request or policy_world.request(), policy_world.registry, policy_world.control, now
    )
    assert isinstance(outcome, Evaluation), outcome
    validate(USE_EVALUATION, outcome.record)
    assert outcome.sealed
    return outcome


def denied(policy_world: World, request: Any = None, now: Any = T1) -> set[str]:
    outcome = run(policy_world, request, now)
    assert outcome.result == "deny", outcome.record
    assert outcome.projection is None and outcome.to_json()["allowed_projection_ref"] is None
    assert outcome.to_json()["decision_versions"] == []
    return set(outcome.to_json()["reason_codes"])


@pytest.fixture
def ready(policy_world: World) -> World:
    policy_world.decide()
    policy_world.entitle()
    return policy_world


def test_baseline_permits(ready: World) -> None:
    outcome = run(ready)
    assert outcome.result == "permit"
    record = outcome.to_json()
    assert record["reason_codes"] == ["permitted"]
    assert record["decision_versions"] == [ref("D1").to_json()]
    assert record["allowed_projection_ref"] == outcome.projection.ref  # type: ignore[union-attr]
    assert outcome.projection.included == ((R1, "PERMIT_NUM", FP_ID),)  # type: ignore[union-attr]
    assert record["required_notice_refs"] == ["notice-attribution"]
    assert record["recheck_at_publish"] is True
    assert record["policy_epoch"] == ready.registry.epoch
    assert record["input_lineage_refs"] == [ref("LM-R1").to_json()]
    # Earliest contributing boundary: the 30-day entitlement, before the 90-day review.
    assert outcome.valid_until == T0 + 30 * DAY
    assert "version" not in record  # exact F1 unversioned identity


# -- deny by default and absent authority (AC2) ------------------------------------------


def test_empty_registry_denies(policy_world: World) -> None:
    assert denied(policy_world) >= {"no_matching_decision"}


def test_shipped_witness_returns_policy_gate_failure(ready: World) -> None:
    outcome = evaluate_use(ready.request(), ready.registry, CONTROL_UNAVAILABLE, T1)
    assert isinstance(outcome, GateFailure)
    record = outcome.to_json()
    assert record["reason_code"] == "current_epoch_unavailable"
    assert record["stage"] == "intake" and record["gate_state"] == "not_evaluated"
    for name in ("current_policy_binding", "payload", "uncertainty_counts", "snapshot_commit"):
        assert record[name] is None
    assert record["execution_eligible"] is False
    assert set(record) == {
        "kind", "correlation_id", "status", "gate_state", "reason_code", "stage",
        "current_policy_binding", "payload", "uncertainty_counts", "snapshot_commit",
        "execution_eligible",
    }  # fmt: skip


class _Answer:
    """A witness answering ``answer`` (raising it when it is an exception)."""

    def __init__(self, answer: object) -> None:
        self.answer = answer

    def available(self, tenant_id: str, now: object) -> object:
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


class _Truthy(int):
    def __bool__(self) -> bool:
        return True


@pytest.mark.parametrize("answer", ["yes", 1, None, _Truthy(1), TimeoutError("witness timed out")])
def test_evaluation_fails_closed_on_any_witness_answer_but_true(
    ready: World, answer: object
) -> None:
    """Only the exact answer ``True`` admits intake (``engine.control.is_available``); a truthy
    string, ``1``, ``None``, a truthy subclass or a raising witness is a sealed gate failure,
    never a permit and never an escaping exception (ADR-113 §1)."""
    outcome = evaluate_use(ready.request(), ready.registry, _Answer(answer), T1)  # type: ignore[arg-type]
    assert isinstance(outcome, GateFailure)
    assert outcome.reason_code == "current_epoch_unavailable"
    assert isinstance(evaluate_use(ready.request(), ready.registry, _Answer(True), T1), Evaluation)  # type: ignore[arg-type]


def test_unreadable_policy_is_a_gate_failure_not_an_evaluation(ready: World) -> None:
    outcome = evaluate_use(ready.request(), UNAVAILABLE_POLICY, ready.control, T1)
    assert isinstance(outcome, GateFailure)
    assert outcome.reason_code == "policy_service_unavailable"


def test_no_lineage_cannot_fabricate_an_evaluation(ready: World) -> None:
    empty = ready.request(inputs=[value_input(R1, ["PERMIT_NUM"])])
    object.__setattr__(empty, "inputs", ())
    outcome = evaluate_use(empty, ready.registry, ready.control, T1)
    assert isinstance(outcome, GateFailure) and outcome.reason_code == "evaluation_unavailable"


def test_deny_reasons_are_safe_codes(policy_world: World) -> None:
    policy_world.decide(
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    )
    reasons = denied(policy_world, policy_world.request(entitlement=None))
    for code in reasons:
        assert "R1" not in code and "PERMIT" not in code and "tenant-a" not in code


# -- actor / resource / act / purpose / channel / recipient ----------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"actors": ["other-svc"]},
        {"act": "download"},
        {"purpose": "other-purpose"},
        {"channels": ["console"]},
        {"recipients": ["tenant-b"]},
        {"jurisdictions": ["US-CA"]},
        {"nexus": kv("CA")},
        {"processors": [kv("vendor-x")]},
    ],
)
def test_each_tuple_dimension_must_match_exactly(ready: World, change: dict[str, Any]) -> None:
    assert "no_matching_decision" in denied(ready, ready.request(**change))


def test_request_subset_of_decision_channels_matches(policy_world: World) -> None:
    policy_world.decide(channels=["pull_api", "console"])
    policy_world.entitle(channels=frozenset({"pull_api"}))
    assert run(policy_world).result == "permit"


def test_material_unknown_blocks(ready: World) -> None:
    assert "material_unknown" in denied(ready, ready.request(nexus=unknown()))


def test_resource_outside_decision(ready: World) -> None:
    request = ready.request([value_input(R3, ["PERMIT_NUM"])])
    assert "no_matching_decision" in denied(ready, request)


def test_purpose_class_must_match_its_recorded_decision(ready: World) -> None:
    reasons = denied(ready, ready.request(purpose_class="campaign"))
    assert "no_matching_decision" in reasons


def test_restricted_purpose_needs_contact_dimension(policy_world: World) -> None:
    withheld = {"contact_personal": dim("contact_personal", "withheld")}
    policy_world.decide(purpose="campaign-x", purpose_class="campaign", dims=withheld)
    # The upstream-bounded comparison refuses an entitlement the decision cannot support.
    with pytest.raises(AuthorityError):
        policy_world.entitle(purposes=frozenset({"campaign-x"}))
    request = policy_world.request(purpose="campaign-x", purpose_class="campaign", entitlement=None)
    assert "dimension_withheld" in denied(policy_world, request)


def test_restricted_purpose_with_its_own_allowed_decision_permits(policy_world: World) -> None:
    policy_world.decide(purpose="campaign-x", purpose_class="campaign")
    policy_world.entitle(purposes=frozenset({"campaign-x"}))
    request = policy_world.request(purpose="campaign-x", purpose_class="campaign")
    assert run(policy_world, request).result == "permit"


def test_prohibited_use(policy_world: World) -> None:
    policy_world.decide(prohibited=["serve"])
    with pytest.raises(AuthorityError):
        policy_world.entitle()
    assert "prohibited_use" in denied(policy_world, policy_world.request(entitlement=None))


def test_decision_not_effective_does_not_permit(policy_world: World) -> None:
    policy_world.decide(record_state="proposed")
    assert "no_matching_decision" in denied(policy_world, policy_world.request(entitlement=None))


# -- dimensions --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        ("withheld", "dimension_withheld"),
        ("unknown", "dimension_unknown"),
        ("not_applicable", "dimension_not_applicable"),
    ],
)
def test_mandatory_dimension_must_permit(policy_world: World, status: str, reason: str) -> None:
    policy_world.decide(
        dims={"row_subset_redistribution": dim("row_subset_redistribution", status)}
    )
    assert reason in denied(policy_world, policy_world.request(entitlement=None))


def test_unknown_unrelated_dimension_does_not_block() -> None:
    other = World()
    unrelated = {
        n: dim(n, "unknown") for n in ("automated_bulk", "excerpt_media", "contact_personal")
    }
    other.decide(dims=unrelated)
    other.entitle()
    assert run(other).result == "permit"


def test_conditional_dimension(policy_world: World) -> None:
    policy_world.decide(
        dims={"attribution_branding_currentness": dim(
            "attribution_branding_currentness", "conditional", conditions=[condition()]
        )}
    )  # fmt: skip
    policy_world.entitle()
    assert run(policy_world).result == "permit"


@pytest.mark.parametrize(
    "cond", [condition("unsatisfied"), condition("unknown"), condition(evidenced=False)]
)
def test_conditional_needs_every_condition_evidenced(
    policy_world: World, cond: dict[str, Any]
) -> None:
    name = "attribution_branding_currentness"
    policy_world.decide(dims={name: dim(name, "conditional", conditions=[cond])})
    assert "condition_unmet" in denied(policy_world, policy_world.request(entitlement=None))


def test_blocked_act_on_a_dimension(policy_world: World) -> None:
    name = "suppression_deletion_withdrawal"
    policy_world.decide(dims={name: dim(name, blocked_act="serve")})
    assert "blocked_act" in denied(policy_world, policy_world.request(entitlement=None))


def test_derived_input_makes_derivative_dimension_mandatory(policy_world: World) -> None:
    name = "derivative_events_aggregates"
    policy_world.decide(dims={name: dim(name, "withheld")})
    policy_world.entitle()
    assert run(policy_world).result == "permit"  # value-only: not mandatory
    selection = [value_input(R1, ["PERMIT_NUM"], roles=["value", "selection"])]
    assert "dimension_withheld" in denied(policy_world, policy_world.request(selection))


# -- fields and pre-sharing minimization (AC4) -------------------------------------------


def test_unlisted_optional_field_is_omitted_required_denies(ready: World) -> None:
    outcome = run(ready, ready.request([value_input(R1, ["PERMIT_NUM", "UNMAPPED"])]))
    assert outcome.result == "permit"
    assert outcome.projection.omitted == ((R1, "UNMAPPED"),)  # type: ignore[union-attr]
    required = [value_input(R1, ["PERMIT_NUM", "UNMAPPED"], required=["UNMAPPED"])]
    assert "unknown_field" in denied(ready, ready.request(required))


def test_excluded_field_never_shared(ready: World) -> None:
    outcome = run(ready, ready.request([value_input(R1, ["PERMIT_NUM", "DESCRIPTION"])]))
    assert outcome.projection.omitted == ((R1, "DESCRIPTION"),)  # type: ignore[union-attr]
    required = [value_input(R1, ["PERMIT_NUM", "DESCRIPTION"], required=["DESCRIPTION"])]
    assert "required_field_blocked" in denied(ready, ready.request(required))


def test_excluded_field_used_for_selection_taints_output(ready: World) -> None:
    selector = value_input(R1, ["DESCRIPTION"], roles=["selection"], lineage="LM-sel")
    request = ready.request([value_input(R2, ["PERMIT_NUM"]), selector])
    assert "restricted_control_input" in denied(ready, request)


def test_personal_field_minimized_unless_contact_allowed(policy_world: World) -> None:
    policy_world.decide(dims={"contact_personal": dim("contact_personal", "withheld")})
    policy_world.entitle()
    outcome = run(
        policy_world, policy_world.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])])
    )
    assert outcome.result == "permit"
    assert outcome.projection.omitted == ((R1, "OWNER_NAME"),)  # type: ignore[union-attr]
    required = [value_input(R1, ["PERMIT_NUM", "OWNER_NAME"], required=["OWNER_NAME"])]
    assert "dimension_withheld" in denied(policy_world, policy_world.request(required))


def test_personal_field_included_with_allowed_contact_dimension(ready: World) -> None:
    outcome = run(ready, ready.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])]))
    assert (R1, "OWNER_NAME", FP_PERSON) in outcome.projection.included  # type: ignore[union-attr]


def test_internal_only_field_not_shared_but_internal_use_ok(policy_world: World) -> None:
    policy_world.decide()
    policy_world.decide("D-int", act="derive", channels=["internal_research"])
    policy_world.entitle()
    shared = run(policy_world, policy_world.request([value_input(R1, ["PERMIT_NUM", "GEO_ID"])]))
    assert shared.projection.omitted == ((R1, "GEO_ID"),)  # type: ignore[union-attr]
    internal = policy_world.request(
        [value_input(R1, ["PERMIT_NUM", "GEO_ID"])],
        act="derive",
        channels=["internal_research"],
        entitlement=None,
    )
    outcome = run(policy_world, internal)
    assert (R1, "GEO_ID", FP_INTERNAL) in outcome.projection.included  # type: ignore[union-attr]


def test_excluded_purpose_on_field_policy(policy_world: World) -> None:
    policy_world.registry.record_field_policy(_fp_with_exclusion(), actor="assessor", now=T0)
    policy_world.decide(
        field_policies=[ref("FP-id", "2"), FP_PERSON, FP_EXCLUDED, FP_INTERNAL, FP_R2, FP_R3]
    )
    policy_world.entitle()
    request = policy_world.request([value_input(R1, ["PERMIT_NUM"], required=["PERMIT_NUM"])])
    assert "required_field_blocked" in denied(policy_world, request)


def _fp_with_exclusion() -> dict[str, Any]:
    from tests.support.use_policy import field_policy_json

    return field_policy_json(
        "FP-id", [R1], ["PERMIT_NUM", "STATUS"], version="2", excluded_purposes=["reference-sync"]
    )


def test_stale_field_policy_binding_in_request_denies(ready: World) -> None:
    request = ready.request(field_policies=[FP_ID, FP_R2])
    assert "invalid_request" in denied(ready, request)


# -- composition: all inputs, independence, conflicts and order (AC1) --------------------


def test_restricted_contributing_input_denies_derived_output(policy_world: World) -> None:
    policy_world.decide()
    policy_world.decide(
        "D-R3",
        [R3],
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")},
    )
    policy_world.entitle(resources=frozenset({R1, R2}))
    mixed = [value_input(R1, ["PERMIT_NUM"]), value_input(R3, ["PERMIT_NUM"], roles=["join"])]
    reasons = denied(policy_world, policy_world.request(mixed, entitlement=None))
    assert "dimension_withheld" in reasons


def test_independent_rebuild_without_restricted_input_permits(policy_world: World) -> None:
    policy_world.decide()
    policy_world.decide(
        "D-R3",
        [R3],
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")},
    )
    policy_world.entitle()
    rebuilt = [value_input(R1, ["PERMIT_NUM"]), value_input(R2, ["PERMIT_NUM"], roles=["join"])]
    outcome = run(policy_world, policy_world.request(rebuilt))
    assert outcome.result == "permit"
    assert outcome.to_json()["required_notice_refs"] == ["notice-attribution", "notice-r2"]


def test_unrelated_restricted_source_does_not_contaminate(policy_world: World) -> None:
    policy_world.decide()
    policy_world.registry.install_hold(
        SourceHold("H3", frozenset({R3}), frozenset(), "synthetic", False, "collector", T0), now=T0
    )
    policy_world.entitle()
    assert run(policy_world).result == "permit"


def test_every_input_is_checked_not_only_value_inputs(ready: World) -> None:
    ready.registry.install_hold(
        SourceHold("H2", frozenset({R2}), frozenset({"serve"}), "synthetic", False, "agent", T0),
        now=T0,
    )
    inputs = [value_input(R1, ["PERMIT_NUM"]), value_input(R2, ["PERMIT_NUM"], roles=["inference"])]
    assert "source_hold" in denied(ready, ready.request(inputs))


def test_conflicting_decisions_need_review(ready: World) -> None:
    ready.decide(
        "D2", dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    )
    outcome = run(ready)
    assert outcome.result == "needs_review"
    assert outcome.to_json()["reason_codes"] == ["conflicting_decisions"]
    assert outcome.projection is None and outcome.valid_until == T1


def test_deny_dominates_review(ready: World) -> None:
    ready.decide(
        "D2", dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    )
    request = ready.request([value_input(R1, ["PERMIT_NUM"]), value_input(R3, ["PERMIT_NUM"])])
    reasons = denied(ready, request)
    assert {"conflicting_decisions", "no_matching_decision"} <= reasons


def test_incomplete_lineage_needs_review(ready: World) -> None:
    outcome = run(ready, ready.request(lineage_complete=False))
    assert outcome.result == "needs_review" and outcome.to_json()["reason_codes"] == [
        "lineage_incomplete"
    ]


def test_agreeing_decisions_both_govern(ready: World) -> None:
    ready.decide("D2")
    outcome = run(ready)
    assert outcome.to_json()["decision_versions"] == [ref("D1").to_json(), ref("D2").to_json()]


def test_superseded_version_no_longer_governs(ready: World) -> None:
    withheld = {"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    ready.decide("D1", version="2", supersedes=ref("D1"), dims=withheld)
    assert "dimension_withheld" in denied(ready)


# -- expiry, review and no renewal (AC3) -------------------------------------------------


def test_review_overdue_and_hard_expiry(policy_world: World) -> None:
    policy_world.decide(review_by=T0 + 10 * DAY)
    policy_world.decide("D-hard", resources=[R3], review_by=T0 + 20 * DAY, hard=T0 + 5 * DAY)
    assert "review_overdue" in denied(
        policy_world, policy_world.request(entitlement=None), T0 + 11 * DAY
    )
    expired = policy_world.request([value_input(R3, ["PERMIT_NUM"])], entitlement=None)
    assert "decision_expired" in denied(policy_world, expired, T0 + 6 * DAY)
    # Expiry neither renews nor deletes: the same single version is still the history.
    assert [e.decision.ref for e in policy_world.registry.history("decision", "D1")] == [ref("D1")]


def test_dimension_expiry_bounds_validity(policy_world: World) -> None:
    # An internal channel needs no entitlement; no entitlement outlives a mandatory dimension
    # (ADR-108 §5), so on a customer channel the entitlement would end with it.
    name = "attribution_branding_currentness"
    internal: dict[str, Any] = {"channels": ["internal_research"]}
    policy_world.decide(dims={name: dim(name, review_by=T0 + 3 * DAY)}, **internal)
    request = policy_world.request(entitlement=None, **internal)
    assert run(policy_world, request).valid_until == T0 + 3 * DAY
    assert "dimension_expired" in denied(policy_world, request, now=T0 + 4 * DAY)


def test_lifecycle_blocking_states(ready: World) -> None:
    from tests.support.use_policy import transition_json

    ready.registry.record_transition(
        transition_json(R1, "active", "quarantined", "collector", "collector", T0), now=T0
    )
    assert "resource_unavailable" in denied(ready)


def test_lifecycle_stage_gates_acts_but_never_grants(policy_world: World) -> None:
    from tests.support.use_policy import LIFECYCLE_PATH, transition_json

    policy_world.decide(activate=False)
    policy_world.decide("D-int", act="derive", channels=["internal_research"], activate=False)
    policy_world.decide(
        "D-doc", act="access_document", channels=["internal_research"], activate=False
    )
    internal = policy_world.request(act="derive", channels=["internal_research"], entitlement=None)
    document = policy_world.request(
        act="access_document", channels=["internal_research"], entitlement=None
    )
    shared = policy_world.request(entitlement=None)
    for request in (internal, document, shared):
        assert "lifecycle_not_admitted" in denied(policy_world, request)  # still discovered
    for frm, to, actor, role, reviewer in LIFECYCLE_PATH:
        policy_world.registry.record_transition(
            transition_json(R1, frm, to, actor, role, T0, decisions=[ref("D1")]),
            now=T0, reviewer=reviewer,
        )  # fmt: skip
        if to == "provenance_checked":
            assert run(policy_world, document).result == "permit"
            assert "lifecycle_not_admitted" in denied(policy_world, internal)
        if to == "rights_reviewed":
            assert run(policy_world, internal).result == "permit"
        if to != "active":
            assert "lifecycle_not_admitted" in denied(policy_world, shared)
    # The walk really reached the end: every gated stage above was observed on the way.
    assert policy_world.registry.snapshot().lifecycle[R1] == "active"
    assert "no_entitlement" in denied(
        policy_world, shared
    )  # active, but the lifecycle never grants


def test_hold_release_restores_only_through_operator(ready: World) -> None:
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector", T0)
    ready.registry.install_hold(hold, now=T0)
    assert "source_hold" in denied(ready)
    ready.registry.release_hold("H1", actor="operator", now=T0 + timedelta(minutes=1))
    assert run(ready).result == "permit"


def test_unresolved_use_guards_its_acts(policy_world: World) -> None:
    policy_world.decide(unresolved=["U01"])
    policy_world.decide("D-int", act="derive", channels=["internal_research"], unresolved=["U01"])
    assert "unresolved_use" in denied(policy_world, policy_world.request(entitlement=None))
    internal = policy_world.request(act="derive", channels=["internal_research"], entitlement=None)
    assert run(policy_world, internal).result == "permit"


def test_open_exception_withholds_and_never_grants(policy_world: World) -> None:
    policy_world.decide(
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    )
    case = _exception("open")
    policy_world.registry.record_exception(case, actor="collector", now=T0)
    reasons = denied(policy_world, policy_world.request(entitlement=None))
    assert {"open_exception", "dimension_withheld"} <= reasons


def test_open_exception_on_permitted_tuple_needs_review(ready: World) -> None:
    ready.registry.record_exception(_exception("open"), actor="collector", now=T0)
    assert run(ready).result == "needs_review"


def _exception(state: str) -> dict[str, Any]:
    return {
        "id": "X1",
        "scope": scope_json([R1], [FP_ID]),
        "state": state,
        "question": "synthetic disputed proposition",
        "evidence_refs": [],
        "blocked_operation": "serve",
        "narrower_route": "internal only",
        "owner": "assessor",
        "required_decider": "operator",
        "review_by": "2030-02-01T00:00:00Z",
        "resolution_decision_ref": None,
    }


# -- delegation, tenant scope and entitlement (AC3, REQ-POL-0009) ------------------------


def _delegation(**kw: Any) -> Delegation:
    values: dict[str, Any] = {
        "ref": ref("DEL-1"), "supersedes": None, "delegator": "researcher", "delegate": "svc-api",
        "role": "researcher", "acts": frozenset({"serve"}),
        "purposes": frozenset({"reference-sync"}), "rationale": "synthetic delegation",
        "granted_at": T0, "review_by": T0 + 2 * DAY,
    }  # fmt: skip
    values.update(kw)
    return Delegation(**values)


def test_delegated_request(ready: World) -> None:
    ready.registry.record_delegation(_delegation(), now=T0)
    assert run(ready, ready.request(delegation=ref("DEL-1"))).valid_until == T0 + 2 * DAY
    assert "delegation_invalid" in denied(
        ready, ready.request(delegation=ref("DEL-1")), T0 + 3 * DAY
    )
    assert "delegation_invalid" in denied(ready, ready.request(delegation=ref("DEL-x")))


def test_delegation_outside_its_acts(ready: World) -> None:
    ready.registry.record_delegation(_delegation(acts=frozenset({"derive"})), now=T0)
    assert "delegation_invalid" in denied(ready, ready.request(delegation=ref("DEL-1")))


def test_tenant_private_input_stays_with_its_tenant(ready: World) -> None:
    mine = [value_input(R1, ["PERMIT_NUM"], tenant_id="tenant-a")]
    assert run(ready, ready.request(mine)).result == "permit"
    other = [value_input(R1, ["PERMIT_NUM"], tenant_id="tenant-b")]
    assert "tenant_scope" in denied(ready, ready.request(other))


def test_customer_channel_needs_current_entitlement(policy_world: World) -> None:
    policy_world.decide()
    assert "no_entitlement" in denied(policy_world, policy_world.request(entitlement=None))
    policy_world.entitle()
    assert "no_entitlement" in denied(policy_world, policy_world.request(tenant_id="tenant-b"))
    assert "no_entitlement" in denied(policy_world, policy_world.request(), T0 + 31 * DAY)
    assert run(policy_world).result == "permit"


def test_entitlement_is_never_sufficient(policy_world: World) -> None:
    policy_world.decide()
    policy_world.entitle()
    withheld = {"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    policy_world.decide("D1", version="2", supersedes=ref("D1"), dims=withheld)
    assert "dimension_withheld" in denied(policy_world)


def test_historical_toronto_scope_is_not_permission(policy_world: World) -> None:
    from tests.support.use_policy import HISTORICAL_TORONTO_USE_DECISIONS

    assert ("M01", "allowed_for_defined_use", ()) in HISTORICAL_TORONTO_USE_DECISIONS
    internal = policy_world.request(
        act="access_document", channels=["internal_design"], entitlement=None
    )
    assert "no_matching_decision" in denied(policy_world, internal)


def test_decision_json_fixture_is_schema_valid() -> None:
    from engine.use_policy.records import AdmissionDecision

    AdmissionDecision.from_json(decision_json("D", scope_json([R1], [FP_ID])))


def test_optional_personal_field_respects_unresolved_u06(policy_world: World) -> None:
    policy_world.decide(unresolved=["U06"])
    policy_world.entitle()
    outcome = run(
        policy_world, policy_world.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])])
    )
    assert outcome.result == "permit"
    assert outcome.projection.omitted == ((R1, "OWNER_NAME"),)  # type: ignore[union-attr]


# -- independent-review regressions --------------------------------------------------------


@pytest.mark.parametrize("name", ["excerpt_media", "contact_personal", "automated_bulk"])
def test_blocked_act_binds_on_non_mandatory_dimensions(policy_world: World, name: str) -> None:
    policy_world.decide(dims={name: dim(name, "withheld", blocked_act="serve")})
    assert "blocked_act" in denied(policy_world, policy_world.request(entitlement=None))


def test_allowed_dimension_with_unmet_condition_does_not_permit(policy_world: World) -> None:
    name = "row_subset_redistribution"
    policy_world.decide(dims={name: dim(name, conditions=[condition("unsatisfied")])})
    assert "condition_unmet" in denied(policy_world, policy_world.request(entitlement=None))


def test_request_window_binds(ready: World) -> None:
    expired = ready.request(valid_from=T0, valid_until=T0 + timedelta(minutes=1))
    assert "request_window" in denied(ready, expired)
    future = ready.request(valid_from=T1 + DAY)
    assert "request_window" in denied(ready, future)
    bounded = ready.request(valid_from=T0, valid_until=T1 + DAY)
    assert run(ready, bounded).valid_until == T1 + DAY


def test_unknown_reviewer_is_a_material_unknown(policy_world: World) -> None:
    value = decision_json("D-u", scope_json([R1, R2], [*policy_world.all_r1(), FP_R2, FP_R3]))
    value["reviewer"] = unknown()
    policy_world.registry.record_decision(value, actor="assessor", purpose_class="general", now=T0)
    policy_world.activate(R1, ref("D-u"))
    assert "material_unknown" in denied(policy_world, policy_world.request(entitlement=None))


def test_correction_notice_uses_its_own_envelope_while_payload_is_suspended(ready: World) -> None:
    from tests.support.use_policy import field_policy_json, resource_json, transition_json

    envelope, fp = ref("R-delivery"), ref("FP-delivery")
    registry = ready.registry
    registry.record_resource(resource_json(envelope.id), actor="collector", now=T0)
    registry.record_field_policy(
        field_policy_json(fp.id, [envelope], ["DELIVERY_ID"], data_class="first_party_service"),
        actor="assessor", now=T0,
    )  # fmt: skip
    ready.decide("D-notice", [envelope], [fp], act="notify_correction",
                 channels=["correction_notice"])  # fmt: skip
    registry.record_transition(
        transition_json(R1, "active", "suspended", "evaluator", "policy_evaluator", T0), now=T0
    )
    notice = ready.request([value_input(envelope, ["DELIVERY_ID"])], act="notify_correction",
                           channels=["correction_notice"], entitlement=None)  # fmt: skip
    assert run(ready, notice).result == "permit"
    # Listing the suspended payload as an input would repeat withdrawn data: it denies.
    payload = ready.request([value_input(R1, ["PERMIT_NUM"])], act="notify_correction",
                            channels=["correction_notice"], entitlement=None)  # fmt: skip
    assert "resource_unavailable" in denied(ready, payload)
