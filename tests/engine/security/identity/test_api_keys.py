"""API keys: owner-issued with recent step-up, scoped, revealed once, stored as a digest.

Covers G3-SEC-33 (rotation overlap and emergency revocation). Fixture-verified only.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.security import IdentityAuthority
from engine.security.limits import LIMITS
from engine.security.permissions import API_KEY_SCOPES

from ..support import T0, later
from .support import Owner, make_owner, refused

CREDENTIAL_KEYS = {
    "credential_id", "principal_id", "tenant_id", "kind", "state", "scopes",
    "principal_generation", "tenant_generation", "issued_at", "expires_at", "revoked_at",
    "secret_material",
}  # fmt: skip


def test_api_keys_are_scoped_revealed_once_and_digest_only(
    authority: IdentityAuthority, owner: Owner
) -> None:
    plain = authority.authenticate_session(owner.session, T0)
    assert refused(authority.issue_api_key, plain, frozenset({"data.read"}), T0).code == (
        "reauthentication_required"
    )
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    for bad in (frozenset(), frozenset({"credentials.manage"}), frozenset({"policy.manage"}),
                frozenset({"preferences.read"})):  # fmt: skip
        assert refused(authority.issue_api_key, reauth, bad, T0).code == "invalid_request"
    assert (
        refused(
            authority.issue_api_key,
            reauth,
            frozenset({"data.read"}),
            T0,
            lifetime_seconds=LIMITS.api_key_default_seconds + 1,
        ).code
        == "invalid_request"
    )
    grant = authority.issue_api_key(reauth, frozenset({"data.read", "usage.read"}), T0)
    assert set(grant.metadata) == CREDENTIAL_KEYS and grant.metadata["secret_material"] is None
    assert grant.metadata["expires_at"] == T0 + timedelta(seconds=LIMITS.api_key_default_seconds)
    assert grant.secret not in repr(grant) and grant.secret not in repr(authority.__dict__)
    listed = authority.list_credentials(reauth, T0)
    assert all(set(m) == CREDENTIAL_KEYS and grant.secret not in str(m) for m in listed)
    k = authority.authenticate_api_key(grant.secret, T0)
    assert k.scopes == {"data.read", "usage.read"} and k.scopes <= API_KEY_SCOPES
    # A session secret is not an API key and vice versa (kind-separated verifier digests).
    assert refused(authority.authenticate_session, grant.secret, T0).status == 401
    assert refused(authority.authenticate_api_key, owner.session, T0).status == 401
    assert refused(authority.authenticate_api_key, grant.secret,
                   grant.metadata["expires_at"]).status == 401  # fmt: skip


@pytest.mark.threat("G3-SEC-33")
def test_rotation_overlap_is_bounded_and_emergency_revocation_is_immediate(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    old = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    old_id = old.metadata["credential_id"]
    assert refused(authority.rotate_api_key, reauth, old_id, LIMITS.api_key_overlap_max_seconds
                   + 1, T0).code == "invalid_request"  # fmt: skip
    new = authority.rotate_api_key(reauth, old_id, 3600, T0)
    authority.authenticate_api_key(old.secret, later(3599))
    assert refused(authority.authenticate_api_key, old.secret, later(3600)).status == 401
    authority.authenticate_api_key(new.secret, later(3600))
    urgent = authority.rotate_api_key(reauth, new.metadata["credential_id"], 0, T0)
    assert refused(authority.authenticate_api_key, new.secret, T0).status == 401
    authority.authenticate_api_key(urgent.secret, T0)
    other = make_owner(authority, tag="o")
    other_ctx = authority.authenticate_session(other.reauth_session, T0)
    assert refused(authority.rotate_api_key, other_ctx, urgent.metadata["credential_id"], 0,
                   T0).code == "not_found"  # fmt: skip


def test_api_key_scopes_never_exceed_the_current_membership(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    grant = authority.issue_api_key(reauth, frozenset(API_KEY_SCOPES), T0)
    k = authority.authenticate_api_key(grant.secret, T0)
    assert k.scopes == API_KEY_SCOPES and "credentials.manage" not in k.scopes
