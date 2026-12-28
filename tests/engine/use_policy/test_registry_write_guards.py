"""Registry write guards: delegation, self-review, exception resolution, transition clock, and
each lifecycle-transition guard.

A collector cannot widen admission through a delegation, and a decision-recording role is never
delegated to an actor that holds no appointment; other delegates keep their ordinary internal
research authority. A decision is never reviewed by its assessor or by whoever records it. An
exception opens pending, and closes as resolved only by naming a decision recorded after it whose
scope covers it. A transition is recorded at the recording clock itself. Every refused write
leaves no state. These are provisional readings under operator decision B10. See ADR-108 §3, §4
§6 and §7, and ADR-012 §2.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from engine.use_policy import (
    AuthorityError,
    Delegation,
    Evaluation,
    HistoryError,
    RecordVersion,
    evaluate_use,
)
from tests.support.use_policy import (
    APPOINTMENTS,
    DAY,
    FP_ID,
    FP_R2,
    FP_R3,
    LIFECYCLE_PATH,
    R1,
    R2,
    R3,
    T0,
    T1,
    World,
    decision_json,
    field_policy_json,
    kv,
    new_registry,
    ref,
    resource_json,
    scope_json,
    transition_json,
)

INTERNAL = {"act": "derive", "purpose": "research", "channels": ["internal_research"]}


def _delegation(delegate: str, *, role: str = "source_assessor", **kw: Any) -> Delegation:
    values: dict[str, Any] = {
        "ref": ref("DEL-1"), "supersedes": None, "delegator": "assessor", "delegate": delegate,
        "role": role, "acts": frozenset({"derive"}), "purposes": frozenset({"research"}),
        "rationale": "ordinary research", "granted_at": T0, "review_by": T0 + 2 * DAY,
    }  # fmt: skip
    values.update(kw)
    return Delegation(**values)


def _state(world: World, kind: str, object_id: str) -> tuple[int, tuple[Any, ...]]:
    return world.registry.epoch, world.registry.history(kind, object_id)


# -- delegation (finding E1-01-r2-009; operator readings O4/O5, B30) ----------------------


@pytest.mark.parametrize(
    "delegate",
    [pytest.param("collector", id="collector"), pytest.param("mallory", id="unappointed")],
)
def test_a_decision_role_is_never_delegated_to_a_collector_or_unappointed_actor(
    policy_world: World, delegate: str
) -> None:
    """The delegation is refused, and the delegate's internal-research decision on R1 (proposed
    by ``agent``) is refused too: nothing is recorded (audit probe P1 round 2; Phase-4 probe)."""
    before = _state(policy_world, "delegation", "DEL-1")
    with pytest.raises(AuthorityError, match="delegate"):
        policy_world.registry.record_delegation(_delegation(delegate), now=T0)
    assert _state(policy_world, "delegation", "DEL-1") == before
    with pytest.raises(AuthorityError):
        policy_world.decide("DX", [R1], [FP_ID], actor=delegate, assessor=delegate,
                            activate=False, **INTERNAL)  # fmt: skip
    assert policy_world.registry.history("decision", "DX") == ()


@pytest.mark.parametrize(
    "delegate", [pytest.param("researcher", id="researcher"), pytest.param("agent", id="agent")]
)
def test_other_delegates_keep_internal_decision_authority(
    policy_world: World, delegate: str
) -> None:
    """A researcher or discovery-agent delegate still records an internal decision within its
    delegation, on a resource it did not propose (ADR-012 §2; the O4 default keeps F1's
    delegated source-assessor agent)."""
    policy_world.registry.record_resource(resource_json("R9"), actor="assessor", now=T0)
    policy_world.registry.record_field_policy(
        field_policy_json("FP-9", [ref("R9")], ["PERMIT_NUM"]), actor="assessor", now=T0
    )
    policy_world.registry.record_delegation(_delegation(delegate), now=T0)
    policy_world.decide("DX", [ref("R9")], [ref("FP-9")], actor=delegate, assessor=delegate,
                        activate=False, **INTERNAL)  # fmt: skip
    assert len(policy_world.registry.history("decision", "DX")) == 1


def test_a_narrowing_role_may_still_be_delegated_to_a_collector(policy_world: World) -> None:
    """Only decision-recording roles are barred: a collector may hold a delegated suspension
    role, which can only narrow."""
    policy_world.registry.record_delegation(
        _delegation("collector", role="policy_evaluator", delegator="evaluator"), now=T0
    )
    assert len(policy_world.registry.history("delegation", "DEL-1")) == 1


@pytest.mark.planted_registry_state
def test_a_collector_delegation_already_in_state_records_no_decision(policy_world: World) -> None:
    """Defence in depth: a decision-recording delegation to a collector that is already in the
    registry state (one recorded before this rule, as a durable store could load it) still
    records no decision. Seam: the registry's private state, written directly in this test."""
    held = _delegation("collector")
    policy_world.registry._s.delegations[held.ref] = held
    policy_world.registry._s.current_delegation[held.ref.id] = held.ref
    before = _state(policy_world, "decision", "DX")
    with pytest.raises(AuthorityError, match="collector"):
        policy_world.decide("DX", [R3], [FP_R3], actor="collector", assessor="collector",
                            activate=False, **INTERNAL)  # fmt: skip
    assert _state(policy_world, "decision", "DX") == before


# -- no self-review (finding E1-01-005, first half) ---------------------------------------


@pytest.mark.parametrize(
    ("assessor", "reviewer", "actor"),
    [
        pytest.param("assessor", "assessor", "operator", id="reviewer-is-the-assessor"),
        pytest.param("assessor", "operator", "operator", id="reviewer-is-the-recorder"),
    ],
)
def test_a_decision_is_never_reviewed_by_its_assessor_or_recorder(
    policy_world: World, assessor: str, reviewer: str, actor: str
) -> None:
    """A known reviewer equal to the assessor or to the recording actor is refused (audit probe
    P3); nothing is recorded."""
    value = decision_json("DX", scope_json([R1], [FP_ID]), assessor=assessor)
    value["reviewer"] = kv(reviewer)
    before = _state(policy_world, "decision", "DX")
    with pytest.raises(AuthorityError, match="review"):
        policy_world.registry.record_decision(value, actor=actor, purpose_class="general", now=T0)
    assert _state(policy_world, "decision", "DX") == before
    value["reviewer"] = kv("reviewer")
    policy_world.registry.record_decision(value, actor=actor, purpose_class="general", now=T0)


# -- exception resolution (finding E1-01-r2-007) ------------------------------------------


def _case(state: str = "open", resolution: RecordVersion | None = None) -> dict[str, Any]:
    return {
        "id": "X1", "scope": scope_json([R1], [FP_ID]), "state": state, "question": "q",
        "evidence_refs": [], "blocked_operation": "serve", "narrower_route": "internal",
        "owner": "assessor", "required_decider": "operator", "review_by": "2030-02-01T00:00:00Z",
        "resolution_decision_ref": None if resolution is None else resolution.to_json(),
    }  # fmt: skip


def test_a_first_exception_version_must_be_pending(policy_world: World) -> None:
    """An exception cannot be recorded as already resolved, even naming a recorded covering
    decision (audit probe Q17); nothing is recorded."""
    policy_world.decide()
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="pending"):
        policy_world.registry.record_exception(
            _case("resolved", ref("D1")), actor="collector", now=T0
        )
    assert _state(policy_world, "exception", "X1") == before


def _resolving(world: World, name: str) -> RecordVersion:
    """Record, after the open exception, a decision that is not a covering resolution."""
    match name:
        case "unrelated-resource":  # audit probe P5
            world.decide("DR3", [R3], [FP_R3])
            return ref("DR3")
        case "another-purpose":
            world.decide("DP", purpose="audit-sync")
            return ref("DP")
        case "another-act":
            world.decide("DA", act="download")
            return ref("DA")
        case "partial-scope":  # covers R2 only, not R1
            world.decide("DR2", [R2], [FP_R2])
            return ref("DR2")
    raise AssertionError(name)


@pytest.mark.parametrize(
    "name", ["unrelated-resource", "another-purpose", "another-act", "partial-scope"]
)
def test_a_resolution_must_name_a_covering_decision(policy_world: World, name: str) -> None:
    """The resolution's decision must cover every resource version of the exception's scope,
    with the same act and purpose; nothing is recorded otherwise."""
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    decision = _resolving(policy_world, name)
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="cover"):
        policy_world.registry.record_exception(
            _case("resolved", decision), actor="assessor", now=T0
        )
    assert _state(policy_world, "exception", "X1") == before


def test_a_resolution_must_name_a_recorded_decision(policy_world: World) -> None:
    """A resolution naming no recorded decision is refused and leaves no state."""
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="recorded"):
        policy_world.registry.record_exception(
            _case("resolved", ref("D-none")), actor="assessor", now=T0
        )
    assert _state(policy_world, "exception", "X1") == before


@pytest.mark.parametrize("state", ["retired", "superseded", "proposed", "expired"])
def test_a_resolution_must_name_a_current_effective_decision(
    policy_world: World, state: str
) -> None:
    """A covering decision recorded after the exception resolves it only while it is effective,
    not superseded and unexpired; nothing is recorded otherwise."""
    policy_world.decide()
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    now = T0
    if state == "superseded":
        policy_world.decide("D1", version="2", supersedes=ref("D1"))
        policy_world.decide("D1", version="3", supersedes=ref("D1", "2"))
        named = ref("D1", "2")
    elif state == "expired":
        policy_world.decide("D7", review_by=T0 + DAY, activate=False)
        named, now = ref("D7"), T0 + 2 * DAY
    else:
        policy_world.decide("D7", record_state=state, activate=False)
        named = ref("D7")
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="effective"):
        policy_world.registry.record_exception(_case("resolved", named), actor="assessor", now=now)
    assert _state(policy_world, "exception", "X1") == before


def test_a_resolution_must_be_recorded_after_the_exception(policy_world: World) -> None:
    """A covering decision recorded before the exception opened (at the same timestamp) does not
    resolve it: registry order, not the clock, decides."""
    policy_world.decide()
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="after"):
        policy_world.registry.record_exception(
            _case("resolved", ref("D1")), actor="assessor", now=T0
        )
    assert _state(policy_world, "exception", "X1") == before


def test_a_resolution_counts_from_the_original_open_not_a_later_version(
    policy_world: World,
) -> None:
    """A covering decision recorded after the exception opened but before a later ``narrowed``
    version still resolves it: the exception's open point is its first version's write, never
    moved by a later pending version."""
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    policy_world.decide()
    policy_world.registry.record_exception(_case("narrowed"), actor="assessor", now=T0)
    policy_world.registry.record_exception(_case("resolved", ref("D1")), actor="assessor", now=T0)
    states = [case.state for case in policy_world.registry.history("exception", "X1")]
    assert states == ["open", "narrowed", "resolved"]


@pytest.mark.parametrize("state", ["open", "narrowed"])
def test_a_first_pending_version_naming_a_resolution_is_refused(
    policy_world: World, state: str
) -> None:
    """A first (pending) version naming a covering decision is refused: no decision can have
    been recorded after an exception that is only now opening (the open point of a first version
    is the write it would commit); nothing is recorded."""
    policy_world.decide()
    before = _state(policy_world, "exception", "X1")
    with pytest.raises(HistoryError, match="after"):
        policy_world.registry.record_exception(_case(state, ref("D1")), actor="collector", now=T0)
    assert _state(policy_world, "exception", "X1") == before


def test_a_covering_superseding_decision_resolves_and_lifts_the_denial(policy_world: World) -> None:
    """A covering decision recorded after the exception resolves it, and the open-exception
    review lifts."""
    policy_world.decide()
    policy_world.entitle()
    policy_world.registry.record_exception(_case(), actor="collector", now=T0)
    pending = _evaluate(policy_world)
    assert (pending.result, pending.to_json()["reason_codes"]) == ("needs_review",
                                                                    ["open_exception"])  # fmt: skip
    policy_world.decide("D1", version="2", supersedes=ref("D1"))
    policy_world.registry.record_exception(
        _case("resolved", ref("D1", "2")), actor="assessor", now=T0
    )
    assert _evaluate(policy_world).result == "permit"


def _evaluate(world: World) -> Evaluation:
    outcome = evaluate_use(world.request(), world.registry, world.control, T1)
    assert isinstance(outcome, Evaluation), outcome
    return outcome


# -- the transition clock (finding E1-01-r2-008; operator reading O3, B29) ----------------


def test_a_transition_is_recorded_at_the_recording_clock(policy_world: World) -> None:
    """A transition stamped T0 but recorded at T0+30d is refused (audit probe P8); one stamped
    with the recording time is accepted."""
    later = T0 + 30 * DAY
    step = transition_json(R1, "discovered", "provenance_checked", "assessor", "source_assessor",
                           T0)  # fmt: skip
    before = _state(policy_world, "transitions", "R1")
    with pytest.raises(HistoryError, match="recording time"):
        policy_world.registry.record_transition(step, now=later)
    assert _state(policy_world, "transitions", "R1") == before
    exact = transition_json(R1, "discovered", "provenance_checked", "assessor", "source_assessor",
                            later)  # fmt: skip
    policy_world.registry.record_transition(exact, now=later)
    assert policy_world.registry.snapshot().lifecycle[R1] == "provenance_checked"


def test_a_first_transition_never_predates_its_resource(policy_world: World) -> None:
    """Even stamped with the recording clock, a transition earlier than the resource's own
    recording is refused."""
    policy_world.registry.record_resource(resource_json("R9"), actor="assessor", now=T1)
    early = transition_json(ref("R9"), "discovered", "provenance_checked", "assessor",
                            "source_assessor", T0)  # fmt: skip
    with pytest.raises(HistoryError, match="recording time"):
        policy_world.registry.record_transition(early, now=T0)
    assert policy_world.registry.history("transitions", "R9") == ()


# -- lifecycle transition guards (finding E1-01-r2-005) -----------------------------------


def test_an_agent_cannot_promote_a_source_it_proposed() -> None:
    """An actor appointed as an agent who also holds the assessor role by appointment cannot
    promote its own proposal, but can promote another proposer's."""
    both = frozenset({"discovery_agent", "source_assessor"})
    registry = new_registry({**APPOINTMENTS, "agent2": both})
    registry.record_resource(resource_json("R8"), actor="agent2", now=T0)
    registry.record_resource(resource_json("R9"), actor="agent", now=T0)
    own = transition_json(ref("R8"), "discovered", "provenance_checked", "agent2",
                          "source_assessor", T0)  # fmt: skip
    with pytest.raises(AuthorityError, match="proposed"):
        registry.record_transition(own, now=T0)
    other = transition_json(ref("R9"), "discovered", "provenance_checked", "agent2",
                            "source_assessor", T0)  # fmt: skip
    registry.record_transition(other, now=T0)


def _walk(world: World, resource: RecordVersion, to: str, decision: RecordVersion) -> None:
    """Walk ``resource`` forward to ``to`` at T0 (every step before activation)."""
    for frm, step_to, actor, role, reviewer in LIFECYCLE_PATH:
        world.registry.record_transition(
            transition_json(resource, frm, step_to, actor, role, T0, decisions=[decision]),
            now=T0,
            reviewer=reviewer,
        )
        if step_to == to:
            return


@pytest.mark.parametrize(
    ("reviewer", "refusal"),
    [
        pytest.param(None, "distinct independent reviewer", id="no-reviewer"),
        pytest.param("quality", "distinct independent reviewer", id="reviewer-is-the-actor"),
        pytest.param("mallory", "holds none", id="unappointed-reviewer"),
        pytest.param("assessor", "holds none", id="reviewer-not-appointed-reviewer"),
        pytest.param("reviewer", None, id="appointed-independent-reviewer"),
    ],
)
def test_qualification_needs_a_distinct_appointed_reviewer(
    policy_world: World, reviewer: str | None, refusal: str | None
) -> None:
    """Qualification needs an independent reviewer who is not the actor and is appointed as
    one; each refusal names its own clause (a missing reviewer is refused as missing, not as an
    unappointed one) and leaves no state."""
    _walk(policy_world, R1, "sampled", ref("D-anchor"))
    step = transition_json(R1, "sampled", "qualified", "quality", "quality_owner", T0)
    before = _state(policy_world, "transitions", "R1")
    if refusal is None:
        policy_world.registry.record_transition(step, now=T0, reviewer=reviewer)
        assert policy_world.registry.snapshot().lifecycle[R1] == "qualified"
        return
    with pytest.raises(AuthorityError, match=refusal):
        policy_world.registry.record_transition(step, now=T0, reviewer=reviewer)
    assert _state(policy_world, "transitions", "R1") == before


def _activation_decision(world: World, name: str) -> tuple[list[RecordVersion], datetime]:
    """The decisions an activation names, and the activation time."""
    match name:
        case "current-effective":
            world.decide(activate=False)
            return [ref("D1")], T0
        case "expired":
            world.decide(review_by=T0 + DAY, activate=False)
            return [ref("D1")], T0 + 2 * DAY
        case "superseded":
            world.decide(activate=False)
            world.decide("D1", version="2", supersedes=ref("D1"), activate=False)
            return [ref("D1")], T0
        case "not-effective":
            world.decide(record_state="proposed", activate=False)
            return [ref("D1")], T0
        case "does-not-name-the-resource":
            world.decide("D2", [R2], [FP_R2], activate=False)
            return [ref("D2")], T0
        case "unrecorded-decision":
            return [ref("D-none")], T0
    raise AssertionError(name)


@pytest.mark.parametrize(
    "name",
    [
        "current-effective", "expired", "superseded", "not-effective",
        "does-not-name-the-resource", "unrecorded-decision",
    ],
)  # fmt: skip
def test_activation_needs_a_current_effective_decision_naming_the_resource(
    policy_world: World, name: str
) -> None:
    """Activation names only current, effective, unexpired decisions that name the resource;
    each refusal leaves no state."""
    decisions, at = _activation_decision(policy_world, name)
    _walk(policy_world, R1, "qualified", ref("D-anchor"))
    step = transition_json(R1, "qualified", "active", "operator", "accountable_operator", at,
                           decisions=decisions)  # fmt: skip
    before = _state(policy_world, "transitions", "R1")
    if name == "current-effective":
        policy_world.registry.record_transition(step, now=at)
        assert policy_world.registry.snapshot().lifecycle[R1] == "active"
        return
    with pytest.raises(AuthorityError, match="activation"):
        policy_world.registry.record_transition(step, now=at)
    assert _state(policy_world, "transitions", "R1") == before


def test_world_transitions_use_the_recording_clock(policy_world: World) -> None:
    """The world builder records every transition at the clock it passes (no backdating)."""
    policy_world.decide(now=T1, valid_from=T1)
    for transition in policy_world.registry.history("transitions", "R1"):
        assert transition.at == T1


def test_qualification_refuses_an_actor_reviewing_its_own_qualification() -> None:
    """An actor appointed both quality owner and independent reviewer cannot review its own
    qualification."""
    both = frozenset({"quality_owner", "independent_reviewer"})
    world = World()
    world.registry = new_registry({**APPOINTMENTS, "qr": both})
    world.registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    _walk(world, R1, "sampled", ref("D-anchor"))
    step = transition_json(R1, "sampled", "qualified", "qr", "quality_owner", T0)
    with pytest.raises(AuthorityError, match="distinct"):
        world.registry.record_transition(step, now=T0, reviewer="qr")
    world.registry.record_transition(step, now=T0, reviewer="reviewer")
