"""Versioned authority: appointments, delegation, lifecycle, append-only history (REQ-POL-0003)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.use_policy import (
    AuthorityError,
    Delegation,
    HistoryError,
    PolicyRegistry,
    SourceHold,
)
from engine.use_policy.records import RecordError
from tests.support.use_policy import (
    DAY,
    FP_ID,
    R1,
    R2,
    T0,
    World,
    decision_json,
    dim,
    field_policy_json,
    new_registry,
    ref,
    resource_json,
    scope_json,
    transition_json,
    unknown,
)


def _t(policy_world: World, frm: str, to: str, actor: str, role: str, **kw: Any) -> int:
    reviewer = kw.pop("reviewer", None)
    return policy_world.registry.record_transition(
        transition_json(R1, frm, to, actor, role, kw.pop("at", T0), **kw), now=T0, reviewer=reviewer
    )


def test_no_appointment_records_nothing() -> None:
    registry = new_registry()
    with pytest.raises(AuthorityError):
        registry.record_resource(resource_json("R1"), actor="anyone", now=T0)
    assert registry.epoch == 0


def test_unknown_role_appointment_refused() -> None:
    with pytest.raises(ValueError):
        PolicyRegistry({"x": frozenset({"founder_superuser"})})


@pytest.mark.parametrize("actor", ["collector", "agent", "researcher", "reviewer", "quality"])
def test_only_assessor_or_operator_records_decisions(policy_world: World, actor: str) -> None:
    with pytest.raises(AuthorityError):
        policy_world.decide(actor=actor, assessor=actor)
    assert policy_world.registry.history("decision", "D1") == ()


def test_recorder_must_be_named_on_the_decision(policy_world: World) -> None:
    with pytest.raises(AuthorityError):
        policy_world.decide(actor="assessor2")


def test_full_lifecycle_by_authorized_roles(policy_world: World) -> None:
    policy_world.decide(activate=False)
    _t(policy_world, "discovered", "provenance_checked", "assessor", "source_assessor")
    _t(policy_world, "provenance_checked", "access_reviewed", "assessor", "source_assessor")
    _t(policy_world, "access_reviewed", "rights_reviewed", "assessor", "source_assessor")
    _t(policy_world, "rights_reviewed", "sampled", "collector", "collector")
    with pytest.raises(AuthorityError):
        _t(policy_world, "sampled", "qualified", "quality", "quality_owner")  # no reviewer
    with pytest.raises(AuthorityError):
        _t(policy_world, "sampled", "qualified", "quality", "quality_owner", reviewer="quality")
    _t(policy_world, "sampled", "qualified", "quality", "quality_owner", reviewer="reviewer")
    with pytest.raises(AuthorityError):
        _t(
            policy_world,
            "qualified",
            "active",
            "operator",
            "accountable_operator",
            decisions=[ref("nope")],
        )
    _t(
        policy_world,
        "qualified",
        "active",
        "operator",
        "accountable_operator",
        decisions=[ref("D1")],
    )
    states = [t.to_state for t in policy_world.registry.history("transitions", "R1")]
    assert states[-1] == "active" and len(states) == 6


@pytest.mark.parametrize(
    ("frm", "to", "actor", "role"),
    [
        ("discovered", "rights_reviewed", "assessor", "source_assessor"),  # skip
        ("discovered", "provenance_checked", "collector", "collector"),  # wrong role
        ("discovered", "provenance_checked", "agent", "discovery_agent"),
        ("discovered", "active", "operator", "accountable_operator"),
    ],
)
def test_illegal_transitions(policy_world: World, frm: str, to: str, actor: str, role: str) -> None:
    with pytest.raises((AuthorityError, HistoryError)):
        _t(policy_world, frm, to, actor, role)
    assert policy_world.registry.history("transitions", "R1") == ()


def test_transition_must_name_the_exercised_role_and_current_state(policy_world: World) -> None:
    with pytest.raises(AuthorityError):
        _t(policy_world, "discovered", "provenance_checked", "assessor", "accountable_operator")
    with pytest.raises(HistoryError):
        _t(policy_world, "sampled", "qualified", "quality", "quality_owner", reviewer="reviewer")


def test_no_backdated_or_future_transition(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        _t(
            policy_world,
            "discovered",
            "provenance_checked",
            "assessor",
            "source_assessor",
            at=T0 + DAY,
        )


def test_agent_cannot_promote_its_own_proposed_source(policy_world: World) -> None:
    policy_world.registry.record_delegation(
        Delegation(ref("DEL-a"), None, "assessor", "agent", "source_assessor",
                   frozenset({"access_document"}), frozenset({"research"}), "ordinary research",
                   T0, T0 + DAY),
        now=T0,
    )  # fmt: skip
    # R1 was proposed by "agent" (World); delegated assessor authority cannot promote it.
    with pytest.raises(AuthorityError):
        _t(policy_world, "discovered", "provenance_checked", "agent", "source_assessor")


def test_quarantine_by_any_worker_and_resume_only_to_prior_stage(policy_world: World) -> None:
    _t(policy_world, "discovered", "provenance_checked", "assessor", "source_assessor")
    _t(policy_world, "provenance_checked", "quarantined", "collector", "collector")
    with pytest.raises(HistoryError):
        _t(policy_world, "quarantined", "access_reviewed", "assessor", "source_assessor")
    with pytest.raises(AuthorityError):
        _t(policy_world, "quarantined", "provenance_checked", "collector", "collector")
    _t(policy_world, "quarantined", "provenance_checked", "assessor", "source_assessor")


def test_suspend_and_retire_authority(policy_world: World) -> None:
    _t(policy_world, "discovered", "provenance_checked", "assessor", "source_assessor")
    with pytest.raises(AuthorityError):
        _t(policy_world, "provenance_checked", "suspended", "collector", "collector")
    _t(policy_world, "provenance_checked", "suspended", "evaluator", "policy_evaluator")
    with pytest.raises(AuthorityError):
        _t(policy_world, "suspended", "retired", "evaluator", "policy_evaluator")
    _t(policy_world, "suspended", "retired", "operator", "accountable_operator")
    with pytest.raises(HistoryError):
        _t(policy_world, "retired", "provenance_checked", "operator", "accountable_operator")


# -- delegation ----------------------------------------------------------------------------


def _del(**kw: Any) -> Delegation:
    values: dict[str, Any] = {
        "ref": ref("DEL-1"), "supersedes": None, "delegator": "assessor",
        "delegate": "researcher", "role": "source_assessor", "acts": frozenset({"derive"}),
        "purposes": frozenset({"reference-sync"}), "rationale": "ordinary research",
        "granted_at": T0, "review_by": T0 + 2 * DAY,
    }  # fmt: skip
    values.update(kw)
    return Delegation(**values)


@pytest.mark.parametrize(
    "change",
    [
        {"role": "accountable_operator", "delegator": "operator"},  # non-delegable
        {"role": "independent_reviewer", "delegator": "reviewer"},
        {"delegator": "researcher", "delegate": "collector"},  # delegator lacks role
        {"delegate": "assessor"},  # self
        {"rationale": "  "},
        {"acts": frozenset()},
        {"granted_at": T0 - DAY},  # backdated
        {"review_by": T0},  # no validity
    ],
)
def test_delegation_refusals(policy_world: World, change: dict[str, Any]) -> None:
    with pytest.raises((AuthorityError, HistoryError)):
        policy_world.registry.record_delegation(_del(**change), now=T0)


def test_delegated_assessor_is_bounded(policy_world: World) -> None:
    policy_world.registry.record_delegation(_del(), now=T0)
    # Outside the delegated act: refused.
    with pytest.raises(AuthorityError):
        policy_world.decide(actor="researcher", assessor="researcher")
    # A customer channel even within the act: refused (internal-channel decisions only).
    with pytest.raises(AuthorityError):
        policy_world.decide(actor="researcher", assessor="researcher", act="derive")
    policy_world.decide(
        actor="researcher", assessor="researcher", act="derive", channels=["internal_research"]
    )
    # A delegate cannot re-delegate: it holds the role by delegation, not appointment.
    with pytest.raises(AuthorityError):
        policy_world.registry.record_delegation(
            _del(ref=ref("DEL-2"), delegator="researcher", delegate="collector"), now=T0
        )


def test_expired_delegation_grants_nothing_and_is_not_renewed(policy_world: World) -> None:
    policy_world.registry.record_delegation(_del(), now=T0)
    with pytest.raises(AuthorityError):
        policy_world.decide(
            actor="researcher", assessor="researcher", act="derive",
            channels=["internal_research"], now=T0 + 3 * DAY, valid_from=T0 + 3 * DAY,
        )  # fmt: skip
    assert policy_world.registry.history("delegation", "DEL-1") == (_del(),)


def test_revocation_is_a_new_version(policy_world: World) -> None:
    policy_world.registry.record_delegation(_del(), now=T0)
    policy_world.registry.revoke_delegation(ref("DEL-1"), "2", actor="assessor", now=T0)
    history = policy_world.registry.history("delegation", "DEL-1")
    assert [d.revoked for d in history] == [False, True]
    with pytest.raises(AuthorityError):
        policy_world.decide(actor="researcher", assessor="researcher", act="derive",
                     channels=["internal_research"])  # fmt: skip


# -- append-only versioned decisions -------------------------------------------------------


def test_versions_are_immutable_and_supersede_the_current_one(policy_world: World) -> None:
    policy_world.decide()
    epoch = policy_world.registry.epoch
    with pytest.raises(HistoryError):
        policy_world.decide()  # same version again
    with pytest.raises(HistoryError):
        policy_world.decide(version="2")  # does not supersede the current version
    with pytest.raises(HistoryError):
        policy_world.decide(version="2", supersedes=ref("D1", "9"))
    assert policy_world.registry.epoch == epoch
    policy_world.decide(version="2", supersedes=ref("D1"))
    policy_world.decide(version="3", supersedes=ref("D1", "2"), record_state="retired")
    versions = [e.decision.ref.version for e in policy_world.registry.history("decision", "D1")]
    assert versions == ["1", "2", "3"]
    assert policy_world.registry.epoch == epoch + 2


def test_decisions_are_prospective(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        policy_world.decide(now=T0 + DAY)  # valid_from T0 < recording time: backdated effect
    future = decision_json("D1", scope_json([R1], [FP_ID]), assessed_at=T0 + DAY,
                           review_by=T0 + 9 * DAY)  # fmt: skip
    with pytest.raises(HistoryError):  # assessed in the future
        policy_world.registry.record_decision(
            future, actor="assessor", purpose_class="general", now=T0
        )


def test_unknown_unresolved_use_and_purpose_class_refused(policy_world: World) -> None:
    with pytest.raises(RecordError):
        policy_world.decide(unresolved=["U99"])
    with pytest.raises(RecordError):
        policy_world.decide(purpose_class="marketing")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["dimensions"].pop(),  # 12 dimensions
        lambda d: d["dimensions"].append(d["dimensions"][0]),  # duplicate
        lambda d: d["dimensions"].__setitem__(0, dim("ordinary_access", basis=False)),
        lambda d: d["dimensions"].__setitem__(0, dim("ordinary_access", "conditional")),
        lambda d: d.__setitem__("reviewer", {"value": None, "unknown_owner": None}),
        lambda d: d["scope"].__setitem__("actor_nexus", {"value": "US", "unknown_owner": "x"}),
        lambda d: d.__setitem__("review_by", d["assessed_at"]),
        lambda d: d.__setitem__("extra", 1),
    ],
)
def test_decision_invariants(policy_world: World, mutate: Any) -> None:
    value = decision_json("D1", scope_json([R1], [FP_ID]))
    mutate(value)
    with pytest.raises(ValueError):
        policy_world.registry.record_decision(
            value, actor="assessor", purpose_class="general", now=T0
        )


def test_unknown_owner_known_value_is_valid_scope(policy_world: World) -> None:
    policy_world.decide(nexus=unknown())  # recordable; it just cannot match a known request
    (entry,) = policy_world.registry.history("decision", "D1")
    assert not entry.decision.scope.actor_nexus.known
    assert entry.decision.scope.actor_nexus.unknown_owner == "operator"


def test_decision_must_name_recorded_resources_and_policies(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        policy_world.decide(resources=[ref("R-unrecorded")])
    with pytest.raises(HistoryError):
        policy_world.decide(field_policies=[ref("FP-unrecorded")])


def test_resource_versions_start_discovered_and_are_immutable(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        policy_world.registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    started = resource_json("R9")
    started["lifecycle"] = "active"
    with pytest.raises(HistoryError):
        policy_world.registry.record_resource(started, actor="agent", now=T0)
    policy_world.registry.record_resource(resource_json("R1", "2"), actor="agent", now=T0)
    assert policy_world.registry.snapshot().lifecycle[ref("R1", "2")] == "discovered"


def test_field_policy_needs_recorded_resource(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        policy_world.registry.record_field_policy(
            field_policy_json("FP-z", [ref("R-none")], ["X"]), actor="assessor", now=T0
        )
    with pytest.raises(AuthorityError):
        policy_world.registry.record_field_policy(
            field_policy_json("FP-z", [R2], ["X"]), actor="collector", now=T0
        )


# -- holds and exceptions ------------------------------------------------------------------


def test_protected_hold_cannot_be_released(policy_world: World) -> None:
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected file", True, "collector", T0)
    policy_world.registry.install_hold(hold, now=T0)
    with pytest.raises(AuthorityError):
        policy_world.registry.release_hold("H1", actor="operator", now=T0)
    with pytest.raises(HistoryError):
        policy_world.registry.install_hold(hold, now=T0)


def test_ordinary_hold_release_needs_operator(policy_world: World) -> None:
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector", T0)
    policy_world.registry.install_hold(hold, now=T0)
    with pytest.raises(AuthorityError):
        policy_world.registry.release_hold("H1", actor="collector", now=T0)
    policy_world.registry.release_hold("H1", actor="operator", now=T0)
    assert [h.released_at for h in policy_world.registry.history("hold", "H1")] == [None, T0]


def test_exception_resolution_needs_a_recorded_decision(policy_world: World) -> None:
    case = {
        "id": "X1", "scope": scope_json([R1], [FP_ID]), "state": "open", "question": "q",
        "evidence_refs": [], "blocked_operation": "serve", "narrower_route": "internal",
        "owner": "assessor", "required_decider": "operator",
        "review_by": "2030-02-01T00:00:00Z", "resolution_decision_ref": None,
    }  # fmt: skip
    policy_world.registry.record_exception(case, actor="collector", now=T0)
    resolved = {**case, "state": "resolved", "resolution_decision_ref": ref("D-none").to_json()}
    with pytest.raises(HistoryError):
        policy_world.registry.record_exception(resolved, actor="assessor", now=T0)
    with pytest.raises(AuthorityError):
        policy_world.registry.record_exception(
            {**case, "state": "rejected"}, actor="collector", now=T0
        )
    policy_world.decide()
    policy_world.registry.record_exception(
        {**resolved, "resolution_decision_ref": ref("D1").to_json()}, actor="assessor", now=T0
    )
    with pytest.raises(HistoryError):
        policy_world.registry.record_exception(case, actor="assessor", now=T0)  # no reopening


def test_snapshot_is_isolated_from_later_writes(policy_world: World) -> None:
    snap = policy_world.registry.snapshot()
    policy_world.decide()
    assert snap.decisions == {} and snap.epoch < policy_world.registry.epoch
    with pytest.raises(TypeError):
        snap.decisions[ref("x")] = None  # type: ignore[index]


def test_entitlement_bounded_by_upstream(policy_world: World) -> None:
    policy_world.decide()
    with pytest.raises(AuthorityError):
        policy_world.entitle(acts=frozenset({"serve", "resell"}))
    with pytest.raises(AuthorityError):
        policy_world.entitle(channels=frozenset({"pull_api", "csv_download"}))
    with pytest.raises(AuthorityError):
        policy_world.entitle(valid_until=T0 + 120 * DAY)  # outlasts the decision
    with pytest.raises(AuthorityError):
        policy_world.entitle(recipients=frozenset({"tenant-a", "tenant-b"}))
    with pytest.raises(AuthorityError):
        policy_world.registry.record_entitlement(world_entitlement(), actor="assessor", now=T0)
    policy_world.entitle()


def world_entitlement() -> Any:
    from engine.use_policy import CustomerEntitlement

    return CustomerEntitlement(
        ref("E9"), None, "tenant-a", frozenset({"tenant-a"}), frozenset({"serve"}),
        frozenset({"pull_api"}), frozenset({"reference-sync"}), frozenset({R1}), T0, T0 + DAY,
    )  # fmt: skip


# -- independent-review regressions --------------------------------------------------------


def test_delegated_agent_cannot_admit_its_own_proposed_source(policy_world: World) -> None:
    policy_world.registry.record_delegation(
        _del(delegate="agent", acts=frozenset({"derive"}), purposes=frozenset({"research"})),
        now=T0,
    )
    with pytest.raises(AuthorityError, match="proposed"):
        policy_world.decide(
            "DSELF", [R1], actor="agent", assessor="agent", act="derive",
            purpose="research", channels=["internal_research"], activate=False,
        )  # fmt: skip
    assert policy_world.registry.history("decision", "DSELF") == ()


def test_delegates_cannot_write_field_policies_or_close_exceptions(policy_world: World) -> None:
    policy_world.registry.record_delegation(_del(), now=T0)
    with pytest.raises(AuthorityError):
        policy_world.registry.record_field_policy(
            field_policy_json("FP-d", [R2], ["X"]), actor="researcher", now=T0
        )
    case = {
        "id": "X2", "scope": scope_json([R1], [FP_ID]), "state": "open", "question": "q",
        "evidence_refs": [], "blocked_operation": "serve", "narrower_route": "internal",
        "owner": "assessor", "required_decider": "operator",
        "review_by": "2030-02-01T00:00:00Z", "resolution_decision_ref": None,
    }  # fmt: skip
    policy_world.registry.record_exception(case, actor="collector", now=T0)
    with pytest.raises(AuthorityError):
        policy_world.registry.record_exception(
            {**case, "state": "rejected"}, actor="researcher", now=T0
        )


def test_exception_scope_is_fixed(policy_world: World) -> None:
    case = {
        "id": "X3", "scope": scope_json([R1], [FP_ID]), "state": "open", "question": "q",
        "evidence_refs": [], "blocked_operation": "serve", "narrower_route": "internal",
        "owner": "assessor", "required_decider": "operator",
        "review_by": "2030-02-01T00:00:00Z", "resolution_decision_ref": None,
    }  # fmt: skip
    policy_world.registry.record_exception(case, actor="collector", now=T0)
    with pytest.raises(HistoryError):  # re-scoping would silently lift the withholding
        policy_world.registry.record_exception(
            {**case, "scope": scope_json([R2], [ref("FP-r2")])}, actor="assessor", now=T0
        )
    with pytest.raises(HistoryError):
        policy_world.registry.record_exception(case, actor="assessor", now=T0)  # no-op version


def test_named_accountable_operator_must_be_appointed(policy_world: World) -> None:
    value = decision_json("D1", scope_json([R1], [FP_ID]))
    value["accountable_operator"] = "assessor"
    with pytest.raises(AuthorityError):
        policy_world.registry.record_decision(
            value, actor="assessor", purpose_class="general", now=T0
        )


def test_first_transition_cannot_predate_the_resource(policy_world: World) -> None:
    with pytest.raises(HistoryError):
        _t(policy_world, "discovered", "provenance_checked", "assessor", "source_assessor",
           at=T0 - 365 * DAY)  # fmt: skip


def test_unknown_local_offset_is_not_utc(policy_world: World) -> None:
    value = decision_json("D1", scope_json([R1], [FP_ID]))
    value["assessed_at"] = "2030-01-01T00:00:00-00:00"
    with pytest.raises(ValueError):  # refused by the schema validator and by parse_time
        policy_world.registry.record_decision(
            value, actor="assessor", purpose_class="general", now=T0
        )


def test_refused_exception_write_leaves_no_state(policy_world: World) -> None:
    case = {
        "id": "X9", "scope": scope_json([R1], [FP_ID]), "state": "open", "question": "q",
        "evidence_refs": [], "blocked_operation": "serve", "narrower_route": "internal",
        "owner": "assessor", "required_decider": "operator",
        "review_by": "2030-02-01T00:00:00Z", "resolution_decision_ref": None,
    }  # fmt: skip
    epoch = policy_world.registry.epoch
    with pytest.raises(AuthorityError):
        policy_world.registry.record_exception(case, actor="mallory", now=T0)
    assert policy_world.registry.history("exception", "X9") == ()
    assert policy_world.registry.snapshot().epoch == epoch  # the registry stays usable


def test_delegation_never_moves_the_lifecycle_forward(policy_world: World) -> None:
    policy_world.registry.record_resource(resource_json("R9"), actor="collector", now=T0)
    policy_world.registry.record_delegation(_del(delegate="agent"), now=T0)
    step = transition_json(ref("R9"), "discovered", "provenance_checked", "agent",
                           "source_assessor", T0)  # fmt: skip
    with pytest.raises(AuthorityError):
        policy_world.registry.record_transition(step, now=T0)


def test_snapshot_decision_dimensions_are_read_only(policy_world: World) -> None:
    policy_world.decide()
    entry = next(iter(policy_world.registry.snapshot().decisions.values()))
    with pytest.raises(TypeError):
        entry.decision.dimensions["row_subset_redistribution"] = None  # type: ignore[index]


def test_delegated_narrowing_only(policy_world: World) -> None:
    policy_world.registry.record_delegation(
        _del(delegator="evaluator", delegate="agent", role="policy_evaluator"), now=T0
    )
    _t(policy_world, "discovered", "provenance_checked", "assessor", "source_assessor")
    _t(
        policy_world, "provenance_checked", "suspended", "agent", "policy_evaluator"
    )  # narrows: allowed
    with pytest.raises(AuthorityError):  # resuming needs an appointment
        _t(policy_world, "suspended", "provenance_checked", "agent", "policy_evaluator")
