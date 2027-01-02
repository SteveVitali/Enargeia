"""A milestone protocol's inputs judged now, not as of its authoring (PROOF03A repair, ADR-239).

Each role's cited study *version* is judged itself (a later head, its expiry, its own blockers),
never its record's head; a role with no threshold row has no adopted criterion; the pending list
a read reports and the role inputs a run binds are recomputed against current state at every
ask, so a study revised, or an outside reference or evidence item revoked, after authoring is
named on the read and blocks (or, unknown, refuses) the run. The whole O208 fixture protocol (21
thresholds, 17 current dependencies) is authored through the registry. The library records a
milestone protocol only under MP-AUTHOR's one operation.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
from typing import Any

import pytest

from engine.evaluation_design import MILESTONE_KIND, PROTOCOL_KIND, DesignRefusal
from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support import milestone as m

REALM = s.REALM
STUDY = {"draft": "/draft_study_ref", "resolution": "/resolution_study_ref",
         "business": "/business_protocol/study_ref"}  # fmt: skip


def _inputs(world: m.MilestoneWorld, ref: Any, role: str, **kw: Any) -> Any:
    args: dict[str, Any] = {
        "tenant_id": world.world.tenant,
        "principal_id": s.AUTHOR,
        "task_kind": m.TASK_KINDS[role],
        "submitted_role": role,
        "now": world.world.clock,
    } | kw
    return world.designs.milestone_inputs(REALM, ref, **args)


def _pending(world: m.MilestoneWorld, ref: Any, **kw: Any) -> Any:
    args: dict[str, Any] = {
        "tenant_id": world.world.tenant, "principal_id": s.AUTHOR, "now": world.world.clock,
    } | kw  # fmt: skip
    return world.designs.milestone_pending(REALM, ref, **args)


def _study(world: m.MilestoneWorld, role: str) -> Any:
    records = world.designs.records(REALM, PROTOCOL_KIND, tenant_id=world.world.tenant)
    return next(r for r in records if r.record_id == world.chains[role]["study"]["id"])


def _revise_study(world: m.MilestoneWorld, role: str, **changes: Any) -> Any:
    """A new version of ``role``'s study record (its head moves on); ``changes`` edit its
    ``stopping`` members or, for ``expires_at``, the member itself."""
    current = _study(world, role)
    body = copy.deepcopy(s.unshared(current.head.body()))
    body["expected_previous"] = s.plain_ref(current.head.ref)
    body["version"] = f"{body['version']}-r{len(current.versions)}"
    for key, value in changes.items():
        if key == "expires_at":
            body[key] = value
        else:
            body["stopping"][key] = value
    return world.world.protocol(body)


def _ref(state: Any) -> dict[str, Any]:
    return s.plain_ref(state.head.ref)


# --- the cited study version, not its record's head (audit M1) --------------------------------


def test_a_superseded_draft_study_version_is_named_though_its_head_is_proposed() -> None:
    """P1: the protocol cites a draft version of the business study whose record's head is a
    later proposed version: the cited version is superseded and a draft, and so is named."""
    world = m.milestone_world()
    cash = _study(world, "business").head.body()["stopping"]["maximum_cash_minor"]
    draft = _revise_study(world, "business", maximum_cash_minor=None)
    assert draft.lifecycle == "draft"
    cited = _ref(draft)
    assert _revise_study(world, "business", maximum_cash_minor=cash).lifecycle == "proposed"
    world.chains["business"]["study"] = cited
    state = world.author(world.body())
    assert state.lifecycle == "draft"
    assert (state.derived or {})["pending"] == (
        f"study_superseded:{STUDY['business']}", f"study_draft:{STUDY['business']}",
    )  # fmt: skip
    blocked = refusal(lambda: _inputs(world, _ref(state), "business"))
    assert (blocked.code, blocked.pointer) == ("milestone_blocked:study_draft", STUDY["business"])
    # The other roles' runs are not blocked by it.
    assert _inputs(world, _ref(state), "draft").role == "draft"


def test_a_proposed_version_under_a_later_draft_head_is_superseded_not_a_draft() -> None:
    world = m.milestone_world()
    cited = world.chains["business"]["study"]
    assert _revise_study(world, "business", maximum_cash_minor=None).lifecycle == "draft"
    state = world.author(world.body())
    assert (state.derived or {})["pending"] == (f"study_superseded:{STUDY['business']}",)
    found = refusal(lambda: _inputs(world, _ref(state), "business"))
    assert (found.code, found.pointer) == ("protocol_superseded", "/study_protocol_ref")
    assert cited == world.chains["business"]["study"]


def test_a_study_already_expired_at_authoring_is_named() -> None:
    """P8: the cited study's ``expires_at`` is not after the authoring instant."""
    world = m.milestone_world()
    current = _study(world, "business").head.body()
    frozen = datetime.fromisoformat(current["frozen_at"].replace("Z", "+00:00"))
    expiring = _revise_study(
        world, "business", expires_at=(frozen + timedelta(seconds=1)).isoformat()
    )
    assert expiring.lifecycle == "proposed"
    world.chains["business"]["study"] = _ref(expiring)
    state = world.author(world.body())
    assert state.lifecycle == "draft"
    assert (state.derived or {})["pending"] == (f"study_expired:{STUDY['business']}",)
    found = refusal(lambda: _inputs(world, _ref(state), "business"))
    assert found.code == "protocol_expired"


@pytest.mark.parametrize(("after", "pending"), [(0, ("study_expired",)), (1, ())])
def test_a_study_expiring_exactly_at_the_authoring_instant_is_expired(
    after: int, pending: tuple[str, ...]
) -> None:
    """Re-review MINOR-1 (mutant R04, ADR-240): ``expires_at`` equal to the authoring instant is
    not after it, so the study is expired there, as ``runnable_protocol`` judges a run; one
    second later it is live."""
    world = m.milestone_world()
    # The revision takes the next tick; authoring takes the one after it.
    authoring = world.world.clock + timedelta(seconds=2)
    expiry = authoring + timedelta(seconds=after)
    world.chains["business"]["study"] = _ref(
        _revise_study(world, "business", expires_at=expiry.isoformat())
    )
    assert world.world.clock + timedelta(seconds=1) == authoring
    state = world.author(world.body())
    assert (state.derived or {})["pending"] == tuple(f"{p}:{STUDY['business']}" for p in pending)
    assert state.lifecycle == ("draft" if pending else "proposed")


def test_a_study_expiring_exactly_at_the_read_or_run_instant_is_expired() -> None:
    """Re-review MINOR-1 (ADR-240): at the expiry instant itself a read names ``study_expired``
    and a run is ``protocol_expired``; one second earlier both are live."""
    world = m.milestone_world()
    expiry = world.world.clock + timedelta(days=1)
    world.chains["draft"]["study"] = _ref(
        _revise_study(world, "draft", expires_at=expiry.isoformat())
    )
    ref = _ref(world.author(world.body()))
    before = expiry - timedelta(seconds=1)
    assert _pending(world, ref, now=before) == ()
    assert _inputs(world, ref, "draft", now=before).role == "draft"
    assert _pending(world, ref, now=expiry) == (f"study_expired:{STUDY['draft']}",)
    found = refusal(lambda: _inputs(world, ref, "draft", now=expiry))
    assert (found.kind, found.code) == ("conflict", "protocol_expired")


def test_a_draft_role_study_keeps_a_named_draft_and_blocks_only_its_role() -> None:
    """Review MINOR-1 (mutant M04): a role study that is not proposed is a pending blocker of
    that role alone."""
    world = m.milestone_world()
    body = s.fixture_protocol("A", world.chains["draft"])
    body["stopping"]["maximum_cash_minor"] = None  # an undecided study value: a draft study
    study = world.world.protocol(body)
    assert study.lifecycle == "draft"
    milestone = world.body()
    milestone["draft_study_ref"] = world.world.ref_of(study)
    state = world.author(milestone)
    assert state.lifecycle == "draft"
    assert (state.derived or {})["pending"] == (f"study_draft:{STUDY['draft']}",)
    assert _pending(world, _ref(state)) == (f"study_draft:{STUDY['draft']}",)
    blocked = refusal(lambda: _inputs(world, _ref(state), "draft"))
    assert (blocked.kind, blocked.code, blocked.pointer) == (
        "conflict", "milestone_blocked:study_draft", STUDY["draft"],
    )  # fmt: skip
    assert _inputs(world, _ref(state), "business").role == "business"


# --- current state at read and at run (audit M2, review MINOR-2) -------------------------------


def test_a_role_study_revised_after_authoring_is_read_as_superseded() -> None:
    """P2: the read names the current invalidated state; the run refuses."""
    world = m.milestone_world()
    state = world.author(world.body())
    ref = _ref(state)
    assert state.lifecycle == "proposed" and _pending(world, ref) == ()
    _revise_study(world, "business")
    assert _pending(world, ref) == (f"study_superseded:{STUDY['business']}",)
    found = refusal(lambda: _inputs(world, ref, "business"))
    assert found.code == "protocol_superseded"
    assert _inputs(world, ref, "resolution").role == "resolution"


def test_a_role_study_that_expires_after_authoring_is_read_as_expired() -> None:
    world = m.milestone_world()
    current = _study(world, "draft").head.body()
    expiry = world.world.clock + timedelta(days=1)
    study = _revise_study(world, "draft", expires_at=expiry.isoformat())
    world.chains["draft"]["study"] = _ref(study)
    assert current["expires_at"] != study.head.body()["expires_at"]
    ref = _ref(world.author(world.body()))
    assert _pending(world, ref) == ()
    later = expiry + timedelta(seconds=1)
    assert _pending(world, ref, now=later) == (f"study_expired:{STUDY['draft']}",)
    assert refusal(lambda: _inputs(world, ref, "draft", now=later)).code == "protocol_expired"


def test_an_outside_reference_revoked_after_authoring_is_read_and_blocks_every_run() -> None:
    """landing-boundary "current revocation ... at each actual consumer": ``CitedReferences``
    is asked again at each read and run."""
    world = m.milestone_world()
    references = world.references
    assert references is not None
    ref = _ref(world.author(world.body()))
    references.refused.add("/scope/source_refs/0")
    assert _pending(world, ref) == ("reference_unresolved:/scope/source_refs/0",)
    for role in m.ROLES:
        found = refusal(lambda role=role: _inputs(world, ref, role))
        assert (found.kind, found.code, found.pointer) == (
            "conflict", "milestone_blocked:reference_unresolved", "/scope/source_refs/0",
        )  # fmt: skip
    references.refused.clear()
    references.unknown = True
    assert _pending(world, ref)[0] == "reference_owner_unknown:/scope/source_refs/0"
    unknown = refusal(lambda: _inputs(world, ref, "business"))
    assert (unknown.kind, unknown.code) == ("unavailable", "reference_owner_unknown")
    references.unknown = False
    assert _inputs(world, ref, "business").role == "business"


def _evidence_id(body: dict[str, Any]) -> str:
    return str(body["source_populations"][0]["lineage_evidence_refs"][0]["id"])


def test_evidence_revoked_after_authoring_is_read_and_blocks_every_run() -> None:
    """``EvidenceAccess`` is asked again, for the reader or the acting principal, at each ask."""
    world = m.milestone_world()
    body = world.body()
    ref = _ref(world.author(body))
    pointer = "/source_populations/0/lineage_evidence_refs/0"
    world.world.evidence.inaccessible.add(_evidence_id(body))
    assert f"evidence_inaccessible:{pointer}" in _pending(world, ref)
    for role in m.ROLES:
        found = refusal(lambda role=role: _inputs(world, ref, role))
        assert (found.code, found.pointer) == ("milestone_blocked:evidence_inaccessible", pointer)
    world.world.evidence.inaccessible.clear()
    world.world.evidence.unknown = True
    assert f"evidence_access_unknown:{pointer}" in _pending(world, ref)
    unknown = refusal(lambda: _inputs(world, ref, "business"))
    assert (unknown.kind, unknown.code) == ("unavailable", "evidence_access_unknown")
    world.world.evidence.unknown = False
    assert _pending(world, ref) == ()


# --- adopted criteria per role (audit M3) -----------------------------------------------------


def test_a_role_with_no_threshold_row_has_no_adopted_criterion() -> None:
    """P3: BR-PROOF run requires "adopted non-null criteria for that executed role"."""
    world = m.milestone_world()
    body = world.body()
    body["thresholds"] = [m.threshold(world.chains, "draft")]
    state = world.author(body)
    assert state.lifecycle == "draft"
    unadopted = (
        "criteria_unadopted:/resolution_metric_policy_ref",
        "criteria_unadopted:/business_protocol/metric_policy_ref",
    )
    assert (state.derived or {})["pending"] == unadopted
    found = refusal(lambda: _inputs(world, _ref(state), "business"))
    assert (found.code, found.pointer) == (
        "milestone_blocked:criteria_unadopted", "/business_protocol/metric_policy_ref",
    )  # fmt: skip
    inputs = _inputs(world, _ref(state), "draft")
    assert [t["duty"] for t in inputs.thresholds] == ["draft"]


# --- the whole fixture protocol (review MINOR-4) ----------------------------------------------


def test_the_whole_o208_fixture_protocol_is_authored_through_the_registry() -> None:
    """All 21 thresholds (draft and resolution undecided, business decided over seven-entry
    policies in ratio, seconds, USD and work units) bind their frozen entries; the read and the
    business run are pinned."""
    world = m.milestone_world(fixture=True)
    body = m.fixture_milestone(world.chains)
    fixture = m.fixture_protocol()
    assert len(body["thresholds"]) == 21 and len(body["current_dependency_refs"]) == 17
    assert body["current_dependency_refs"] == fixture["current_dependency_refs"]
    state = world.author(body)
    assert state.lifecycle == "draft"
    undecided = tuple(
        f"threshold_undefined:/thresholds/{i}/value"
        for i, row in enumerate(fixture["thresholds"])
        if row["value"] is None
    )
    assert len(undecided) == 14
    assert (state.derived or {})["pending"] == undecided
    assert _pending(world, _ref(state)) == undecided
    assert state.head.body()["thresholds"][14:] == body["thresholds"][14:]
    inputs = _inputs(world, _ref(state), "business")
    assert [(t["metric"], t["unit"]) for t in inputs.thresholds] == [
        (row["metric"], row["unit"]) for row in fixture["thresholds"] if row["duty"] == "business"
    ]
    assert {t["unit"] for t in inputs.thresholds} == {"ratio", "seconds", "USD", "work_units"}
    for role in ("draft", "resolution"):
        assert refusal(lambda role=role: _inputs(world, _ref(state), role)).code == (
            "milestone_blocked:threshold_undefined"
        )
    # A decided business row still equals its frozen entry exactly.
    moved = copy.deepcopy(body)
    moved["thresholds"][19]["value"] = 11
    with pytest.raises(DesignRefusal) as caught:
        world.author(moved | {"expected_previous": _ref(state), "version": "3"})
    assert (caught.value.code, caught.value.pointer) == (
        "threshold_value_differs", "/thresholds/19/value",
    )  # fmt: skip


# --- the library's one authoring entry (audit LOW-6) ------------------------------------------


def test_the_library_records_a_milestone_protocol_only_under_mp_author() -> None:
    world = m.milestone_world()
    for operation in ("e201_authoring_read", "sem_c07_4", "fixture", ""):
        with pytest.raises(DesignRefusal) as caught:
            world.designs.author(
                REALM, MILESTONE_KIND, world.body(), tenant_id=world.world.tenant,
                actor=s.AUTHOR, command_id=f"cmd-{operation}", operation_id=operation,
                now=world.world.tick(),
            )  # fmt: skip
        assert (caught.value.kind, caught.value.code) == (
            "unavailable", "milestone_operation_untrusted",
        )  # fmt: skip
    assert world.designs.records(REALM, MILESTONE_KIND, tenant_id=world.world.tenant) == ()


def _expose(world: m.MilestoneWorld, role: str, run_id: str) -> datetime:
    """Record that ``run_id`` served every included outcome of ``role``'s study frame (what
    ``EvaluationRuns.settle`` does); returns the instant."""
    frame = world.chains[role]["frame"]
    found = world.designs.record(REALM, str(frame["id"]), tenant_id=world.world.tenant)
    assert found is not None and found.frozen is not None
    ids = [str(e["opportunity_id"]) for e in found.frozen["opportunities"]
           if e["disposition"] == "included"]  # fmt: skip
    at = world.world.tick()
    world.designs.record_outcome_exposure(
        REALM, frame, ids, tenant_id=world.world.tenant, exposed_by={"id": run_id}, at=at
    )
    return at


@pytest.mark.parametrize("role", m.ROLES)
def test_a_role_studys_own_served_run_never_blocks_its_descriptive_lock(role: str) -> None:
    """Re-review MINOR-2 (probe q1): the lock passes its bound run's admission instant
    (``exposed_before``), so the outcomes that run served do not block its own lock; a run
    admission passes none and is blocked (ADR-249 §2)."""
    world = m.milestone_world()
    ref = dict(world.author(world.body()).head.ref)
    admitted = world.world.tick()  # the role study's own run is admitted ...
    _expose(world, role, "run-own")  # ... then served
    world.world.tick()
    assert _inputs(world, ref, role, exposed_before=admitted).role == role
    found = refusal(lambda: _inputs(world, ref, role))
    assert (found.kind, found.code) == ("conflict", "protocol_blocked:untouched_exposed")


@pytest.mark.parametrize("role", m.ROLES)
def test_another_runs_earlier_exposure_still_blocks_the_descriptive_lock(role: str) -> None:
    """Outcomes another run served before the bound run was admitted block the lock."""
    world = m.milestone_world()
    ref = dict(world.author(world.body()).head.ref)
    _expose(world, role, "run-other")
    admitted = world.world.tick()
    found = refusal(lambda: _inputs(world, ref, role, exposed_before=admitted))
    assert (found.kind, found.code) == ("conflict", "protocol_blocked:untouched_exposed")
