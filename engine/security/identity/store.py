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

The durable records seam (ADR-214, ADR-215). ``IdentityStore(records)`` takes an
``IdentityRecords`` backend by construction; ``IN_PROCESS_RECORDS`` (the default) stores nothing
and changes nothing. With a durable backend (``engine.database.identity_records``) every act of
the store (each outermost hold of its lock) is one durable act:

* on entry the store copies its row maps; on exit it projects every row the act changed into its
  J1 record (``RecordChange``: tenant, principal, membership, credential metadata, mailbox
  verification, recovery request) and hands the backend one ``IdentityChange``, so a generation
  advance and every re-binding it implies are written in one transaction;
* if the backend refuses the change (``IdentityRecordsUnavailable``) the store restores the
  copied rows and the act fails with ``SafeFailure("identity_store_unavailable", 503)``; when the
  commit outcome is unknown (``unknown=True``) the store also fails closed: every later act
  raises that failure;
* every authentication, current-authority read and membership-generation read re-reads the stored
  current rows (``IdentityRecords.current``), so a revocation, suspension or generation advance
  recorded by any writer is visible on the next check.

What has no installed J1 home stays in process (credential verifiers and password hashes, session
timestamps and scopes, challenge verifiers, replayable effects, idempotent actions, signups and
rate windows). The rate windows are bounded (``RateWindow``).
``snapshot`` is the documented read-only inspection seam for tests only, so it is not in
``__all__``. See ADR-008, ADR-085 and ADR-086.
"""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, is_dataclass
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any, Final, Literal, Protocol, TypeGuard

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


# The most keys one rate window tracks (D-CODEORG01-3). At the cap a new key evicts the key whose
# latest hit is oldest (expired keys go first): a full table never throttles a key it does not
# track, so filling it can never lock other users out (ADR-216 §R4).
RATE_KEYS_MAX: Final = 4096


class RateWindow:
    """Bounded sliding-window counter; windows expire, so no victim is permanently locked.

    A key is tracked only while it has a hit inside the window; at most ``max_keys`` keys are
    tracked (``RATE_KEYS_MAX``) and each keeps at most its ``limit`` latest hits (all the limit
    needs: the key is exceeded exactly while its ``limit`` latest hits are inside the window).
    Keys are kept in the order of their latest hit, so expiry and eviction start at the oldest
    and every operation touches only the keys it reads or evicts (ADR-216 §R4).
    """

    def __init__(self, limit: int, seconds: int, *, max_keys: int = RATE_KEYS_MAX) -> None:
        self.limit, self.window = limit, timedelta(seconds=seconds)
        self.max_keys = max_keys
        self._hits: dict[str, deque[datetime]] = {}

    def _prune(self, key: str, now: datetime) -> deque[datetime] | None:
        hits = self._hits.get(key)
        if hits is None:
            return None
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return None
        return hits

    def exceeded(self, key: str, now: datetime) -> bool:
        """Whether ``key`` has ``limit`` hits inside the window (an untracked key never has)."""
        hits = self._prune(key, now)
        return hits is not None and len(hits) >= self.limit

    def record(self, key: str, now: datetime) -> None:
        hits = self._prune(key, now)
        if hits is None:
            while len(self._hits) >= self.max_keys:
                oldest = next(iter(self._hits))  # the key whose latest hit is oldest
                if self._prune(oldest, now) is not None:
                    del self._hits[oldest]  # evicted: forgotten, never a lockout of others
            hits = deque(maxlen=max(self.limit, 1))
        else:
            del self._hits[key]  # re-inserted below: the latest hit orders the keys
        hits.append(now)
        self._hits[key] = hits

    def release(self, key: str, now: datetime) -> None:
        """Undo one reservation made at ``now`` (a successful attempt is not a failure)."""
        hits = self._hits.get(key)
        if hits is not None and now in hits:
            hits.remove(now)
            if not hits:
                del self._hits[key]

    def tracked(self) -> int:
        """How many keys the window tracks now (a bound check for tests)."""
        return len(self._hits)


# ----- the durable records seam (module docstring; ADR-214, ADR-215) --------------------------

RecordKind = Literal[
    "tenant", "principal", "membership", "credential", "mailbox_verification", "recovery_request"
]
# The order a durable backend writes an act's records in (each one's references come first).
RECORD_ORDER: Final[tuple[RecordKind, ...]] = (
    "tenant",
    "mailbox_verification",
    "recovery_request",
    "principal",
    "membership",
    "credential",
)


@dataclass(frozen=True, slots=True)
class RecordChange:
    """One J1 record an act changed: its projection before the act (``None``: new) and after.

    ``after`` is the record body the backend stores (G3 ``Principal``/``Membership``, J1Security
    ``CredentialMetadata``, J1 ``MailboxVerification``, G3 ``RecoveryRequest``, or the tenant's
    ``tenant_id``/``auth_generation``/``state``); ``tenant_id`` the tenant whose context the
    record is written under (``None``: tenantless, the AM-02 writer path). A principal's
    ``evidence_id`` and a credential's ``membership_id`` are the row references J1 needs beside
    the body."""

    kind: RecordKind
    key: str
    before: Mapping[str, Any] | None
    after: Mapping[str, Any]
    tenant_id: str | None
    evidence_id: str | None = None
    membership_id: str | None = None


@dataclass(frozen=True, slots=True)
class IdentityChange:
    """Every J1 record one act changed, in ``RECORD_ORDER``."""

    changes: tuple[RecordChange, ...]


@dataclass(frozen=True, slots=True)
class StoredIdentity:
    """The stored current rows one check re-reads (``None``: no such stored row)."""

    principal_state: str | None
    principal_generation: int | None
    tenant_state: str | None
    tenant_auth_generation: int | None
    membership_state: str | None = None
    membership_revision: int | None = None
    credential_state: str | None = None
    credential_principal_generation: int | None = None
    credential_tenant_generation: int | None = None


class IdentityRecordsUnavailable(Exception):
    """The backend could not store or read. ``unknown``: a commit's outcome is unknown."""

    def __init__(self, message: str, *, unknown: bool) -> None:
        super().__init__(message)
        self.unknown = unknown


class IdentityRecords(Protocol):
    """The durable records backend of ``IdentityStore`` (module docstring).

    ``durable`` is ``False`` only for ``IN_PROCESS_RECORDS``. ``persist`` stores one act's change
    whole or raises ``IdentityRecordsUnavailable``; ``current`` returns the stored current rows of
    a principal in a tenant (with the membership and credential when named) or raises it."""

    @property
    def durable(self) -> bool: ...

    def persist(self, change: IdentityChange) -> None: ...

    def current(
        self,
        principal_id: str,
        tenant_id: str,
        *,
        membership_id: str | None = None,
        credential_id: str | None = None,
    ) -> StoredIdentity: ...


class _InProcessRecords:
    """Stores nothing: the in-process store is the whole authority (the default)."""

    durable: Final = False

    def persist(self, change: IdentityChange) -> None:
        return None

    def current(
        self,
        principal_id: str,
        tenant_id: str,
        *,
        membership_id: str | None = None,
        credential_id: str | None = None,
    ) -> StoredIdentity:
        raise IdentityRecordsUnavailable("the in-process records store nothing", unknown=False)


IN_PROCESS_RECORDS: Final[IdentityRecords] = _InProcessRecords()


def _instant(moment: object) -> object:
    if type(moment) is datetime:
        return moment.isoformat().replace("+00:00", "Z")
    return moment


def _frozen(body: dict[str, Any]) -> Mapping[str, Any]:
    return MappingProxyType({k: _instant(v) for k, v in body.items()})


class _ActLock:
    """The store's one re-entrant lock; each outermost hold is one durable act (module
    docstring). With ``IN_PROCESS_RECORDS`` it is exactly a ``threading.RLock``."""

    def __init__(self, store: IdentityStore) -> None:
        self._rlock = threading.RLock()
        self._store = store
        self._depth = 0
        self._copy: dict[str, dict[Any, tuple[Any, dict[str, Any] | None]]] | None = None

    def acquire(self) -> None:
        self._rlock.acquire()
        self._depth += 1
        if self._depth > 1:
            return
        store = self._store
        try:
            if store._records_broken:
                raise _refuse("identity_store_unavailable", 503)
            if store._records.durable:
                self._copy = {
                    name: {
                        key: (row, dict(vars(row)) if is_dataclass(row) else None)
                        for key, row in getattr(store, f"_{name}").items()
                    }
                    for name in SNAPSHOT_STORES
                }
        except BaseException:
            self._depth -= 1
            self._rlock.release()
            raise

    def release(self, failed: bool = False) -> None:
        if self._depth > 1:
            self._depth -= 1
            self._rlock.release()
            return
        copy, self._copy = self._copy, None
        try:
            if copy is not None:
                self._store._finish_act(copy)
        finally:
            self._depth -= 1
            self._rlock.release()

    def _is_owned(self) -> bool:
        """Whether the calling thread holds the lock (``threading.RLock``'s own answer, kept so
        the lock stays a drop-in ``RLock`` for lock-discipline checks; ADR-216 §R2)."""
        owned: bool = self._rlock._is_owned()  # type: ignore[attr-defined]
        return owned

    def __enter__(self) -> _ActLock:
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


class IdentityStore:
    """The in-process identity store: private rows and indexes under one re-entrant lock.

    The flows (``challenges``, ``generations``, ``sessions``, ``signup``, ``recovery``,
    ``api_keys``, ``account_actions``, ``email_change``) read and write these attributes while
    they hold ``_lock``; the record readers below take the lock themselves.
    """

    def __init__(self, records: IdentityRecords = IN_PROCESS_RECORDS) -> None:
        if not isinstance(getattr(records, "durable", None), bool):
            raise TypeError("records is an IdentityRecords backend")
        self._records = records
        self._records_broken = False
        self._lock = _ActLock(self)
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
        an active principal in a tenant that is not closed (``None``: no such membership; a
        closed tenant ends every grant of its members, ADR-216 §R3). Read by the grant owner
        (ADR-212)."""
        with self._lock:
            principal = self._principals.get(principal_id)
            if type(principal) is not _Principal or vars(principal).get("state") != "active":
                return None
            tenant = self._tenants.get(tenant_id)
            if type(tenant) is not _Tenant or vars(tenant).get("state") == "closed":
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
                    stored = self._stored(principal_id, tenant_id, vars(m).get("membership_id"))
                    if stored is not None and (
                        stored.principal_state != "active"
                        or stored.tenant_state in (None, "closed")
                        or stored.principal_generation != vars(principal).get("security_generation")
                        or stored.membership_state != "active"
                        or stored.membership_revision != revision
                    ):
                        return None
                    return revision
            return None

    # ----- the durable records seam ---------------------------------------------------------

    def _stored(
        self, principal_id: str, tenant_id: str, membership_id: object, credential_id: object = None
    ) -> StoredIdentity | None:
        """The stored current rows (``None``: in process only). Fails closed on any doubt."""
        if not self._records.durable:
            return None
        if type(membership_id) is not str or (
            credential_id is not None and type(credential_id) is not str
        ):
            raise _refuse()
        try:
            return self._records.current(
                principal_id, tenant_id, membership_id=membership_id, credential_id=credential_id
            )
        except IdentityRecordsUnavailable as error:
            if error.unknown:
                self._records_broken = True
            raise _refuse("identity_store_unavailable", 503) from error

    def _stored_current(self, cred: Any, principal: Any, membership: Any, tenant: Any) -> bool:
        """Whether the stored rows still say exactly what the in-process rows say for one
        credential (always ``True`` in process). Called by authentication and current authority."""
        if not self._records.durable:
            return True
        c, p, m, t = (vars(x) for x in (cred, principal, membership, tenant))
        stored = self._stored(c.get("principal_id"), c.get("tenant_id"), c.get("membership_id"),
                              c.get("credential_id"))  # fmt: skip
        assert stored is not None
        return bool(
            stored.credential_state == c.get("state") == "active"
            and stored.credential_principal_generation == c.get("principal_generation")
            and stored.credential_tenant_generation == c.get("tenant_generation")
            and stored.principal_state == p.get("state")
            and stored.principal_generation == p.get("security_generation")
            and stored.membership_state == m.get("state")
            and stored.membership_revision == m.get("scope_revision")
            and stored.tenant_state == t.get("state")
            and stored.tenant_auth_generation == t.get("auth_generation")
        )

    def _finish_act(self, copy: dict[str, dict[Any, tuple[Any, dict[str, Any] | None]]]) -> None:
        """Persist the act's projected changes, or restore ``copy`` and fail (module docstring)."""
        try:
            change = self._act_change(copy)
            if change.changes:
                self._records.persist(change)
        except IdentityRecordsUnavailable as error:
            if error.unknown:
                self._records_broken = True
            self._restore(copy)
            raise _refuse("identity_store_unavailable", 503) from error
        except BaseException:
            self._records_broken = True  # an interruption mid-persist: the outcome is unknown
            self._restore(copy)
            raise

    def _restore(self, copy: dict[str, dict[Any, tuple[Any, dict[str, Any] | None]]]) -> None:
        for name, rows in copy.items():
            live = getattr(self, f"_{name}")
            live.clear()
            for key, (row, fields) in rows.items():
                if fields is not None:
                    vars(row).clear()
                    vars(row).update(fields)
                live[key] = row

    def _act_change(
        self, copy: dict[str, dict[Any, tuple[Any, dict[str, Any] | None]]]
    ) -> IdentityChange:
        found: list[RecordChange] = []
        for name, kind in (
            ("tenants", "tenant"),
            ("mailbox_evidence", "mailbox_verification"),
            ("challenges", "recovery_request"),
            ("principals", "principal"),
            ("memberships", "membership"),
            ("credentials", "credential"),
        ):
            before_rows = copy[name]
            for key, row in getattr(self, f"_{name}").items():
                prior = before_rows.get(key)
                fields_now = _fields(row)
                if fields_now is None:
                    continue  # a row the flows would not vouch for is never stored
                if prior is not None and prior[0] is row and prior[1] in (None, fields_now):
                    continue  # unchanged (an evidence dict never changes after it is recorded)
                after = self._project(kind, key, row, fields_now)  # type: ignore[arg-type]
                if after is None:
                    continue  # a row the flows would not vouch for is never stored
                before = None
                if prior is not None:
                    fields = prior[1] if prior[1] is not None else prior[0]
                    projected = self._project(kind, key, prior[0], fields)  # type: ignore[arg-type]
                    before = None if projected is None else projected.after
                if before == after.after:
                    continue  # no stored column or body changed
                if (
                    kind == "recovery_request"
                    and before is not None
                    and (before.get("state") == after.after.get("state"))
                ):
                    continue  # one stored record per request state (single use)
                found.append(RecordChange(**{**_change_fields(after), "before": before}))
        order = {kind: index for index, kind in enumerate(RECORD_ORDER)}
        found.sort(key=lambda c: order[c.kind])
        return IdentityChange(tuple(found))

    def _project(
        self, kind: RecordKind, key: Any, row: Any, fields: Mapping[str, Any]
    ) -> RecordChange | None:
        """The J1 record of one row (``None``: not a row the flows vouch for)."""
        try:
            if kind == "tenant" and type(row) is _Tenant:
                body = {k: fields[k] for k in ("tenant_id", "auth_generation", "state")}
                return RecordChange(kind, str(key), None, _frozen(body), None)
            if kind == "principal" and type(row) is _Principal:
                evidence_id = fields["verified_email_ref"]
                mailbox = None
                if evidence_id is not None:
                    mailbox = self._mailbox_evidence[evidence_id]["mailbox_ref"]
                body = {
                    "principal_id": fields["principal_id"],
                    "state": fields["state"],
                    "security_generation": fields["security_generation"],
                    # J1 reads verified_email_ref as the verified mailbox (core_tail.sql:291);
                    # the evidence itself is the row's verified_mailbox_evidence_id.
                    "verified_email_ref": mailbox,
                    "created_at": fields["created_at"],
                }
                return RecordChange(kind, str(key), None, _frozen(body), None, evidence_id)
            if kind == "membership" and type(row) is _Membership:
                names = ("membership_id", "principal_id", "tenant_id", "role", "state",
                         "scope_revision", "created_at")  # fmt: skip
                body = {k: fields[k] for k in names}
                return RecordChange(kind, str(key), None, _frozen(body), fields["tenant_id"])
            if kind == "credential" and type(row) is _Credential:
                body = {
                    "credential_id": fields["credential_id"],
                    "principal_id": fields["principal_id"],
                    "tenant_id": fields["tenant_id"],
                    "kind": fields["kind"],
                    "state": fields["state"],
                    "scopes": sorted(fields["scopes"]),
                    "principal_generation": fields["principal_generation"],
                    "tenant_generation": fields["tenant_generation"],
                    "issued_at": fields["issued_at"],
                    "expires_at": fields["expires_at"],
                    "revoked_at": fields["revoked_at"],
                    "secret_material": None,
                }
                return RecordChange(kind, str(key), None, _frozen(body), fields["tenant_id"],
                                    membership_id=fields["membership_id"])  # fmt: skip
            if kind == "recovery_request" and type(row) is _Challenge:
                record = self._recovery_record(row) if fields is _fields(row) else None
                if record is None:
                    request_fields = ("request_id", "principal_id", "purpose",
                             "expected_principal_generation", "state", "created_at",
                             "expires_at", "consumed_at", "proof_kind", "proof_ref")  # fmt: skip
                    record = {k: fields[k] for k in request_fields} | {"token_secret": None}
                return RecordChange(kind, str(key), None, _frozen(record), None)
            if kind == "mailbox_verification" and type(row) is dict:
                challenge = self._challenges[row["challenge_id"]]
                body = {
                    "verification_id": str(key),
                    "principal_id": row["principal_id"],
                    "mailbox_ref": row["mailbox_ref"],
                    "verified_at": vars(challenge)["consumed_at"],
                    "authenticator_evidence_ref": f"recovery-request:{row['challenge_id']}",
                    "method": row["method"],
                }
                if body["verified_at"] is None:
                    return None
                return RecordChange(kind, str(key), None, _frozen(body), None)
        except (KeyError, TypeError, AttributeError):
            return None
        return None

    def _records_rows(self) -> dict[RecordKind, dict[str, RecordChange]]:
        """Every row's current J1 projection, by kind (the teardown mirror check reads it)."""
        with self._lock:
            out: dict[RecordKind, dict[str, RecordChange]] = {}
            for name, kind in (
                ("tenants", "tenant"),
                ("mailbox_evidence", "mailbox_verification"),
                ("challenges", "recovery_request"),
                ("principals", "principal"),
                ("memberships", "membership"),
                ("credentials", "credential"),
            ):
                found: dict[str, RecordChange] = {}
                for key, row in getattr(self, f"_{name}").items():
                    fields = _fields(row)
                    if fields is None:
                        continue
                    projected = self._project(kind, key, row, fields)  # type: ignore[arg-type]
                    if projected is not None:
                        found[str(key)] = projected
                out[kind] = found  # type: ignore[index]
            return out

    def tenant_generation(self, tenant_id: str) -> int | None:
        with self._lock:
            t = self._tenants.get(tenant_id)
            return None if t is None else t.auth_generation


def _fields(row: object) -> Mapping[str, Any] | None:
    """A row's recorded facts: an evidence ``dict`` itself, a dataclass row's fields."""
    if type(row) is dict:
        return row
    if is_dataclass(row) and not isinstance(row, type):
        return vars(row)
    return None


def _change_fields(change: RecordChange) -> dict[str, Any]:
    return {name: getattr(change, name) for name in RecordChange.__slots__}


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


__all__ = [
    "IN_PROCESS_RECORDS",
    "RATE_KEYS_MAX",
    "RECORD_ORDER",
    "SNAPSHOT_STORES",
    "IdentityChange",
    "IdentityRecords",
    "IdentityRecordsUnavailable",
    "IdentityStore",
    "RateWindow",
    "RecordChange",
    "SafeFailure",
    "StoredIdentity",
]
