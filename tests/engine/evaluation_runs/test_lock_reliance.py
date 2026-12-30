"""Invalidation and what every later read re-judges of a lock (ADR-254): the reviewer's
independence and appointment, the cited impact, the threshold predicates; history never changes."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.evaluation_design import MINIMUM_SAMPLE_KIND
from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import REALM, ext_ref, minimum_sample_body, plain_ref
from tests.support.evaluation_runs import REVIEWER, REVIEWER_ROLE, RunWorld, run_world


def _refused(world: RunWorld, call: Any, kind: str, code: str) -> None:
    before = world.runs.runs(REALM, tenant_id=world.design.tenant)
    with pytest.raises(RunRefusal) as caught:
        call()
    assert (caught.value.kind, caught.value.code) == (kind, code)
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == before


def _reasons(world: RunWorld, run: Any) -> list[str]:
    document, reasons = world.current(run)
    found = [r for r in reasons if r.startswith("invalidated:")]
    assert (document["current_eligibility"] == "invalidated") is bool(found)
    return found


def test_an_invalidation_ends_reliance_and_keeps_the_lock(world: RunWorld) -> None:
    run = world.reviewed()
    _, locked = world.lock(run)
    basis = world.evidence.hold("basis", ext_ref("Incident", "incident-1"))
    state, outcome = world.invalidate(run, basis_refs=[basis], reason="synthetic: bad source")
    ended = outcome.invalidation
    before = locked.lock.readout.document()["document"]
    after = ended.readout.document()["document"]
    assert {k for k in after if after[k] != before[k]} == {
        "current_eligibility", "invalidation_refs",
    }  # fmt: skip
    assert after["current_eligibility"] == "invalidated"
    assert after["invalidation_refs"] == [ended.control.ref]
    assert after["locked"] is True and after["lock_review_ref"] == locked.lock.review.ref
    assert ended.readout.ref["version"] == "3" and ended.reason == "synthetic: bad source"
    assert ended.control.document()["basis_refs"] == [basis]
    assert outcome.lock == locked.lock and outcome.readout == run.outcomes[0].readout
    assert [e.event for e in state.events] == ["admitted", "completed", "locked", "invalidated"]
    # A caller holding the run as it was before is still told; the reason is final.
    assert _reasons(world, run) == [f"invalidated:recorded:{ended.control.ref['id']}"]
    world.artifacts.arms_unknown = True
    assert _reasons(world, run) == [f"invalidated:recorded:{ended.control.ref['id']}"]
    _refused(world, lambda: world.invalidate(run), "conflict", "evaluation_invalidated")


def test_an_unlocked_or_protocol_less_result_can_be_invalidated() -> None:
    for study in ("A", None):
        world = run_world(study)
        run = world.completed()
        _, outcome = world.invalidate(run)
        assert outcome.lock is None and outcome.invalidation.control.author_id == REVIEWER
        assert (outcome.invalidation.readout is None) is (study is None)
        reasons = world.runs.current_reliance(
            REALM, world.design.tenant, run, run.outcomes[0], world.design.tick()
        )
        assert reasons == [f"invalidated:recorded:{outcome.invalidation.control.ref['id']}"]


def test_an_invalidation_names_the_exact_evaluation_and_resolved_basis(world: RunWorld) -> None:
    run = world.completed()
    sibling = plain_ref(run.outcomes[1].binding.ref)
    basis = ext_ref("Incident", "incident-1")
    for changes, kind, code in (
        ({"target_ref": sibling}, "conflict", "target_not_evaluation"),
        ({"checkpoint_ref": basis}, "invalid", "checkpoint_not_applicable"),
        ({"basis_refs": [basis]}, "absent", "basis_unresolved"),
        ({"root": "root-other"}, "invalid", "budget_root_not_admitted"),
        ({"tenant": "tenant-other"}, "absent", "evaluation_absent"),
        ({"reason": "synthetic\x00"}, "invalid", "nul_character"),
    ):
        _refused(world, lambda c=changes: world.invalidate(run, **c), kind, code)
    world.evidence.unknown = True
    _refused(world, lambda: world.invalidate(run, basis_refs=[basis]), "unavailable",
             "basis_authority_unknown")  # fmt: skip


def test_a_lock_stands_only_while_its_reviewer_is_appointed(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    assert _reasons(world, run) == []
    # An unknown appointment refuses the read and ends nothing.
    world.design.authorities.unknown = True
    with pytest.raises(RunRefusal) as caught:
        world.current(run)
    assert (caught.value.kind, caught.value.code) == ("unavailable", "reviewer_authority_unknown")
    world.design.authorities.unknown = False
    assert _reasons(world, run) == []
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert _reasons(world, run) == ["invalidated:lock_reviewer_not_appointed"]


def test_a_lock_falls_when_its_reviewer_later_labels_what_it_reviewed(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    world.label_truth("dev", "supported", actor=REVIEWER)
    assert _reasons(world, run) == ["invalidated:lock_reviewer_not_independent"]


def test_a_lock_falls_with_its_impact_evidence(world: RunWorld) -> None:
    run = world.reviewed()
    _, outcome = world.lock(run)
    assert set(world.evidence.asked) == {("impact", outcome.binding.ref["id"])}
    world.evidence.drop("impact", ext_ref("ImpactAssessment", "impact-1"))
    assert _reasons(world, run) == ["invalidated:lock_impact_not_current"]


def test_a_changed_threshold_predicate_ends_reliance_and_refuses_a_lock(world: RunWorld) -> None:
    """The metric policy's minimum-sample predicate gains a new version after the freeze."""
    run = world.reviewed()
    assert _reasons(world, run) == []
    head = world.design.refs["minimum"]
    body = minimum_sample_body(
        version="2",
        expected_previous=head,
        per_stratum=[{"stratum_id": "S", "minimum_count": 2, "on_shortfall": "inconclusive"}],
    )
    world.design.author(MINIMUM_SAMPLE_KIND, body)
    reason = "invalidated:threshold_changed:minimum_sample_policy_ref"
    assert _reasons(world, run) == [reason]
    _refused(world, lambda: world.lock(run), "conflict", f"readout_not_current:{reason}")


def test_a_superseded_metric_policy_ends_reliance(world: RunWorld) -> None:
    """No route revises a metric policy today; the head is compared all the same."""
    run = world.reviewed()
    designs = world.design.designs
    key = (REALM, world.design.tenant, str(world.design.refs["metric"]["id"]))
    state = designs._records[key]
    head = state.versions[-1]
    later = dataclasses.replace(head, ref=dict(head.ref) | {"version": "2", "digest": "e" * 64})
    designs._records[key] = dataclasses.replace(state, versions=(*state.versions, later))
    assert _reasons(world, run) == ["invalidated:threshold_changed:metric_policy_ref"]


def test_what_a_reader_is_told_about_locking(world: RunWorld) -> None:
    run = world.reviewed()
    evaluation = str(run.outcomes[0].binding.ref["id"])

    def blocker(actor: str = REVIEWER) -> str | None:
        return world.runs.lock_blocker(
            REALM, evaluation, tenant_id=world.design.tenant, actor=actor, now=world.design.tick()
        )

    assert blocker() is None
    assert blocker(run.request.author_id) == "reviewer_not_independent"
    assert blocker("principal-stranger") == "reviewer_not_appointed"
    world.runs.evidence = None
    assert blocker() == "impact_authority_unknown"
    world.runs.evidence = world.evidence
    world.artifacts.arms_unknown = True
    assert blocker() == f"arm_identity_unknown:{world.arms[0]['id']}"
    world.artifacts.arms_unknown = False
    world.artifacts.revoked.add(tuple(str(world.arms[0][n]) for n in (
        "schema_uri", "kind", "id", "version", "digest")))  # fmt: skip
    assert blocker() == "readout_not_current"
    world.artifacts.revoked.clear()
    world.lock(run)
    assert blocker() == "evaluation_already_locked"
    world.invalidate(run)
    assert blocker() == "evaluation_invalidated"
