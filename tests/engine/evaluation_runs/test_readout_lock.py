"""SP-LOCK: one independent, appointed review of the exact trusted readout locks it (ADR-254).
Every refusal records nothing; a lock never changes a metric, a missing duty or an eligibility."""

from __future__ import annotations

import copy
import dataclasses
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from engine.evaluation_design import digest_of, stated_groups
from engine.evaluation_runs import (
    LockRequest,
    Observation,
    RunRefusal,
    check_branch,
    lock_omissions,
)
from engine.evaluation_runs.locking import metric_problems
from tests.support.evaluation_design import (
    AUTHOR,
    LABELER,
    REALM,
    binomial_protocol,
    ext_ref,
    fixture_protocol,
    http_protocol,
    one_unit_protocol,
    plain_ref,
    sharing,
    study_fixtures,
)
from tests.support.evaluation_runs import (
    ARM_AUTHOR,
    EVALUATOR,
    REVIEWER,
    REVIEWER_ROLE,
    RunWorld,
    run_world,
)

LOCK_MEMBERS = {"locked", "locked_by", "locked_at", "lock_review_ref"}


def _refused(world: RunWorld, call: Any, kind: str, code: str, pointer: str | None = None) -> None:
    """``call`` is refused exactly so, and no run of the tenant changed."""
    before = world.runs.runs(REALM, tenant_id=world.design.tenant)
    with pytest.raises(RunRefusal) as caught:
        call()
    found = caught.value
    assert (found.kind, found.code) == (kind, code), found
    if pointer is not None:
        assert found.pointer == pointer
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == before


@pytest.mark.parametrize("study", ["A", "B"])
def test_the_exact_lock_of_both_studies(study: str) -> None:
    """The pinned oracle of studies A and B: the same readout identity, locked by a recorded
    ``ReviewInput``, its metrics and ``inconclusive`` eligibility exactly as produced."""
    world = run_world(study)
    run = world.reviewed()
    produced = run.outcomes[0].readout
    assert produced is not None
    state, outcome = world.lock(run)
    locked = outcome.lock.readout
    expected = next(s for s in study_fixtures()["studies"] if s["id"] == study)["readout"][
        "study_readout"
    ]
    before, after = produced.document()["document"], locked.document()["document"]
    assert {k for k in after if after[k] != before[k]} == LOCK_MEMBERS
    assert after["locked"] is expected["locked"] is True
    assert after["current_eligibility"] == expected["current_eligibility"] == "inconclusive"
    review = after["lock_review_ref"]
    for member in ("schema_uri", "kind", "version"):
        assert review[member] == expected["lock_review_ref"][member]
    assert review == outcome.lock.review.ref
    assert outcome.lock.review.document() == world.review_body(run)
    assert after["locked_by"] == REVIEWER
    assert (locked.ref["id"], locked.ref["version"]) == (produced.ref["id"], "2")
    assert locked.ref["digest"] == digest_of("StudyReadout", locked.ref["id"], "2", after)
    assert outcome.readout == produced and outcome.binding == run.outcomes[0].binding
    assert "locked_without_pass:inconclusive" in lock_omissions(outcome)
    event = state.events[-1]
    assert (event.event, event.actor_id, event.evaluation_id) == (
        "locked", REVIEWER, outcome.binding.ref["id"],
    )  # fmt: skip
    # Only this arm's evaluation is locked.
    assert [o.lock is None for o in state.outcomes] == [False, True, True]
    document, reasons = world.current(run)
    assert document["locked"] is True and document["current_eligibility"] == "inconclusive"
    assert not [r for r in reasons if r.startswith("invalidated")]


def test_a_legacy_review_never_locks_a_protocol_run(world: RunWorld) -> None:
    """Fixture negative ``legacy-lock-protocol-run``; half a protocol lock is refused too."""
    run = world.reviewed()
    code = "study_protocol_lock_required"
    _refused(world, lambda: world.lock(run, world.review_body(run)), "conflict", code)
    for member in ("study_protocol_ref", "study_readout_ref"):
        _refused(world, lambda m=member: world.lock(run, **{m: None}), "conflict", code)


def test_another_protocol_never_locks(world: RunWorld) -> None:
    """Fixture negative ``changed-lock-protocol``."""
    run = world.reviewed()
    other = plain_ref(world.design.protocol(fixture_protocol("B", world.refs)).head.ref)
    _refused(world, lambda: world.lock(run, study_protocol_ref=other), "conflict",
             "study_protocol_mismatch", "/study_protocol_ref")  # fmt: skip
    digest = world.lock_body(run)["study_protocol_ref"] | {"digest": "b" * 64}
    _refused(world, lambda: world.lock(run, study_protocol_ref=digest), "conflict",
             "study_protocol_mismatch")  # fmt: skip


def test_the_readout_is_the_exact_trusted_one(world: RunWorld) -> None:
    run = world.reviewed()
    exact = world.lock_body(run)["study_readout_ref"]
    for member, value in (("digest", "c" * 64), ("version", "2"), ("id", "readout-x")):
        _refused(world, lambda m=member, v=value: world.lock(run, study_readout_ref=exact | {m: v}),
                 "absent", "study_readout_unresolved", "/study_readout_ref")  # fmt: skip
    sibling = plain_ref(run.outcomes[1].readout.ref)  # type: ignore[union-attr]
    _refused(world, lambda: world.lock(run, study_readout_ref=sibling), "conflict",
             "study_readout_mismatch")  # fmt: skip
    for cited in ([], [sibling], [exact, exact]):
        _refused(world, lambda c=cited: world.lock(run, readout_refs=c), "conflict",
                 "readout_not_evaluation", "/readout_refs")  # fmt: skip


def test_the_candidate_and_rubric_are_the_stored_ones(world: RunWorld) -> None:
    run = world.reviewed()
    sibling = plain_ref(run.outcomes[1].binding.ref)
    _refused(world, lambda: world.lock(run, candidate_ref=sibling), "conflict",
             "candidate_not_evaluation", "/candidate_ref")  # fmt: skip
    _refused(world, lambda: world.lock(run, rubric_ref=ext_ref("LabelRubric", "rubric-x")),
             "conflict", "rubric_differs", "/rubric_ref")  # fmt: skip


@pytest.mark.parametrize("decision", ["reject", "abstain", "request_changes"])
def test_only_an_approval_locks(world: RunWorld, decision: str) -> None:
    run = world.reviewed()
    _refused(world, lambda: world.lock(run, decision=decision), "invalid",
             "review_does_not_lock", "/decision")  # fmt: skip


@pytest.mark.parametrize("actor", [EVALUATOR, AUTHOR, LABELER, ARM_AUTHOR])
def test_no_author_of_what_is_reviewed_locks_it(world: RunWorld, actor: str) -> None:
    """The run, charter, protocol, label and arm authors, appointed or not."""
    run = world.reviewed()
    world.design.appoint(actor, REVIEWER_ROLE)
    _refused(world, lambda: world.lock(run, actor=actor), "forbidden", "reviewer_not_independent")


def test_each_recorded_authorship_bars_alone() -> None:
    """Charter (any version), study protocol, metric policy and adjudication each bar the one
    principal who holds only that authorship."""
    for role in ("charter", "charter_revision", "protocol", "metric", "adjudication"):
        world = run_world("A")
        person = f"principal-only-{role}"
        if role in ("charter", "charter_revision"):
            first = person if role == "charter" else AUTHOR
            charter = world.charter(actor=first)
            second = person if role == "charter_revision" else AUTHOR
            charter = _revised(world, charter, second, task_kind="revised_fixture")
            world.label_truth("u1", "supported")
            world.label_truth("u2", "contradicted")
            run = world.produce(world.admit(charter))
            world.design.appoint(REVIEWER, REVIEWER_ROLE)
            world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
        else:
            run = world.reviewed()
        if role in ("protocol", "metric"):
            assert world.protocol is not None
            cited = world.protocol.head.ref if role == "protocol" else world.design.refs["metric"]
            _authored_by(world, str(cited["id"]), person)
        if role == "adjudication":
            _adjudicated_by(world, person)
        world.design.appoint(person, REVIEWER_ROLE)
        _refused(world, lambda w=world, r=run, p=person: w.lock(r, actor=p), "forbidden",
                 "reviewer_not_independent")  # fmt: skip
        world.lock(run)


def _revised(world: RunWorld, charter: Any, actor: str, **changes: Any) -> Any:
    return world.runs.revise_charter(
        REALM, charter.charter_id, world.charter_body(**changes), expected=charter.head.ref,
        tenant_id=world.design.tenant, actor=actor, command_id=world.design.command(),
        operation_id="sem_c07_12", now=world.design.tick(),
    )  # fmt: skip


def _authored_by(world: RunWorld, record_id: str, person: str) -> None:
    """The stored record as if ``person`` had authored it (the design registry has no other act
    that separates the policy's author from the frame's)."""
    designs = world.design.designs
    key = (REALM, world.design.tenant, record_id)
    state = designs._records[key]
    versions = tuple(dataclasses.replace(v, author_id=person) for v in state.versions)
    designs._records[key] = dataclasses.replace(state, versions=versions)


def _adjudicated_by(world: RunWorld, person: str) -> None:
    designs = world.design.designs
    label = designs.labels_on(
        REALM, world.design.tenant, world.design.opportunity_ref(world.frame, "u1")["id"]
    )[0]
    key = (REALM, world.design.tenant, label.record_id)
    state = designs._records[key]
    decisions = (*state.decisions, {"actor_id": person, "at": world.design.tick().isoformat()})
    designs._records[key] = dataclasses.replace(state, decisions=decisions)


def test_the_reviewer_is_appointed_now(world: RunWorld) -> None:
    run = world.reviewed()
    stranger = "principal-stranger"
    _refused(world, lambda: world.lock(run, actor=stranger), "forbidden", "reviewer_not_appointed")
    world.design.appoint(stranger, "labeler")  # another role appoints nobody to this one
    _refused(world, lambda: world.lock(run, actor=stranger), "forbidden", "reviewer_not_appointed")
    world.design.authorities.unknown = True
    _refused(world, lambda: world.lock(run), "unavailable", "reviewer_authority_unknown")


def test_unknown_arm_authorship_is_unavailable(world: RunWorld) -> None:
    run = world.reviewed()
    world.artifacts.arms_unknown = True
    _refused(world, lambda: world.lock(run), "unavailable",
             f"arm_identity_unknown:{world.arms[0]['id']}")  # fmt: skip


def test_the_impact_and_every_obligation_resolve(world: RunWorld) -> None:
    run = world.reviewed()
    other = ext_ref("ImpactAssessment", "impact-2")
    _refused(world, lambda: world.lock(run, impact_ref=other), "absent", "impact_unresolved",
             "/impact_ref")  # fmt: skip
    owed = world.evidence.hold("obligation", ext_ref("Obligation", "owed-1"))
    # A ref held in another role is not this role's, and one bad item refuses the whole list.
    held_elsewhere = ext_ref("ImpactAssessment", "impact-1")
    _refused(world, lambda: world.lock(run, remaining_obligation_refs=[owed, held_elsewhere]),
             "absent", "obligation_unresolved", "/remaining_obligation_refs/1")  # fmt: skip
    bare = {k: owed[k] for k in ("schema_uri", "kind", "id")}
    _refused(world, lambda: world.lock(run, remaining_obligation_refs=[bare]), "invalid",
             "unversioned_ref", "/remaining_obligation_refs/0")  # fmt: skip
    world.evidence.unknown = True
    _refused(world, lambda: world.lock(run), "unavailable", "impact_authority_unknown")
    world.evidence.unknown = False
    world.runs.evidence = None
    _refused(world, lambda: world.lock(run), "unavailable", "impact_authority_unknown")
    world.runs.evidence = world.evidence
    _, outcome = world.lock(run, remaining_obligation_refs=[owed])
    (named,) = [o for o in lock_omissions(outcome) if o.startswith("remaining_obligation:")]
    assert named.startswith("remaining_obligation:Obligation:owed-1@1#")


def test_scope_state_and_root(world: RunWorld) -> None:
    run = world.reviewed()
    _refused(world, lambda: world.lock(run, tenant="tenant-other"), "absent", "evaluation_absent")
    _refused(world, lambda: world.lock(run, root="root-other"), "invalid",
             "budget_root_not_admitted")  # fmt: skip
    world.lock(run)
    _refused(world, lambda: world.lock(run), "conflict", "evaluation_already_locked")
    world.invalidate(run, index=1)
    _refused(world, lambda: world.lock(run, index=1), "conflict", "evaluation_invalidated")


def test_a_superseded_charter_is_not_locked(world: RunWorld) -> None:
    """A changed role scope: the charter's newer version names another reviewer role."""
    run = world.reviewed()
    charter = world.runs.charter(REALM, run.charter_ref["id"], tenant_id=world.design.tenant)
    assert charter is not None
    _revised(world, charter, AUTHOR, reviewer_role="another_role")
    _refused(world, lambda: world.lock(run), "conflict", "charter_superseded")


def test_an_evaluation_no_longer_current_is_not_locked(world: RunWorld) -> None:
    run = world.reviewed()
    world.artifacts.revoked.add(tuple(str(world.arms[1][n]) for n in (
        "schema_uri", "kind", "id", "version", "digest")))  # fmt: skip
    _refused(world, lambda: world.lock(run), "conflict",
             "readout_not_current:invalidated:artifact_not_current:/arm_refs/1")  # fmt: skip
    world.artifacts.unknown |= world.artifacts.revoked
    _refused(world, lambda: world.lock(run), "unavailable", "artifact_authority_unknown")


def _problems(document: Any) -> list[str]:
    """The structural problems of a readout whose frame links nothing its rows do not state."""
    return metric_problems(document, stated_groups(document["protocol"]))


def _tamper(world: RunWorld, run: Any, rehash: bool, change: Any) -> Any:
    """The run stored with its first readout body changed (and, ``rehash``, its digest too)."""
    key = (REALM, world.design.tenant, run.run_id)
    stored = copy.deepcopy(world.runs._runs[key])
    outcome = stored.outcomes[0]
    body = copy.deepcopy(dict(outcome.readout.body))  # type: ignore[union-attr]
    change(body["document"])
    ref = dict(outcome.readout.ref)  # type: ignore[union-attr]
    if rehash:
        ref["digest"] = digest_of("StudyReadout", ref["id"], ref["version"], body["document"])
    readout = dataclasses.replace(outcome.readout, ref=ref, body=body)  # type: ignore[type-var]
    held = dataclasses.replace(outcome, readout=readout)
    state = dataclasses.replace(stored, outcomes=(held, *stored.outcomes[1:]))
    world.runs._runs[key] = state
    return state


def test_a_changed_readout_or_protocol_body_never_locks() -> None:
    def metric(document: Any) -> None:
        document["metrics"][0]["weighted_numerator"] = 11

    def threshold(document: Any) -> None:
        document["protocol"]["interval_plans"][0]["minimum_independent_groups"] = 1

    def frame(document: Any) -> None:
        document["frame_ref"]["digest"] = "d" * 64

    def role(document: Any) -> None:
        document["metrics"][0]["analytic_role"] = "development"

    for change, rehash, code in (
        (metric, False, "readout_body_differs"),
        (threshold, True, "protocol_body_differs"),
        (frame, True, "readout_mismatch:frame_ref"),
        (role, True, "readout_not_frozen:analytic_role:accuracy"),
    ):
        world = run_world("A")
        run = _tamper(world, world.reviewed(), rehash, change)
        _refused(world, lambda w=world, r=run: w.lock(r), "conflict", code)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"estimand_id": "other"}, "estimands"),
        ({"sampling_design_id": "other"}, "sampling_design_id:accuracy"),
        ({"estimator": "complete_case_ratio"}, "estimator:accuracy"),
        ({"opportunity_ids": ["u1", "dev"]}, "opportunity_ids:accuracy"),
        ({"opportunity_ids": ["u1", "u1"]}, "opportunity_ids:accuracy"),
        ({"interval_plan_index": 9}, "interval_plan_index:accuracy"),
        ({"unknown_outcome_ids": ["u1"]}, "unknown_outcome_ids:accuracy"),
        ({"unknown_outcome_ids": ["dev"], "estimate": None}, "opportunity_ids:accuracy"),
        ({"reason_codes": ["none"]}, "disposition:accuracy"),
        ({"disposition": "eligible_scoped"}, "disposition:accuracy"),
    ],
)
def test_metrics_implement_their_frozen_estimands(
    world: RunWorld, change: dict[str, Any], problem: str
) -> None:
    readout = world.completed().outcomes[0].readout
    assert readout is not None
    document = readout.document()["document"]
    assert _problems(document) == []
    document["metrics"][0] |= change
    assert problem in _problems(document)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"opportunity_ids": ["u1"]}, "opportunity_ids"),
        ({"unknown_outcome_ids": ["u1"], "estimate": None}, "unknown_outcome_ids"),
        ({"independent_group_count": 500}, "independent_group_count"),
        ({"weighted_denominator": 999}, "weighted_denominator"),
        ({"weighted_denominator": None}, "weighted_denominator"),
        ({"estimate": None}, "estimate"),
        ({"estimate": 0.99}, "identification"),
        ({"identification_upper": None}, "identification"),
        ({"identification_lower": 0.5}, "identification"),
        ({"confidence_lower": 0.9, "confidence_upper": 1.0}, "confidence"),
    ],
)
def test_a_metric_that_departs_from_the_stored_rows_never_locks(
    world: RunWorld, change: dict[str, Any], problem: str
) -> None:
    """What the stored rows settle without the metric owner's arithmetic (ADR-256 §6)."""
    run = _tamper(world, world.reviewed(), True, lambda d: d["metrics"][0].update(change))
    _refused(world, lambda: world.lock(run), "conflict", f"readout_not_frozen:{problem}:accuracy")


def test_a_bound_over_linked_rows_never_locks_even_with_the_right_count() -> None:
    """u1 and u2 are copies and the readout says one group; only its bound is forged."""

    def protocol(refs: Any) -> Any:
        body = sharing(one_unit_protocol(refs), "copy_cluster_id", "u1", "u2")
        body["interval_plans"][0]["minimum_independent_groups"] = 1
        return body

    world = run_world("A", protocol=protocol)
    run = world.reviewed({"u1": "supported", "u2": "supported"})
    forged = {"confidence_lower": Decimal("0.5"), "confidence_upper": 1}
    run = _tamper(world, run, True, lambda d: d["metrics"][0].update(forged))
    metric = run.outcomes[0].readout.document()["document"]["metrics"][0]
    assert metric["independent_group_count"] == 1
    _refused(
        world, lambda: world.lock(run), "conflict", "readout_not_frozen:confidence:accuracy"
    )


def test_what_a_lock_trusts_from_the_metric_owner(world: RunWorld) -> None:
    """A numerator that disagrees with its own estimate still locks: the lock recomputes no
    metric (ADR-256 §6; the durable store owes the recomputation, D-EVAL02A-1)."""
    run = _tamper(
        world, world.reviewed(), True, lambda d: d["metrics"][0].update(weighted_numerator=11)
    )
    world.lock(run)


@pytest.mark.parametrize("outcomes", [
    {"u1": "supported", "u2": "contradicted"}, {"u1": "supported", "u2": "uncertain"}, {},
])  # fmt: skip
@pytest.mark.parametrize("coding", ["correct_is_one", "material_error_is_one", "useful_is_one"])
@pytest.mark.parametrize("silent", [(), ("u1",), ("u1", "u2")])
def test_every_readout_the_metric_owner_makes_is_lockable(
    outcomes: dict[str, str], coding: str, silent: tuple[str, ...]
) -> None:
    """The row checks accept whatever ``compute_metric`` produced: a released-only coding counts
    exactly the released rows, unknowns keep the estimate open, nothing released is undefined."""

    def protocol(refs: Any) -> Any:
        body = http_protocol(refs)
        body["estimands"][0]["outcome_coding"] = coding
        return body

    world = run_world("A", protocol=protocol)
    for arm in world.arms:
        for opportunity in silent:
            world.observations.reports[(arm["id"], opportunity)] = Observation("abstained")
    for opportunity, verdict in outcomes.items():
        world.label_truth(opportunity, verdict)
    run = world.produce(world.admit(world.charter()))
    world.design.appoint(REVIEWER, REVIEWER_ROLE)
    world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
    document = run.outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    assert _problems(document) == []
    world.lock(run)


def test_an_unread_look_is_a_problem(world: RunWorld) -> None:
    document = world.completed().outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    document["look_id"] = "look-x"
    assert _problems(document) == ["look_id"]


def test_an_eligible_descriptive_role_is_a_problem(world: RunWorld) -> None:
    document = world.completed().outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    protocol = document["protocol"]
    for holder in (document["metrics"][0], protocol["estimands"][0], *protocol["opportunities"]):
        holder["analytic_role"] = "development"
    document["metrics"][0] |= {"disposition": "eligible_scoped", "reason_codes": ["none"]}
    assert "analytic_role:accuracy" in _problems(document)


def test_a_run_with_no_protocol_takes_only_a_legacy_review() -> None:
    world = run_world(None)
    run = world.reviewed()
    ref = ext_ref("StudyProtocolV1", "protocol-x")
    body = {"review": world.review_body(run), "study_protocol_ref": ref, "study_readout_ref": ref}
    _refused(world, lambda: world.lock(run, body), "conflict", "study_protocol_not_charter")
    _refused(world, lambda: world.lock(run, world.review_body(run, readout_refs=[ref])),
             "conflict", "readout_not_evaluation")  # fmt: skip
    _, outcome = world.lock(run, world.review_body(run))
    assert outcome.lock.readout is None and outcome.head_readout is None
    assert lock_omissions(outcome) == ["locked_without_pass:legacy_descriptive"]


def test_an_unbound_run_takes_no_milestone_member(world: RunWorld) -> None:
    run = world.reviewed()
    ref = ext_ref("MilestoneProtocolV1", "milestone-x")
    for member, value in (("milestone_protocol_ref", ref), ("milestone_readout_ref", ref),
                          ("study_role", "draft")):  # fmt: skip
        body = world.lock_body(run) | {member: value}
        _refused(world, lambda b=body: world.lock(run, b), "conflict",
                 "milestone_protocol_required")  # fmt: skip


def test_a_milestone_run_takes_the_whole_milestone_request(world: RunWorld) -> None:
    """The stored charter and run, as bound to a milestone, name each part a request lacks or
    states differently (the mounted branch is in the route tests)."""
    run = world.reviewed()
    ref = ext_ref("MilestoneProtocolV1", "milestone-x")
    charter = world.charter_body(milestone_protocol_ref=ref)
    body = dict(run.request.body) | {"milestone_role": "draft"}
    bound = dataclasses.replace(run, request=dataclasses.replace(run.request, body=body))
    exact = world.lock_body(run) | {
        "milestone_protocol_ref": ref, "milestone_readout_ref": ref, "study_role": "draft",
    }  # fmt: skip
    check_branch(LockRequest(**exact), charter, bound)
    for changes, code in (
        ({"milestone_protocol_ref": None}, "milestone_lock_required"),
        ({"milestone_readout_ref": None}, "milestone_lock_required"),
        ({"study_role": None}, "milestone_lock_required"),
        ({"milestone_protocol_ref": ref | {"version": "2"}}, "milestone_protocol_mismatch"),
        ({"study_role": "resolution"}, "milestone_role_differs"),
        ({"study_protocol_ref": None}, "study_protocol_lock_required"),
    ):
        request = LockRequest(**(exact | changes))
        _refused(world, lambda q=request: check_branch(q, charter, bound), "conflict", code)


def test_a_locked_eligible_readout_is_not_promoted_without_a_defined_expiry() -> None:
    """The fixture predicate defines no expiry: the readout is served ``inconclusive`` with the
    reason, locked or not, and the stored versions keep what was computed."""
    world = run_world("A", protocol=lambda refs: binomial_protocol(http_protocol(refs)))
    run = world.reviewed({"u1": "supported", "u2": "supported"})
    reason = "promotion_blocked:expires_after_seconds_undefined"
    assert world.current(run)[0]["current_eligibility"] == "inconclusive"
    _, outcome = world.lock(run)
    document, reasons = world.current(run)
    assert document["current_eligibility"] == "inconclusive" and reason in reasons
    stored = outcome.lock.readout.document()["document"]
    assert stored["current_eligibility"] == "eligible_scoped"


def test_a_defined_expiry_ends_eligibility_at_its_instant() -> None:
    world = run_world(
        "A", protocol=lambda refs: binomial_protocol(http_protocol(refs)), promotion_expires=60
    )
    run = world.reviewed({"u1": "supported", "u2": "supported"})
    produced = run.outcomes[0].binding.at
    just_before = produced + timedelta(seconds=60) - timedelta(microseconds=1)
    assert world.current(run, at=just_before)[0]["current_eligibility"] == "eligible_scoped"
    document, reasons = world.current(run, at=produced + timedelta(seconds=60))
    assert document["current_eligibility"] == "invalidated"
    assert "invalidated:promotion_expired" in reasons


def test_the_lock_request_and_records_are_private_copies(world: RunWorld) -> None:
    run = world.reviewed()
    body = world.lock_body(run)
    state, outcome = world.lock(run, body)
    body["review"]["impact_ref"]["id"] = "changed"
    outcome.lock.readout.body["document"]["locked"] = False
    found = world.runs.evaluation(REALM, outcome.binding.ref["id"], tenant_id=world.design.tenant)
    assert found is not None and found[1].lock is not None and found[1].lock.readout is not None
    assert found[1].lock.review.body["impact_ref"]["id"] == "impact-1"
    assert found[1].lock.readout.body["document"]["locked"] is True
    assert state.run_id == run.run_id
