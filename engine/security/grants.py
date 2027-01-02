"""Scoped engine authority grants: the root security owner's grant book (E201-ACCESS, ADR-212).

A grant names exactly one principal, tenant, realm and purpose, the exact operations it covers
(each with the one permission the capability catalog states for it and the one purpose its owner
runs it under, both passed in by the caller: an operation of another purpose is refused), its
scope references and an expiry at most ``GRANT_SECONDS_MAX`` ahead. It opens exactly its named
operations, never every operation of the same permission (``GrantVersion.opens``). It is issued
by a principal other than its subject who itself currently holds every operation it grants (the
caller resolves ``issuer_operations`` from the issuer's current scope), with at least one
independent approval, a recent step-up of the issuer and the subject's exact current membership
generation; it is revoked by appending an inactive version. Versions are immutable and the
history only grows.

An approval (``Approval``, recorded by the access-review workflow) has its own identity
(``approval_id``, assigned by its source) and binds exactly what it approves: its approver
(neither the issuer nor the subject), the subject, tenant, realm, purpose and the exact set of
operations. It backs one grant only: once a grant cites it, it is consumed for good, even after
that grant is revoked (ADR-216 §R3). Consumption and the repeat check are keyed by that identity,
never by the form of the client's reference, so the same approval cited again in another form
(with ``version`` and ``digest`` added, say) is still consumed or repeated (ADR-217 §1).

Readings where the contract is silent, each the most restrictive:

* a principal holds at most one active grant per (tenant, realm, purpose): a second issue is a
  conflict until the first is revoked or expires, so no two grants are ever unioned into one
  authority (``active_for`` answers one grant or none);
* a grant names no role: role names never grant a permission (G3 "no role gains a permission
  because a request names it"), so any role ID is refused until a role table is registered;
* an expired grant is inactive for every check from its expiry on, without a new version;
* a revocation is final: an inactive grant takes no further version;
* a grant is in force only while its subject's membership generation, re-read through the one
  identity store's ``membership_generation`` reader at every use, equals the generation it was
  issued under (D-ADMIN02-8, ADR-215): an erasure of the principal, a revocation of the
  membership, a closed tenant or any scope change ends it for every check, without a new
  version. A suspension only pauses it: the reader answers no generation while the principal is
  suspended, and a recovery that restores the principal leaves the membership's generation where
  it was, so the grant is in force again (D-ADMIN02-12, routed to the operator);
* a grant lives at most ``GRANT_SECONDS_MAX`` (90 days: G3's default API-key lifetime,
  ``api_key_default_seconds``, taken by analogy; G3 and the packet state no grant maximum, so the
  operator confirms or sets it, D-ADMIN02-14, ADR-216 §R3, ADR-217 §2).

In process under one lock (the durable grant store is D-ADMIN02-2); Django-free; writes no table.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from engine.codec import encode

from .limits import LIMITS
from .tokens import new_identifier

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale"]
Action = Literal["issued", "revoked"]
ID_MAX: Final = 256
OPERATIONS_MAX: Final = 1000
REFS_MAX: Final = 1000
# The longest a grant may live (module docstring; a reading, ADR-216 §R3, D-ADMIN02-14).
GRANT_SECONDS_MAX: Final = LIMITS.api_key_default_seconds


class GrantRefusal(Exception):
    """A refusal before any change: ``kind`` (its class), ``code`` and the input ``pointer``."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code, self.pointer = kind, code, pointer


@dataclass(frozen=True, slots=True)
class Approval:
    """One recorded independent approval: its own identity and exactly what it approves (module
    docstring). ``approval_id`` is the source's identifier of the approval itself; every
    reference that resolves to it answers the same identifier."""

    approval_id: str
    approver_id: str
    principal_id: str
    tenant_id: str
    realm: str
    purpose: str
    operation_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class GrantRequest:
    """What an issuer asks for (E201 ``PolicyGrantRequest``, decoded by the caller)."""

    principal_id: str
    role_ids: tuple[str, ...]
    operation_ids: tuple[str, ...]
    tenant_id: str | None
    realm: str
    purpose: str
    scope_refs: tuple[Mapping[str, str], ...]
    expires_at: datetime
    approval_refs: tuple[Mapping[str, str], ...]
    expected_membership_generation: int


@dataclass(frozen=True, slots=True)
class GrantVersion:
    """One immutable grant version."""

    grant_id: str
    version: int
    principal_id: str
    tenant_id: str
    realm: str
    purpose: str
    operations: tuple[str, ...]
    permissions: tuple[str, ...]
    scope_refs: tuple[Mapping[str, str], ...]
    expires_at: datetime
    control_generation: int
    membership_generation: int
    active: bool
    review_refs: tuple[Mapping[str, str], ...]
    proof_ref: Mapping[str, str]
    actor_id: str
    action: Action
    command_id: str
    recorded_at: datetime

    def body(self) -> dict[str, Any]:
        """The version's canonical body (every member but the derived digest)."""
        return {
            "grant_id": self.grant_id,
            "version": self.version,
            "principal_id": self.principal_id,
            "tenant_id": self.tenant_id,
            "realm": self.realm,
            "purpose": self.purpose,
            "operations": list(self.operations),
            "permissions": list(self.permissions),
            "scope_refs": [dict(r) for r in self.scope_refs],
            "expires_at": _instant(self.expires_at),
            "control_generation": self.control_generation,
            "membership_generation": self.membership_generation,
            "active": self.active,
            "review_refs": [dict(r) for r in self.review_refs],
            "proof_ref": dict(self.proof_ref),
            "actor_id": self.actor_id,
            "action": self.action,
            "command_id": self.command_id,
            "recorded_at": _instant(self.recorded_at),
        }

    @property
    def digest(self) -> str:
        return hashlib.sha256(encode(self.body())).hexdigest()

    def current(self, now: datetime) -> bool:
        """Active and not yet expired at ``now``."""
        return self.active and now < self.expires_at

    def opens(self, operation_id: str) -> bool:
        """Whether this version names ``operation_id`` (a provider applying the grant opens
        exactly these operations, never another of the same permission)."""
        return operation_id in self.operations


@dataclass(frozen=True, slots=True)
class GrantState:
    """A grant's immutable versions, oldest first."""

    grant_id: str
    versions: tuple[GrantVersion, ...]

    @property
    def head(self) -> GrantVersion:
        return self.versions[-1]


def _instant(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def _utc(moment: object, pointer: str) -> datetime:
    if type(moment) is not datetime or moment.utcoffset() != timedelta(0):
        raise GrantRefusal("invalid", "instant_not_utc", pointer)
    return moment


def _text(value: object, pointer: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= ID_MAX or "\x00" in value:
        raise GrantRefusal("invalid", "text", pointer)
    return value


def _ref_key(ref: Mapping[str, str], pointer: str) -> frozenset[tuple[str, str]]:
    """A reference's identity (its members); a NUL anywhere is refused (stored text never holds
    one)."""
    items = frozenset(dict(ref).items())
    if any(type(v) is not str or "\x00" in k or "\x00" in v for k, v in items):
        raise GrantRefusal("invalid", "nul_character", pointer)
    return items


MembershipGeneration = Callable[[str, str], "int | None"]


class AuthorityGrants:
    """The grant book (module docstring). ``permission_of`` maps every grantable operation ID
    to its one catalog permission and ``purpose_of`` to the one purpose its owner runs it under;
    an operation outside them is never granted.
    ``membership_generation(principal_id, tenant_id)`` is the identity store's reader
    (``IdentityAuthority.membership_generation``): it is asked again at every use of a grant."""

    def __init__(
        self,
        permission_of: Mapping[str, str],
        *,
        purpose_of: Mapping[str, str],
        membership_generation: MembershipGeneration,
    ) -> None:
        if not callable(membership_generation):
            raise TypeError("membership_generation is the identity store's reader")
        if set(purpose_of) != set(permission_of):
            raise ValueError("every grantable operation has exactly one owning purpose")
        self._permission_of = dict(permission_of)
        self._purpose_of = dict(purpose_of)
        self._membership_generation = membership_generation
        self._lock = threading.RLock()
        self._grants: dict[tuple[str, str, str], GrantState] = {}
        # Each approval backs one grant: (realm, tenant, Approval.approval_id) -> the grant.
        self._consumed: dict[tuple[str, str, str], str] = {}

    # --- reads ------------------------------------------------------------------------------

    def grant(self, realm: str, tenant_id: str, grant_id: str) -> GrantState | None:
        with self._lock:
            return self._grants.get((realm, tenant_id, grant_id))

    def grants(self, realm: str, tenant_id: str) -> tuple[GrantState, ...]:
        """Every grant of the tenant in the realm, by identifier."""
        with self._lock:
            found = [s for (r, t, _), s in self._grants.items() if (r, t) == (realm, tenant_id)]
        return tuple(sorted(found, key=lambda s: s.grant_id))

    def in_force(self, version: GrantVersion, now: datetime) -> bool:
        """``version`` is current at ``now`` and its subject's membership generation, read now,
        is exactly the one it was issued under (module docstring)."""
        if not version.current(now):
            return False
        generation = self._membership_generation(version.principal_id, version.tenant_id)
        return type(generation) is int and generation == version.membership_generation

    def active_for(
        self, realm: str, tenant_id: str, principal_id: str, purpose: str, now: datetime
    ) -> GrantVersion | None:
        """The one grant of ``principal_id`` for ``purpose`` in force at ``now`` (``None``:
        none). The membership generation is re-read at this call (``in_force``)."""
        with self._lock:
            for state in self._grants.values():
                head = state.head
                if (head.realm, head.tenant_id, head.principal_id, head.purpose) == (
                    realm,
                    tenant_id,
                    principal_id,
                    purpose,
                ) and self.in_force(head, now):
                    return head
        return None

    # --- writes -----------------------------------------------------------------------------

    def issue(
        self,
        request: GrantRequest,
        *,
        tenant_id: str,
        realm: str,
        issuer_id: str,
        issuer_operations: frozenset[str],
        approvals: Sequence[Approval | None],
        membership_generation: int | None,
        control_generation: int,
        proof_ref: Mapping[str, str],
        command_id: str,
        now: datetime,
    ) -> GrantState:
        """Record a new active grant (module docstring), or refuse before any change.

        ``approvals[i]`` is the recorded approval ``request.approval_refs[i]`` names (``None``:
        no such recorded approval); ``issuer_operations`` the operations the issuer holds now
        under the grant's purpose; ``membership_generation`` the subject's current membership
        generation in ``tenant_id`` (``None``: no active membership)."""
        now = _utc(now, "/now")
        expires = _utc(request.expires_at, "/input/expires_at")
        principal = _text(request.principal_id, "/input/principal_id")
        purpose = _text(request.purpose, "/input/scope/purpose")
        if request.tenant_id != tenant_id:
            raise GrantRefusal("forbidden", "tenant_differs", "/input/scope/tenant_id")
        if request.realm != realm:
            raise GrantRefusal("forbidden", "realm_differs", "/input/scope/realm")
        if principal == issuer_id:
            raise GrantRefusal("forbidden", "self_grant", "/input/principal_id")
        if request.role_ids:
            raise GrantRefusal("invalid", "role_unregistered", "/input/role_ids/0")
        operations = request.operation_ids
        if not operations:
            raise GrantRefusal("invalid", "operations_required", "/input/operation_ids")
        if len(operations) > OPERATIONS_MAX or len(set(operations)) != len(operations):
            raise GrantRefusal("invalid", "operations_repeated", "/input/operation_ids")
        for index, operation_id in enumerate(operations):
            if operation_id not in self._permission_of:
                raise GrantRefusal(
                    "invalid", "operation_unregistered", f"/input/operation_ids/{index}"
                )
            if self._purpose_of[operation_id] != purpose:
                raise GrantRefusal(
                    "invalid", "operation_outside_purpose", f"/input/operation_ids/{index}"
                )
        if type(issuer_operations) is not frozenset:
            raise TypeError("issuer_operations is a frozenset")
        for index, operation_id in enumerate(operations):
            if operation_id not in issuer_operations:
                raise GrantRefusal(
                    "forbidden", "issuer_lacks_operation", f"/input/operation_ids/{index}"
                )
        if len(request.scope_refs) > REFS_MAX:
            raise GrantRefusal("invalid", "scope_refs_max", "/input/scope")
        for index, ref in enumerate(request.scope_refs):
            _ref_key(ref, f"/input/scope/refs/{index}")
        if expires <= now:
            raise GrantRefusal("invalid", "expiry_not_future", "/input/expires_at")
        if expires - now > timedelta(seconds=GRANT_SECONDS_MAX):
            raise GrantRefusal("invalid", "expiry_too_far", "/input/expires_at")
        if not request.approval_refs:
            raise GrantRefusal("forbidden", "approval_required", "/input/independent_approval_refs")
        if len(approvals) != len(request.approval_refs):
            raise ValueError("one approval answer per approval reference")
        keys: list[str] = []
        wanted = (principal, tenant_id, realm, purpose, frozenset(operations))
        for index, approval in enumerate(approvals):
            pointer = f"/input/independent_approval_refs/{index}"
            _ref_key(request.approval_refs[index], pointer)
            if type(approval) is not Approval:
                raise GrantRefusal("forbidden", "approval_unrecorded", pointer)
            # Keyed by the approval's own identity, never the reference's form (ADR-217 §1).
            key = _text(approval.approval_id, pointer)
            if key in keys:
                raise GrantRefusal("invalid", "approval_repeated", pointer)
            keys.append(key)
            if approval.approver_id in (issuer_id, principal):
                raise GrantRefusal("forbidden", "approval_not_independent", pointer)
            bound = (approval.principal_id, approval.tenant_id, approval.realm,
                     approval.purpose, approval.operation_ids)  # fmt: skip
            if bound != wanted:
                raise GrantRefusal("forbidden", "approval_not_for_this_grant", pointer)
        if membership_generation is None:
            raise GrantRefusal("forbidden", "principal_not_member", "/input/principal_id")
        if membership_generation != request.expected_membership_generation:
            raise GrantRefusal(
                "stale", "membership_generation_changed", "/input/expected_membership_generation"
            )
        with self._lock:
            for index, key in enumerate(keys):
                if (realm, tenant_id, key) in self._consumed:
                    pointer = f"/input/independent_approval_refs/{index}"
                    raise GrantRefusal("forbidden", "approval_consumed", pointer)
            if self.active_for(realm, tenant_id, principal, purpose, now) is not None:
                raise GrantRefusal("conflict", "active_grant_exists", "/input/principal_id")
            grant_id = new_identifier("grant")
            version = GrantVersion(
                grant_id=grant_id,
                version=1,
                principal_id=principal,
                tenant_id=tenant_id,
                realm=realm,
                purpose=purpose,
                operations=tuple(operations),
                permissions=tuple(sorted({self._permission_of[o] for o in operations})),
                scope_refs=tuple(dict(r) for r in request.scope_refs),
                expires_at=expires,
                control_generation=control_generation,
                membership_generation=membership_generation,
                active=True,
                review_refs=tuple(dict(r) for r in request.approval_refs),
                proof_ref=dict(proof_ref),
                actor_id=issuer_id,
                action="issued",
                command_id=command_id,
                recorded_at=now,
            )
            state = GrantState(grant_id, (version,))
            self._grants[realm, tenant_id, grant_id] = state
            for key in keys:
                self._consumed[realm, tenant_id, key] = grant_id
            return state

    def revoke(
        self,
        realm: str,
        tenant_id: str,
        grant_id: str,
        *,
        expected_version: str,
        expected_digest: str,
        actor_id: str,
        control_generation: int,
        command_id: str,
        now: datetime,
    ) -> GrantState:
        """Append the inactive version of the grant's exact current head (or refuse)."""
        now = _utc(now, "/now")
        with self._lock:
            state = self._grants.get((realm, tenant_id, grant_id))
            if state is None:
                raise GrantRefusal("absent", "grant_absent", "/input/target_ref")
            head = state.head
            if (expected_version, expected_digest) != (str(head.version), head.digest):
                raise GrantRefusal("stale", "grant_head_changed", "/input/target_ref")
            if not head.active:
                raise GrantRefusal("conflict", "grant_revoked", "/input/target_ref")
            revoked = GrantVersion(
                **{
                    **{name: getattr(head, name) for name in GrantVersion.__slots__},
                    "version": head.version + 1,
                    "active": False,
                    "control_generation": control_generation,
                    "actor_id": actor_id,
                    "action": "revoked",
                    "command_id": command_id,
                    "recorded_at": now,
                }
            )
            updated = GrantState(grant_id, (*state.versions, revoked))
            self._grants[realm, tenant_id, grant_id] = updated
            return updated


__all__ = [
    "GRANT_SECONDS_MAX",
    "Approval",
    "AuthorityGrants",
    "GrantRefusal",
    "GrantRequest",
    "GrantState",
    "GrantVersion",
]
