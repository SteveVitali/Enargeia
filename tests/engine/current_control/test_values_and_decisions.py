"""Offline: the request fingerprint spelling, envelope rules, fresh-read acceptance and the RB1
cutover decision (AC2, G5-OPS-05/16)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from engine.current_control import (
    ControlMutation,
    ControlRefusal,
    Envelope,
    FreshRead,
    HeadKey,
    NonceBook,
    RecoveryDecision,
    ScopeDefinition,
    cutover_permitted,
    envelope_from_json,
    request_fingerprint,
    verify_fresh_read,
)

NOW = datetime.now(UTC)
D = "d" * 64
HEAD = Envelope("dep", "s", "inc", 3, "nonce", "ready", "snap:3", D, D, True, NOW + timedelta(1),
                NOW + timedelta(1), "permitted", "0" * 64, 0, 0)  # fmt: skip
MUTATION = ControlMutation("m", "s", "actor", 1, "revoke", "0" * 64, 2, "etag", "inc", "inc",
                           None, "ledger")  # fmt: skip


def test_fingerprint_is_sha256_of_sorted_compact_ascii_json() -> None:
    body = MUTATION.to_json()
    del body["fingerprint"], body["phase"]
    head = HEAD.to_json()
    del head["phase"], head["request_fingerprint"]
    spelled = json.dumps({"mutation": body, "intended": head, "intended_control_available": False},
                         sort_keys=True, separators=(",", ":"), ensure_ascii=True)  # fmt: skip
    expected = hashlib.sha256(spelled.encode()).hexdigest()
    assert request_fingerprint(MUTATION, HEAD, False) == expected
    assert request_fingerprint(MUTATION, HEAD, True) != expected
    with pytest.raises(ControlRefusal):
        request_fingerprint(MUTATION, HEAD, 1)  # type: ignore[arg-type]


def test_envelope_rules() -> None:
    with pytest.raises(ControlRefusal, match="complete permitted snapshot"):
        replace(HEAD, coverage_complete=False)
    with pytest.raises(ControlRefusal, match="complete permitted snapshot"):
        replace(HEAD, record_permission="coarse_only")
    assert (
        replace(HEAD, phase="blocked", snapshot_ref=None, snapshot_digest=None).phase == "blocked"
    )
    with pytest.raises(ControlRefusal, match="printable ASCII"):
        replace(HEAD, scope_id="sé")
    assert envelope_from_json(HEAD.to_json()).to_json() == HEAD.to_json()
    with pytest.raises(ControlRefusal):
        envelope_from_json({**HEAD.to_json(), "extra": 1})


def _read(**changes: object) -> FreshRead:
    base = FreshRead("req", "resp", True, True, "ctl", NOW, NOW, "etag", HEAD)
    return replace(base, **changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "changes",
    [
        {"authenticated_transport": False}, {"direct_uncached": False},
        {"controller_identity": "other"}, {"request_nonce": "old"},
        {"read_at": NOW - timedelta(seconds=2.5), "received_at": NOW - timedelta(seconds=2.5)},
        {"read_at": NOW + timedelta(seconds=1), "received_at": NOW + timedelta(seconds=1)},
        {"received_at": NOW - timedelta(seconds=1)}, {"etag": ""},
        {"envelope": replace(HEAD, scope_id="other")},
    ],
)  # fmt: skip
def test_fresh_read_rejections(changes: dict[str, object]) -> None:
    args = dict(controller_identity="ctl", now=NOW, clock_uncertainty=timedelta(0))
    assert verify_fresh_read(_read(**changes), HeadKey("dep", "s"), "req", nonces=NonceBook(),
                             **args) is None  # type: ignore[arg-type]  # fmt: skip


def test_fresh_read_nonce_is_single_use_and_uncertainty_bounded() -> None:
    book = NonceBook()
    args = dict(controller_identity="ctl", now=NOW, nonces=book)
    key = HeadKey("dep", "s")
    assert verify_fresh_read(_read(), key, "req", clock_uncertainty=timedelta(0), **args) == HEAD  # type: ignore[arg-type]
    assert verify_fresh_read(_read(), key, "req", clock_uncertainty=timedelta(0), **args) is None  # type: ignore[arg-type]
    other = _read(response_nonce="resp-2")
    assert (
        verify_fresh_read(other, key, "req", clock_uncertainty=timedelta(seconds=3), **args) is None
    )  # type: ignore[arg-type]
    assert (
        verify_fresh_read("not a read", key, "req", clock_uncertainty=timedelta(0), **args) is None
    )  # type: ignore[arg-type]


READY = {
    **{name: True for name in (
        "actor_active", "actor_authenticated", "approval_active", "witness_trusted",
        "witness_direct", "witness_complete", "deployment_match", "snapshot_digest_match",
        "response_nonce_match", "policy_allowed", "retention_allowed", "not_expired",
        "cleanup_complete", "credentials_current", "leases_fenced", "cursors_invalidated",
        "effects_reconciled", "usage_reconciled", "provider_reconciled", "notices_reconciled",
        "network_isolated_until_canary", "integrity_verified")},
    "read_age_seconds": 0.5, "clock_uncertainty_seconds": 0.1, "operation": "restore.cutover",
    "permission": "backup.restore", "witness_phase": "ready", "witness_revision": 4,
    "mirror_revision": 4, "witness_incarnation": "inc-2", "candidate_incarnation": "inc-2",
    "actor_generation": 3, "required_actor_generation": 3, "budget_remaining": 1,
    "result_state": "new", "existing_fingerprint": None, "fingerprint": D,
}  # fmt: skip
SELECTIVE = RecoveryDecision("selective", ())


def test_cutover_is_an_and_over_every_readiness_field() -> None:
    assert cutover_permitted(READY, SELECTIVE) == (True, ())
    assert cutover_permitted(READY, RecoveryDecision("reset_only", ("open_intents",)))[0] is False
    for name, value in READY.items():
        if value is True:
            for bad in (False, None, "true"):
                assert cutover_permitted({**READY, name: bad}, SELECTIVE)[0] is False, name
    for name, bad in [("read_age_seconds", 2.5), ("clock_uncertainty_seconds", 3),
                      ("witness_phase", "pending"), ("mirror_revision", 3),
                      ("candidate_incarnation", "inc-1"), ("required_actor_generation", 4),
                      ("budget_remaining", 0), ("operation", "restore.inspect")]:  # fmt: skip
        assert cutover_permitted({**READY, name: bad}, SELECTIVE)[0] is False, name


def test_a_completed_restore_never_reenables_and_a_changed_fingerprint_conflicts() -> None:
    same = {**READY, "result_state": "completed", "existing_fingerprint": D}
    assert cutover_permitted(same, SELECTIVE) == (False, ("completed_diagnostic_only",))
    changed = {**same, "existing_fingerprint": "e" * 64}
    assert cutover_permitted(changed, SELECTIVE) == (False, ("fingerprint_conflict",))


@pytest.mark.parametrize(
    "change",
    [
        {"decision_refs": ()},  # an RB7 scope is admitted only from cited decisions
        {"decision_refs": ("vr-retention", "vr-policy")},  # unsorted
        {"decision_refs": ("vr-policy", "vr-policy")},  # repeated
        {"decision_refs": ["vr-policy"]},  # not a tuple
        {"scope_id": "@deployment"},  # the deployment head's scope, never a control scope
        {"barrier_installed": 1},
        {"review_at": datetime(2026, 1, 1)},  # naive time
    ],
)
def test_a_scope_definition_is_closed(change: dict[str, object]) -> None:
    """P20 (audit mutants R03-R05): a new scope's definition refuses every malformed member."""
    base: dict[str, object] = {
        "scope_id": "n", "policy_epoch": 0, "control_basis_ref": "b", "review_at": NOW,
        "barrier_installed": False, "decision_refs": ("vr-policy",),
    }  # fmt: skip
    ScopeDefinition(**base)  # type: ignore[arg-type]
    with pytest.raises(ControlRefusal):
        ScopeDefinition(**{**base, **change})  # type: ignore[arg-type]
