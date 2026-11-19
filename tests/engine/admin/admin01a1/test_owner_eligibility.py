"""Mounted denial checks interrupt the first forbidden effect before it can happen."""

import pytest

from engine.admin.admin01a1 import accounts
from engine.foundation.fund03 import identity
from engine.foundation.fund03.authorization import context_problem

from .conftest import T0
from .test_mount import MAILBOX, NEW, PASSWORD, active, form, post


@pytest.fixture
def owner(mount):
    a = mount.identity
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    ids = a.verify_mailbox(delivery.code, PASSWORD, "signup", T0)
    return a._principals[ids["principal_id"]], a._memberships[ids["membership_id"]]


def lose(owner, condition):
    principal, membership = owner
    if condition == "role":
        membership.role = "tenant_reader"
    else:
        principal.verified_email_ref = None


def forbid(*_args, **_kwargs):
    pytest.fail("ineligible owner reached forbidden effect")


def guard_credential_use(monkeypatch):
    # Both the idle-clock write and context construction must follow eligibility.
    setter = identity._Credential.__setattr__

    def before_write(obj, field, value):
        if field == "last_seen_at":
            forbid()
        setter(obj, field, value)

    monkeypatch.setattr(identity._Credential, "__setattr__", before_write)
    monkeypatch.setattr(identity, "_mint", forbid)


@pytest.mark.parametrize("condition", ["role", "mailbox"])
@pytest.mark.parametrize("during", [False, True])
def test_signin_requires_current_eligible_owner_at_password_check_and_commit(
    mount, client, owner, condition, during, monkeypatch
):
    a = mount.identity
    principal, _ = owner
    before = principal.password_hash
    verify = identity.passwords.verify_password
    visited = []
    if not during:
        lose(owner, condition)

    def checked(candidate, encoded, upgrade):
        visited.append(True)
        if not during:
            assert encoded is None, "ineligible owner reached real verifier"
            return verify(candidate, None)
        assert verify(candidate, encoded)
        # Simulate Django requesting a normal work-factor upgrade during this valid check.
        upgrade("fixture-upgraded-verifier")
        lose(owner, condition)
        return True

    setter = type(principal).__setattr__

    def guarded_set(obj, key, value):
        if obj is principal and key == "password_hash":
            forbid()
        setter(obj, key, value)

    monkeypatch.setattr(identity.passwords, "verify_password", checked)
    monkeypatch.setattr(type(principal), "__setattr__", guarded_set)
    monkeypatch.setattr(a, "_new_session", forbid)
    fields = {**form(client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    result = post(client, "/signin", fields)
    assert visited and result.status_code == 401
    assert not a._credentials and accounts.SESSION not in client.session
    assert principal.password_hash == before


@pytest.mark.parametrize("condition", ["role", "mailbox"])
def test_ordinary_reset_request_suppresses_ineligible_delivery(
    mount, client, owner, condition, monkeypatch
):
    lose(owner, condition)
    monkeypatch.setattr(mount.identity, "_challenge", forbid)
    fields = {**form(client, "/recover"), "email": MAILBOX}
    result = post(client, "/recover", fields)
    assert result.status_code == 202 and not mount.deliveries


@pytest.mark.parametrize("condition", ["role", "mailbox"])
@pytest.mark.parametrize("during", [False, True])
def test_reset_requires_eligible_owner_before_hash_and_at_commit(
    mount, client, owner, condition, during, monkeypatch
):
    a = mount.identity
    principal, membership = owner
    code = a.request_password_reset(MAILBOX, T0, "fixture").code
    fields = {**form(client, "/recover", 1), "new_password": NEW, "token": code}
    ch = next(c for c in a._challenges.values() if c.purpose == "reset_password")
    before = (
        principal.password_hash,
        principal.security_generation,
        a.tenant_generation(membership.tenant_id),
    )
    real_hash = identity._hash
    if not during:
        lose(owner, condition)

    def checked(candidate):
        if not during:
            forbid()
        result = real_hash(candidate)
        lose(owner, condition)
        return result

    monkeypatch.setattr(identity, "_hash", checked)
    monkeypatch.setattr(a, "_consume", forbid)
    response = post(client, "/recover", fields)
    assert response.status_code in {400, 403}
    assert ch.state == "pending" and not a._credentials
    assert before == (
        principal.password_hash,
        principal.security_generation,
        a.tenant_generation(membership.tenant_id),
    )


@pytest.mark.parametrize("condition", ["role", "mailbox"])
def test_issued_session_and_minted_context_require_current_eligible_owner(
    mount, client, condition, monkeypatch
):
    a = mount.identity
    ids = active(mount, client)
    context = a.authenticate_session(client.session[accounts.SESSION], T0)
    lose((a._principals[ids["principal_id"]], a._memberships[ids["membership_id"]]), condition)
    guard_credential_use(monkeypatch)
    assert client.get("/workbench").status_code == 302
    assert context_problem(context, a.current_authority(context), T0) is not None


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("public", [False, True])
def test_historical_account_effect_needs_a_current_owner(
    mount, client, monkeypatch, purpose, public
):
    a = mount.identity
    start = a.begin_signup(MAILBOX, T0, "fixture")
    ids = a.verify_mailbox(start.code, PASSWORD, "signup-request-key", T0)
    code, key = start.code, "signup-request-key"
    if purpose == "reset_password":
        code = a.request_password_reset(MAILBOX, T0, "fixture").code
        key = "password-reset-request-key"
        a.complete_password_reset(code, NEW, key, T0)
    principal = a._principals[ids["principal_id"]]
    before = principal.password_hash, principal.security_generation, len(a._effects)
    a._memberships[ids["membership_id"]].role = "tenant_reader"
    # Do not release or copy the historical payload on an ineligible path.
    from collections.abc import Mapping

    class Unreadable(Mapping):
        def __len__(self):
            return 3

        def __iter__(self):
            forbid()

        def __getitem__(self, key):
            forbid()

    effect_key = a._effect_key(code, purpose, key)
    monkeypatch.setitem(a._effects, effect_key, (purpose, Unreadable()))
    if public:
        path = "/verify" if purpose == "verify_email" else "/recover"
        fields = form(client, path, 0 if purpose == "verify_email" else 1)
        fields.update(token=code, request_key=key)
        if purpose == "reset_password":
            fields["new_password"] = NEW
        assert post(client, path, fields).status_code == 403
    else:
        redeem = a.verify_mailbox if purpose == "verify_email" else a.complete_password_reset
        with pytest.raises(identity.SafeFailure):
            redeem(code, NEW, key, T0)
    assert before == (principal.password_hash, principal.security_generation, len(a._effects))


@pytest.mark.parametrize(
    "fault", ["two_memberships", "missing_tenant", "closed_tenant", "mailbox_index"]
)
def test_credential_use_requires_one_current_owner_and_matching_mailbox(
    mount, client, monkeypatch, fault
):
    from dataclasses import replace

    a = mount.identity
    ids = active(mount, client)
    membership = a._memberships[ids["membership_id"]]
    if fault == "two_memberships":
        other = replace(membership, membership_id="other")
        a._memberships[other.membership_id] = other
    elif fault == "missing_tenant":
        del a._tenants[membership.tenant_id]
    elif fault == "closed_tenant":
        a._tenants[membership.tenant_id].state = "closed"
    else:
        del a._by_mailbox[MAILBOX]
    guard_credential_use(monkeypatch)
    assert client.get("/workbench").status_code == 302


@pytest.mark.parametrize("field", ["principal_id", "mailbox_ref"])
def test_missing_mailbox_evidence_field_suppresses_delivery(
    mount, client, owner, monkeypatch, field
):
    principal, _ = owner
    del mount.identity._mailbox_evidence[principal.verified_email_ref][field]
    monkeypatch.setattr(mount.identity, "_challenge", forbid)
    assert (
        post(client, "/recover", {**form(client, "/recover"), "email": MAILBOX}).status_code == 202
    )
    assert not mount.deliveries


def test_closed_former_membership_does_not_hide_the_sole_current_owner(mount, client, owner):
    from dataclasses import replace

    _, membership = owner
    a = mount.identity
    former = replace(a._tenants[membership.tenant_id], tenant_id="former", state="closed")
    a._tenants[former.tenant_id] = former
    a._memberships["former"] = replace(
        membership, membership_id="former", tenant_id=former.tenant_id
    )
    result = post(
        client, "/signin", {**form(client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    )
    assert result.status_code == 200
    assert (
        a.authenticate_session(client.session[accounts.SESSION], T0).membership_id
        == membership.membership_id
    )


def test_signin_mailbox_must_match_the_owner_evidence(mount, client, owner, monkeypatch):
    principal, _ = owner
    alias = "other@example.invalid"
    mount.identity._by_mailbox[alias] = principal.principal_id
    verify = identity.passwords.verify_password

    def dummy_only(candidate, encoded, upgrade):
        assert encoded is None, "mailbox mismatch reached real verifier"
        return verify(candidate, None)

    monkeypatch.setattr(identity.passwords, "verify_password", dummy_only)
    monkeypatch.setattr(mount.identity, "_new_session", forbid)
    result = post(
        client, "/signin", {**form(client, "/signin"), "email": alias, "password": PASSWORD}
    )
    assert result.status_code == 401 and not mount.identity._credentials


def test_replacing_owner_during_password_check_retires_old_verifier(
    mount, client, owner, monkeypatch
):
    from dataclasses import replace

    principal, _ = owner
    verify = identity.passwords.verify_password

    def replace_owner(candidate, encoded, upgrade):
        valid = verify(candidate, encoded)
        with mount.identity._lock:
            mount.identity._principals[principal.principal_id] = replace(
                principal, password_hash=None
            )
        return valid

    monkeypatch.setattr(identity.passwords, "verify_password", replace_owner)
    monkeypatch.setattr(mount.identity, "_new_session", forbid)
    result = post(
        client, "/signin", {**form(client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    )
    assert result.status_code == 401 and not mount.identity._credentials


def test_credential_tenant_binding_is_current_for_session_and_release(mount, client, monkeypatch):
    from dataclasses import replace

    a = mount.identity
    ids = active(mount, client)
    ctx = a.authenticate_session(client.session[accounts.SESSION], T0)
    other = replace(a._tenants[ids["tenant_id"]], tenant_id="unrelated")
    a._tenants[other.tenant_id] = other
    a._credentials[ctx.credential_id].tenant_id = other.tenant_id
    guard_credential_use(monkeypatch)
    assert client.get("/workbench").status_code == 302
    assert context_problem(ctx, a.current_authority(ctx), T0) is not None


def test_step_up_cannot_rotate_with_a_replaced_verifier(mount, client, monkeypatch):
    from dataclasses import replace

    a = mount.identity
    ids = active(mount, client)
    principal = a._principals[ids["principal_id"]]
    fields = {**form(client, "/workbench/reauth"), "password": PASSWORD}
    check = identity.passwords.verify_password

    def replace_after_check(candidate, encoded):
        ok = check(candidate, encoded)
        with a._lock:
            a._principals[principal.principal_id] = replace(principal, password_hash=None)
        return ok

    monkeypatch.setattr(identity.passwords, "verify_password", replace_after_check)
    monkeypatch.setattr(a, "_revoke", forbid)
    assert post(client, "/workbench/reauth", fields).status_code == 401


def test_replay_needs_the_matching_consumed_challenge(mount, owner, monkeypatch):
    from collections.abc import Mapping

    a = mount.identity
    reset = a.request_password_reset(MAILBOX, T0, "fixture")
    key = "receipt-replay-fixture"
    a.complete_password_reset(reset.code, NEW, key, T0)
    challenge = next(x for x in a._challenges.values() if x.purpose == "reset_password")
    # Inconsistent commit evidence: the effect row alone cannot release its acknowledgement.
    challenge.state = "pending"
    challenge.expected_principal_generation = owner[0].security_generation

    class Receipt(Mapping):
        def __iter__(self):
            forbid()

        def __getitem__(self, key):
            forbid()

        def __len__(self):
            return 2

    monkeypatch.setitem(
        a._effects, a._effect_key(reset.code, "reset_password", key), ("reset_password", Receipt())
    )
    with pytest.raises(identity.SafeFailure):
        a.complete_password_reset(reset.code, NEW, key, T0)


@pytest.mark.parametrize("missing", ["former_tenant", "credential_tenant", "credential_principal"])
def test_generation_preparation_resolves_all_dependencies_without_effects(mount, owner, missing):
    from dataclasses import replace

    a = mount.identity
    principal, membership = owner
    session = a.login(MAILBOX, PASSWORD, T0, "fixture")
    cred = a._credentials[session.metadata["credential_id"]]
    if missing == "former_tenant":
        a._memberships["former"] = replace(
            membership, membership_id="former", tenant_id="missing", state="revoked"
        )
    elif missing == "credential_tenant":
        cred.tenant_id = "missing"
    else:
        cred.principal_id = "missing"
    tenant = a._tenants[membership.tenant_id]
    before = principal.security_generation, tenant.auth_generation, cred.state
    with a._lock, pytest.raises(identity.SafeFailure) as exc:
        a._prepare_advance(principal, None)
    assert (exc.value.code, exc.value.status) == ("proof_required", 403)
    assert (principal.security_generation, tenant.auth_generation, cred.state) == before


def test_reset_prepares_before_first_effect(mount, client, owner, monkeypatch):
    a = mount.identity
    principal, membership = owner
    token = a.request_password_reset(MAILBOX, T0, "fixture").code
    challenge = a._redeemable(token, "reset_password", T0)
    generation = a.tenant_generation(membership.tenant_id)
    before = principal.security_generation, principal.password_hash, len(a._effects)
    visits = []

    def unavailable(target, tenant):
        assert target is principal and tenant is None
        visits.append(True)
        raise identity.SafeFailure("proof_required", 403)

    monkeypatch.setattr(a, "_prepare_advance", unavailable)
    monkeypatch.setattr(a, "_consume", forbid)
    fields = {**form(client, "/recover", 1), "new_password": NEW, "token": token}
    response = post(client, "/recover", fields)
    assert response.status_code == 403 and visits == [True]
    assert challenge.state == "pending" and a.tenant_generation(membership.tenant_id) == generation
    assert (principal.security_generation, principal.password_hash, len(a._effects)) == before


def test_reset_advances_distinct_current_and_former_tenants_once(mount, owner):
    from dataclasses import replace
    from datetime import timedelta

    a = mount.identity
    principal, membership = owner
    current = a._tenants[membership.tenant_id]
    former = replace(current, tenant_id="former", auth_generation=7)
    a._tenants[former.tenant_id] = former
    for name in ("former-1", "former-2"):
        a._memberships[name] = replace(
            membership, membership_id=name, tenant_id=former.tenant_id, state="revoked"
        )
    initial = principal.security_generation, current.auth_generation
    token = a.request_password_reset(MAILBOX, T0, "fixture").code
    key = "synthetic-reset-retry"
    done = a.reset_password_token(token, NEW, key, T0)
    assert a.reset_password_token(token, PASSWORD, key, T0 + timedelta(days=1)) == done
    assert (principal.security_generation, current.auth_generation, former.auth_generation) == (
        initial[0] + 1,
        initial[1] + 1,
        8,
    )


@pytest.mark.parametrize(
    ("field", "wrong"),
    [
        ("verifier", "0" * 64),
        ("verifier", None),
        ("verifier", chr(0xD800)),
        ("purpose", "reset_password"),
        ("request_id", "different"),
    ],
)
def test_exact_proof_row_is_independent_of_redemption(mount, field, wrong):
    a = mount.identity
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    with a._lock:
        row = a._proof_row(delivery.code, "verify_email")
        assert row is not None
        setattr(row, field, wrong)
        assert a._proof_row(delivery.code, "verify_email") is None
        assert row.state == "pending" and not a._effects


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
def test_fresh_and_historical_entrypoints_use_the_exact_proof_lookup(
    mount, monkeypatch, public, historical, purpose
):
    from collections.abc import Mapping
    from datetime import timedelta
    from unittest.mock import Mock

    a = mount.identity
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    if purpose == "reset_password":
        a.verify_mailbox(delivery.code, PASSWORD, "fixture-signup-key", T0)
        delivery = a.request_password_reset(MAILBOX, T0, "fixture")
    code, key = delivery.code, "fixture-proof-row-key"
    if purpose == "verify_email":

        def redeem(now):
            return (
                a.verify_mailbox_token(code, key, now)
                if public
                else a.verify_mailbox(code, PASSWORD, key, now)
            )
    else:

        def redeem(now):
            return (
                a.reset_password_token(code, NEW, key, now)
                if public
                else a.complete_password_reset(code, NEW, key, now)
            )

    clock = T0
    if historical:
        result = redeem(clock)
        clock += timedelta(days=2)
        assert redeem(clock) == result

        class NoReceiptCopy(Mapping):
            __len__ = __iter__ = __getitem__ = forbid

        monkeypatch.setitem(
            a._effects, a._effect_key(code, purpose, key), (purpose, NoReceiptCopy())
        )
    before = [(v.state, v.consumed_at) for v in a._challenges.values()]
    resolver = Mock(return_value=None)
    monkeypatch.setattr(a, "_proof_row", resolver)
    monkeypatch.setattr(a, "_consume", forbid)
    with pytest.raises(identity.SafeFailure):
        redeem(clock)
    resolver.assert_called_once_with(code, purpose)
    assert before == [(v.state, v.consumed_at) for v in a._challenges.values()]


@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize("path", ["/verify", "/recover"])
def test_missing_redemption_principal_has_a_closed_account_error(
    mount, client, monkeypatch, historical, path
):
    a = mount.identity
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    key = "fixture-original-request-key"
    if path == "/recover":
        ids = a.verify_mailbox(delivery.code, PASSWORD, key, T0)
        delivery = a.request_password_reset(MAILBOX, T0, "fixture")
        if historical:
            a.complete_password_reset(delivery.code, NEW, key, T0)
        principal_id = ids["principal_id"]
    else:
        principal_id = a._by_mailbox[MAILBOX]
        if historical:
            a.verify_mailbox_token(delivery.code, key, T0)
    del a._principals[principal_id]
    monkeypatch.setattr(a, "_consume", forbid)
    fields = {
        **form(client, path, int(path == "/recover")),
        "request_key": key,
        "token": delivery.code,
    }
    if path == "/recover":
        fields["new_password"] = NEW
    response = post(client, path, fields)
    assert response.status_code == 403 and b'data-code="proof_required"' in response.content
    assert not mount.deliveries


@pytest.mark.parametrize("invalid_ref", [False, True])
def test_unresolvable_evidence_suppresses_ordinary_reset(
    mount, client, owner, invalid_ref, monkeypatch
):
    a = mount.identity
    principal, _ = owner
    if invalid_ref:
        principal.verified_email_ref = []
    else:
        a._mailbox_evidence[principal.verified_email_ref] = []
    monkeypatch.setattr(a, "_challenge", forbid)
    fields = {**form(client, "/recover"), "email": MAILBOX}
    response = post(client, "/recover", fields)
    assert response.status_code == 202 and not mount.deliveries


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_authenticator_and_current_context_share_inclusive_idle_deadline(
    mount, owner, offset, monkeypatch
):
    from datetime import timedelta

    a = mount.identity
    grant = a.login(MAILBOX, PASSWORD, T0, "fixture")
    ctx = a.authenticate_session(grant.secret, T0)
    now = T0 + timedelta(seconds=identity.LIMITS.session_idle_seconds + offset)
    assert (context_problem(ctx, a.current_authority(ctx), now) is None) == (offset < 0)
    cred = a._credentials[ctx.credential_id]
    if offset < 0:
        assert a.authenticate_session(grant.secret, now).credential_id == ctx.credential_id
        assert cred.last_seen_at == now
    else:
        guard_credential_use(monkeypatch)
        with pytest.raises(identity.SafeFailure):
            a.authenticate_session(grant.secret, now)
        assert cred.last_seen_at == T0


@pytest.mark.parametrize("row", ["principal", "tenant"])
@pytest.mark.parametrize("fault", ["wrong_id", "negative", "boolean"])
def test_generation_preparation_requires_bound_integer_generations(mount, owner, row, fault):
    a = mount.identity
    principal, member = owner
    tenant = a._tenants[member.tenant_id]
    target, id_field, counter = (
        (principal, "principal_id", "security_generation")
        if row == "principal"
        else (tenant, "tenant_id", "auth_generation")
    )
    if fault == "wrong_id":
        if row == "principal":
            from dataclasses import replace

            # Preserve the lookup key and pass the original owner as the advance target.
            a._principals[principal.principal_id] = replace(principal, principal_id="different")
            # A second principal's credential in an affected tenant resolves by ID alone.
            with a._lock, pytest.raises(identity.SafeFailure):
                a._generation_principal(principal.principal_id)
        else:
            setattr(target, id_field, "different")
    else:
        setattr(target, counter, -1 if fault == "negative" else True)
    before = principal.security_generation, tenant.auth_generation
    with a._lock, pytest.raises(identity.SafeFailure):
        a._prepare_advance(principal, None)
    assert (principal.security_generation, tenant.auth_generation) == before


def test_generation_preparation_rejects_a_replaced_principal_object(mount, owner):
    from dataclasses import replace

    a = mount.identity
    principal, _ = owner
    with a._lock, pytest.raises(identity.SafeFailure):
        a._prepare_advance(replace(principal), None)
