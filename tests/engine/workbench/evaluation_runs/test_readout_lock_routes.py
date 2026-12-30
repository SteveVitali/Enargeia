"""``sem_c07_6`` (lock) and ``sem_c07_7`` (invalidate) over the mounted HTTP transport (ADR-254):
the stored charter selects the lock shape, every refusal is typed and records nothing, and every
read after either act judges reliance again."""

from __future__ import annotations

import json

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.workbench.evaluation_runs.support import (
    EVALUATIONS,
    INVALIDATE,
    LOCK,
    READOUTS,
    EvaluationRouteWorld,
    FixtureRoleChain,
    command_target,
    control_body,
    error_codes,
    milestone_run,
    recorded_acts,
    response_body,
    shown_action,
    wire_valid,
)
from tests.support.evaluation_design import ext_ref, plain_ref
from tests.support.evaluation_runs import REVIEWER_ROLE
from tests.support.milestone import o207_ref
from tests.support.source_catalog import BUDGET_ROOT, REALM


def test_a_lock_then_an_invalidation_over_the_routes(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    before = w.json(f"{EVALUATIONS}/{identifier}")
    assert shown_action(before["state"], LOCK) == ("available", None)
    lock = next(a for a in before["state"]["actions"] if a["operation_id"] == LOCK)
    # The exact refs a client must cite are the state's own prerequisites.
    assert [r["kind"] for r in lock["prerequisite_refs"]] == ["EvaluationBinding", "StudyReadout"]
    assert lock["prerequisite_refs"][1] == w.world.lock_body(run)["study_readout_ref"]
    owed = w.world.evidence.hold("obligation", ext_ref("Obligation", "owed-1"))
    response, _, _, _ = w.command(
        LOCK, w.world.lock_body(run, remaining_obligation_refs=[owed]), identifier
    )
    assert response.status_code == 202, response.content
    sent = response_body(response)
    assert sent["target_ref"] == plain_ref(run.outcomes[0].binding.ref)
    assert recorded_acts(w, run) == [(True, False), (False, False), (False, False)]
    locked = w.json(f"{EVALUATIONS}/{identifier}")
    assert wire_valid(locked, "Wire_sem_c07_2") == []
    readout, state = locked["study_readout"], locked["state"]
    assert readout["locked"] is True and readout["current_eligibility"] == "inconclusive"
    assert readout["metrics"] == before["study_readout"]["metrics"]
    assert readout["lock_review_ref"]["kind"] == "ReviewInput"
    assert locked["document"] == before["document"]
    assert state["lifecycle"] == "locked" and state["etag"] != before["state"]["etag"]
    for named in ("locked_without_pass:inconclusive", "milestone_readout_unavailable"):
        assert named in state["omissions"]
    assert any(
        o.startswith("remaining_obligation:Obligation:owed-1@1#") for o in state["omissions"]
    )
    assert shown_action(state, LOCK) == ("blocked", "evaluation_already_locked")
    alias = w.json(f"{READOUTS}/{identifier}")
    assert alias["state"]["lifecycle"] == "locked"
    assert "locked_without_pass:inconclusive" in alias["state"]["omissions"]
    history = w.json(f"{EVALUATIONS}/{identifier}/history")
    assert wire_valid(history, "Wire_sem_c07_3") == []
    entry = history["items"][-1]
    assert (entry["action"], entry["operation_id"]) == ("locked", LOCK)
    assert entry["outstanding_obligation_refs"] == [owed]
    assert entry["after_ref"] == sent["result_refs"][1] and entry["after_ref"]["version"] == "2"
    assert readout["lock_review_ref"] in entry["evidence_refs"]
    # Another arm's evaluation keeps its own history and stays unlocked.
    sibling = w.json(f"{EVALUATIONS}/{w.evaluation_id(run, 1)}/history")
    assert [e["action"] for e in sibling["items"]] == ["admitted", "completed"]
    ended, _, _, _ = w.command(INVALIDATE, control_body(run), identifier)
    assert ended.status_code == 202, ended.content
    final = w.json(f"{EVALUATIONS}/{identifier}")
    assert wire_valid(final, "Wire_sem_c07_2") == []
    assert final["study_readout"]["current_eligibility"] == "invalidated"
    assert final["study_readout"]["locked"] is True
    assert final["state"]["lifecycle"] == "invalidated"
    assert final["state"]["etag"] not in (state["etag"], before["state"]["etag"])
    assert shown_action(final["state"], INVALIDATE) == ("blocked", "evaluation_invalidated")
    assert f"invalidated:{identifier}" in w.json(EVALUATIONS)["omission_codes"]


def test_a_reader_other_than_the_locker_sees_a_pseudonym(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    locker = "principal-independent-reviewer"
    w.world.design.appoint(locker, REVIEWER_ROLE)
    w.world.lock(run, actor=locker, root=BUDGET_ROOT)
    raw = w.get(f"{EVALUATIONS}/{w.evaluation_id(run)}").content.decode()
    assert locker not in raw
    assert json.loads(raw)["study_readout"]["locked_by"]


def test_the_branch_is_the_stored_charters(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    legacy, _, _, _ = w.command(LOCK, w.world.review_body(run), identifier)
    assert legacy.status_code == 409, legacy.content
    assert response_body(legacy)["code"] == "conflict"
    ref = o207_ref("MilestoneProtocolV1", "milestone-x")
    milestone = {
        "study_lock": w.world.lock_body(run),
        "milestone_protocol_ref": ref,
        "milestone_readout_ref": o207_ref("MilestoneReadoutV1", "readout-x"),
        "study_role": "draft",
    }
    unbound, _, _, _ = w.command(LOCK, milestone, identifier)
    assert unbound.status_code == 409, unbound.content
    assert error_codes(unbound) == {
        ("/input/milestone_protocol_ref", "milestone_protocol_required")
    }
    assert recorded_acts(w, run) == [(False, False)] * 3


def test_a_malformed_lock_is_400(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    exact = w.world.lock_body(run)
    ref = o207_ref("MilestoneProtocolV1", "milestone-x")
    readout = o207_ref("MilestoneReadoutV1", "readout-x")
    whole = {"study_lock": exact, "milestone_protocol_ref": ref, "milestone_readout_ref": readout,
             "study_role": "draft"}  # fmt: skip
    for body, code in (
        ({k: v for k, v in exact.items() if k != "study_protocol_ref"},
         ("/input/study_protocol_ref", "required")),
        (exact | {"eligible": True}, ("/input/eligible", "unexpected")),
        (whole | {"study_role": "final"}, ("/input/study_role", "enum")),
        (whole | {"study_role": ["draft"]}, ("/input/study_role", "enum")),
        (whole | {"study_lock": exact["review"]},
         ("/input/study_lock/study_protocol_ref", "required")),
        ({k: v for k, v in whole.items() if k != "milestone_readout_ref"},
         ("/input/milestone_readout_ref", "required")),
        # Each typed ref is held to the one schema URI, kind and versioned form of its contract.
        (whole | {"milestone_readout_ref": readout | {"schema_uri": "urn:enargeia:test:fixture"}},
         ("/input/milestone_readout_ref/schema_uri", "const")),
        (whole | {"milestone_readout_ref": ref}, ("/input/milestone_readout_ref/kind", "const")),
        (whole | {"milestone_readout_ref": {n: readout[n] for n in ("schema_uri", "kind", "id")}},
         ("/input/milestone_readout_ref/version", "required")),
        (whole | {"milestone_protocol_ref": readout},
         ("/input/milestone_protocol_ref/kind", "const")),
        (exact | {"study_readout_ref": exact["study_protocol_ref"]},
         ("/input/study_readout_ref/kind", "const")),
        (exact | {"study_protocol_ref": exact["study_protocol_ref"] | {"schema_uri": "urn:x"}},
         ("/input/study_protocol_ref/schema_uri", "const")),
    ):  # fmt: skip
        response, _, _, _ = w.command(LOCK, body, w.evaluation_id(run))
        assert response.status_code == 400, response.content
        assert code in error_codes(response)
    assert recorded_acts(w, run) == [(False, False)] * 3


@pytest.mark.parametrize(
    ("setup", "status", "code"),
    [
        ("author", 403, "forbidden"),
        ("unappointed", 403, "forbidden"),
        ("unknown", 503, "current_authority_unknown"),
        ("impact", 404, "absent"),
        ("revoked", 409, "conflict"),
        ("decision", 422, "invalid_semantics"),
        ("exhausted", 429, "budget_exhausted"),
    ],
)
def test_a_refused_lock_is_typed_and_records_nothing(
    evaluation_routes: EvaluationRouteWorld, setup: str, status: int, code: str
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    body = w.world.lock_body(run)
    if setup == "author":
        w.world.label_truth("dev", "supported", actor=w.principal)
    elif setup == "unappointed":
        w.world.design.authorities.appointed.discard((w.principal, REVIEWER_ROLE))
    elif setup == "unknown":
        w.world.runs.evidence = None
    elif setup == "impact":
        w.world.evidence.held.clear()
    elif setup == "revoked":
        w.world.artifacts.revoked.add(tuple(str(w.world.arms[0][n]) for n in (
            "schema_uri", "kind", "id", "version", "digest")))  # fmt: skip
    elif setup == "decision":
        body["review"]["decision"] = "abstain"
    else:
        w.provider.root = "exhausted"
    response, _, _, _ = w.command(LOCK, body, w.evaluation_id(run))
    assert response.status_code == status, response.content
    assert response_body(response)["code"] == code
    assert recorded_acts(w, run) == [(False, False)] * 3


def test_the_run_author_is_refused_by_the_shared_protocol(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """The stored run author never reaches the owner; without a stored author nobody does."""
    w = evaluation_routes
    run = w.completed_run()  # admitted by the signed caller
    w.world.design.appoint(w.principal, REVIEWER_ROLE)
    w.world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
    called: list[str] = []
    w.owner._lock = lambda *a: called.append("lock")  # type: ignore[method-assign,assignment]
    response, _, _, _ = w.command(LOCK, w.world.lock_body(run), w.evaluation_id(run))
    assert response.status_code == 403, response.content
    assert called == [] and recorded_acts(w, run) == [(False, False)] * 3
    registry = CommandRegistry(catalog())
    assert registry.stored_actor(LOCK, REALM, w.tenant, ()) is None


def test_an_exhausted_root_never_keeps_a_bad_result_relied_on(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    w.provider.root = "exhausted"
    response, _, _, _ = w.command(INVALIDATE, control_body(run), w.evaluation_id(run))
    assert response.status_code == 202, response.content
    assert recorded_acts(w, run)[0] == (False, True)


def test_a_stale_view_cannot_act_and_a_replay_acts_once(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """A lock changes the evaluation's validator, so an admission read before it is 412; the
    same command replayed answers as it first did."""
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    body = w.world.lock_body(run)
    session, signed = w.sessions["author"]
    seen = session.precondition(command_target(signed.tenant_id, INVALIDATE, identifier))
    unlocked = response_body(seen)["admission_etag"]
    first, if_match, key, _ = w.command(LOCK, body, identifier)
    assert first.status_code == 202, first.content
    replay, _, _, _ = w.command(LOCK, body, identifier, key=key, if_match=if_match)
    assert replay.status_code == 202
    assert response_body(replay)["result_refs"] == response_body(first)["result_refs"]
    stale, _, _, _ = w.command(INVALIDATE, control_body(run), identifier, if_match=unlocked)
    assert stale.status_code == 412, stale.content
    again, _, _, _ = w.command(LOCK, body, identifier)
    assert again.status_code == 409, again.content
    found = w.world.runs.run(REALM, run.run_id, tenant_id=w.tenant)
    assert found is not None
    assert [e.event for e in found.events] == ["admitted", "completed", "locked"]


def test_another_tenant_can_neither_lock_nor_invalidate(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    other = w.sessions["other"][1].principal_id
    w.world.design.appoint(other, REVIEWER_ROLE)
    for operation, body in ((LOCK, w.world.lock_body(run)), (INVALIDATE, control_body(run))):
        response, _, _, _ = w.command(
            operation, body, w.evaluation_id(run), who="other", if_match="m"
        )
        assert response.status_code == 404, response.content
        assert recorded_acts(w, run) == [(False, False)] * 3


def test_a_milestone_run_is_locked_only_by_its_whole_request(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """MP-LOCK: no fallback to a study or legacy lock, the stored protocol and role, the one
    BR-PROOF guard (503 while no role chain is connected), and the duties it reports pending
    kept on the lock: a descriptive lock is not a readiness claim."""
    w = evaluation_routes
    run, exact = milestone_run(w)
    identifier = w.evaluation_id(run)
    w.owner.milestones.role_chain = None
    absent, _, _, _ = w.command(LOCK, exact, identifier)
    assert absent.status_code == 503, absent.content
    # The stored branch is judged first: a lesser or other lock is a conflict, never a retry.
    wrong = exact | {"milestone_protocol_ref": o207_ref("MilestoneProtocolV1", "milestone-x")}
    for body in (exact["study_lock"], wrong):
        lesser, _, _, _ = w.command(LOCK, body, identifier)
        assert lesser.status_code == 409, lesser.content
    state = w.json(f"{EVALUATIONS}/{identifier}")["state"]
    assert shown_action(state, LOCK) == ("blocked", "milestone_role_chain_unavailable")
    chain = FixtureRoleChain()
    w.owner.milestones.role_chain = chain
    other = o207_ref("MilestoneProtocolV1", "milestone-x")
    for body, code in (
        (exact["study_lock"], None),
        (exact["study_lock"]["review"], None),
        (exact | {"milestone_protocol_ref": other}, "milestone_protocol_mismatch"),
        (exact | {"study_role": "resolution"}, "milestone_role_differs"),
    ):
        response, _, _, _ = w.command(LOCK, body, identifier)
        assert response.status_code == 409, response.content
        assert code is None or code in {c for _, c in error_codes(response)}
    unresolved = exact | {"milestone_readout_ref": o207_ref("MilestoneReadoutV1", "readout-x")}
    missing, _, _, _ = w.command(LOCK, unresolved, identifier)
    assert missing.status_code == 404, missing.content
    assert error_codes(missing) == {
        ("/input/milestone_readout_ref", "milestone_readout_unresolved")
    }
    assert recorded_acts(w, run) == [(False, False)] * 3
    response, _, _, _ = w.command(LOCK, exact, identifier)
    assert response.status_code == 202, response.content
    assert "descriptive_lock" in chain.phases
    served = w.json(f"{EVALUATIONS}/{identifier}")
    omissions = served["state"]["omissions"]
    assert "lock_pending:business_result_pending" in omissions
    assert "locked_without_pass:inconclusive" in omissions
    assert "milestone_readout_unavailable" in omissions
    assert served["study_readout"]["current_eligibility"] == "inconclusive"
    w.world.evidence.drop("milestone_readout", exact["milestone_readout_ref"])
    fallen = w.json(f"{EVALUATIONS}/{identifier}")
    assert "invalidated:lock_milestone_readout_not_current" in fallen["state"]["omissions"]
    assert fallen["study_readout"]["current_eligibility"] == "invalidated"
