"""A refusal leaves nothing in the caller's transaction, whenever it comes; the transaction checks,
stores and fingerprints only its own decoding and its own reads, never what the caller or the
validator holds; derived identities never collide; and every gate answer is reported as what it is
(ADR-164 §§3, 5, 7)."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import (
    Allocation,
    CommitRefusal,
    PendingChange,
    ValidatedChange,
    accept_change,
)
from engine.canonical_commits import acceptance as acceptance_module
from engine.codec import owner_digest
from engine.execution import read_ledger
from tests.support.canonical_commits import (
    ACCEPTED_HEAD,
    RETENTION,
    ROOT,
    TENANT,
    CommitWorld,
    FixtureUse,
    accepted_proposal,
    decoded,
    gates,
    kernel_writes_unguarded,
    only_a,
    refingerprint,
    single_owner_proposal,
    trusted_handler,
    validators,
    with_vector,
    without_artifact,
)

pytestmark = pytest.mark.pg

DERIVE = "correction-fixture-use-derive"
STORE = "correction-fixture-use-store"
OTHER = '["assertion_effects","other-status"]'


def accept(world: CommitWorld, body: dict[str, Any] | Any, **options: Any) -> Any:
    return accept_change(
        world.conn,
        body if not isinstance(body, dict) else decoded(body),
        tenant_id=options.get("tenant_id", TENANT),
        validators=options.get("validators") or validators(trusted_handler(shape=only_a)),
        gates=options.get("gates") or gates(),
        retention_ref=RETENTION,
    )


def refused(world: CommitWorld, body: Any, **options: Any) -> CommitRefusal:
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(world, body, **options)
    assert world.written() == before
    return caught.value


def high_water(world: CommitWorld, scope: str) -> int:
    return int(
        world.value(
            "SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = %s", scope
        )
    )


# --- §3: one savepoint ---------------------------------------------------------------------


def test_a_refusal_after_the_writes_began_leaves_nothing_in_the_callers_transaction(
    commit_world: CommitWorld,
) -> None:
    """Audit F3 / review MINOR-1: A's prefix A:1 has no retained frontier and the change read A
    at 0, so the member A:2 is refused only after its commit point and the high-water update were
    written. The caller's transaction is as before, and still usable."""
    body = with_vector(single_owner_proposal(commit_world, []), [("A", 0)])
    body["attempt"]["read_policy_bindings"] = []
    refingerprint(body)
    commit_world.x("DELETE FROM engine_p2.commit_requirement WHERE scope_id = 'A'")
    before, mark = commit_world.written(), high_water(commit_world, "A")
    with pytest.raises(CommitRefusal) as caught:
        accept(commit_world, body)
    assert caught.value.code == "frontier_unavailable"
    assert commit_world.written() == before and high_water(commit_world, "A") == mark
    assert commit_world.value("SELECT 1") == 1


def test_a_validators_own_writes_are_rolled_back_with_its_refusal(
    commit_world: CommitWorld,
) -> None:
    class Writing:
        identity = trusted_handler().identity

        def validate(self, conn: Any, change: PendingChange) -> ValidatedChange:
            conn.execute(
                "UPDATE g2_contract.control_scope SET review_at = review_at + interval '1 day'"
            )
            raise CommitRefusal("impact_incomplete", "invalid")

    before = commit_world.value("SELECT array_agg(review_at ORDER BY scope_id) FROM"
                                " g2_contract.control_scope")  # fmt: skip
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]),
                      validators=validators(Writing()))  # fmt: skip
    assert refusal.code == "impact_incomplete"
    after = commit_world.value("SELECT array_agg(review_at ORDER BY scope_id) FROM"
                               " g2_contract.control_scope")  # fmt: skip
    assert after == before


# --- §5: the validator's copies ------------------------------------------------------------


def test_a_validator_rewriting_its_allocation_copy_cannot_pass_another_allocation(
    commit_world: CommitWorld,
) -> None:
    """Audit F5: rewriting the resolved allocation body in memory used to make the kernel compare
    the validator's allocation with the rewritten body."""

    def forged(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
        stored = change.references["allocation_manifest_ref"].body
        assert stored is not None
        stored["allocations"] = [{"effect_key": OTHER, "owning_scope_id": "A"}]  # type: ignore[index]
        return ValidatedChange((Allocation(OTHER, "A"),), result.head_changes)

    vs = validators(trusted_handler(shape=forged))
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), validators=vs)
    assert (refusal.code, refusal.detail) == ("allocation_manifest", "not the stored allocation")


def test_a_validator_changing_its_proposal_copy_changes_nothing_stored(
    commit_world: CommitWorld,
) -> None:
    def mutate(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
        change.proposal._body["effect"]["requested_operation"] = "retraction"  # type: ignore[index]
        return only_a(change, result)

    body = single_owner_proposal(commit_world, ["B"])
    accept(commit_world, body, validators=validators(trusted_handler(shape=mutate)))
    stored = commit_world.value(
        "SELECT proposal_body FROM engine_p2.change_set WHERE group_id = 'G-A'"
    )
    effect = commit_world.value(
        "SELECT body FROM engine_p2.artifact_version WHERE artifact_id = 'effect:G-A'"
    )
    requested = body["effect"]["requested_operation"]
    assert requested != "retraction"
    assert stored["effect"]["requested_operation"] == effect["requested_operation"] == requested
    assert owner_digest("canonical-change/2", stored).hex == body["fingerprint"]


def test_the_fingerprint_is_recomputed_after_validation(
    commit_world: CommitWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the validator handed the transaction's own proposal (as before the copies), a change
    of its body is caught by the recomputed fingerprint."""

    def aliased(
        proposal: Any, references: Any, heads: Any, tenant: str, now: Any, allocation: Any
    ) -> Any:
        return PendingChange(proposal, references, heads, tenant, now, allocation)

    def mutate(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
        change.proposal._body["effect"]["requested_operation"] = "retraction"  # type: ignore[index]
        return only_a(change, result)

    monkeypatch.setattr(acceptance_module, "_pending", aliased)
    vs = validators(trusted_handler(shape=mutate))
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), validators=vs)
    assert refusal.code == "fingerprint_mismatch"


# --- §7: forged proposals ------------------------------------------------------------------


def test_a_replaced_proposal_is_refused(commit_world: CommitWorld) -> None:
    """Audit F7: ``dataclasses.replace`` with a fake key and fingerprint was accepted."""
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    forged = dataclasses.replace(proposal, effect_key="forged-key", fingerprint="cd" * 32)
    refusal = refused(commit_world, forged)
    assert (refusal.code, refusal.detail) == ("proposal_shape", "not the decoding of its own body")


def test_a_proposal_whose_body_changed_after_decoding_is_refused(
    commit_world: CommitWorld,
) -> None:
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    proposal._body["effect"]["requested_operation"] = "retraction"  # type: ignore[index]
    assert refused(commit_world, proposal).code == "fingerprint_mismatch"


# --- §7: derived identities ---------------------------------------------------------------


def test_a_derived_identity_another_row_holds_is_an_identifier_conflict(
    commit_world: CommitWorld,
) -> None:
    """Group ``G-A`` in scope ``A`` derives the outbox ``outbox-G%2DA-A``; another writer already
    holds it, so the write is refused as a typed conflict (never a raw unique violation)."""
    commit_world.x(
        "INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
        " dependency_id, state, fence, max_attempts, deadline) VALUES ('outbox-G%%2DA-A', 'A',"
        " %s, 'cleanup', 'another-writer', 'another', 'pending', 0, 1, clock_timestamp())",
        TENANT,
    )
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]))
    assert (refusal.code, refusal.disposition) == ("identifier_conflict", "conflict")


def test_member_identities_are_escaped(commit_world: CommitWorld) -> None:
    accept(commit_world, single_owner_proposal(commit_world, ["B"]))
    row = commit_world.value(
        "SELECT m.participant_effect_key, m.outbox_id, c.change_set_id, p.commit_id"
        " FROM engine_p2.commit_group_member m"
        " JOIN engine_p2.change_set c ON c.group_id = m.group_id"
        " JOIN g2_contract.commit_point p ON p.scope_id = m.scope_id"
        " AND p.sequence = m.knowledge_sequence WHERE m.group_id = 'G-A'"
    )
    assert row == ("G%2DA:A", "outbox-G%2DA-A", "G%2DA-A", "canonical-commit:G%2DA:A")


# --- §7: the group check comes after the gates and is the tenant's ------------------------


def test_a_used_group_id_is_answered_only_after_the_current_gates(
    commit_world: CommitWorld,
) -> None:
    """Audit F9: with every use denied the answer was ``group_conflict``."""
    accept(commit_world, single_owner_proposal(commit_world, ["B"]))
    body = accepted_proposal()
    body["effect"]["group_id"] = "G-A"
    denied = FixtureUse(denied={DERIVE, STORE})
    refusal = refused(commit_world, refingerprint(body), validators=validators(),
                      gates=gates(denied))  # fmt: skip
    assert refusal.code == "use_denied"
    refusal = refused(commit_world, refingerprint(body), validators=validators())
    assert refusal.code == "group_conflict"


def test_another_tenants_group_id_is_never_looked_up(commit_world: CommitWorld) -> None:
    """A group of another tenant is not answered as ``group_conflict``: only the write itself
    finds the identity taken, after every gate."""
    commit_world.x("INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
    commit_world.root("job-R2", "A", "cancel-R2", ledger="root-2")
    held = commit_world.claim("job-R2", scope="A")
    content = commit_world.value(
        "SELECT body FROM engine_p2.artifact_version WHERE kind = 'ContentManifest'"
    )
    body = single_owner_proposal(commit_world, ["B"])
    effect = body["effect"]
    effect["root_budget_id"], effect["effect_key"] = "root-2", "accept-root-2"
    effect["proposed_content_manifest"] = commit_world.stage_sealed(
        "ContentManifest", "content-root-2", without_artifact(content)
    )
    body["attempt"]["participants"][0].update(
        job_id="job-R2", fence=held.fence, cancellation_scope_id="cancel-R2"
    )
    body["effect"]["expected_heads"] = []
    accept(commit_world, refingerprint(body))
    commit_world.x("UPDATE j1_contract.job SET tenant_id = 't2' WHERE job_id = 'job-R2'")
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]))
    assert (refusal.code, refusal.disposition) == ("identifier_conflict", "conflict")


# --- gate answers --------------------------------------------------------------------------


def test_a_gate_that_times_out_is_unknown(commit_world: CommitWorld) -> None:
    """Review mutant R09."""
    use = FixtureUse(raising={DERIVE: TimeoutError("policy service timed out")})
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), gates=gates(use))
    assert (refusal.code, refusal.disposition) == ("current_use_unknown", "unavailable")


def test_a_gate_that_fails_is_a_typed_refusal_with_nothing_written(
    commit_world: CommitWorld,
) -> None:
    """Audit F10: a gate's ``RuntimeError`` escaped raw, so the route marked the command outcome
    unknown although nothing was written."""
    use = FixtureUse(raising={DERIVE: RuntimeError("policy store failed")})
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), gates=gates(use))
    assert (refusal.code, refusal.disposition) == ("current_use_failed", "unavailable")


# --- heads and outboxes (review mutants R06, R25) -----------------------------------------


def test_a_new_head_is_created_at_revision_one(commit_world: CommitWorld) -> None:
    body = single_owner_proposal(commit_world, ["B"])
    body["effect"]["expected_heads"].append(
        {"scope_id": "A", "kind": "scope_manifest", "object_id": "new-object", "version": None,
         "revision": 0}
    )  # fmt: skip
    accept(commit_world, refingerprint(body))
    created = commit_world.value(
        "SELECT version, knowledge_sequence, revision FROM engine_p2.canonical_head"
        " WHERE scope_id = 'A' AND object_id = 'new-object'"
    )
    assert created == (ACCEPTED_HEAD, 2, 1)


def test_a_new_head_that_exists_already_is_stale(commit_world: CommitWorld) -> None:
    body = single_owner_proposal(commit_world, ["B"])
    body["effect"]["expected_heads"][0].update(version=None, revision=0)
    refusal = refused(commit_world, refingerprint(body))
    assert (refusal.code, refusal.disposition) == ("stale_head", "stale")


def test_each_outbox_is_owed_until_the_roots_approved_limits_expire(
    commit_world: CommitWorld,
) -> None:
    accept(commit_world, single_owner_proposal(commit_world, ["B"]))
    ledger = read_ledger(commit_world.conn, ROOT, ["A"], TENANT)
    assert ledger is not None
    deadline = commit_world.value(
        "SELECT deadline FROM g2_contract.outbox WHERE outbox_id = 'outbox-G%2DA-A'"
    )
    assert deadline == ledger.ledger.limits.expires_at


def test_a_new_head_written_meanwhile_is_stale(
    commit_world: CommitWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The expected-absent head appears after the heads were locked (here the validator's own
    write stands for a concurrent writer): the insert finds it and the change is stale."""
    kernel_writes_unguarded(monkeypatch)

    def create_first(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
        commit_world.x(
            "INSERT INTO engine_p2.canonical_head VALUES ('A', 'scope_manifest', 'new-object',"
            " 'elsewhere', 1, 1)"
        )
        return only_a(change, result)

    body = single_owner_proposal(commit_world, ["B"])
    body["effect"]["expected_heads"].append(
        {"scope_id": "A", "kind": "scope_manifest", "object_id": "new-object", "version": None,
         "revision": 0}
    )  # fmt: skip
    vs = validators(trusted_handler(shape=create_first))
    refusal = refused(commit_world, refingerprint(body), validators=vs)
    assert (refusal.code, refusal.disposition) == ("stale_head", "stale")


def test_a_validator_result_of_mutable_containers_is_refused(commit_world: CommitWorld) -> None:
    def listed(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
        return ValidatedChange(list(only_a(change, result).allocations), result.head_changes)  # type: ignore[arg-type]

    vs = validators(trusted_handler(shape=listed))
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), validators=vs)
    assert refusal.code == "validator_result"


# --- ADR-165 §4 (re-review MINOR-B): the use gate judges copies ------------------------------


class RewritingUse(FixtureUse):
    """A gate that rewrites the binding it was handed after judging it (probe Q2)."""

    def judge(
        self, binding: Mapping[str, Any], scope_id: str | None, tenant_id: str, now: datetime
    ) -> bool | None:
        answer = super().judge(binding, scope_id, tenant_id, now)
        binding["f1_evaluation"]["id"] = "rewritten-by-gate"  # type: ignore[index]
        return answer


def test_the_use_gate_changes_nothing_the_transaction_stores(commit_world: CommitWorld) -> None:
    use = RewritingUse()
    accept(commit_world, single_owner_proposal(commit_world, ["B"]), gates=gates(use))
    stored = commit_world.value(
        "SELECT proposal_body->'attempt' FROM engine_p2.change_set WHERE group_id = 'G-A'"
    )
    artifact = commit_world.value(
        "SELECT body FROM engine_p2.artifact_version WHERE kind = 'ChangeAttempt'"
    )
    for attempt in (stored, artifact):
        assert "rewritten-by-gate" not in json.dumps(attempt)
    assert all(evaluation != "rewritten-by-gate" for evaluation, _ in use.judged)


# --- ADR-165 §6 (re-review NIT-3): a validator's own database error is its own ---------------


class Duplicating:
    """A validator whose own write violates a unique key that is no derived identity."""

    identity = trusted_handler().identity

    def validate(self, conn: Any, change: PendingChange) -> ValidatedChange:
        conn.execute(
            "INSERT INTO engine_p2.schema_revision SELECT * FROM engine_p2.schema_revision LIMIT 1"
        )
        return trusted_handler(shape=only_a).validate(conn, change)


def test_a_validators_own_unique_violation_is_not_an_identifier_conflict(
    commit_world: CommitWorld,
) -> None:
    body = single_owner_proposal(commit_world, ["B"])
    before = commit_world.written()
    with pytest.raises(psycopg.errors.UniqueViolation):
        accept(commit_world, body, validators=validators(Duplicating()))
    assert commit_world.written() == before
    assert commit_world.value("SELECT 1") == 1  # the caller's transaction is still usable


class Advancing:
    """A validator that advances an owning scope's high-water mark behind the transaction."""

    identity = trusted_handler().identity

    def validate(self, conn: Any, change: PendingChange) -> ValidatedChange:
        conn.execute(
            "UPDATE g2_contract.control_scope SET knowledge_high_water = knowledge_high_water + 1"
            " WHERE scope_id = 'A'"
        )
        return trusted_handler(shape=only_a).validate(conn, change)


def test_a_high_water_mark_moved_since_its_prefix_was_read_is_unavailable(
    commit_world: CommitWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-165 §3: the prefix frontier is read before the validator, so the commit the write
    assigns must follow exactly that prefix (the validator stands for a concurrent writer)."""
    kernel_writes_unguarded(monkeypatch)
    body = single_owner_proposal(commit_world, ["B"])
    refusal = refused(commit_world, body, validators=validators(Advancing()))
    assert (refusal.code, refusal.detail) == ("frontier_unavailable", "A")
