"""The fenced acceptance transaction over the native rows (C201 §3 atomicity E, I06, I07, I19,
I20; F2 ``accept``; AC1-AC3 of the native acceptance owner)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.native_acceptance import (
    AcceptanceRefusal,
    comparable_head,
    fingerprint,
    read_native_batch,
)
from tests.support.acquisition import ok, page
from tests.support.canonical_commits import CommitWorld
from tests.support.native_acceptance import (
    IntakeWorld,
    accept_here,
    native_counts,
    permits,
    rows_page,
)
from tests.support.native_contracts import REALM

pytestmark = pytest.mark.pg


def _head(rows: CommitWorld, world: IntakeWorld) -> str | None:
    stream = world.acquisition.stream.ref.id
    epoch = world.acquisition.stream.body()["source_epoch"]
    return comparable_head(rows.conn, "A", stream, str(epoch))


def test_a_complete_comparable_frame_is_accepted_with_its_exact_members_and_outbox(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A staged, provably consistent frame is accepted comparable: the batch, its exact members,
    their observations, adapter records and evidence objects and one ``NativeBatchReady`` outbox
    row are written together, and the batch becomes the stream's comparable head."""
    world, rows = comparable_world, native_rows
    before = native_counts(rows)
    staged = world.stage(world.staged_run(permits(1, 2)))
    assert staged.decision_class == "accept_comparable"
    prepared = accept_here(world, rows, world.propose(staged))
    assert prepared.document["decision"] == "accept_comparable"
    assert prepared.document["accepted_batch_id"] == staged.batch_id
    after = native_counts(rows)
    assert {k: after[k] - before[k] for k in after} == {
        "engine_p2.native_batch": 1,
        "engine_p2.native_batch_member": 2,
        "engine_p2.native_observation": 2,
        "engine_p2.native_intake_adapter": 2,
        "engine_p2.object_representation": 1,
        "g2_contract.outbox": 1,
    }
    assert _head(rows, world) == staged.batch_id
    inspected = read_native_batch(rows.conn, world.tenant, staged.batch_id)
    assert inspected is not None
    document = inspected.document
    assert document["completeness"] == "complete_in_frame"
    assert [o["id"] for o in document["observations"]] == [o["id"] for o in staged.observations]
    assert document["store_binding"]["policy_binding"]["gate_act"] == "store"
    assert all(o["policy_binding"]["gate_act"] == "extract" for o in document["observations"])
    stored = rows.value(
        "SELECT fingerprint FROM engine_p2.native_batch WHERE batch_id = %s", staged.batch_id
    )
    assert stored == fingerprint(prepared.document)
    decision = world.intake.decision(REALM, staged.decision_id, tenant_id=world.tenant)
    assert decision is not None and decision.accepted_batch_id == staged.batch_id


def test_a_comparable_head_advances_only_from_the_expected_head(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A second comparable batch names the first as its prior head; a proposal expecting any
    other head (or none) is refused stale and writes nothing."""
    world, rows = comparable_world, native_rows
    first = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(first))
    second = world.stage(world.staged_run(permits(1, 2)))
    stale = world.propose(second, head=None)
    before = native_counts(rows)
    with pytest.raises(AcceptanceRefusal) as refused:
        accept_here(world, rows, stale)
    assert (refused.value.kind, refused.value.code) == ("stale", "native_head_changed")
    assert native_counts(rows) == before
    world.intake.refuse(REALM, stale.proposal_id, "native_head_changed", now=world.tick())
    accept_here(world, rows, world.propose(second, head=first.batch_id))
    assert _head(rows, world) == second.batch_id
    prior = rows.value(
        "SELECT prior_batch_id FROM engine_p2.native_batch WHERE batch_id = %s", second.batch_id
    )
    assert prior == first.batch_id


def test_a_missing_required_partition_never_advances_the_comparable_head(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """AC1: a run whose required partition failed is decided ``reject`` with comparison blocked;
    nothing is written and the comparable head stays where it was, even though some pages were
    read (no retrospective narrower plan turns the failure into a success)."""
    world, rows = comparable_world, native_rows
    accepted = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(accepted))
    # A page that makes no progress while the source says more: the partition is partial.
    world.acquisition.exchange.script["/api/permits?offset=2"] = [ok(page(0, more=True, start=2))]
    run = world.run(ok(rows_page(permits(1, 2), more=True)))
    assert run.state in ("partial", "failed")
    staged = world.stage(run)
    assert staged.decision_class == "reject"
    assert staged.coverage["comparison"]["status"] == "blocked"
    assert staged.coverage["declared_frame"]["status"] in ("partial", "failed")
    before = native_counts(rows)
    prepared = accept_here(world, rows, world.propose(staged, head=accepted.batch_id))
    assert prepared.document["decision"] == "reject"
    assert prepared.document["accepted_batch_id"] is None
    assert "comparable_frame" in prepared.document["blocked_claims"]
    assert native_counts(rows) == before
    assert _head(rows, world) == accepted.batch_id


def test_a_mutable_sweep_is_accepted_as_positive_observations_without_moving_the_head(
    observation_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A complete mutable sweep is accepted as positive observations only: a batch is written,
    but it is no comparable head and allows no point-in-time absence."""
    world, rows = observation_world, native_rows
    staged = world.stage(world.staged_run(permits(1, 2)))
    prepared = accept_here(world, rows, world.propose(staged))
    assert prepared.document["decision"] == "accept_observation"
    assert "comparable_frame" in prepared.document["blocked_claims"]
    assert "not_observed_in_declared_view_only" in prepared.document["blocked_claims"]
    assert _head(rows, world) is None
    inspected = read_native_batch(rows.conn, world.tenant, staged.batch_id)
    assert inspected is not None and inspected.document["completeness"] == "partial"


def test_duplicate_rows_stay_distinct_observations_and_a_conflict_blocks_comparison(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """AC3: two identical rows of one key are two observations (``duplicate_identical``), both
    members of the accepted batch; a key seen with different content is ``conflicting`` and the
    frame is accepted as positive observations only (no last-row-wins)."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run([*permits(7), *permits(7)]))
    assert [o["key_status"] for o in staged.observations] == ["duplicate_identical"] * 2
    assert staged.decision_class == "accept_comparable"
    accept_here(world, rows, world.propose(staged))
    members = rows.value(
        "SELECT count(*) FROM engine_p2.native_batch_member WHERE batch_id = %s", staged.batch_id
    )
    assert members == 2
    conflicting = world.stage(world.staged_run([*permits(8), *permits(8, status="X")]))
    assert [o["key_status"] for o in conflicting.observations] == ["conflicting"] * 2
    assert conflicting.decision_class == "accept_observation"
    assert conflicting.coverage["comparison"]["status"] == "positive_observation_only"


def _reextract(world: IntakeWorld, accepted: Any) -> Any:
    """Revise the stream to parser 2, record its preservation profile and re-extract."""
    from tests.support.native_acceptance import profile_document

    acquisition = world.acquisition
    contracts = acquisition.contracts.contracts
    head = contracts.record(REALM, acquisition.stream.ref.id, tenant_id=world.tenant)
    assert head is not None
    body = head.head.body()
    parser = dict(body["parser_ref"]) | {"version": "2"}
    contracts.revise_stream(
        REALM, acquisition.stream.ref.id, body | {"parser_ref": parser}, "engineer", "c-parser-2",
        world.tick(), tenant_id=world.tenant,
    )  # fmt: skip
    profile = world.intake.record_profile(
        REALM, profile_document(acquisition, version="2"), tenant_id=world.tenant, now=world.tick()
    )
    return world.stage(
        world.acquisition.runs.run(REALM, accepted.run_id, tenant_id=world.tenant),
        profile_ref=profile["ref"], supersedes_batch_id=accepted.batch_id,
    )  # fmt: skip


def test_a_reextraction_changes_the_interpretation_and_keeps_the_capture_clock(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """AC3: a parser re-extraction of an accepted batch has new observation and extraction
    identities and a later interpretation time, the same origin and the original observation
    clock, supersedes each old observation and needs its own guarded acceptance."""
    world, rows = comparable_world, native_rows
    accepted = world.stage(world.staged_run(permits(1, 2)))
    accept_here(world, rows, world.propose(accepted))
    again = _reextract(world, accepted)
    old = {o["origin_observation_id"]: o for o in accepted.observations}
    for new in again.observations:
        before = old[new["origin_observation_id"]]
        assert new["id"] != before["id"]
        assert new["observation_clock"] == before["observation_clock"]
        assert new["interpretation_created_at"] > before["interpretation_created_at"]
        assert new["supersedes_native_observation_id"] == before["id"]
        assert new["parser_ref"]["version"] == "2"
        assert new["extraction_ref"] != before["extraction_ref"]
    assert again.state == "staged"
    accept_here(world, rows, world.propose(again, head=accepted.batch_id))
    superseded = rows.value(
        "SELECT supersedes_observation_id FROM engine_p2.native_observation"
        " WHERE observation_id = %s",
        again.observations[0]["id"],
    )
    assert superseded == accepted.observations[0]["id"]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("the same profile", id="profile-unchanged"),
        pytest.param("not accepted", id="not-accepted"),
    ],
)
def test_a_reextraction_needs_a_new_profile_of_an_accepted_batch(
    comparable_world: IntakeWorld, native_rows: CommitWorld, change: str
) -> None:
    """A re-extraction under the batch's own profile, or of a batch never accepted, is refused
    before anything is staged."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    if change == "the same profile":
        accept_here(world, rows, world.propose(staged))
    run = world.acquisition.runs.run(REALM, staged.run_id, tenant_id=world.tenant)
    assert run is not None
    with pytest.raises(AcceptanceRefusal) as refused:
        world.stage(run, supersedes_batch_id=staged.batch_id)
    assert refused.value.code == (
        "reextraction_profile_unchanged" if change == "the same profile"
        else "superseded_batch_not_accepted"
    )  # fmt: skip


def test_a_lost_commit_answer_is_reconciled_from_the_stored_batch_never_written_twice(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """When the commit's outcome is lost, the next attempt finds the stored batch carrying the
    pending decision's fingerprint and records that decision, writing nothing again."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged)
    prepared = accept_here(world, rows, proposal, record_it=False)
    world.intake.unknown(REALM, proposal.proposal_id, prepared.document)
    written = native_counts(rows)
    again = accept_here(world, rows, proposal)
    assert again.reconciled and again.document == prepared.document
    assert native_counts(rows) == written
    decision = world.intake.decision(REALM, staged.decision_id, tenant_id=world.tenant)
    assert decision is not None and decision.document == prepared.document
