"""Account actions commit once against expected generations, or conflict, or refuse.

A replay returns the record only to the committing credential; a password change prepares its
replacement session before any account effect. Fixture-verified only.
"""

from __future__ import annotations

import pytest

from engine.security import IdentityAuthority, SafeFailure
from engine.security.identity.store import snapshot
from engine.security.permissions import SESSION

from ..support import T0
from .support import Owner, make_owner, refused


def test_account_actions_commit_once_conflict_on_stale_generation(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    stale = dict(args, expected_auth_generation=reauth.auth_generation + 7)
    conflict, _ = authority.apply_account_action(
        reauth, "revoke_key", idempotency_key="c0", now=T0,
        target_credential_id=key.metadata["credential_id"], **stale,
    )  # fmt: skip
    assert conflict["state"] == "conflict"
    authority.authenticate_api_key(key.secret, T0)  # nothing changed
    done, _ = authority.apply_account_action(
        reauth, "revoke_key", idempotency_key="c1", now=T0,
        target_credential_id=key.metadata["credential_id"], **args,
    )  # fmt: skip
    assert done["state"] == "committed"
    assert done["result_auth_generation"] > args["expected_auth_generation"]
    assert done["result_principal_generation"] > args["expected_principal_generation"]
    assert refused(authority.authenticate_api_key, key.secret, T0).status == 401
    # Idempotent replay returns the prior record; the same key for another action refuses.
    fresh = authority.authenticate_session(owner.reauth_session, T0)
    again, _ = authority.apply_account_action(fresh, "revoke_key", idempotency_key="c1", now=T0,
                                              **args)  # fmt: skip
    assert again == done
    assert refused(authority.apply_account_action, fresh, "suspend", idempotency_key="c1",
                   now=T0, **args).code == "invalid_request"  # fmt: skip
    for action in ("change_mfa", "change_membership"):
        rec, _ = authority.apply_account_action(fresh, action, idempotency_key=f"u-{action}",
                                                now=T0, **args)  # fmt: skip
        assert rec["state"] == "refused"
    before = snapshot(authority)
    invalid = refused(
        authority.apply_account_action,
        fresh,
        "grant_admin",
        idempotency_key="u-grant_admin",
        now=T0,
        **args,
    )
    assert (invalid.status, invalid.code) == (400, "invalid_request")
    assert snapshot(authority) == before


def test_password_change_revokes_other_sessions_and_rotates_the_actor(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    record, rotated = authority.apply_account_action(
        reauth, "change_password", expected_auth_generation=reauth.auth_generation,
        expected_principal_generation=reauth.principal_generation, idempotency_key="pw",
        now=T0, new_password="a brand new long password",
    )  # fmt: skip
    assert record["state"] == "committed" and rotated is not None
    for old in (owner.session, owner.reauth_session):
        assert refused(authority.authenticate_session, old, T0).status == 401
    authority.authenticate_session(rotated.secret, T0)
    authority.authenticate_api_key(key.secret, T0)  # an ordinary change keeps API keys
    assert authority.login(owner.mailbox, "a brand new long password", T0, "ip").secret


def test_suspension_and_erasure_revoke_everything(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    authority.suspend_principal(owner.principal_id, T0)
    for secret, fn in ((owner.session, authority.authenticate_session),
                       (key.secret, authority.authenticate_api_key)):  # fmt: skip
        assert refused(fn, secret, T0).status == 401
    assert refused(authority.login, owner.mailbox, owner.password, T0, "ip").status == 401


def test_account_action_keys_are_scoped_per_principal(authority: IdentityAuthority) -> None:
    one, two = make_owner(authority, tag="1"), make_owner(authority, tag="2")
    c1 = authority.authenticate_session(one.reauth_session, T0)
    c2 = authority.authenticate_session(two.reauth_session, T0)
    for c in (c1, c2):
        rec, _ = authority.apply_account_action(
            c, "change_password", expected_auth_generation=c.auth_generation,
            expected_principal_generation=c.principal_generation, idempotency_key="same",
            now=T0, new_password="another synthetic password",
        )  # fmt: skip
        assert rec["state"] == "committed" and rec["principal_id"] == c.principal_id


def test_idempotent_replay_is_bound_to_the_committing_credential(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    authority.apply_account_action(
        reauth,
        "revoke_key",
        idempotency_key="b1",
        now=T0,
        target_credential_id=key.metadata["credential_id"],
        **args,
    )
    second = authority.login(owner.mailbox, owner.password, T0, "ip-b").secret
    other = authority.reauthenticate(second, owner.password, T0, "ip-b").secret
    ctx = authority.authenticate_session(other, T0)
    assert refused(authority.apply_account_action, ctx, "revoke_key", idempotency_key="b1",
                   now=T0, **args).code == "invalid_request"  # fmt: skip


def test_hand_built_context_cannot_read_back_an_action_record(
    authority: IdentityAuthority, owner: Owner
) -> None:
    import dataclasses

    from engine.security import SecurityContext

    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    authority.apply_account_action(
        reauth,
        "revoke_key",
        idempotency_key="v1",
        now=T0,
        target_credential_id=key.metadata["credential_id"],
        **args,
    )
    names = [f.name for f in dataclasses.fields(reauth) if f.init]
    forged = SecurityContext(**{n: getattr(reauth, n) for n in names})
    assert refused(authority.apply_account_action, forged, "revoke_key", idempotency_key="v1",
                   now=T0, **args).code == "unauthenticated"  # fmt: skip


@pytest.mark.parametrize(
    ("key", "action", "outcome"),
    [
        ("", "change_password", "invalid_request"),
        ("x" * 257, "change_password", "invalid_request"),
        ([], "change_password", "invalid_request"),
        (None, "change_password", "invalid_request"),
        ("\ud800", "change_password", "invalid_request"),
        ("x", "change_password", "conflict"),
        ("🌍" * 256, "change_password", "conflict"),
        ("x", "", "invalid_request"),
        ("x", "grant_admin", "invalid_request"),
        ("x", [], "invalid_request"),
        ("x", None, "invalid_request"),
        ("x", "change_mfa", "refused"),
        ("x", "change_membership", "refused"),
        ("x", "issue_key", "refused"),
    ],
)
def test_stale_account_action_inputs(authority, owner, key, action, outcome):
    actor = authority.authenticate_session(owner.reauth_session, T0)
    before = snapshot(authority)
    try:
        record, grant = authority.apply_account_action(
            actor,
            action,
            expected_auth_generation=actor.auth_generation + 1,
            expected_principal_generation=actor.principal_generation,
            idempotency_key=key,
            now=T0,
        )
    except SafeFailure as error:
        assert error.status == 400
        actual = error.code
    else:
        assert grant is None
        assert (record["action"], record["idempotency_key"]) == (action, key)
        actual = record["state"]
    assert snapshot(authority) == before
    assert actual == outcome


@pytest.mark.parametrize("prepare", ["_prepare_credential", "_metadata"])
def test_password_change_prepares_replacement_before_any_account_effect(
    authority, owner, monkeypatch, prepare
):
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
    before = snapshot(a)

    def unavailable(*_):
        raise RuntimeError("replacement preparation failed")

    with monkeypatch.context() as blocked:
        blocked.setattr(a, prepare, unavailable)
        with pytest.raises(RuntimeError, match="replacement preparation failed"):
            a.apply_account_action(actor, "change_password", **change)
    unchanged = snapshot(a) == before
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
        with pytest.raises(SafeFailure, match="unauthenticated"):
            a.authenticate_session(secret, T0)
    assert a.apply_account_action(actor, "change_password", **change) == (record, None)
    assert sum(c.kind == SESSION and c.state == "active" for c in a._credentials.values()) == 1


@pytest.mark.parametrize("field", ["expected_auth_generation", "expected_principal_generation"])
@pytest.mark.parametrize("invalid", [True, -1, 10.5, "10"])
def test_stale_conflict_requires_well_typed_expected_generations(authority, owner, field, invalid):
    actor = authority.authenticate_session(owner.reauth_session, T0)
    stale = {
        "expected_auth_generation": actor.auth_generation + 10,
        "expected_principal_generation": actor.principal_generation,
    }
    before = snapshot(authority)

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
    except SafeFailure as error:
        outcome = (error.status, error.code)
    else:
        assert result["state"] == "conflict" and grant is None
        outcome = ("conflict", type(result[field]).__name__)
    unchanged = snapshot(authority) == before
    assert unchanged
    assert outcome == (400, "invalid_request")
