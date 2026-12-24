"""One stable effect per ``(root, canonical_change, effect_key)``: a changed fingerprint conflicts
before any completed shortcut; a re-fenced retry of the same effect returns the original receipt
only after every current gate (D201 §4.5 and x-semantic-rules/16, /35)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, accept_change
from engine.execution import cancel
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    FixtureUse,
    accepted_proposal,
    context,
    d201_designed_fixture,
    d201_example,
    d202_scenario,
    decoded,
    gates,
    refingerprint,
    validators,
)

pytestmark = pytest.mark.pg


def accept(world: CommitWorld, body: dict[str, Any], use: FixtureUse | None = None) -> Any:
    return accept_change(
        world.conn, decoded(body), tenant_id=TENANT, validators=validators(), gates=gates(use),
        retention_ref=RETENTION,
    )  # fmt: skip


def lost_acknowledgement(world: CommitWorld) -> Any:
    """Attempt-1 commits; its acknowledgement is lost, so both holders record a transient
    failure and their jobs are claimed again at fence 2."""
    first = accept(world, accepted_proposal())
    world.refence("job-A")
    world.refence("job-B")
    assert world.claims["job-A"].fence == world.claims["job-B"].fence == 2
    return first


def test_schema_example_23_refenced_same_effect_returns_the_original_receipt(
    commit_world: CommitWorld,
) -> None:
    """D201 schema example 23 (and D202 scenarios/34, R35): the same fingerprint at fence 2 with
    current leases, cancellation and use returns the original G2 receipt unchanged; no new
    commit, effect, outcome, outbox or head move."""
    assert d202_scenario(34)["id"] == "R35"
    first = lost_acknowledgement(commit_world)
    before = commit_world.written()
    use = FixtureUse()
    again = accept(commit_world, d201_example(23)["instance"], use)
    assert again.replayed and again.receipt == first.receipt
    assert again.receipt_ref == first.receipt_ref and again.members == first.members
    assert commit_world.written() == before
    # Every participant binding in its own scope, then the read binding in each read scope it
    # stands for (A and B, both at epoch 3): all judged now (ADR-164 §2).
    derive, store = "correction-fixture-use-derive", "correction-fixture-use-store"
    assert use.judged == [(derive, "A"), (store, "A"), (derive, "B"), (store, "B"),
                          (derive, "A"), (derive, "B")]  # fmt: skip


def test_a_retry_still_at_the_old_fence_is_refused_after_refencing(
    commit_world: CommitWorld,
) -> None:
    lost_acknowledgement(commit_world)
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, accepted_proposal())  # attempt-1 at fence 1
    assert (caught.value.code, caught.value.disposition) == ("stale_fence", "stale")


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        pytest.param(
            lambda w: cancel(w.conn, "cancel-B", "authority:fixture", context("B")),
            "stale_fence", id="cancelled-since",
        ),
        pytest.param(
            lambda w: w.x("UPDATE g2_contract.control_scope SET control_available = false"
                          " WHERE scope_id = 'A'"),
            "control_unavailable", id="control-lost",
        ),
    ],
)  # fmt: skip
def test_a_completed_effect_is_not_returned_without_current_gates(
    commit_world: CommitWorld, fault: Any, code: str
) -> None:
    """No completed-result shortcut bypasses current authority."""
    lost_acknowledgement(commit_world)
    fault(commit_world)
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, d201_example(23)["instance"])
    assert caught.value.code == code


def test_a_denied_use_withholds_the_completed_receipt(commit_world: CommitWorld) -> None:
    lost_acknowledgement(commit_world)
    with pytest.raises(CommitRefusal) as caught:
        accept(
            commit_world,
            d201_example(23)["instance"],
            FixtureUse(denied={"correction-fixture-use-derive"}),
        )
    assert caught.value.code == "use_denied"


def test_old_expected_heads_are_not_reapplied_to_a_completed_effect(
    commit_world: CommitWorld,
) -> None:
    """After acceptance the heads moved to revision 2; the retry still expects revision 1 and
    is answered with the original receipt, not ``stale_head``."""
    first = lost_acknowledgement(commit_world)
    assert commit_world.head("A")[1] == 2
    assert accept(commit_world, d201_example(23)["instance"]).receipt == first.receipt


def test_scenario_r36_same_key_changed_effect_conflicts(commit_world: CommitWorld) -> None:
    """D202 scenarios/35 (R36): the same effect key with a changed lineage digest conflicts,
    before and after acceptance; the original reservation stays."""
    assert d202_scenario(35)["id"] == "R36"
    accept(commit_world, accepted_proposal())
    changed = accepted_proposal()
    changed["effect"]["lineage_manifest"]["digest"] = "c" * 64
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, refingerprint(changed))
    assert (caught.value.code, caught.value.disposition) == ("effect_conflict", "conflict")
    assert commit_world.written() == before


def test_a_replan_takes_a_new_key_and_a_new_group_under_the_same_root(
    commit_world: CommitWorld,
) -> None:
    """A group ID already used by another effect conflicts; a new key and group are a new
    effect whose acceptance is checked in full (here the content manifest it names is already
    accepted, so the replan needs a new manifest)."""
    accept(commit_world, accepted_proposal())
    replan = accepted_proposal()
    replan["effect"]["effect_key"] = "accept-AB-replan"
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, refingerprint(replan))
    assert caught.value.code == "group_conflict"
    replan["effect"]["group_id"] = "G3"
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, refingerprint(replan))
    assert caught.value.code == "manifest_accepted"


def test_scenario_r19_a_stale_head_and_fence_accept_nothing(commit_world: CommitWorld) -> None:
    """D202 scenarios/18 (R19): staged against head h1 at fence 1, current head h2 at fence 2:
    stale, zero accepted effects and zero outbox effects; the next step is a replan under the
    current head and the original root."""
    scenario = d202_scenario(18)
    assert scenario["expected"]["apply"] == "stale"
    commit_world.x(
        "UPDATE engine_p2.canonical_head SET version = 'h2', revision = 2 WHERE scope_id = 'A'"
    )
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, accepted_proposal())
    assert (caught.value.code, caught.value.disposition) == ("stale_head", "stale")
    commit_world.refence("job-A")
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, accepted_proposal())
    assert caught.value.code == "stale_fence"
    after = commit_world.written()
    assert after["engine_p2.operation_effect"] == before["engine_p2.operation_effect"] == 0
    assert after["g2_contract.outbox"] == before["g2_contract.outbox"] == 0


def test_designed_fixture_v14_exactly_one_effect_or_none(commit_world: CommitWorld) -> None:
    """D201 x-designed-fixtures/13 (V14), in one connection: an old fence is rejected, the
    current attempt accepts once, and the unknown-outcome retry under the same key and root
    reconciles to that one receipt."""
    fixture = d201_designed_fixture(13)
    assert fixture["id"] == "D201-V14"
    first = lost_acknowledgement(commit_world)
    with pytest.raises(CommitRefusal):
        accept(commit_world, accepted_proposal())
    again = accept(commit_world, d201_example(23)["instance"])
    assert again.receipt_ref == first.receipt_ref
    assert commit_world.count("engine_p2.commit_group") == 1
