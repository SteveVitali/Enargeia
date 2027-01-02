"""``IdentityStore.membership_generation``: the subject's exact current membership generation.

The grant book (ADR-212 §1) binds every grant to this value, so it answers only an active
membership of an active principal in exactly that tenant, and only a well-formed generation;
anything else is ``None`` (no membership), never a guessed revision.
"""

from __future__ import annotations

import pytest

from engine.security import IdentityAuthority
from tests.support.identity_store import in_process_only

from ..support import T0
from .support import Owner, make_owner


def membership(authority: IdentityAuthority, owner: Owner):
    return authority._memberships[owner.membership_id]


@in_process_only
def test_an_active_membership_answers_its_current_scope_revision(
    authority: IdentityAuthority, owner: Owner
) -> None:
    row = membership(authority, owner)
    assert (
        authority.membership_generation(owner.principal_id, owner.tenant_id) == row.scope_revision
    )
    row.scope_revision += 3  # a scope change advances the generation the grant must name
    assert (
        authority.membership_generation(owner.principal_id, owner.tenant_id) == row.scope_revision
    )


def test_another_tenant_or_an_unknown_principal_has_no_membership(
    authority: IdentityAuthority, owner: Owner
) -> None:
    other = make_owner(authority, T0, tag="other")
    assert authority.membership_generation(owner.principal_id, other.tenant_id) is None
    assert authority.membership_generation("principal-unknown", owner.tenant_id) is None
    assert authority.membership_generation(other.principal_id, other.tenant_id) is not None


def test_a_suspended_principal_has_no_current_membership(
    authority: IdentityAuthority, owner: Owner
) -> None:
    authority.suspend_principal(owner.principal_id, T0)
    assert authority.membership_generation(owner.principal_id, owner.tenant_id) is None


@in_process_only
@pytest.mark.parametrize("state", ["suspended", "revoked", "invited"])
def test_an_inactive_membership_answers_none(
    authority: IdentityAuthority, owner: Owner, state: str
) -> None:
    membership(authority, owner).state = state
    assert authority.membership_generation(owner.principal_id, owner.tenant_id) is None


@in_process_only
@pytest.mark.parametrize("revision", [-1, True, "0", 1.0, None])
def test_a_malformed_generation_is_never_answered(
    authority: IdentityAuthority, owner: Owner, revision: object
) -> None:
    membership(authority, owner).scope_revision = revision  # type: ignore[assignment]
    assert authority.membership_generation(owner.principal_id, owner.tenant_id) is None


def test_a_foreign_row_is_never_read_as_a_membership(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """A row that is not the store's own membership type is skipped (as every store reader)."""
    row = membership(authority, owner)
    authority._memberships[owner.membership_id] = type("Lookalike", (), dict(vars(row)))()
    assert authority.membership_generation(owner.principal_id, owner.tenant_id) is None
