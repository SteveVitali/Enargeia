"""The identity store: rows, indexes, the lock, rate windows and record readers.

This is the store interface the account flows read and write, with its in-process implementation
(``IdentityStore``): principal, membership, tenant, credential and challenge rows, the mailbox
and verifier indexes, retained mailbox evidence, replayable effects, idempotent action records,
the bounded signup table and the authentication/recovery rate windows, all guarded by one
re-entrant lock. Every mutation and every check runs under that lock, so a challenge is consumed
exactly once and a revocation is visible to the very next check. The store keeps keyed digests
and password hashes as values only: it never sees a secret, hashes nothing and imports neither
the flows, ``passwords`` nor Django, so a durable store implementing the same interface (ADMIN02,
``engine/database/``; D-FUND03-2) loads no Django either.

Threat model of the row re-validation. The flows re-check the rows they read from this store with
``type(row) is <Row>`` and ``vars(row).get(name)`` instead of trusting attribute access:

* a row may be inconsistent with the decision it supports (a partially written, rebound or
  foreign record; later, a row read back from a durable store), so a deciding fact that is
  missing, of the wrong type or bound to another identifier must fail closed with the same safe
  refusal, never raise an unexpected error or be trusted;
* ``vars(row).get(name)`` reads the recorded fact itself: a deleted field never falls back to the
  dataclass's class-level default (``consumed_at = None``, ``proof_ref = None``, ...), which would
  silently turn a missing record into a valid-looking one;
* ``type(row) is <Row>`` (not ``isinstance``) means neither a subclass nor a lookalike object (a
  ``dict`` in a row map) vouches for a row.

The re-validation belongs to the flows that decide; the store states the threat once, here.
``snapshot`` is the documented read-only inspection seam for tests only, so it is not in
``__all__``. See ADR-008, ADR-085 and ADR-086.
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass, field, is_dataclass
from datetime import datetime, timedelta
from typing import Any, TypeGuard

from ..limits import LIMITS
from ..tokens import new_identifier


class SafeFailure(Exception):
    """A refusal with a safe code only; never secrets, hashes, existence or counts."""

    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def _refuse(code: str = "unauthenticated", status: int = 401) -> SafeFailure:
    return SafeFailure(code, status)


def _utc(now: datetime) -> datetime:
    if now.tzinfo is None or now.utcoffset() != timedelta(0):
        raise ValueError("times are timezone-aware UTC")
    return now


def _generation(value: object) -> bool:
    return type(value) is int and value >= 0


def _utc_clock(value: object) -> TypeGuard[datetime]:
    try:
        return type(value) is datetime and value.utcoffset() == timedelta(0)
    except (OverflowError, ValueError, TypeError):
        return False


@dataclass
class _Principal:
    principal_id: str
    state: str
    security_generation: int
    created_at: datetime
    pending_mailbox_ref: str | None
    verified_email_ref: str | None = None
    password_hash: str | None = field(default=None, repr=False)
    suspension: str | None = None


@dataclass
class _Membership:
    membership_id: str
    principal_id: str
    tenant_id: str
    role: str
    state: str
    scope_revision: int
    created_at: datetime


@dataclass
class _Tenant:
    tenant_id: str
    auth_generation: int
    state: str


@dataclass
class _Credential:
    credential_id: str
    principal_id: str
    tenant_id: str
    membership_id: str
    kind: str
    state: str
    scopes: frozenset[str]
    principal_generation: int
    tenant_generation: int
    issued_at: datetime
    expires_at: datetime
    verifier: str = field(repr=False)
    revoked_at: datetime | None = None
    owner_delegation_ref: str | None = None
    authenticated_at: datetime | None = None
    reauthenticated_at: datetime | None = None
    reauthentication_ref: str | None = None
    last_seen_at: datetime | None = None


@dataclass
class _Challenge:
    request_id: str
    principal_id: str
    purpose: str
    mailbox_ref: str
    expected_principal_generation: int
    state: str
    created_at: datetime
    expires_at: datetime
    verifier: str = field(repr=False)
    consumed_at: datetime | None = None
    proof_kind: str | None = None
    proof_ref: str | None = None
    accepted_terms: tuple[str, str, str, str] | None = None
    committed_generation: int | None = None
    public_request_id: str = field(default_factory=lambda: new_identifier("req"))


class RateWindow:
    """Bounded sliding-window counter; windows expire, so no victim is permanently locked."""

    def __init__(self, limit: int, seconds: int) -> None:
        self.limit, self.window = limit, timedelta(seconds=seconds)
        self._hits: defaultdict[str, deque[datetime]] = defaultdict(deque)

    def exceeded(self, key: str, now: datetime) -> bool:
        hits = self._hits[key]
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        return len(hits) >= self.limit

    def record(self, key: str, now: datetime) -> None:
        self._hits[key].append(now)

    def release(self, key: str, now: datetime) -> None:
        """Undo one reservation made at ``now`` (a successful attempt is not a failure)."""
        hits = self._hits[key]
        if now in hits:
            hits.remove(now)


class IdentityStore:
    """The in-process identity store: private rows and indexes under one re-entrant lock.

    The flows (``challenges``, ``generations``, ``sessions``, ``signup``, ``recovery``,
    ``api_keys``, ``account_actions``, ``email_change``) read and write these attributes while
    they hold ``_lock``; the record readers below take the lock themselves.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._principals: dict[str, _Principal] = {}
        self._by_mailbox: dict[str, str] = {}
        self._memberships: dict[str, _Membership] = {}
        self._tenants: dict[str, _Tenant] = {}
        self._credentials: dict[str, _Credential] = {}
        self._by_verifier: dict[str, str] = {}
        self._challenges: dict[str, _Challenge] = {}
        self._challenge_by_verifier: dict[str, str] = {}
        self._mailbox_evidence: dict[str, dict[str, str]] = {}
        self._effects: dict[str, tuple[str, Any]] = {}
        # Restricted, bounded idempotency for the lifetime of a preauthentication session.
        self._signups: dict[
            tuple[str, str], tuple[str, tuple[str, str, str, str], str, datetime]
        ] = {}
        self._actions: dict[tuple[str, str], dict[str, Any]] = {}
        self._login_account = RateWindow(LIMITS.auth_failures_per_account_15m, 900)
        self._login_ip = RateWindow(LIMITS.auth_failures_per_ip_15m, 900)
        self._send_account = RateWindow(LIMITS.recovery_sends_per_account_hour, 3600)
        self._send_ip = RateWindow(LIMITS.recovery_sends_per_ip_hour, 3600)

    # ----- record readers -------------------------------------------------------------------

    def recovery_request(self, request_id: str) -> dict[str, Any] | None:
        with self._lock:
            ch = self._challenges.get(request_id)
            return None if ch is None else self._recovery_record(ch)

    def _recovery_record(self, ch: _Challenge) -> dict[str, Any]:
        """G3/J1 ``RecoveryRequest``: ``token_secret`` is always null."""
        return {
            "request_id": ch.request_id,
            "principal_id": ch.principal_id,
            "purpose": ch.purpose,
            "expected_principal_generation": ch.expected_principal_generation,
            "state": ch.state,
            "created_at": ch.created_at,
            "expires_at": ch.expires_at,
            "consumed_at": ch.consumed_at,
            "proof_kind": ch.proof_kind,
            "proof_ref": ch.proof_ref,
            "token_secret": None,
        }

    def _metadata(self, c: _Credential) -> dict[str, Any]:
        """G3/J1 ``CredentialMetadata``: safe fields only; ``secret_material`` is always null."""
        return {
            "credential_id": c.credential_id,
            "principal_id": c.principal_id,
            "tenant_id": c.tenant_id,
            "kind": c.kind,
            "state": c.state,
            "scopes": sorted(c.scopes),
            "principal_generation": c.principal_generation,
            "tenant_generation": c.tenant_generation,
            "issued_at": c.issued_at,
            "expires_at": c.expires_at,
            "revoked_at": c.revoked_at,
            "secret_material": None,
        }

    def principal_record(self, principal_id: str) -> dict[str, Any] | None:
        with self._lock:
            p = self._principals.get(principal_id)
            if p is None:
                return None
            return {
                "principal_id": p.principal_id,
                "state": p.state,
                "security_generation": p.security_generation,
                "verified_email_ref": p.verified_email_ref,
                "created_at": p.created_at,
            }

    def membership_record(self, membership_id: str) -> dict[str, Any] | None:
        with self._lock:
            m = self._memberships.get(membership_id)
            if m is None:
                return None
            return {
                "membership_id": m.membership_id,
                "principal_id": m.principal_id,
                "tenant_id": m.tenant_id,
                "role": m.role,
                "state": m.state,
                "scope_revision": m.scope_revision,
                "created_at": m.created_at,
            }

    def membership_generation(self, principal_id: str, tenant_id: str) -> int | None:
        """The ``scope_revision`` of ``principal_id``'s active membership in ``tenant_id``, under
        an active principal (``None``: no such membership). Read by the grant owner (ADR-212)."""
        with self._lock:
            principal = self._principals.get(principal_id)
            if type(principal) is not _Principal or vars(principal).get("state") != "active":
                return None
            for m in self._memberships.values():
                if (
                    type(m) is _Membership
                    and vars(m).get("principal_id") == principal_id
                    and vars(m).get("tenant_id") == tenant_id
                    and vars(m).get("state") == "active"
                    and _generation(vars(m).get("scope_revision"))
                ):
                    revision: int = vars(m)["scope_revision"]
                    return revision
            return None

    def tenant_generation(self, tenant_id: str) -> int | None:
        with self._lock:
            t = self._tenants.get(tenant_id)
            return None if t is None else t.auth_generation


# The row maps and indexes ``snapshot`` copies, by snapshot key (the attribute without "_").
SNAPSHOT_STORES = (
    "principals",
    "memberships",
    "tenants",
    "by_mailbox",
    "challenges",
    "challenge_by_verifier",
    "credentials",
    "by_verifier",
    "mailbox_evidence",
    "actions",
    "effects",
    "signups",
)


def snapshot(store: IdentityStore) -> dict[str, dict[Any, Any]]:
    """Read-only inspection seam for tests: a deep copy of every row map and index.

    Taken under the store lock. Each dataclass row is copied as its recorded field dict (a
    deleted field stays absent); any other value, including a deliberately foreign row, is
    deep-copied as is. Mutating the result never changes the store. The rate windows are not
    included: a refused attempt reserves them by design. The copy holds the keyed verifier
    digests and password hashes the rows keep (never a secret): it is for tests, not for output.
    """
    with store._lock:
        return {
            name: {
                key: deepcopy(vars(row) if is_dataclass(row) else row)
                for key, row in getattr(store, f"_{name}").items()
            }
            for name in SNAPSHOT_STORES
        }


__all__ = ["SNAPSHOT_STORES", "IdentityStore", "RateWindow", "SafeFailure"]
