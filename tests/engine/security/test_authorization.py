"""ReleaseCheck: every read/replay/page/effect checks current actor/tenant/generation/permission.

Each denial has an allowed control; the default witness denies until OPS01 (AC1).
G3-SEC-13/14/19/21/22/29 at the authorization layer (fixture-verified; mounted API is later).
"""

from __future__ import annotations

import dataclasses
import hashlib
from datetime import timedelta

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.security import (
    CorrectionAuthority,
    IdentityAuthority,
    NoticeCheck,
    ReleaseRequest,
    SecurityContext,
    evaluate_notice,
)
from engine.security.context import ContextShapeError
from engine.security.service_credentials import ServicePrincipal, ServiceRegistry
from engine.security.tokens import DigestKey
from tests.support.identity_store import new_authority

from .identity.support import Owner, make_owner
from .support import ORIGIN, T0, AlwaysAvailable, later

# Every authorization test runs on both identity store backends (ADR-215).
pytestmark = pytest.mark.usefixtures("identity_backend")

OK = ReleaseRequest(
    object_tenant_id="", ordinary_entitlement=True, current_policy="allowed",
    lineage_complete=True, retention_allowed=True,
)  # fmt: skip
PAYLOAD = hashlib.sha256(b"synthetic correction payload").hexdigest()


def ok_for(owner: Owner, **changes: object) -> ReleaseRequest:
    fields = {"object_tenant_id": owner.tenant_id, **changes}
    return dataclasses.replace(OK, **fields)  # type: ignore[arg-type]


def ctx(authority: IdentityAuthority, owner: Owner, *, reauth: bool = False) -> SecurityContext:
    return authority.authenticate_session(owner.reauth_session if reauth else owner.session, T0)


def test_positive_control_own_tenant_read(authority: IdentityAuthority, owner: Owner) -> None:
    decision = authority.authorize(ctx(authority, owner), "getCase", ok_for(owner), T0)
    assert decision.allowed and decision.status == 200 and decision.tenant_id == owner.tenant_id


def test_default_witness_denies_every_check_until_ops01(owner: Owner) -> None:
    del owner
    plain = new_authority(ORIGIN)
    assert plain.control is CONTROL_UNAVAILABLE
    o = make_owner(plain)
    d = plain.authorize(plain.authenticate_session(o.session, T0), "getUsage", ok_for(o), T0)
    assert (d.allowed, d.code, d.status) == (False, "unavailable", 503)


@pytest.mark.threat("G3-SEC-14")
def test_other_tenant_and_absent_object_are_the_same_not_found(
    authority: IdentityAuthority, owner: Owner
) -> None:
    other = make_owner(authority, tag="b")
    c = ctx(authority, owner)
    for tenant in (other.tenant_id, None, ""):
        d = authority.authorize(c, "getCase", ok_for(owner, object_tenant_id=tenant), T0)
        assert (d.allowed, d.code, d.status) == (False, "not_found", 404)
        assert d.detail and "tenant" not in d.code  # internal detail only


@pytest.mark.threat("G3-SEC-20")
@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"ordinary_entitlement": False}, "forbidden"),
        ({"current_policy": "unknown"}, "forbidden"),
        ({"current_policy": "denied"}, "forbidden"),
        ({"lineage_complete": False}, "forbidden"),
        ({"retention_allowed": False}, "forbidden"),
        ({"chunk_bytes": 65537}, "invalid_request"),
        ({"chunk_bytes": -1}, "invalid_request"),
    ],
)
def test_current_policy_lineage_retention_entitlement_and_chunk_bound(
    authority: IdentityAuthority, owner: Owner, changes: dict[str, object], code: str
) -> None:
    c = ctx(authority, owner)
    assert authority.authorize(c, "getCase", ok_for(owner, chunk_bytes=65536), T0).allowed
    d = authority.authorize(c, "getCase", ok_for(owner, **changes), T0)
    assert (d.allowed, d.code) == (False, code)


def test_unknown_operation_and_expired_context_deny(
    authority: IdentityAuthority, owner: Owner
) -> None:
    c = ctx(authority, owner)
    assert authority.authorize(c, "adminDump", ok_for(owner), T0).code == "invalid_request"
    assert authority.authorize(c, "getCase", ok_for(owner), c.expires_at).code == "unauthenticated"


@pytest.mark.threat("G3-SEC-19")
def test_revocation_takes_effect_at_the_gate_not_at_expiry(
    authority: IdentityAuthority, owner: Owner
) -> None:
    c = ctx(authority, owner)
    assert authority.authorize(c, "getCase", ok_for(owner), T0).allowed
    authority.logout(owner.session, T0)
    d = authority.authorize(c, "getCase", ok_for(owner), later(1))
    assert (d.allowed, d.code) == (False, "unauthenticated")


@pytest.mark.threat("G3-SEC-22")
def test_stale_generation_context_is_reset_not_widened(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-22: a context minted before a generation advance cannot release anything."""
    stale = ctx(authority, owner)
    reauth = ctx(authority, owner, reauth=True)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    record, _ = authority.apply_account_action(
        reauth, "revoke_key", expected_auth_generation=reauth.auth_generation,
        expected_principal_generation=reauth.principal_generation, idempotency_key="k1",
        now=T0, target_credential_id=key.metadata["credential_id"],
    )  # fmt: skip
    assert record["state"] == "committed"
    d = authority.authorize(stale, "getCase", ok_for(owner), later(1))
    assert (d.allowed, d.code, d.status) == (False, "authority_changed", 409)
    fresh = authority.authenticate_session(owner.session, later(2))
    assert authority.authorize(fresh, "getCase", ok_for(owner), later(2)).allowed


@pytest.mark.threat("G3-SEC-29")
def test_account_service_cannot_reach_content_by_relabelling(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-29: ordinary reads need entitlement; account service never releases content."""
    c = ctx(authority, owner)
    no_ent = ok_for(owner, ordinary_entitlement=False)
    assert authority.authorize(c, "getUsage", no_ent, T0).allowed  # account service control
    assert authority.authorize(c, "getCase", no_ent, T0).code == "forbidden"
    # The corrective lane exists only on its five operations and needs the exact authority.
    assert (
        authority.authorize(c, "getUsage", ok_for(owner, corrective=True), T0).code == "forbidden"
    )
    assert authority.authorize(c, "getCase", ok_for(owner, corrective=True), T0).code == "forbidden"


def _correction(owner: Owner, **changes: object) -> CorrectionAuthority:
    base = CorrectionAuthority(
        obligation_id="obl-1", tenant_id=owner.tenant_id, use_evaluation_id="ue-1",
        use_action="notify_correction", service_basis_ref="sb", recipient_basis_ref="rb",
        recipient_ref="rr", manifest_ref="mf", projection_ref="pj", payload_digest=PAYLOAD,
        allowed_operations=frozenset({"getCase"}), evaluated_at=T0 - timedelta(minutes=1),
        expires_at=T0 + timedelta(hours=1), recipient_principal_id=owner.principal_id,
    )  # fmt: skip
    return dataclasses.replace(base, **changes)  # type: ignore[arg-type]


@pytest.mark.threat("G3-SEC-29")
def test_required_correction_lane_succeeds_without_entitlement_only_when_exact(
    authority: IdentityAuthority, owner: Owner
) -> None:
    c = ctx(authority, owner)

    def req(auth: CorrectionAuthority | None, digest: str | None = PAYLOAD) -> ReleaseRequest:
        return ok_for(owner, ordinary_entitlement=False, corrective=True,
                      correction_authority=auth, payload_digest=digest)  # fmt: skip

    assert authority.authorize(c, "getCase", req(_correction(owner)), T0).allowed
    other = make_owner(authority, tag="c")
    for bad in (
        None,
        _correction(owner, tenant_id=other.tenant_id),
        _correction(owner, recipient_principal_id=other.principal_id),
        _correction(owner, allowed_operations=frozenset({"getChanges"})),
        _correction(owner, use_action="notify_service"),
        _correction(owner, expires_at=T0),
        _correction(owner, evaluated_at=later(60)),
        _correction(owner, manifest_ref=""),
    ):
        assert not authority.authorize(c, "getCase", req(bad), T0).allowed
    assert not authority.authorize(c, "getCase", req(_correction(owner), "0" * 64), T0).allowed
    assert not authority.authorize(c, "getCase", req(_correction(owner), None), T0).allowed
    # An authority attached to an ordinary release is refused, not silently ignored.
    d = authority.authorize(
        c, "getCase", ok_for(owner, correction_authority=_correction(owner)), T0
    )
    assert d.code == "invalid_request"


def test_session_cancellation_needs_recent_reauthentication(
    authority: IdentityAuthority, owner: Owner
) -> None:
    plain, recent = ctx(authority, owner), ctx(authority, owner, reauth=True)
    assert authority.authorize(plain, "cancelSubscription", ok_for(owner), T0).code == (
        "reauthentication_required"
    )
    assert authority.authorize(recent, "cancelSubscription", ok_for(owner), T0).allowed
    late = later(301)
    renewed = authority.authenticate_session(owner.reauth_session, late)
    assert authority.authorize(renewed, "cancelSubscription", ok_for(owner), late).code == (
        "reauthentication_required"
    )


def test_api_key_cancel_needs_its_recorded_owner_delegation(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = ctx(authority, owner, reauth=True)
    with_cancel = authority.issue_api_key(reauth, frozenset({"subscription.cancel"}), T0)
    without = authority.issue_api_key(reauth, frozenset({"subscription.read"}), T0)
    a = authority.authenticate_api_key(with_cancel.secret, T0)
    assert a.owner_delegation_ref is not None and a.role == "tenant_api"
    assert authority.authorize(a, "cancelSubscription", ok_for(owner), T0).allowed
    b = authority.authenticate_api_key(without.secret, T0)
    assert authority.authorize(b, "cancelSubscription", ok_for(owner), T0).code == "forbidden"
    # API keys cannot use session-only account, credential or preference operations.
    for op in ("issueCredential", "changeAccount", "requestPrivacy", "readCasePreference",
               "setCasePreference", "createSubscription"):  # fmt: skip
        assert authority.authorize(a, op, ok_for(owner), T0).code == "forbidden"


def test_permission_outside_scopes_or_role_is_denied(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = ctx(authority, owner, reauth=True)
    key = authority.issue_api_key(reauth, frozenset({"usage.read"}), T0)
    k = authority.authenticate_api_key(key.secret, T0)
    assert authority.authorize(k, "getUsage", ok_for(owner), T0).allowed
    assert authority.authorize(k, "getCase", ok_for(owner), T0).code == "forbidden"
    assert authority.authorize(k, "createReference", ok_for(owner), T0).code == "forbidden"


@pytest.mark.threat("G3-SEC-13")
def test_contexts_cannot_be_built_from_request_data(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-13: a caller cannot claim a context, role, tenant or is_staff."""
    real = ctx(authority, owner)
    names = [f.name for f in dataclasses.fields(real) if f.init]
    built = SecurityContext(**{n: getattr(real, n) for n in names})
    assert authority.authorize(built, "getCase", ok_for(owner), T0).code == "unauthenticated"
    copied = dataclasses.replace(real)
    assert authority.authorize(copied, "getCase", ok_for(owner), T0).code == "unauthenticated"
    assert authority.authorize(real, "getCase", ok_for(owner), T0).allowed
    with pytest.raises(ContextShapeError):
        SecurityContext(
            principal_id="p", tenant_id="t", membership_id="m", credential_id="c",
            credential_kind="session", principal_scope_ref="s", principal_generation=0,
            auth_generation=0, role="serving_gateway", scopes=frozenset({"data.read"}),
            authenticated_at=T0, reauthenticated_at=None, expires_at=later(60),
            owner_delegation_ref=None,
        )  # fmt: skip


def test_context_shape_rules(authority: IdentityAuthority, owner: Owner) -> None:
    c = ctx(authority, owner)
    with pytest.raises(ContextShapeError):
        dataclasses.replace(c, scopes=frozenset({"policy.manage", "records.commit", "x"}))
    with pytest.raises(ContextShapeError):
        dataclasses.replace(c, credential_kind="api_key")  # role stays tenant_owner
    with pytest.raises(ContextShapeError):
        dataclasses.replace(c, source="request_json")
    with pytest.raises(ContextShapeError):
        dataclasses.replace(c, role="serving_gateway")


@pytest.mark.threat("G3-SEC-29")
def test_notice_release_is_independent_and_exact() -> None:
    check = NoticeCheck(
        tenant_id="t1", obligation_id="o", service_basis_ref="s", recipient_basis_ref="r",
        recipient_ref="rr", current_evaluation_id="e", policy_action="notify_service",
        safe_projection_ref="p", approved_payload_digest=PAYLOAD, actual_payload_digest=PAYLOAD,
        current_policy="allowed", retention_allowed=True, evaluated_at=T0,
        expires_at=later(600),
    )  # fmt: skip
    live = AlwaysAvailable()
    registry = ServiceRegistry(DigestKey.generate())
    worker = registry.authenticate(registry.issue("billing_notice_worker")[1],
                                   "billing_notice_worker")  # fmt: skip
    gateway = registry.authenticate(registry.issue("serving_gateway")[1], "serving_gateway")
    forged = ServicePrincipal("x", "billing_notice_worker", frozenset({"notice.send"}))
    assert evaluate_notice(worker, check, live, T0).allowed
    assert not evaluate_notice(gateway, check, live, T0).allowed
    assert not evaluate_notice(forged, check, live, T0).allowed  # not from the registry
    relabelled = dataclasses.replace(gateway, role="billing_notice_worker",
                                     permissions=frozenset({"notice.send"}))  # fmt: skip
    assert not relabelled.authenticated
    assert not evaluate_notice(relabelled, check, live, T0).allowed
    assert not evaluate_notice(worker, check, CONTROL_UNAVAILABLE, T0).allowed
    for answer in ("yes", 1, None, TimeoutError("witness timed out")):  # ADR-110 §5
        assert not evaluate_notice(worker, check, _Answer(answer), T0).allowed
    for change in (
        {"actual_payload_digest": "1" * 64},
        {"current_policy": "unknown"},
        {"retention_allowed": False},
        {"recipient_basis_ref": ""},
        {"policy_action": "send_marketing"},
        {"subject_identifiers": "case-1"},
        {"expires_at": T0},
    ):
        bad = dataclasses.replace(check, **change)  # type: ignore[arg-type]
        assert not evaluate_notice(worker, bad, live, T0).allowed


class _Answer:
    """A witness answering a fixed value (or raising it): only ``True`` may allow (ADR-110 §5)."""

    def __init__(self, answer: object) -> None:
        self.answer = answer

    def available(self, tenant_id: str, now: object) -> object:
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


@pytest.mark.parametrize("answer", ["yes", 1, None, object(), TimeoutError("witness timed out")])
def test_release_check_fails_closed_on_any_witness_answer_but_true(answer: object) -> None:
    plain = new_authority(ORIGIN, control=_Answer(answer))
    o = make_owner(plain)
    d = plain.authorize(plain.authenticate_session(o.session, T0), "getUsage", ok_for(o), T0)
    assert (d.allowed, d.code, d.status) == (False, "unavailable", 503)
