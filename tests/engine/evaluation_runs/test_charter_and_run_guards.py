"""SP-RUN and the charter's exact bindings: every refusal records nothing."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import AUTHOR, REALM, ext_ref, fixture_protocol, plain_ref
from tests.support.evaluation_runs import EVALUATOR, RunWorld, run_world


def _refused(call: Any, kind: str, code: str) -> RunRefusal:
    with pytest.raises(RunRefusal) as caught:
        call()
    assert (caught.value.kind, caught.value.code) == (kind, code)
    return caught.value


def test_charter_binds_an_exact_frozen_frame_and_its_policies(world: RunWorld) -> None:
    other = ext_ref("FrameDraft", "frame-x")
    _refused(lambda: world.charter(frame_ref=other), "absent", "frame_unresolved")
    split = world.design.refs["metric"]
    _refused(
        lambda: world.charter(split_manifest_ref=split), "conflict", "split_manifest_not_frame"
    )
    _refused(lambda: world.charter(baseline_ref=ext_ref("arm", "arm-other")), "invalid",
             "baseline_not_candidate")  # fmt: skip
    _refused(lambda: world.charter(candidate_refs=world.arms[:2]), "conflict",
             "protocol_mismatch:candidate_refs")  # fmt: skip
    assert world.runs.charters(REALM, tenant_id=world.design.tenant) == ()


def test_charter_protocol_and_artifacts_resolve(world: RunWorld) -> None:
    _refused(lambda: world.charter(study_protocol_ref=ext_ref("StudyProtocolV1", "nope") | {
        "schema_uri": "urn:enargeia:phase2:E201:contracts:1"}), "absent",
        "study_protocol_unresolved")  # fmt: skip
    oracle = ext_ref("oracle", "eval-oracle")
    world.artifacts.revoked.add(tuple(str(oracle[n]) for n in ("schema_uri", "kind", "id",
                                                                "version", "digest")))  # fmt: skip
    _refused(lambda: world.charter(), "conflict", "artifact_not_current")
    world.artifacts.revoked.clear()
    world.artifacts.unknown.add(tuple(str(oracle[n]) for n in ("schema_uri", "kind", "id",
                                                                "version", "digest")))  # fmt: skip
    _refused(lambda: world.charter(), "unavailable", "artifact_authority_unknown")


def test_wrong_run_protocol_and_omission_are_refused(world: RunWorld) -> None:
    charter = world.charter()
    other = world.design.protocol(fixture_protocol("B", world.refs))
    _refused(lambda: world.admit(charter, study_protocol_ref=plain_ref(other.head.ref)),
             "conflict", "study_protocol_mismatch")  # fmt: skip
    body = world.run_body(charter)
    del body["study_protocol_ref"]
    _refused(lambda: world.runs.admit_run(
        REALM, body, tenant_id=world.design.tenant, actor=EVALUATOR, command_id="c-omit",
        operation_id="sem_c07_4", now=world.design.tick(), admitted_root="root-evaluation-1"),
        "conflict", "study_protocol_required")  # fmt: skip
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == ()
    assert world.jobs.admitted == []


def test_a_legacy_charter_cannot_gain_a_protocol_at_run() -> None:
    world = run_world(None)
    charter = world.charter()
    protocol = world.design.protocol(fixture_protocol("A", world.refs))
    _refused(lambda: world.admit(charter, study_protocol_ref=plain_ref(protocol.head.ref)),
             "conflict", "study_protocol_not_charter")  # fmt: skip


def test_exposed_untouched_row_blocks_the_run() -> None:
    world = run_world(None)
    body = fixture_protocol("A", world.refs)
    u1 = next(o for o in body["opportunities"] if o["opportunity_id"] == "u1")
    u1["exposure"]["state"] = "exposed"
    world.protocol = world.design.protocol(body)
    charter = world.charter()
    refusal = _refused(lambda: world.admit(charter), "conflict",
                       "protocol_blocked:untouched_exposed")  # fmt: skip
    assert refusal.pointer is not None


def test_the_run_bindings_equal_the_charter(world: RunWorld) -> None:
    charter = world.charter()
    _refused(lambda: world.admit(charter, arm_refs=[*world.arms[:2], ext_ref("arm", "x")]),
             "conflict", "run_mismatch:arm_refs")  # fmt: skip
    _refused(lambda: world.admit(charter, oracle_ref=ext_ref("oracle", "other")), "conflict",
             "run_mismatch:oracle_ref")  # fmt: skip
    revised = world.runs.revise_charter(
        REALM, charter.charter_id, world.charter_body(task_kind="revised"),
        expected=charter.head.ref, tenant_id=world.design.tenant, actor=AUTHOR,
        command_id="c-rev", operation_id="sem_c07_12", now=world.design.tick())  # fmt: skip
    assert [v.ref["version"] for v in revised.versions] == ["1", "2"]
    _refused(lambda: world.admit(charter), "conflict", "charter_superseded")
    _refused(lambda: world.runs.revise_charter(
        REALM, charter.charter_id, world.charter_body(task_kind="again"), expected=charter.head.ref,
        tenant_id=world.design.tenant, actor=AUTHOR, command_id="c-rev2", operation_id="sem_c07_12",
        now=world.design.tick()), "stale", "charter_head_changed")  # fmt: skip


def test_self_review_and_environment_and_root(world: RunWorld) -> None:
    charter = world.charter()
    _refused(lambda: world.admit(charter, actor=AUTHOR), "forbidden", "evaluator_not_independent")
    _refused(lambda: world.admit(charter, environment="admitted_source"), "unavailable",
             "environment_unavailable:admitted_source")  # fmt: skip
    _refused(lambda: world.admit(charter, root="root-other"), "invalid", "budget_root_not_admitted")
    world.jobs.state = "exhausted"
    _refused(lambda: world.admit(charter), "exhausted", "budget_exhausted")
    world.jobs.state = None
    _refused(lambda: world.admit(charter), "unavailable", "budget_root_unknown")
    world.jobs.state, world.jobs.refuse = "admitted", "effect_conflict"
    _refused(lambda: world.admit(charter), "conflict", "effect_conflict")
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == ()
    world.jobs.refuse = None
    run = world.admit(charter)
    assert run.state == "admitted" and run.job_id == "job-1"
    assert world.jobs.admitted[0].budget_root_id == "root-evaluation-1"


def test_one_frozen_final_look_per_protocol(world: RunWorld) -> None:
    charter = world.charter()
    world.admit(charter)
    _refused(lambda: world.admit(charter), "conflict", "protocol_outcomes_exposed")


def test_unreported_observations_leave_the_run_admitted(world: RunWorld) -> None:
    run = world.admit(world.charter())
    world.observations.reports[(world.arms[1]["id"], "u2")] = None
    _refused(lambda: world.produce(run), "unavailable",
             f"observations_unreported:{world.arms[1]['id']}/u2")  # fmt: skip
    assert world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant).state == "admitted"  # type: ignore[union-attr]


def test_neither_the_charter_nor_the_protocol_author_evaluates(world: RunWorld) -> None:
    """The charter's author and the study protocol's author are each refused as evaluator."""
    charter = world.charter(actor="charter-author")
    _refused(lambda: world.admit(charter, actor="charter-author"), "forbidden",
             "evaluator_not_independent")  # fmt: skip
    _refused(lambda: world.admit(charter, actor=AUTHOR), "forbidden", "evaluator_not_independent")
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == ()
    assert world.admit(charter).state == "admitted"
