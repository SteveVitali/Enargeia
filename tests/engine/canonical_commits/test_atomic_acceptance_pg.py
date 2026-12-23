"""TX-A accepts a connected change in one transaction: every owning scope's commit, change set,
frontier, head and outbox plus one group receipt, or nothing (D202 scenarios/31, R32)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, accept_change, stored_frontier
from engine.execution import cancel
from tests.support.canonical_commits import (
    ACCEPTED_HEAD,
    RETENTION,
    TENANT,
    CommitWorld,
    FixtureUse,
    accepted_proposal,
    context,
    d201_registry,
    d202_scenario,
    decoded,
    gates,
    only_a,
    single_owner_proposal,
    trusted_handler,
    two_scope_trace,
    validators,
)

pytestmark = pytest.mark.pg


def accept(world: CommitWorld, body: dict[str, Any] | None = None, **options: Any) -> Any:
    return accept_change(
        world.conn,
        decoded(body or accepted_proposal()),
        tenant_id=TENANT,
        validators=options.get("validators") or validators(),
        gates=options.get("gates") or gates(),
        retention_ref=RETENTION,
    )


def test_scenario_r32_one_participant_per_owner_one_atomic_group_receipt(
    commit_world: CommitWorld,
) -> None:
    """D202 scenarios/31 (R32): the A/B change commits A:2 and B:2 under one group G2 whose receipt
    names both members, their jobs, fences, participant keys and outboxes, the original input
    vector and the cumulative frontier {A:2, B:2} (the D201 trace's)."""
    assert d202_scenario(31)["id"] == "R32"
    before = commit_world.written()
    accepted = accept(commit_world)
    after = commit_world.written()
    assert {k: after[k] - before[k] for k in after} == {
        "g2_contract.commit_point": 2,
        "g2_contract.outbox": 2,
        "engine_p2.commit_group": 1,
        "engine_p2.commit_group_member": 2,
        "engine_p2.change_set": 2,
        "engine_p2.commit_requirement": 4,
        "engine_p2.operation_effect": 1,
        "engine_p2.operation_effect_outcome": 1,
        "engine_p2.accepted_artifact": 1,
        "engine_p2.artifact_version": 3,
    }
    expected = d201_registry(6)  # the registry's G2 receipt
    receipt = accepted.receipt
    for member in ("group_id", "root_budget_id", "effect_key", "effect_fingerprint", "members",
                   "input_vector", "dependency_frontier"):  # fmt: skip
        assert receipt[member] == expected[member], member
    assert accepted.members == (("A", 2), ("B", 2)) and not accepted.replayed
    trace = two_scope_trace()
    for row in trace["frontiers"][:2]:
        stored = stored_frontier(commit_world.conn, (row["scope"], row["cut"]))
        assert stored == {c["scope_id"]: c["sequence"] for c in row["requires"]}
    change_sets = commit_world.conn.execute(
        "SELECT change_set_id, group_id, scope_id, knowledge_sequence, job_id, root_ledger_id,"
        " manifest_kind, manifest_id, manifest_version, manifest_scope,"
        " manifest_knowledge_sequence FROM engine_p2.change_set ORDER BY change_set_id"
    ).fetchall()
    assert change_sets == [
        (c["change_set_id"], c["group_id"], c["scope_id"], c["knowledge_sequence"], c["job_id"],
         c["root_ledger_id"], c["manifest"]["kind"], c["manifest"]["id"],
         c["manifest"]["version"], c["manifest_scope"], c["manifest_knowledge_sequence"])
        for c in trace["change_sets"]
    ]  # fmt: skip
    assert commit_world.head("A") == commit_world.head("B") == (ACCEPTED_HEAD, 2)
    states = commit_world.conn.execute(
        "SELECT outbox_id, state, kind FROM g2_contract.outbox ORDER BY outbox_id"
    ).fetchall()
    assert states == [("outbox-G2-A", "pending", "publish"), ("outbox-G2-B", "pending", "publish")]


def test_the_receipt_is_a_stored_d201_logical_artifact(commit_world: CommitWorld) -> None:
    """The receipt, effect and attempt are registered artifacts whose digests the one codec
    recomputes, and the effect reservation names the effect artifact as its subject."""
    from engine.codec import owner_digest

    accepted = accept(commit_world)
    rows = commit_world.conn.execute(
        "SELECT kind, body, digest FROM engine_p2.artifact_version WHERE producer ="
        " 'canonical commits' ORDER BY kind"
    ).fetchall()
    assert [r[0] for r in rows] == ["CanonicalChangeEffect", "ChangeAttempt", "CommitGroupReceipt"]
    for _, body, digest in rows:
        assert owner_digest("logical-artifact/1", body).hex == digest == body["artifact"]["digest"]
    subject = commit_world.value("SELECT subject_kind, subject_id FROM engine_p2.operation_effect")
    assert subject == ("CanonicalChangeEffect", accepted.receipt["effect_ref"]["id"])


def nothing_written(world: CommitWorld, before: dict[str, int]) -> None:
    assert world.written() == before
    assert world.head("A") == ("native-registration-1", 1)
    assert world.head("B")[0] == "native-registration-1"


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        pytest.param(lambda w: w.refence("job-B"), "stale_fence", id="b-old-fence"),
        pytest.param(
            lambda w: cancel(w.conn, "cancel-B", "authority:fixture", context("B")),
            "stale_fence", id="b-cancelled",
        ),
        pytest.param(
            lambda w: w.x("UPDATE j1_contract.job SET root_ledger_id = 'ledger-job-B'"
                          " WHERE job_id = 'job-B'"),
            "participant_root", id="b-another-root",
        ),
        pytest.param(
            lambda w: w.x("UPDATE g2_contract.control_scope SET barrier_installed = true"
                          " WHERE scope_id = 'B'"),
            "control_unavailable", id="b-barrier",
        ),
        pytest.param(
            lambda w: w.x("UPDATE g2_contract.control_scope SET policy_epoch = 4"
                          " WHERE scope_id = 'B'"),
            "policy_epoch_changed", id="b-policy-epoch",
        ),
        pytest.param(
            lambda w: w.x("UPDATE engine_p2.canonical_head SET revision = 2"
                          " WHERE scope_id = 'B'"),
            "stale_head", id="b-head",
        ),
    ],
)  # fmt: skip
def test_any_participant_failure_writes_no_side(
    commit_world: CommitWorld, fault: Any, code: str
) -> None:
    """D201 trace all_or_none: a B fence, cancellation, root, control, policy or head failure
    aborts both commits, heads and outboxes and the group; no first-scope acceptance."""
    fault(commit_world)
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world)
    assert caught.value.code == code
    nothing_written(commit_world, before)


def test_a_use_the_gate_denies_for_b_writes_nothing(commit_world: CommitWorld) -> None:
    use = FixtureUse(denied={"correction-fixture-use-store"})
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, gates=gates(use))
    assert (caught.value.code, caught.value.disposition) == ("use_denied", "forbidden")
    nothing_written(commit_world, before)


def test_a_validator_refusal_writes_nothing(commit_world: CommitWorld) -> None:
    handler = trusted_handler(refusal=CommitRefusal("impact_incomplete", "invalid"))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, validators=validators(handler))
    assert caught.value.code == "impact_incomplete"
    nothing_written(commit_world, before)


def test_a_change_with_no_installed_subtype_is_never_executed(commit_world: CommitWorld) -> None:
    """The dispatch refuses before any statement: the trusted handler is never called and the
    database is untouched."""
    from engine.canonical_commits import NO_VALIDATORS

    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            commit_world.conn, decoded(accepted_proposal()), tenant_id=TENANT,
            validators=NO_VALIDATORS, gates=gates(), retention_ref=RETENTION,
        )  # fmt: skip
    assert caught.value.code == "subtype_unavailable"
    nothing_written(commit_world, before)


def test_a_single_scope_change_on_kernel_registered_jobs(commit_world: CommitWorld) -> None:
    """A single-owner group needs no cross-scope participant: job-A, registered and claimed
    through the kernel, accepts A:2 alone, and its frontier requires only A."""
    body = single_owner_proposal(commit_world, ["A"])
    accepted = accept(commit_world, body, validators=validators(trusted_handler(shape=only_a)))
    assert accepted.members == (("A", 2),)
    assert stored_frontier(commit_world.conn, ("A", 2)) == {"A": 2}
    assert commit_world.head("B") == ("native-registration-1", 1)


def test_a_read_only_scope_needs_current_control_but_no_job(commit_world: CommitWorld) -> None:
    """B is read, not owned: no participant job is invented for it and it gets no commit, but
    its frontier is consumed (A:2 requires B:1) and its control must be current."""
    body = single_owner_proposal(commit_world, ["A", "B"])
    accepted = accept(commit_world, body, validators=validators(trusted_handler(shape=only_a)))
    assert accepted.members == (("A", 2),)
    assert stored_frontier(commit_world.conn, ("A", 2)) == {"A": 2, "B": 1}
    assert commit_world.value("SELECT knowledge_high_water FROM g2_contract.control_scope"
                              " WHERE scope_id = 'B'") == 1  # fmt: skip


@pytest.mark.parametrize(
    "fault",
    [
        pytest.param("barrier_installed = true", id="barrier"),
        pytest.param("control_available = false", id="unavailable"),
    ],
)
def test_a_read_only_scope_without_current_control_refuses(
    commit_world: CommitWorld, fault: str
) -> None:
    body = single_owner_proposal(commit_world, ["A", "B"])
    commit_world.x(f"UPDATE g2_contract.control_scope SET {fault} WHERE scope_id = 'B'")
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, body, validators=validators(trusted_handler(shape=only_a)))
    assert (caught.value.code, caught.value.detail) == ("control_unavailable", "B")
    assert commit_world.written() == before
