"""What may become a stream's accepted interpretation, and in which order (ADR-172 §§2-5; C201
I06, I10, I20; F2 ``accept``): a run's captures have one live interpretation, an older capture
never becomes the comparable head, an observation batch never takes the head, a re-extraction
keeps its origin's epoch and key and supersedes the current interpretation only, and the act
judges the extraction grant, the retained bytes and its own writes as one unit."""

from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest

from engine.native_acceptance import AcceptanceRefusal, NativeIntake, comparable_head
from tests.support.acquisition import ok, page
from tests.support.canonical_commits import RETENTION, CommitWorld
from tests.support.native_acceptance import (
    IntakeWorld,
    accept_here,
    native_counts,
    permits,
    profile_document,
    rows_page,
)
from tests.support.native_contracts import REALM
from tests.support.use_policy import FP_ID, FP_R2, R1, R2, R3

pytestmark = pytest.mark.pg


def _head(rows: CommitWorld, world: IntakeWorld) -> str | None:
    stream = world.acquisition.stream.ref.id
    epoch = world.acquisition.stream.body()["source_epoch"]
    return comparable_head(rows.conn, "A", stream, str(epoch))


def _refused(call: Any) -> AcceptanceRefusal:
    with pytest.raises(AcceptanceRefusal) as refused:
        call()
    return refused.value


def _revise(world: IntakeWorld, parser: str, **members: Any) -> dict[str, Any]:
    """Revise the stream to parser ``parser`` (and ``members``) and record its profile."""
    contracts = world.acquisition.contracts.contracts
    head = contracts.record(REALM, world.acquisition.stream.ref.id, tenant_id=world.tenant)
    assert head is not None
    body = head.head.body()
    contracts.revise_stream(
        REALM, world.acquisition.stream.ref.id,
        body | {"parser_ref": dict(body["parser_ref"]) | {"version": parser}} | members,
        "engineer", f"revise-parser-{parser}", world.tick(), tenant_id=world.tenant,
    )  # fmt: skip
    return world.intake.record_profile(
        REALM, profile_document(world.acquisition, version=parser), tenant_id=world.tenant,
        now=world.tick(),
    )  # fmt: skip


def _reextract(world: IntakeWorld, batch: Any, profile: dict[str, Any]) -> Any:
    run = world.acquisition.runs.run(REALM, batch.run_id, tenant_id=world.tenant)
    return world.stage(run, profile_ref=profile["ref"], supersedes_batch_id=batch.batch_id)


def test_an_older_capture_accepted_late_never_becomes_the_comparable_head(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """Two complete frames proposed out of capture order: the newer is the head, and the older
    one, proposed against it, is refused (``capture_not_after_head``); nothing is written."""
    world, rows = comparable_world, native_rows
    older = world.staged_run(permits(1, 2))
    world.tick(120)
    newer = world.stage(world.staged_run(permits(1, 2, 3)))
    accept_here(world, rows, world.propose(newer))
    late = world.stage(older)
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(world, rows, world.propose(late, head=newer.batch_id)))
    assert (refused.kind, refused.code) == ("conflict", "capture_not_after_head")
    assert native_counts(rows) == before
    assert _head(rows, world) == newer.batch_id


def test_a_run_is_staged_once_while_an_interpretation_of_it_stands(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """While an intake of a run is staged, and after it is accepted, the run is not staged again
    (no second batch of the same captures; a parser change is a re-extraction)."""
    world, rows = comparable_world, native_rows
    run = world.staged_run(permits(1, 2))
    first = world.stage(run)
    assert _refused(lambda: world.stage(run)).code == "run_already_staged"
    accept_here(world, rows, world.propose(first))
    assert _refused(lambda: world.stage(run)).code == "run_already_staged"
    assert len(world.intake.staged_list(REALM, tenant_id=world.tenant)) == 1


def test_a_rejected_run_may_be_staged_again(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A run decided ``reject`` leaves no interpretation standing: it may be staged again."""
    world, rows = comparable_world, native_rows
    world.acquisition.exchange.script["/api/permits?offset=2"] = [ok(page(0, more=True, start=2))]
    run = world.run(ok(rows_page(permits(1, 2), more=True)))
    rejected = world.stage(run)
    assert accept_here(world, rows, world.propose(rejected)).document["decision"] == "reject"
    again = world.stage(run)
    assert again.batch_id != rejected.batch_id and again.state == "staged"


def test_after_a_restart_a_run_already_accepted_is_never_accepted_again(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """The stored batches decide too: an intake registry that lost its state (D-DISC03C-1)
    stages the accepted run again, but its acceptance is refused (``run_already_accepted``)."""
    world, rows = comparable_world, native_rows
    run = world.staged_run(permits(1, 2))
    accept_here(world, rows, world.propose(world.stage(run)))
    fresh = NativeIntake(world.acquisition.runs, world.acquisition.contracts.contracts)
    fresh.record_profile(
        REALM, profile_document(world.acquisition), tenant_id=world.tenant, now=world.tick()
    )
    restarted = dataclasses.replace(world, intake=fresh, admitted=[])
    again = restarted.stage(run)
    proposal = restarted.propose(again, head=_head(rows, world))
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(restarted, rows, proposal))
    assert (refused.kind, refused.code) == ("conflict", "run_already_accepted")
    assert native_counts(rows) == before


def test_an_observation_batch_after_a_comparable_one_leaves_the_head_alone(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A conflicting frame accepted as positive observations after a comparable batch has no
    prior head and does not reset the head; the next comparable frame chains on the first."""
    world, rows = comparable_world, native_rows
    first = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(first))
    sweep = world.stage(world.staged_run([*permits(8), *permits(8, status="X")]))
    assert sweep.decision_class == "accept_observation"
    accept_here(world, rows, world.propose(sweep, head=first.batch_id))
    prior = rows.value(
        "SELECT prior_batch_id FROM engine_p2.native_batch WHERE batch_id = %s", sweep.batch_id
    )
    assert prior is None
    assert _head(rows, world) == first.batch_id
    second = world.stage(world.staged_run(permits(1, 2)))
    accept_here(world, rows, world.propose(second, head=first.batch_id))
    assert _head(rows, world) == second.batch_id


@pytest.mark.parametrize(
    ("member", "value"),
    [
        pytest.param("source_epoch", "2031-portal-v3", id="epoch"),
        pytest.param("key_selectors", ["STATUS"], id="key"),
    ],
)
def test_a_reextraction_never_relabels_its_captures(
    comparable_world: IntakeWorld, native_rows: CommitWorld, member: str, value: Any
) -> None:
    """A re-extraction under a profile of a later stream version whose epoch or native key
    differs from the run's is refused: the captures keep the epoch and key they were made under
    (no new comparable chain in an epoch nothing was captured in)."""
    world, rows = comparable_world, native_rows
    accepted = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(accepted))
    changes: dict[str, Any] = {member: value}
    if member == "source_epoch":  # a new epoch needs new capability evidence
        body = world.acquisition.stream.body()
        changes["capabilities"] = [
            c | {"status": "documented_only",
                 "evidence_refs": [e for e in c["evidence_refs"]
                                   if e["kind"] != "capability_observation"]}
            for c in body["capabilities"]
        ]  # fmt: skip
    profile = _revise(world, "2", **changes)
    refused = _refused(lambda: _reextract(world, accepted, profile))
    assert (refused.kind, refused.code) == ("invalid", f"reextraction_changes_{member}")


def test_a_second_reextraction_of_one_batch_is_refused(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """A re-extraction supersedes the current interpretation only: while one re-extraction of a
    batch stands, another of the same batch is refused (no supersession fork); the next one
    supersedes the re-extraction."""
    world, rows = comparable_world, native_rows
    accepted = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(accepted))
    again = _reextract(world, accepted, _revise(world, "2"))
    third = _revise(world, "3")
    assert _refused(lambda: _reextract(world, accepted, third)).code == "reextraction_superseded"
    accept_here(world, rows, world.propose(again, head=accepted.batch_id))
    assert _refused(lambda: _reextract(world, accepted, third)).code == "reextraction_superseded"
    latest = _reextract(world, again, third)
    assert {o["supersedes_native_observation_id"] for o in latest.observations} == {
        o["id"] for o in again.observations
    }


def test_an_extraction_grant_not_valid_at_the_act_is_refused_there(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """The observations' ``extract`` evaluation is judged again at the act on its own: staged
    under an extraction review valid from a later instant than the act (no policy epoch moves,
    the ``store`` evaluation still permits), the acceptance is refused ``extract_*`` and writes
    nothing (review MINOR-1, mutant A4)."""
    world, rows = comparable_world, native_rows
    later = world.now + timedelta(hours=2)
    extract = world.use_review(
        (R1, R2, R3), (FP_ID, FP_R2), act="extract", valid_from=world.now + timedelta(hours=1)
    )
    staged = world.stage(world.staged_run(permits(1)), extract_evaluation_id=extract, now=later)
    proposal = world.propose(staged)
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(world, rows, proposal))
    assert refused.kind == "forbidden" and refused.code.startswith("extract_"), refused.code
    assert native_counts(rows) == before


def test_bytes_no_longer_retained_are_never_accepted(
    comparable_world: IntakeWorld, native_rows: CommitWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The captured bodies the observations were parsed from are judged retained at the act
    (ADR-172 §6; the provenance half is D-DISC03C-9)."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged)
    monkeypatch.setattr(world.acquisition.runs, "retained_bytes", lambda held: None)
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(world, rows, proposal))
    assert (refused.kind, refused.code) == ("unavailable", "evidence_not_retained")
    assert native_counts(rows) == before


def test_a_refusal_inside_the_write_leaves_nothing_in_the_callers_transaction(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """An evidence object already held under the batch's object identity with other bytes is
    refused (``evidence_object_conflict``) after the outbox row was inserted; the write's
    savepoint takes that row back, so a composing caller that keeps its transaction keeps
    nothing of the refused acceptance."""
    world, rows = comparable_world, native_rows
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged)
    rows.x(
        "INSERT INTO engine_p2.object_representation VALUES (%s, 'A', %s, 'original_bytes', 10,"
        " 'application/json', %s, clock_timestamp(), 'verified')",
        f"native-evidence-{staged.evidence[0][0]}", "cd" * 32, RETENTION,
    )  # fmt: skip
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(world, rows, proposal))
    assert (refused.kind, refused.code) == ("conflict", "evidence_object_conflict")
    assert native_counts(rows) == before


def test_a_frame_captured_at_the_heads_own_instant_never_advances_it(
    comparable_world: IntakeWorld, native_rows: CommitWorld
) -> None:
    """D-DISC03C-14 (c): the head advances only for a capture strictly after its latest one; a
    second complete frame whose capture ends at exactly the head's latest capture instant is
    refused (``capture_not_after_head``) and nothing is written."""
    world, rows = comparable_world, native_rows
    start = world.acquisition.clock_at[0]
    first = world.stage(world.staged_run(permits(1, 2)))
    accept_here(world, rows, world.propose(first))
    world.acquisition.clock_at[0] = start  # the second run captures at the same instants
    same = world.stage(world.staged_run(permits(1, 2, 3)))
    ends = {str(o["observation_clock"]["upper"]) for o in (*first.observations, *same.observations)}
    assert len(ends) == 1
    before = native_counts(rows)
    refused = _refused(lambda: accept_here(world, rows, world.propose(same, head=first.batch_id)))
    assert (refused.kind, refused.code) == ("conflict", "capture_not_after_head")
    assert native_counts(rows) == before
    assert _head(rows, world) == first.batch_id
