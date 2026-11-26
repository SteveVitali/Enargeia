"""Generation transitions on the restricted identity owner, including its first write boundary."""

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.foundation.fund03 import identity
from engine.foundation.fund03.authorization import context_problem

from .conftest import T0, make_owner


@pytest.mark.parametrize(
    "operation",
    [
        "rotate_key",
        "suspend_principal",
        "recover_compromise",
        "email_change",
        "revoke_key",
        "change_password",
        "suspend",
        "request_erasure",
        "close",
    ],
)
def test_generation_preflight_precedes_first_write(authority, owner, monkeypatch, operation):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    key = a.issue_api_key(actor, frozenset({"data.read"}), T0)
    proof = a.request_email_change(actor, "replacement", T0, "fixture")
    p, t = a._principals[owner.principal_id], a._tenants[owner.tenant_id]
    m = a._memberships[owner.membership_id]
    a._memberships["former"] = replace(
        m, membership_id="former", tenant_id="unknown", state="revoked"
    )
    monkeypatch.setattr(a, "_proof_verifier", lambda *_: True)

    def forbidden(*_):
        pytest.fail("first shared write reached before generation refusal")

    class GuardedRows(dict):
        __setitem__ = forbidden

    for table in ("_challenges", "_credentials", "_actions"):
        monkeypatch.setattr(a, table, GuardedRows(getattr(a, table)))
    for obj in (p, t):
        original = type(obj).__setattr__

        def setter(target, name, value, *, subject=obj, assign=original):
            if target is subject:
                forbidden()
            assign(target, name, value)

        monkeypatch.setattr(type(obj), "__setattr__", setter)
    monkeypatch.setattr(a, "_revoke", forbidden)
    monkeypatch.setattr(a, "_consume", forbidden)
    with pytest.raises(identity.SafeFailure) as denied:
        if operation == "rotate_key":
            a.rotate_api_key(actor, key.metadata["credential_id"], 0, T0)
        elif operation == "suspend_principal":
            a.suspend_principal(p.principal_id, T0)
        elif operation == "recover_compromise":
            a.recover_compromise(p.principal_id, "enrolled_recovery_code", "fixture", T0, "fixture")
        elif operation == "email_change":
            a.complete_email_change(proof.code, "fixture-key", T0)
        else:
            a.apply_account_action(
                actor,
                operation,
                expected_auth_generation=t.auth_generation,
                expected_principal_generation=p.security_generation,
                idempotency_key="fixture-key",
                now=T0,
                target_credential_id=key.metadata["credential_id"],
                new_password=owner.password,
            )
    assert (denied.value.status, denied.value.code) == (403, "proof_required")


@pytest.mark.parametrize("counter", ["principal_generation", "tenant_generation"])
@pytest.mark.parametrize("delta", [-1, 1, "bool", "float"])
@pytest.mark.parametrize("neighbor", [False, True])
def test_plan_requires_each_credentials_own_pretransition_generation(
    authority, owner, counter, delta, neighbor
):
    a = authority
    principal = a._principals[owner.principal_id]
    other = make_owner(a, tag="neighbor") if neighbor else owner
    m = a._memberships[owner.membership_id]
    a._memberships["former"] = replace(
        m, membership_id="former", tenant_id=other.tenant_id, state="revoked"
    )
    current = a._principals[other.principal_id]
    t = a._tenants[other.tenant_id]
    # This row is for pure planning only. It has no indexed or usable secret.
    record = identity._Credential(
        "fixture",
        other.principal_id,
        other.tenant_id,
        other.membership_id,
        identity.API_KEY,
        "active",
        frozenset(),
        current.security_generation,
        t.auth_generation,
        T0,
        T0 + timedelta(minutes=1),
        "",
    )
    a._credentials[record.credential_id] = record
    with a._lock:
        plan = a._prepare_advance(principal, None)
        assert any(row is record for row, _, _ in plan.credentials)
        initial = getattr(record, counter)
        fault = (
            bool(initial)
            if delta == "bool"
            else float(initial)
            if delta == "float"
            else initial + delta
        )
        setattr(record, counter, fault)
        with pytest.raises(identity.SafeFailure, match="proof_required"):
            a._prepare_advance(principal, None)
        assert getattr(record, counter) is fault and record.state == "active"


def test_valid_reset_rebinds_key_and_neighbor_to_their_own_generations(authority, owner):
    a = authority
    neighbor = make_owner(a, tag="neighbor")
    actor = a.authenticate_session(owner.reauth_session, T0)
    api = a.issue_api_key(actor, frozenset({"data.read"}), T0)
    before = a.authenticate_api_key(api.secret, T0)
    adjacent = a.authenticate_session(neighbor.session, T0)
    m = a._memberships[owner.membership_id]
    a._memberships["former"] = replace(
        m, membership_id="former", tenant_id=neighbor.tenant_id, state="revoked"
    )
    proof = a.request_password_reset(owner.mailbox, T0, "fixture")
    result = a.reset_password_token(proof.code, owner.password, "same", T0)
    assert (
        a.reset_password_token(proof.code, owner.password, "same", T0 + timedelta(days=2)) == result
    )
    key = a.authenticate_api_key(api.secret, T0)
    other = a.authenticate_session(neighbor.session, T0)
    assert (key.principal_generation, key.auth_generation) == (
        before.principal_generation + 1,
        before.auth_generation + 1,
    )
    assert (other.principal_generation, other.auth_generation) == (
        adjacent.principal_generation,
        adjacent.auth_generation + 1,
    )
    for ctx in (actor, before, adjacent):
        assert context_problem(ctx, a.current_authority(ctx), T0)


@pytest.mark.parametrize(
    "operation",
    [
        "rotate_key",
        "suspend_principal",
        "recover_compromise",
        "email_change",
        "revoke_key",
        "change_password",
        "suspend",
        "request_erasure",
        "close",
    ],
)
def test_valid_advancing_transition_commits_its_intended_effect(
    authority, owner, monkeypatch, operation
):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    key = a.issue_api_key(actor, frozenset({"data.read"}), T0)
    target = a._credentials[key.metadata["credential_id"]]
    if operation == "rotate_key":
        grant = a.rotate_api_key(actor, target.credential_id, 0, T0)
        current = a.authenticate_api_key(grant.secret, T0)
        assert (
            current.principal_generation
            == grant.metadata["principal_generation"]
            == actor.principal_generation + 1
        )
        assert (
            current.auth_generation
            == grant.metadata["tenant_generation"]
            == actor.auth_generation + 1
        )
    elif operation == "suspend_principal":
        a.suspend_principal(owner.principal_id, T0)
    elif operation == "recover_compromise":
        monkeypatch.setattr(a, "_proof_verifier", lambda *_: True)
        result = a.recover_compromise(
            owner.principal_id, "enrolled_recovery_code", "fixture", T0, "fixture"
        )
        assert result["state"] == "consumed"
    elif operation == "email_change":
        proof = a.request_email_change(actor, "replacement", T0, "fixture")
        a.complete_email_change(proof.code, "change", T0)
        assert a.verified_mailbox(owner.principal_id) == "replacement"
    else:
        result, rotated = a.apply_account_action(
            actor,
            operation,
            expected_auth_generation=actor.auth_generation,
            expected_principal_generation=actor.principal_generation,
            idempotency_key="action",
            now=T0,
            target_credential_id=target.credential_id,
            new_password=owner.password,
        )
        assert result["state"] == "committed"
        if operation == "change_password":
            assert a.authenticate_session(rotated.secret, T0).credential_id != actor.credential_id
    assert a._principals[owner.principal_id].security_generation == actor.principal_generation + 1
    assert a.tenant_generation(owner.tenant_id) == actor.auth_generation + 1
    retained = operation in {"change_password", "email_change"}
    assert target.state == ("active" if retained else "revoked")
    if retained:
        assert a.authenticate_api_key(key.secret, T0).credential_id == target.credential_id


@pytest.mark.parametrize("prepare", ["_prepare_credential", "_metadata"])
def test_password_change_prepares_replacement_before_any_account_effect(
    authority, owner, monkeypatch, prepare
):
    from .test_challenge_transitions import stores

    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    key = a.issue_api_key(actor, frozenset({"data.read"}), T0)
    change = dict(
        expected_auth_generation=actor.auth_generation,
        expected_principal_generation=actor.principal_generation,
        idempotency_key="replace",
        now=T0,
        new_password="the new synthetic holder password",
    )
    before = stores(a)

    def unavailable(*_):
        raise RuntimeError("replacement preparation failed")

    with monkeypatch.context() as blocked:
        blocked.setattr(a, prepare, unavailable)
        with pytest.raises(RuntimeError, match="replacement preparation failed"):
            a.apply_account_action(actor, "change_password", **change)
    unchanged = stores(a) == before
    assert unchanged
    record, rotated = a.apply_account_action(actor, "change_password", **change)
    restored = a.authenticate_session(rotated.secret, T0)
    survivor = a.authenticate_api_key(key.secret, T0)
    assert restored.auth_generation == survivor.auth_generation == record["result_auth_generation"]
    assert (
        restored.principal_generation
        == survivor.principal_generation
        == record["result_principal_generation"]
    )
    for secret in (owner.session, owner.reauth_session):
        with pytest.raises(identity.SafeFailure, match="unauthenticated"):
            a.authenticate_session(secret, T0)
    assert a.apply_account_action(actor, "change_password", **change) == (record, None)
    assert (
        sum(c.kind == identity.SESSION and c.state == "active" for c in a._credentials.values())
        == 1
    )


@pytest.mark.parametrize("field", ["expected_auth_generation", "expected_principal_generation"])
@pytest.mark.parametrize("invalid", [True, -1, 10.5, "10"])
def test_stale_conflict_requires_well_typed_expected_generations(authority, owner, field, invalid):
    from .test_challenge_transitions import stores

    actor = authority.authenticate_session(owner.reauth_session, T0)
    stale = {
        "expected_auth_generation": actor.auth_generation + 10,
        "expected_principal_generation": actor.principal_generation,
    }
    before = stores(authority)

    def change(expected):
        return authority.apply_account_action(
            actor, "change_password", now=T0, idempotency_key="conflict-only", **expected
        )

    record, grant = change(stale)
    assert record["state"] == "conflict" and grant is None
    for name, value in stale.items():
        assert type(record[name]) is int and record[name] == value
    # Every submitted tenant generation still differs from this fixture's current generation.
    candidate = {**stale, field: invalid}
    assert candidate["expected_auth_generation"] != actor.auth_generation
    try:
        result, grant = change(candidate)
    except identity.SafeFailure as error:
        outcome = (error.status, error.code)
    else:
        assert result["state"] == "conflict" and grant is None
        outcome = ("conflict", type(result[field]).__name__)
    unchanged = stores(authority) == before
    assert unchanged
    assert outcome == (400, "invalid_request")
