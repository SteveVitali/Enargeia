"""The sole UseEvaluation: allowed/blocked matrix per dimension, composition and deny-by-default.

Each negative changes exactly one fact of the permitting baseline (``test_baseline_permits``),
so every test fails if the rule it names is removed.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.foundation.fund03.authorization import UNAVAILABLE_UNTIL_OPS01
from engine.foundation.fund04 import (
    UNAVAILABLE_POLICY,
    AuthorityError,
    Delegation,
    Evaluation,
    GateFailure,
    SourceHold,
    evaluate_use,
)
from engine.foundation.fund04.records import USE_EVALUATION
from engine.foundation.fund04.schemas import validate

from .conftest import (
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


def run(world: World, request: Any = None, now: Any = T1) -> Evaluation:
    outcome = evaluate_use(request or world.request(), world.registry, world.control, now)
    assert isinstance(outcome, Evaluation), outcome
    validate(USE_EVALUATION, outcome.record)
    assert outcome.sealed
    return outcome


def denied(world: World, request: Any = None, now: Any = T1) -> set[str]:
    outcome = run(world, request, now)
    assert outcome.result == "deny", outcome.record
    assert outcome.projection is None and outcome.to_json()["allowed_projection_ref"] is None
    assert outcome.to_json()["decision_versions"] == []
    return set(outcome.to_json()["reason_codes"])


@pytest.fixture
def ready(world: World) -> World:
    world.decide()
    world.entitle()
    return world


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


def test_empty_registry_denies(world: World) -> None:
    assert denied(world) >= {"no_matching_decision"}


def test_shipped_witness_returns_policy_gate_failure(ready: World) -> None:
    outcome = evaluate_use(ready.request(), ready.registry, UNAVAILABLE_UNTIL_OPS01, T1)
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


def test_unreadable_policy_is_a_gate_failure_not_an_evaluation(ready: World) -> None:
    outcome = evaluate_use(ready.request(), UNAVAILABLE_POLICY, ready.control, T1)
    assert isinstance(outcome, GateFailure)
    assert outcome.reason_code == "policy_service_unavailable"


def test_no_lineage_cannot_fabricate_an_evaluation(ready: World) -> None:
    empty = ready.request(inputs=[value_input(R1, ["PERMIT_NUM"])])
    object.__setattr__(empty, "inputs", ())
    outcome = evaluate_use(empty, ready.registry, ready.control, T1)
    assert isinstance(outcome, GateFailure) and outcome.reason_code == "evaluation_unavailable"


def test_deny_reasons_are_safe_codes(world: World) -> None:
    world.decide(dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")})
    reasons = denied(world, world.request(entitlement=None))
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


def test_request_subset_of_decision_channels_matches(world: World) -> None:
    world.decide(channels=["pull_api", "console"])
    world.entitle(channels=frozenset({"pull_api"}))
    assert run(world).result == "permit"


def test_material_unknown_blocks(ready: World) -> None:
    assert "material_unknown" in denied(ready, ready.request(nexus=unknown()))


def test_resource_outside_decision(ready: World) -> None:
    request = ready.request([value_input(R3, ["PERMIT_NUM"])])
    assert "no_matching_decision" in denied(ready, request)


def test_purpose_class_must_match_its_recorded_decision(ready: World) -> None:
    reasons = denied(ready, ready.request(purpose_class="campaign"))
    assert "no_matching_decision" in reasons


def test_restricted_purpose_needs_contact_dimension(world: World) -> None:
    withheld = {"contact_personal": dim("contact_personal", "withheld")}
    world.decide(purpose="campaign-x", purpose_class="campaign", dims=withheld)
    # The upstream-bounded comparison refuses an entitlement the decision cannot support.
    with pytest.raises(AuthorityError):
        world.entitle(purposes=frozenset({"campaign-x"}))
    request = world.request(purpose="campaign-x", purpose_class="campaign", entitlement=None)
    assert "dimension_withheld" in denied(world, request)


def test_restricted_purpose_with_its_own_allowed_decision_permits(world: World) -> None:
    world.decide(purpose="campaign-x", purpose_class="campaign")
    world.entitle(purposes=frozenset({"campaign-x"}))
    request = world.request(purpose="campaign-x", purpose_class="campaign")
    assert run(world, request).result == "permit"


def test_prohibited_use(world: World) -> None:
    world.decide(prohibited=["serve"])
    with pytest.raises(AuthorityError):
        world.entitle()
    assert "prohibited_use" in denied(world, world.request(entitlement=None))


def test_decision_not_effective_does_not_permit(world: World) -> None:
    world.decide(record_state="proposed")
    assert "no_matching_decision" in denied(world, world.request(entitlement=None))


# -- dimensions --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        ("withheld", "dimension_withheld"),
        ("unknown", "dimension_unknown"),
        ("not_applicable", "dimension_not_applicable"),
    ],
)
def test_mandatory_dimension_must_permit(world: World, status: str, reason: str) -> None:
    world.decide(dims={"row_subset_redistribution": dim("row_subset_redistribution", status)})
    assert reason in denied(world, world.request(entitlement=None))


def test_unknown_unrelated_dimension_does_not_block() -> None:
    other = World()
    unrelated = {
        n: dim(n, "unknown") for n in ("automated_bulk", "excerpt_media", "contact_personal")
    }
    other.decide(dims=unrelated)
    other.entitle()
    assert run(other).result == "permit"


def test_conditional_dimension(world: World) -> None:
    world.decide(
        dims={"attribution_branding_currentness": dim(
            "attribution_branding_currentness", "conditional", conditions=[condition()]
        )}
    )  # fmt: skip
    world.entitle()
    assert run(world).result == "permit"


@pytest.mark.parametrize(
    "cond", [condition("unsatisfied"), condition("unknown"), condition(evidenced=False)]
)
def test_conditional_needs_every_condition_evidenced(world: World, cond: dict[str, Any]) -> None:
    name = "attribution_branding_currentness"
    world.decide(dims={name: dim(name, "conditional", conditions=[cond])})
    assert "condition_unmet" in denied(world, world.request(entitlement=None))


def test_blocked_act_on_a_dimension(world: World) -> None:
    name = "suppression_deletion_withdrawal"
    world.decide(dims={name: dim(name, blocked_act="serve")})
    assert "blocked_act" in denied(world, world.request(entitlement=None))


def test_derived_input_makes_derivative_dimension_mandatory(world: World) -> None:
    name = "derivative_events_aggregates"
    world.decide(dims={name: dim(name, "withheld")})
    world.entitle()
    assert run(world).result == "permit"  # value-only: not mandatory
    selection = [value_input(R1, ["PERMIT_NUM"], roles=["value", "selection"])]
    assert "dimension_withheld" in denied(world, world.request(selection))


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


def test_personal_field_minimized_unless_contact_allowed(world: World) -> None:
    world.decide(dims={"contact_personal": dim("contact_personal", "withheld")})
    world.entitle()
    outcome = run(world, world.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])]))
    assert outcome.result == "permit"
    assert outcome.projection.omitted == ((R1, "OWNER_NAME"),)  # type: ignore[union-attr]
    required = [value_input(R1, ["PERMIT_NUM", "OWNER_NAME"], required=["OWNER_NAME"])]
    assert "dimension_withheld" in denied(world, world.request(required))


def test_personal_field_included_with_allowed_contact_dimension(ready: World) -> None:
    outcome = run(ready, ready.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])]))
    assert (R1, "OWNER_NAME", FP_PERSON) in outcome.projection.included  # type: ignore[union-attr]


def test_internal_only_field_not_shared_but_internal_use_ok(world: World) -> None:
    world.decide()
    world.decide("D-int", act="derive", channels=["internal_research"])
    world.entitle()
    shared = run(world, world.request([value_input(R1, ["PERMIT_NUM", "GEO_ID"])]))
    assert shared.projection.omitted == ((R1, "GEO_ID"),)  # type: ignore[union-attr]
    internal = world.request(
        [value_input(R1, ["PERMIT_NUM", "GEO_ID"])],
        act="derive",
        channels=["internal_research"],
        entitlement=None,
    )
    outcome = run(world, internal)
    assert (R1, "GEO_ID", FP_INTERNAL) in outcome.projection.included  # type: ignore[union-attr]


def test_excluded_purpose_on_field_policy(world: World) -> None:
    world.registry.record_field_policy(_fp_with_exclusion(), actor="assessor", now=T0)
    world.decide(
        field_policies=[ref("FP-id", "2"), FP_PERSON, FP_EXCLUDED, FP_INTERNAL, FP_R2, FP_R3]
    )
    world.entitle()
    request = world.request([value_input(R1, ["PERMIT_NUM"], required=["PERMIT_NUM"])])
    assert "required_field_blocked" in denied(world, request)


def _fp_with_exclusion() -> dict[str, Any]:
    from .conftest import field_policy_json

    return field_policy_json(
        "FP-id", [R1], ["PERMIT_NUM", "STATUS"], version="2", excluded_purposes=["reference-sync"]
    )


def test_stale_field_policy_binding_in_request_denies(ready: World) -> None:
    request = ready.request(field_policies=[FP_ID, FP_R2])
    assert "invalid_request" in denied(ready, request)


# -- composition: all inputs, independence, conflicts and order (AC1) --------------------


def test_restricted_contributing_input_denies_derived_output(world: World) -> None:
    world.decide()
    world.decide(
        "D-R3",
        [R3],
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")},
    )
    world.entitle(resources=frozenset({R1, R2}))
    mixed = [value_input(R1, ["PERMIT_NUM"]), value_input(R3, ["PERMIT_NUM"], roles=["join"])]
    reasons = denied(world, world.request(mixed, entitlement=None))
    assert "dimension_withheld" in reasons


def test_independent_rebuild_without_restricted_input_permits(world: World) -> None:
    world.decide()
    world.decide(
        "D-R3",
        [R3],
        dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")},
    )
    world.entitle()
    rebuilt = [value_input(R1, ["PERMIT_NUM"]), value_input(R2, ["PERMIT_NUM"], roles=["join"])]
    outcome = run(world, world.request(rebuilt))
    assert outcome.result == "permit"
    assert outcome.to_json()["required_notice_refs"] == ["notice-attribution", "notice-r2"]


def test_unrelated_restricted_source_does_not_contaminate(world: World) -> None:
    world.decide()
    world.registry.install_hold(
        SourceHold("H3", frozenset({R3}), frozenset(), "synthetic", False, "collector", T0), now=T0
    )
    world.entitle()
    assert run(world).result == "permit"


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


def test_review_overdue_and_hard_expiry(world: World) -> None:
    world.decide(review_by=T0 + 10 * DAY)
    world.decide("D-hard", resources=[R3], review_by=T0 + 20 * DAY, hard=T0 + 5 * DAY)
    assert "review_overdue" in denied(world, world.request(entitlement=None), T0 + 11 * DAY)
    expired = world.request([value_input(R3, ["PERMIT_NUM"])], entitlement=None)
    assert "decision_expired" in denied(world, expired, T0 + 6 * DAY)
    # Expiry neither renews nor deletes: the same single version is still the history.
    assert [e.decision.ref for e in world.registry.history("decision", "D1")] == [ref("D1")]


def test_dimension_expiry_bounds_validity(world: World) -> None:
    name = "attribution_branding_currentness"
    world.decide(dims={name: dim(name, review_by=T0 + 3 * DAY)})
    world.entitle()
    assert run(world).valid_until == T0 + 3 * DAY
    assert "dimension_expired" in denied(world, now=T0 + 4 * DAY)


def test_lifecycle_blocking_states(ready: World) -> None:
    from .conftest import transition_json

    ready.registry.record_transition(
        transition_json(R1, "active", "quarantined", "collector", "collector", T0), now=T0
    )
    assert "resource_unavailable" in denied(ready)


def test_lifecycle_stage_gates_acts_but_never_grants(world: World) -> None:
    from .conftest import LIFECYCLE_PATH, transition_json

    world.decide(activate=False)
    world.decide("D-int", act="derive", channels=["internal_research"], activate=False)
    world.decide("D-doc", act="access_document", channels=["internal_research"], activate=False)
    internal = world.request(act="derive", channels=["internal_research"], entitlement=None)
    document = world.request(
        act="access_document", channels=["internal_research"], entitlement=None
    )
    shared = world.request(entitlement=None)
    for request in (internal, document, shared):
        assert "lifecycle_not_admitted" in denied(world, request)  # still discovered
    for step, (frm, to, actor, role, reviewer) in enumerate(LIFECYCLE_PATH):
        world.registry.record_transition(
            transition_json(R1, frm, to, actor, role, T0, decisions=[ref("D1")]),
            now=T0, reviewer=reviewer,
        )  # fmt: skip
        if to == "provenance_checked":
            assert run(world, document).result == "permit"
            assert "lifecycle_not_admitted" in denied(world, internal)
        if to == "rights_reviewed":
            assert run(world, internal).result == "permit"
        if to != "active":
            assert "lifecycle_not_admitted" in denied(world, shared)
        assert step < len(LIFECYCLE_PATH)
    assert "no_entitlement" in denied(world, shared)  # active, but the lifecycle never grants


def test_hold_release_restores_only_through_operator(ready: World) -> None:
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector", T0)
    ready.registry.install_hold(hold, now=T0)
    assert "source_hold" in denied(ready)
    ready.registry.release_hold("H1", actor="operator", now=T0 + timedelta(minutes=1))
    assert run(ready).result == "permit"


def test_unresolved_use_guards_its_acts(world: World) -> None:
    world.decide(unresolved=["U01"])
    world.decide("D-int", act="derive", channels=["internal_research"], unresolved=["U01"])
    assert "unresolved_use" in denied(world, world.request(entitlement=None))
    internal = world.request(act="derive", channels=["internal_research"], entitlement=None)
    assert run(world, internal).result == "permit"


def test_open_exception_withholds_and_never_grants(world: World) -> None:
    world.decide(dims={"row_subset_redistribution": dim("row_subset_redistribution", "withheld")})
    case = _exception("open")
    world.registry.record_exception(case, actor="collector", now=T0)
    reasons = denied(world, world.request(entitlement=None))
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
        "ref": ref("DEL-1"), "supersedes": None, "delegator": "assessor", "delegate": "svc-api",
        "role": "source_assessor", "acts": frozenset({"serve"}),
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


def test_customer_channel_needs_current_entitlement(world: World) -> None:
    world.decide()
    assert "no_entitlement" in denied(world, world.request(entitlement=None))
    world.entitle()
    assert "no_entitlement" in denied(world, world.request(tenant_id="tenant-b"))
    assert "no_entitlement" in denied(world, world.request(), T0 + 31 * DAY)
    assert run(world).result == "permit"


def test_entitlement_is_never_sufficient(world: World) -> None:
    world.decide()
    world.entitle()
    withheld = {"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}
    world.decide("D1", version="2", supersedes=ref("D1"), dims=withheld)
    assert "dimension_withheld" in denied(world)


def test_historical_toronto_scope_is_not_permission(world: World) -> None:
    from engine.foundation.fund04.catalog import HISTORICAL_TORONTO_USE_DECISIONS

    assert ("M01", "allowed_for_defined_use", ()) in HISTORICAL_TORONTO_USE_DECISIONS
    internal = world.request(act="access_document", channels=["internal_design"], entitlement=None)
    assert "no_matching_decision" in denied(world, internal)


def test_decision_json_fixture_is_schema_valid() -> None:
    from engine.foundation.fund04.records import AdmissionDecision

    AdmissionDecision.from_json(decision_json("D", scope_json([R1], [FP_ID])))


def test_optional_personal_field_respects_unresolved_u06(world: World) -> None:
    world.decide(unresolved=["U06"])
    world.entitle()
    outcome = run(world, world.request([value_input(R1, ["PERMIT_NUM", "OWNER_NAME"])]))
    assert outcome.result == "permit"
    assert outcome.projection.omitted == ((R1, "OWNER_NAME"),)  # type: ignore[union-attr]


# -- independent-review regressions --------------------------------------------------------


@pytest.mark.parametrize("name", ["excerpt_media", "contact_personal", "automated_bulk"])
def test_blocked_act_binds_on_non_mandatory_dimensions(world: World, name: str) -> None:
    world.decide(dims={name: dim(name, "withheld", blocked_act="serve")})
    assert "blocked_act" in denied(world, world.request(entitlement=None))


def test_allowed_dimension_with_unmet_condition_does_not_permit(world: World) -> None:
    name = "row_subset_redistribution"
    world.decide(dims={name: dim(name, conditions=[condition("unsatisfied")])})
    assert "condition_unmet" in denied(world, world.request(entitlement=None))


def test_request_window_binds(ready: World) -> None:
    expired = ready.request(valid_from=T0, valid_until=T0 + timedelta(minutes=1))
    assert "request_window" in denied(ready, expired)
    future = ready.request(valid_from=T1 + DAY)
    assert "request_window" in denied(ready, future)
    bounded = ready.request(valid_from=T0, valid_until=T1 + DAY)
    assert run(ready, bounded).valid_until == T1 + DAY


def test_unknown_reviewer_is_a_material_unknown(world: World) -> None:
    value = decision_json("D-u", scope_json([R1, R2], [*world.all_r1(), FP_R2, FP_R3]))
    value["reviewer"] = unknown()
    world.registry.record_decision(value, actor="assessor", purpose_class="general", now=T0)
    world.activate(R1, ref("D-u"))
    assert "material_unknown" in denied(world, world.request(entitlement=None))


def test_correction_notice_uses_its_own_envelope_while_payload_is_suspended(ready: World) -> None:
    from .conftest import field_policy_json, resource_json, transition_json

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
