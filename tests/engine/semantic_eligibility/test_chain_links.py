"""AC1: each link of the chain refuses on its own, with the member that failed.

Each row edits one record (``R``: resealed, so every digest is consistent and only the named rule
can refuse; ``C``: changed under the same reference) or one owner's answer.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from engine.semantic_eligibility import ActiveHead, DecidedSubject, EligibilityRefusal
from tests.support.semantic_eligibility import (
    ACTIVATION,
    COMPILE,
    EVALUATION,
    JOIN,
    JOIN_PROPOSAL,
    JOIN_REVIEW,
    MAPPING,
    NOW,
    OTHER,
    POLICY,
    PROFILE,
    PROFILE_REVIEW,
    PROGRAM,
    PROMOTION,
    REPLAY,
    FakeConnection,
    JourneyChain,
    journey_chain,
    rekinded,
    succeeding,
)

Edit = Callable[[JourneyChain], Any]
LATER = "2026-11-12T13:00:00Z"


def R(name: str, **changes: Any) -> Edit:
    return lambda c: c.reseal(name, lambda b: b.update(changes))


def S(name: str, scope: str = "scope", **changes: Any) -> Edit:
    return lambda c: c.reseal(name, lambda b: b[scope].update(changes))


def ref_of(name: str, member: str, **changes: Any) -> Edit:
    """The ref at ``member`` pointed elsewhere, its record resealed."""
    return lambda c: c.reseal(name, lambda b: b[member].update(changes or {"digest": "9" * 64}))


def answers(**values: Any) -> Edit:
    return lambda c: c.answers.update(values)


def state(**values: Any) -> Edit:
    return lambda c: [setattr(c, k, v) for k, v in values.items()]


def later(name: str, subject: str, **changes: Any) -> Edit:
    def edit(chain: JourneyChain) -> None:
        body = chain.held(name).body
        chain.later_reviews.append({**body, "artifact": {**body["artifact"], "id": "later"}}
                                   | {"subject_ref": chain.ref(subject)} | changes)  # fmt: skip

    return edit


def recorded(name: str, at: str) -> Edit:
    return lambda c: c.recorded.update({name: datetime.fromisoformat(at)})


# A replay and promotion older than everything else, so that only the other instants can refuse.
EARLIER = dict.fromkeys((REPLAY, PROMOTION), datetime(2026, 11, 12, tzinfo=UTC))


def activated(at: str) -> Edit:
    def edit(chain: JourneyChain) -> None:
        chain.recorded.update(EARLIER)
        chain.reseal(ACTIVATION, lambda b: b.update(effective_at=at))

    return edit


PRO, PRR, REV, POL = (
    "/promotion_decision_ref", "/replay_impact_ref", "/profile_review_ref", "/task_policy_ref",
)  # fmt: skip
EVA, JON, COM = (
    "/evaluation_refs/0", "/program_ref/approved_join_refs/0", "/compile_record_ref",
)  # fmt: skip

LINKS: dict[str, tuple[Edit, tuple[str, str, str]]] = {
    # --- the binding and its head
    "suspended": (R(ACTIVATION, state="suspended"), ("stale", "activation_not_active", "/state")),
    "retired": (R(ACTIVATION, state="retired"), ("stale", "activation_not_active", "/state")),
    "not effective": (
        R(ACTIVATION, effective_at=LATER), ("unavailable", "clock_behind_records", "/effective_at"),
    ),
    "expired": (
        R(ACTIVATION, expires_at="2026-11-12T12:20:00Z"),
        ("stale", "activation_expired", "/expires_at"),
    ),
    "epoch": (R(ACTIVATION, policy_epoch=2), ("stale", "policy_epoch_changed", "/policy_epoch")),
    "generation": (
        R(ACTIVATION, control_generation=2),
        ("stale", "control_generation_changed", "/control_generation"),
    ),
    "no head": (answers(active=ActiveHead(None)), ("conflict", "activation_head_changed", "/")),
    "another head": (
        lambda c: c.answers.update(active=ActiveHead(c.ref(ACTIVATION) | {"version": "2"})),
        ("conflict", "activation_head_changed", "/"),
    ),
    "rewritten binding": (
        lambda c: c.change(ACTIVATION, lambda b: b.update(expires_at="2026-11-12T23:00:00Z")),
        ("stale", "record_not_exact", "/"),
    ),
    "recorded later": (
        lambda c: c.recorded.update({ACTIVATION: NOW + timedelta(microseconds=1)}),
        ("unavailable", "clock_behind_records", "/"),
    ),
    # --- program, manifest, compile, proposal
    "compile failed": (R(COMPILE, status="failed"), ("forbidden", "compile_not_passed", COM)),
    "compile check missing": (
        lambda c: c.reseal(COMPILE, lambda b: b["checks"].remove("bounded_ops")),
        ("forbidden", "compile_not_passed", COM),
    ),
    "compile of another program": (
        ref_of(COMPILE, "program_ref"), ("stale", "compile_of_another", f"{COM}/program_ref"),
    ),
    "compile under another manifest": (
        ref_of(COMPILE, "dependency_manifest_ref"),
        ("stale", "compile_of_another", f"{COM}/dependency_manifest_ref"),
    ),
    "compile of another proposal": (
        ref_of(COMPILE, "proposal_ref"), ("stale", "compile_of_another", f"{COM}/proposal_ref"),
    ),
    "compile by another compiler": (
        ref_of(COMPILE, "compiler_ref"), ("stale", "compile_of_another", f"{COM}/compiler_ref"),
    ),
    "compiled later": (
        R(COMPILE, compiled_at=LATER),
        ("unavailable", "clock_behind_records", f"{COM}/compiled_at"),
    ),
    "program of another manifest": (
        ref_of(PROGRAM, "dependency_manifest_ref"),
        ("stale", "manifest_of_another", "/dependency_manifest_ref"),
    ),
    "proposal rewritten": (
        lambda c: c.change(MAPPING, lambda b: b["artifact"].update(version="2")),
        ("stale", "record_not_exact", "/program_ref/mapping_proposal_ref"),
    ),
    "mapped for another scope": (
        S(MAPPING, jurisdictions=["elsewhere"]),
        ("stale", "scope_beyond", "/program_ref/mapping_proposal_ref/scope"),
    ),
    "closure answered instead of judged": (
        answers(require_program_current=False), ("unavailable", "program_unknown", "/program_ref"),
    ),
    "closure no longer current": (
        lambda c: c.answers.update(require_program_current=None) or c.fails.add(
            "require_program_current"),
        ("unavailable", "program_unknown", "/program_ref"),
    ),
    "a record of another kind": (
        rekinded(COMPILE, "ReplayImpact"), ("invalid", "record_wrong_kind", COM),
    ),
    "a record that calls itself another": (
        lambda c: c.change(COMPILE, lambda b: b["artifact"].update(digest="0" * 64)),
        ("stale", "record_not_exact", COM),
    ),
    # --- reviews
    "no decision recorded": (
        lambda c: c.answers.update(profile_review=DecidedSubject((c.ref(PROFILE),), {}, ())),
        ("absent", "review_unresolved", REV),
    ),
    "review rejects": (
        R(PROFILE_REVIEW, decision="reject"), ("forbidden", "review_not_approving", REV),
    ),
    "review needs evidence": (
        R(PROFILE_REVIEW, decision="needs_evidence"), ("forbidden", "review_not_approving", REV),
    ),
    "review left required open": (
        R(PROFILE_REVIEW, required_unresolveds=["key issuer"]),
        ("stale", "review_unresolved_required", REV),
    ),
    "review says not independent": (
        R(PROFILE_REVIEW, independent_of_author=False),
        ("forbidden", "review_not_independent", REV),
    ),
    "reviewer is the recorded author": (
        lambda c: c.authors.update({PROFILE: "scenario-reviewer"}),
        ("forbidden", "review_not_independent", REV),
    ),
    "author unknown": (
        lambda c: c.authors.update({PROFILE: ""}), ("unavailable", "authorship_unknown", REV),
    ),
    "a later decision stands": (
        later(PROFILE_REVIEW, PROFILE, decision="reject"), ("stale", "record_not_exact", REV),
    ),
    "review of another subject": (
        ref_of(PROFILE_REVIEW, "subject_ref"), ("stale", "review_of_another", REV),
    ),
    "review decided later": (
        R(PROFILE_REVIEW, decided_at=LATER),
        ("unavailable", "clock_behind_records", f"{REV}/decided_at"),
    ),
    "join review rejects": (
        R(JOIN_REVIEW, decision="reject"),
        ("forbidden", "review_not_approving", f"{JON}/review_ref"),
    ),
    "join reviewer is its author": (
        lambda c: c.authors.update({JOIN_PROPOSAL: "scenario-reviewer"}),
        ("forbidden", "review_not_independent", f"{JON}/review_ref"),
    ),
    "later join decision": (
        later(JOIN_REVIEW, JOIN_PROPOSAL, decision="needs_evidence"),
        ("stale", "record_not_exact", f"{JON}/review_ref"),
    ),
    "join of another proposal": (
        ref_of(JOIN, "proposal_ref"), ("stale", "review_of_another", JON),
    ),
    "join of a narrower scope": (
        S(JOIN, jurisdictions=["elsewhere"]), ("stale", "scope_beyond", f"{JON}/scope"),
    ),
    "reviewer lost the role": (
        answers(may_review=False),
        ("forbidden", "reviewer_without_role", f"{POL}/required_review_role"),
    ),
    # --- task policy
    "policy omission": (
        state(omissions=("policy_expired",)), ("stale", "task_policy:policy_expired", POL),
    ),
    "policy expired": (
        R(POLICY, expiry="2026-11-12T12:20:00Z"), ("stale", "task_policy_expired", f"{POL}/expiry"),
    ),
    "activation outlives policy": (
        R(POLICY, expiry="2026-11-13T11:59:59Z"),
        ("invalid", "activation_outlives_policy", "/expires_at"),
    ),
    "policy scope": (
        S(POLICY, relation_class="another"), ("stale", "scope_beyond", f"{POL}/scope"),
    ),
    "policy lists sources the scope does not": (
        S(POLICY, source_refs=[dict(OTHER)]), ("stale", "scope_beyond", f"{POL}/scope"),
    ),
    "policy method": (
        R(POLICY, method="fixed_model"), ("forbidden", "method_mismatch", f"{POL}/method"),
    ),
    # --- evaluations
    "no evaluation": (
        R(ACTIVATION, evaluation_refs=[]), ("invalid", "record_malformed", "/"),
    ),
    "evaluation of another program": (
        ref_of(EVALUATION, "program_ref"), ("stale", "evaluation_of_another", f"{EVA}/program_ref"),
    ),
    "evaluation of another manifest": (
        ref_of(EVALUATION, "dependency_manifest_ref"),
        ("stale", "evaluation_of_another", f"{EVA}/dependency_manifest_ref"),
    ),
    "evaluation of another policy": (
        ref_of(EVALUATION, "task_policy_ref"),
        ("stale", "evaluation_of_another", f"{EVA}/task_policy_ref"),
    ),
    "evaluated for another scope": (
        S(EVALUATION, "eligible_scope", family_ids=["H3"]),
        ("stale", "scope_beyond", f"{EVA}/eligible_scope"),
    ),
    "evaluation invalidated": (
        state(against=("invalidated:lock_ended",)),
        ("stale", "evaluation_invalidated:lock_ended", EVA),
    ),
    "evaluated without naming a jurisdiction": (
        S(EVALUATION, "eligible_scope", jurisdictions=[]),
        ("stale", "scope_beyond", f"{EVA}/eligible_scope"),
    ),
    "replay recorded after the activation took effect": (
        recorded(REPLAY, "2026-11-12T12:15:00.000001+00:00"),
        ("invalid", "activation_precedes_evidence", "/effective_at"),
    ),
    "replay of an unknown instant": (
        lambda c: c.recorded.pop(REPLAY), ("unavailable", "recorded_at_unknown", PRR),
    ),
    # --- replay and impact
    "replay of another program": (
        ref_of(REPLAY, "program_ref"), ("stale", "replay_of_another", f"{PRR}/program_ref"),
    ),
    "replay of another manifest": (
        ref_of(REPLAY, "dependency_manifest_ref"),
        ("stale", "replay_of_another", f"{PRR}/dependency_manifest_ref"),
    ),
    **{
        f"replay {status}": (
            R(REPLAY, replay_status=status),
            ("forbidden", "replay_not_complete", f"{PRR}/replay_status"),
        )
        for status in ("partial", "unavailable", "failed")
    },
    "replay scope incomplete": (
        R(REPLAY, complete_scope=False), ("forbidden", "impact_incomplete", PRR),
    ),
    "replay withheld": (R(REPLAY, withheld_count=1), ("forbidden", "impact_incomplete", PRR)),
    "replay unavailable reason": (
        R(REPLAY, unavailable_reasons=["index offline"]), ("forbidden", "impact_incomplete", PRR),
    ),
    "replay over a baseline nobody activated": (
        lambda c: c.reseal(REPLAY, lambda b: b.update(baseline_program_ref=dict(OTHER))),
        ("stale", "replay_baseline_changed", f"{PRR}/baseline_program_ref"),
    ),
    "a first mapping called a change": (
        R(REPLAY, correction_cause="mapping_only_change"),
        ("invalid", "replay_cause_mismatch", f"{PRR}/correction_cause"),
    ),
    "repair plan": (
        ref_of(REPLAY, "repair_plan_ref", id="no-such-plan"),
        ("forbidden", "plan_not_admissible", f"{PRR}/repair_plan_ref"),
    ),
    # --- promotion and authority
    **{
        f"promotion {decision}": (
            R(PROMOTION, decision=decision),
            ("forbidden", "promotion_not_allowed", f"{PRO}/decision"),
        )
        for decision in ("deny", "inconclusive")
    },
    **{
        f"promotion of another {member}": (
            ref_of(PROMOTION, member), ("stale", "promotion_of_another", f"{PRO}/{member}"),
        )
        for member in ("program_ref", "proposal_ref", "dependency_manifest_ref", "replay_ref",
                       "impact_ref", "policy_ref", "authority_ref")
    },
    "promotion over another prior binding": (
        lambda c: c.reseal(PROMOTION, lambda b: b.update(prior_binding_ref=dict(OTHER))),
        ("stale", "promotion_of_another", f"{PRO}/prior_binding_ref"),
    ),
    "promotion at another generation": (
        R(PROMOTION, current_control_generation=2),
        ("stale", "promotion_of_another", f"{PRO}/current_control_generation"),
    ),
    "promotion on other readouts": (
        lambda c: c.reseal(PROMOTION, lambda b: b["readout_refs"].append(dict(OTHER))),
        ("stale", "promotion_of_another", f"{PRO}/readout_refs"),
    ),
    "an approval is missing": (
        lambda c: c.reseal(PROMOTION, lambda b: b["required_approval_refs"].pop()),
        ("stale", "approvals_not_exact", f"{PRO}/required_approval_refs"),
    ),
    "an approval nobody resolved": (
        lambda c: c.reseal(PROMOTION, lambda b: b["required_approval_refs"].append(dict(OTHER))),
        ("stale", "approvals_not_exact", f"{PRO}/required_approval_refs"),
    ),
    "promoted after the activation took effect": (
        recorded(PROMOTION, "2026-11-12T12:15:00.000001+00:00"),
        ("invalid", "activation_precedes_evidence", "/effective_at"),
    ),
    "promoted before its replay was recorded": (
        recorded(REPLAY, "2026-11-12T12:12:00.000001+00:00"),
        ("invalid", "promotion_precedes_evidence", PRO),
    ),
    "promoted before its compile": (
        lambda c: c.recorded.update(EARLIER), ("invalid", "promotion_precedes_evidence", PRO),
    ),
    **{
        f"promoted before the {name} it cites was recorded": (
            recorded(name, "2026-11-12T12:13:00+00:00"),
            ("invalid", "promotion_precedes_evidence", PRO),
        )
        for name in (PROGRAM, MAPPING, JOIN, POLICY, EVALUATION)
    },
    **{
        f"activated before its {name} was recorded": (
            recorded(name, "2026-11-12T12:15:01+00:00"),
            ("invalid", "activation_precedes_evidence", "/effective_at"),
        )
        for name in (PROGRAM, MAPPING, JOIN, POLICY)
    },
    "promoted at an unknown instant": (
        lambda c: c.recorded.pop(PROMOTION), ("unavailable", "recorded_at_unknown", PRO),
    ),
    "promotion scope": (
        S(PROMOTION, consequence_class="identity"), ("stale", "scope_beyond", f"{PRO}/scope"),
    ),
    "promotion expired": (
        R(PROMOTION, expires_at="2026-11-12T12:20:00Z"),
        ("stale", "promotion_expired", f"{PRO}/expires_at"),
    ),
    "activation outlives promotion": (
        R(PROMOTION, expires_at="2026-11-13T11:59:59Z"),
        ("invalid", "activation_outlives_promotion", "/expires_at"),
    ),
    "no effect allowed": (
        R(PROMOTION, allowed_effects=[]),
        ("forbidden", "effect_not_allowed", f"{PRO}/allowed_effects"),
    ),
    "promoted by the proposal's author": (
        lambda c: c.authors.update({PROMOTION: "scenario-author"}),
        ("forbidden", "promotion_not_independent", PRO),
    ),
    "promoter unknown": (
        lambda c: c.authors.update({PROMOTION: ""}), ("unavailable", "authorship_unknown", PRO),
    ),
    "proposal's author unknown": (
        lambda c: c.authors.update({MAPPING: ""}),
        ("unavailable", "authorship_unknown", "/program_ref/mapping_proposal_ref"),
    ),
    "promoted by somebody without the authority": (
        lambda c: c.authors.update({PROMOTION: "intern-without-any-role"}),
        ("forbidden", "authority_denied", "/authority_ref"),
    ),
    "rollback plan": (
        ref_of(PROMOTION, "rollback_plan_ref", id="no-such-plan"),
        ("forbidden", "plan_not_admissible", f"{PRO}/rollback_plan_ref"),
    ),
    "authority denied": (
        answers(may_promote=False), ("forbidden", "authority_denied", "/authority_ref"),
    ),
    "activated before its review": (
        activated("2026-11-12T12:09:59Z"),
        ("invalid", "activation_precedes_evidence", "/effective_at"),
    ),
    "activated before its compile": (
        activated("2026-11-12T12:11:59Z"),
        ("invalid", "activation_precedes_evidence", "/effective_at"),
    ),
}  # fmt: skip


@pytest.mark.parametrize("link", LINKS)
def test_one_changed_link_refuses(
    chain: JourneyChain, connection: FakeConnection, link: str
) -> None:
    edit, expected = LINKS[link]
    edit(chain)
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    found = (caught.value.kind, caught.value.code, caught.value.pointer)
    assert found == expected


def test_a_successor_is_activated_only_over_the_binding_it_expects(
    connection: FakeConnection,
) -> None:
    chain = succeeding(journey_chain())
    check = chain.check()
    check.require_current(connection, chain.ref(ACTIVATION), chain.act())
    chain.head = chain.ref("activation-0")
    check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
    for head in (None, chain.ref(ACTIVATION)):  # the slot moved: emptied, or already activated
        chain.head = head
        with pytest.raises(EligibilityRefusal) as caught:
            check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
        assert caught.value.code == "activation_head_changed"


def test_a_successor_needs_its_prior_binding_and_that_bindings_program(
    connection: FakeConnection,
) -> None:
    chain = succeeding(journey_chain())
    chain.reseal(REPLAY, lambda b: b["baseline_program_ref"].update(digest="8" * 64))
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    assert caught.value.code == "replay_baseline_changed"
    chain = succeeding(journey_chain())
    del chain.records["activation-0"]
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    assert (caught.value.kind, caught.value.pointer) == ("absent", "/expected_previous_binding_ref")


def test_the_impacts_expected_heads_are_required_when_activating(
    connection: FakeConnection,
) -> None:
    chain = journey_chain(active=False)
    chain.reseal(REPLAY, lambda b: b.update(expected_head_refs=[dict(OTHER)]))
    check = chain.check()
    check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
    for answer, code in ((False, "expected_heads_changed"), (None, "expected_heads_unknown")):
        chain.answers["heads_current"] = answer
        with pytest.raises(EligibilityRefusal) as caught:
            check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
        kind = "stale" if answer is False else "unavailable"
        assert (caught.value.kind, caught.value.code) == (kind, code)
    chain.head = chain.ref(ACTIVATION)  # once active, later commits move the heads it changed
    check.require_current(connection, chain.ref(ACTIVATION), chain.act())


@pytest.mark.parametrize(("mode", "allowed"), [("D0", False), ("D1", False), ("D2", True)])
def test_a_model_program_needs_a_policy_and_a_mode_that_run_models(
    chain: JourneyChain, connection: FakeConnection, mode: str, allowed: bool
) -> None:
    model = {"kind": "ModelProgramVersion", "id": "model-x", "version": "1", "schema_version": "1",
             "digest": "d" * 64}  # fmt: skip
    chain.reseal("dependency-closure-1", lambda b: b["entries"].append(
        {"ref": dict(model), "role": "dependency", "schema_def": "ModelProgramVersion",
         "requires": []}))  # fmt: skip
    chain.reseal(PROGRAM, lambda b: b.update(model_program_refs=[dict(model)], deterministic=False))
    chain.reseal(POLICY, lambda b: b.update(allowed_model_program_refs=[dict(model)],
                                            method="fixed_model"))  # fmt: skip
    chain.reseal(PROMOTION, lambda b: b.update(discretion_mode=mode))
    check = chain.check()
    if allowed:
        check.require_current(connection, chain.ref(ACTIVATION), chain.act())
        return
    with pytest.raises(EligibilityRefusal) as caught:
        check.require_current(connection, chain.ref(ACTIVATION), chain.act())
    assert caught.value.code == "discretion_exceeded"
