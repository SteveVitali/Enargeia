"""Mounted denial checks interrupt the first forbidden effect before it can happen."""

import pytest

from engine.security import SafeFailure, context_problem, passwords
from engine.security.identity import sessions, store
from engine.workbench import account_forms
from tests.engine.workbench.support import MAILBOX, NEW, PASSWORD, T0, active, form, post


@pytest.fixture
def owner(workbench_mount):
    a = workbench_mount.identity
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
    setter = store._Credential.__setattr__

    def before_write(obj, field, value):
        if field == "last_seen_at":
            forbid()
        setter(obj, field, value)

    monkeypatch.setattr(store._Credential, "__setattr__", before_write)
    monkeypatch.setattr(sessions, "_mint", forbid)


@pytest.mark.parametrize("condition", ["role", "mailbox"])
@pytest.mark.parametrize("during", [False, True])
def test_signin_requires_current_eligible_owner_at_password_check_and_commit(
    workbench_mount, workbench_client, owner, condition, during, monkeypatch
):
    a = workbench_mount.identity
    principal, _ = owner
    before = principal.password_hash
    verify = passwords.verify_password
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

    with monkeypatch.context() as patch:
        patch.setattr(passwords, "verify_password", checked)
        patch.setattr(type(principal), "__setattr__", guarded_set)
        patch.setattr(a, "_new_session", forbid)
        fields = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD}
        result = post(workbench_client, "/signin", fields)
    assert visited and result.status_code == 401
    assert not a._credentials and account_forms.SESSION not in workbench_client.session
    assert principal.password_hash == before


@pytest.mark.parametrize("condition", ["role", "mailbox"])
def test_ordinary_reset_request_suppresses_ineligible_delivery(
    workbench_mount, workbench_client, owner, condition, monkeypatch
):
    lose(owner, condition)
    monkeypatch.setattr(workbench_mount.identity, "_challenge", forbid)
    fields = {**form(workbench_client, "/recover"), "email": MAILBOX}
    result = post(workbench_client, "/recover", fields)
    assert result.status_code == 202 and not workbench_mount.deliveries


@pytest.mark.parametrize("condition", ["role", "mailbox"])
@pytest.mark.parametrize("during", [False, True])
def test_reset_requires_eligible_owner_before_hash_and_at_commit(
    workbench_mount, workbench_client, owner, condition, during, monkeypatch
):
    a = workbench_mount.identity
    principal, membership = owner
    code = a.request_password_reset(MAILBOX, T0, "fixture").code
    fields = {**form(workbench_client, "/recover", 1), "new_password": NEW, "token": code}
    ch = next(c for c in a._challenges.values() if c.purpose == "reset_password")
    before = (
        principal.password_hash,
        principal.security_generation,
        a.tenant_generation(membership.tenant_id),
    )
    real_hash = sessions._hash
    if not during:
        lose(owner, condition)

    def checked(candidate):
        if not during:
            forbid()
        result = real_hash(candidate)
        lose(owner, condition)
        return result

    monkeypatch.setattr(sessions, "_hash", checked)
    monkeypatch.setattr(a, "_consume", forbid)
    response = post(workbench_client, "/recover", fields)
    assert response.status_code in {400, 403}
    assert ch.state == "pending" and not a._credentials
    assert before == (
        principal.password_hash,
        principal.security_generation,
        a.tenant_generation(membership.tenant_id),
    )


@pytest.mark.parametrize("condition", ["role", "mailbox"])
def test_issued_session_and_minted_context_require_current_eligible_owner(
    workbench_mount, workbench_client, condition, monkeypatch
):
    a = workbench_mount.identity
    ids = active(workbench_mount, workbench_client)
    context = a.authenticate_session(workbench_client.session[account_forms.SESSION], T0)
    lose((a._principals[ids["principal_id"]], a._memberships[ids["membership_id"]]), condition)
    with monkeypatch.context() as patch:
        guard_credential_use(patch)
        assert workbench_client.get("/workbench").status_code == 302
        assert context_problem(context, a.current_authority(context), T0) is not None


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("public", [False, True])
def test_historical_account_effect_needs_a_current_owner(
    workbench_mount, workbench_client, monkeypatch, purpose, public
):
    a = workbench_mount.identity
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
        fields = form(workbench_client, path, 0 if purpose == "verify_email" else 1)
        fields.update(token=code, request_key=key)
        if purpose == "reset_password":
            fields["new_password"] = NEW
        assert post(workbench_client, path, fields).status_code == 403
    else:
        redeem = a.verify_mailbox if purpose == "verify_email" else a.complete_password_reset
        with pytest.raises(SafeFailure):
            redeem(code, NEW, key, T0)
    assert before == (principal.password_hash, principal.security_generation, len(a._effects))


@pytest.mark.parametrize(
    "fault", ["two_memberships", "missing_tenant", "closed_tenant", "mailbox_index"]
)
def test_credential_use_requires_one_current_owner_and_matching_mailbox(
    workbench_mount, workbench_client, monkeypatch, fault
):
    from dataclasses import replace

    a = workbench_mount.identity
    ids = active(workbench_mount, workbench_client)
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
    with monkeypatch.context() as patch:
        guard_credential_use(patch)
        assert workbench_client.get("/workbench").status_code == 302


@pytest.mark.parametrize("field", ["principal_id", "mailbox_ref"])
def test_missing_mailbox_evidence_field_suppresses_delivery(
    workbench_mount, workbench_client, owner, monkeypatch, field
):
    principal, _ = owner
    del workbench_mount.identity._mailbox_evidence[principal.verified_email_ref][field]
    monkeypatch.setattr(workbench_mount.identity, "_challenge", forbid)
    assert (
        post(
            workbench_client, "/recover", {**form(workbench_client, "/recover"), "email": MAILBOX}
        ).status_code
        == 202
    )
    assert not workbench_mount.deliveries


def test_closed_former_membership_does_not_hide_the_sole_current_owner(
    workbench_mount, workbench_client, owner
):
    from dataclasses import replace

    _, membership = owner
    a = workbench_mount.identity
    former = replace(a._tenants[membership.tenant_id], tenant_id="former", state="closed")
    a._tenants[former.tenant_id] = former
    a._memberships["former"] = replace(
        membership, membership_id="former", tenant_id=former.tenant_id
    )
    result = post(
        workbench_client,
        "/signin",
        {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD},
    )
    assert result.status_code == 200
    assert (
        a.authenticate_session(workbench_client.session[account_forms.SESSION], T0).membership_id
        == membership.membership_id
    )


def test_signin_mailbox_must_match_the_owner_evidence(
    workbench_mount, workbench_client, owner, monkeypatch
):
    principal, _ = owner
    alias = "other@example.invalid"
    workbench_mount.identity._by_mailbox[alias] = principal.principal_id
    verify = passwords.verify_password

    def dummy_only(candidate, encoded, upgrade):
        assert encoded is None, "mailbox mismatch reached real verifier"
        return verify(candidate, None)

    monkeypatch.setattr(passwords, "verify_password", dummy_only)
    monkeypatch.setattr(workbench_mount.identity, "_new_session", forbid)
    result = post(
        workbench_client,
        "/signin",
        {**form(workbench_client, "/signin"), "email": alias, "password": PASSWORD},
    )
    assert result.status_code == 401 and not workbench_mount.identity._credentials


def test_replacing_owner_during_password_check_retires_old_verifier(
    workbench_mount, workbench_client, owner, monkeypatch
):
    from dataclasses import replace

    principal, _ = owner
    verify = passwords.verify_password

    def replace_owner(candidate, encoded, upgrade):
        valid = verify(candidate, encoded)
        with workbench_mount.identity._lock:
            workbench_mount.identity._principals[principal.principal_id] = replace(
                principal, password_hash=None
            )
        return valid

    monkeypatch.setattr(passwords, "verify_password", replace_owner)
    monkeypatch.setattr(workbench_mount.identity, "_new_session", forbid)
    result = post(
        workbench_client,
        "/signin",
        {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD},
    )
    assert result.status_code == 401 and not workbench_mount.identity._credentials


def test_credential_tenant_binding_is_current_for_session_and_release(
    workbench_mount, workbench_client, monkeypatch
):
    from dataclasses import replace

    a = workbench_mount.identity
    ids = active(workbench_mount, workbench_client)
    ctx = a.authenticate_session(workbench_client.session[account_forms.SESSION], T0)
    other = replace(a._tenants[ids["tenant_id"]], tenant_id="unrelated")
    a._tenants[other.tenant_id] = other
    a._credentials[ctx.credential_id].tenant_id = other.tenant_id
    with monkeypatch.context() as patch:
        guard_credential_use(patch)
        assert workbench_client.get("/workbench").status_code == 302
        assert context_problem(ctx, a.current_authority(ctx), T0) is not None


def test_step_up_cannot_rotate_with_a_replaced_verifier(
    workbench_mount, workbench_client, monkeypatch
):
    from dataclasses import replace

    a = workbench_mount.identity
    ids = active(workbench_mount, workbench_client)
    principal = a._principals[ids["principal_id"]]
    fields = {**form(workbench_client, "/workbench/reauth"), "password": PASSWORD}
    check = passwords.verify_password

    def replace_after_check(candidate, encoded):
        ok = check(candidate, encoded)
        with a._lock:
            a._principals[principal.principal_id] = replace(principal, password_hash=None)
        return ok

    monkeypatch.setattr(passwords, "verify_password", replace_after_check)
    monkeypatch.setattr(a, "_revoke", forbid)
    assert post(workbench_client, "/workbench/reauth", fields).status_code == 401


def test_reset_prepares_before_first_effect(workbench_mount, workbench_client, owner, monkeypatch):
    a = workbench_mount.identity
    principal, membership = owner
    token = a.request_password_reset(MAILBOX, T0, "fixture").code
    challenge = a._redeemable(token, "reset_password", T0)
    generation = a.tenant_generation(membership.tenant_id)
    before = principal.security_generation, principal.password_hash, len(a._effects)
    visits = []

    def unavailable(target, tenant):
        assert target is principal and tenant is None
        visits.append(True)
        raise SafeFailure("proof_required", 403)

    monkeypatch.setattr(a, "_prepare_advance", unavailable)
    monkeypatch.setattr(a, "_consume", forbid)
    fields = {**form(workbench_client, "/recover", 1), "new_password": NEW, "token": token}
    response = post(workbench_client, "/recover", fields)
    assert response.status_code == 403 and visits == [True]
    assert challenge.state == "pending" and a.tenant_generation(membership.tenant_id) == generation
    assert (principal.security_generation, principal.password_hash, len(a._effects)) == before


@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize("path", ["/verify", "/recover"])
def test_missing_redemption_principal_has_a_closed_account_error(
    workbench_mount, workbench_client, monkeypatch, historical, path
):
    a = workbench_mount.identity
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
        **form(workbench_client, path, int(path == "/recover")),
        "request_key": key,
        "token": delivery.code,
    }
    if path == "/recover":
        fields["new_password"] = NEW
    response = post(workbench_client, path, fields)
    assert response.status_code == 403 and b'data-code="proof_required"' in response.content
    assert not workbench_mount.deliveries


@pytest.mark.parametrize("invalid_ref", [False, True])
def test_unresolvable_evidence_suppresses_ordinary_reset(
    workbench_mount, workbench_client, owner, invalid_ref, monkeypatch
):
    a = workbench_mount.identity
    principal, _ = owner
    if invalid_ref:
        principal.verified_email_ref = []
    else:
        a._mailbox_evidence[principal.verified_email_ref] = []
    monkeypatch.setattr(a, "_challenge", forbid)
    fields = {**form(workbench_client, "/recover"), "email": MAILBOX}
    response = post(workbench_client, "/recover", fields)
    assert response.status_code == 202 and not workbench_mount.deliveries
