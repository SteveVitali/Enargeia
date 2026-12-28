"""Owner eligibility, generation preparation and exact proof lookup inside the identity authority.

These tests drive ``IdentityAuthority`` directly, as the workbench mounts it (the default
deny-all current-control witness and the local origin), and make no HTTP request; the mounted
account-form checks stay with the workbench tests. Moved from the workbench tests (APP-TESTS-03).
"""

from datetime import UTC, datetime, timedelta

import pytest

from engine.security import SafeFailure, context_problem
from engine.security.identity import sessions, store
from engine.security.identity.store import snapshot
from engine.security.limits import LIMITS
from tests.support.identity_store import in_process_only, new_authority

# Deliberate copies of the workbench fixture values these tests used before the move
# (now in tests/engine/workbench/support.py): the local origin, a fresh
# synthetic credential clock and the fixture mailbox and passwords.
ORIGIN = "http://localhost:8000"
T0 = datetime.now(UTC) - timedelta(minutes=1)
MAILBOX = "owner@example.invalid"
PASSWORD = "fixture-only owner password"
NEW = "fixture-only holder password"


@pytest.fixture
def workbench_authority():
    """A fresh in-process authority configured as the workbench runtime builds it."""
    return new_authority(ORIGIN)


@pytest.fixture
def owner_rows(workbench_authority):
    """The principal and membership rows of one verified synthetic owner."""
    a = workbench_authority
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    ids = a.verify_mailbox(delivery.code, PASSWORD, "signup", T0)
    return a._principals[ids["principal_id"]], a._memberships[ids["membership_id"]]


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


def test_replay_needs_the_matching_consumed_challenge(workbench_authority, owner_rows, monkeypatch):
    from collections.abc import Mapping

    a = workbench_authority
    reset = a.request_password_reset(MAILBOX, T0, "fixture")
    key = "receipt-replay-fixture"
    a.complete_password_reset(reset.code, NEW, key, T0)
    challenge = next(x for x in a._challenges.values() if x.purpose == "reset_password")
    # Inconsistent commit evidence: the effect row alone cannot release its acknowledgement.
    challenge.state = "pending"
    challenge.expected_principal_generation = owner_rows[0].security_generation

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
    with pytest.raises(SafeFailure):
        a.complete_password_reset(reset.code, NEW, key, T0)


@in_process_only
@pytest.mark.parametrize("missing", ["former_tenant", "credential_tenant", "credential_principal"])
def test_generation_preparation_resolves_all_dependencies_without_effects(
    workbench_authority, owner_rows, missing
):
    from dataclasses import replace

    a = workbench_authority
    principal, membership = owner_rows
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
    with a._lock, pytest.raises(SafeFailure) as exc:
        a._prepare_advance(principal, None)
    assert (exc.value.code, exc.value.status) == ("proof_required", 403)
    assert (principal.security_generation, tenant.auth_generation, cred.state) == before


@in_process_only
def test_reset_advances_distinct_current_and_former_tenants_once(workbench_authority, owner_rows):
    from dataclasses import replace
    from datetime import timedelta

    a = workbench_authority
    principal, membership = owner_rows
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
def test_exact_proof_row_is_independent_of_redemption(workbench_authority, field, wrong):
    a = workbench_authority
    delivery = a.begin_signup(MAILBOX, T0, "fixture")
    with a._lock:
        row = a._proof_row(delivery.code, "verify_email")
        assert row is not None
        setattr(row, field, wrong)
        assert a._proof_row(delivery.code, "verify_email") is None
        assert row.state == "pending" and not snapshot(a)["effects"]


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
def test_fresh_and_historical_entrypoints_use_the_exact_proof_lookup(
    workbench_authority, monkeypatch, public, historical, purpose
):
    from collections.abc import Mapping
    from datetime import timedelta
    from unittest.mock import Mock

    a = workbench_authority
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
    with pytest.raises(SafeFailure):
        redeem(clock)
    resolver.assert_called_once_with(code, purpose)
    assert before == [(v.state, v.consumed_at) for v in a._challenges.values()]


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_authenticator_and_current_context_share_inclusive_idle_deadline(
    workbench_authority, owner_rows, offset, monkeypatch
):
    from datetime import timedelta

    a = workbench_authority
    grant = a.login(MAILBOX, PASSWORD, T0, "fixture")
    ctx = a.authenticate_session(grant.secret, T0)
    now = T0 + timedelta(seconds=LIMITS.session_idle_seconds + offset)
    assert (context_problem(ctx, a.current_authority(ctx), now) is None) == (offset < 0)
    cred = a._credentials[ctx.credential_id]
    if offset < 0:
        assert a.authenticate_session(grant.secret, now).credential_id == ctx.credential_id
        assert cred.last_seen_at == now
    else:
        guard_credential_use(monkeypatch)
        with pytest.raises(SafeFailure):
            a.authenticate_session(grant.secret, now)
        assert cred.last_seen_at == T0


@in_process_only
@pytest.mark.parametrize("row", ["principal", "tenant"])
@pytest.mark.parametrize("fault", ["wrong_id", "negative", "boolean"])
def test_generation_preparation_requires_bound_integer_generations(
    workbench_authority, owner_rows, row, fault
):
    a = workbench_authority
    principal, member = owner_rows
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
            with a._lock, pytest.raises(SafeFailure):
                a._generation_principal(principal.principal_id)
        else:
            setattr(target, id_field, "different")
    else:
        setattr(target, counter, -1 if fault == "negative" else True)
    before = principal.security_generation, tenant.auth_generation
    with a._lock, pytest.raises(SafeFailure):
        a._prepare_advance(principal, None)
    assert (principal.security_generation, tenant.auth_generation) == before


def test_generation_preparation_rejects_a_replaced_principal_object(
    workbench_authority, owner_rows
):
    from dataclasses import replace

    a = workbench_authority
    principal, _ = owner_rows
    with a._lock, pytest.raises(SafeFailure):
        a._prepare_advance(replace(principal), None)


def test_restricted_and_public_reset_share_a_single_effect(workbench_authority):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    authority = workbench_authority
    signup = authority.begin_signup(MAILBOX, T0, "fixture")
    authority.verify_mailbox_token(signup.code, "verify", T0)
    reset = authority.request_password_reset(MAILBOX, T0, "fixture")
    both = Barrier(2)

    def redeem(method):
        both.wait(timeout=5)
        return method(reset.code, NEW, "same-effect", T0)

    with ThreadPoolExecutor(max_workers=2) as pool:
        public = pool.submit(redeem, authority.reset_password_token)
        restricted = pool.submit(redeem, authority.complete_password_reset)
        assert public.result()["generation"] == 2
        assert restricted.result()["outcome"] == "password_reset"
    assert len(snapshot(authority)["effects"]) == 2  # this signup plus one reset
    assert not snapshot(authority)["credentials"]
    with pytest.raises(SafeFailure):
        authority.reset_password_token(reset.code, NEW, "different-effect", T0)
    assert authority.login(MAILBOX, NEW, T0, "fixture").secret
