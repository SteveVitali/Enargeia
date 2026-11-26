"""The sole principal/membership/credential/challenge authority (G3 sections 4-5, REQ-SEC-0001).

``IdentityAuthority`` owns generation, verification, recovery and revocation semantics over a
restricted in-process store. Every mutation and every check runs under one lock, so a
challenge is consumed exactly once and a revocation is visible to the very next check. Secrets
are returned once to the caller and never stored: the store keeps keyed digests only.

The workbench mounts selected account forms on this in-process authority with a fixture
Delivery sink. Restarting the process discards the fixture identities and sessions; the durable
J1 identity and evidence store is still owed (DEFERRALS D-FUND03-2).
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, TypeGuard

from engine.control import CONTROL_UNAVAILABLE, CurrentControl

from . import passwords
from .authorization import (
    CurrentAuthority,
    Decision,
    ReleaseRequest,
    context_problem,
    evaluate,
    recent_reauthentication,
)
from .context import SecurityContext, _mint, is_minted
from .limits import LIMITS
from .permissions import (
    API_KEY,
    API_KEY_SCOPES,
    ROLE_PERMISSIONS,
    SESSION,
    require_transition,
)
from .tokens import DigestKey, digests_equal, new_identifier, new_secret, well_formed_secret

# Account actions that strictly advance the affected tenant and principal generations.
ADVANCING: Final = frozenset(
    {"revoke_key", "change_password", "change_email", "suspend", "close", "request_erasure"}
)
UNSUPPORTED_ACTIONS: Final = frozenset({"change_mfa", "change_membership"})
ACCOUNT_ACTIONS: Final = ADVANCING | UNSUPPORTED_ACTIONS | {"issue_key"}


class SafeFailure(Exception):
    """A refusal with a safe code only; never secrets, hashes, existence or counts."""

    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def _refuse(code: str = "unauthenticated", status: int = 401) -> SafeFailure:
    return SafeFailure(code, status)


def _hash(candidate: str) -> str:
    try:
        return passwords.hash_password(candidate)
    except passwords.PasswordPolicyError as exc:
        raise _refuse(str(exc), 400) from None


def _utc(now: datetime) -> datetime:
    if now.tzinfo is None or now.utcoffset() != timedelta(0):
        raise ValueError("times are timezone-aware UTC")
    return now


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


@dataclass(frozen=True, slots=True)
class _GenerationAdvance:
    principal: _Principal
    principal_generation: int
    tenants: tuple[tuple[_Tenant, int], ...]
    credentials: tuple[tuple[_Credential, int, int], ...]

    def apply(self) -> None:
        """Caller still holds the lock. All references and values were resolved before effects."""
        self.principal.security_generation = self.principal_generation
        for tenant, generation in self.tenants:
            tenant.auth_generation = generation
        for credential, principal_generation, tenant_generation in self.credentials:
            if credential.state == "active":
                credential.principal_generation = principal_generation
                credential.tenant_generation = tenant_generation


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


def _generation(value: object) -> bool:
    return type(value) is int and value >= 0


def _public_result_supported(request_id: object, generation: object) -> bool:
    """The public account form must preserve its ID and decimal counter exactly."""
    if (
        type(request_id) is not str
        or not request_id.startswith("req_")
        or len(request_id) > 256
        or "\r" in request_id
        or "\x00" in request_id
        or any(0xD800 <= ord(char) <= 0xDFFF for char in request_id)
        or not _generation(generation)
    ):
        return False
    try:
        str(generation)
    except ValueError:  # The interpreter bounds decimal integer rendering.
        return False
    return True


def _utc_clock(value: object) -> TypeGuard[datetime]:
    try:
        return type(value) is datetime and value.utcoffset() == timedelta(0)
    except (OverflowError, ValueError, TypeError):
        return False


def _proof_event(challenge: _Challenge, event: object) -> str:
    """Classify the actual event against this purpose's original UTC validity interval."""
    issued, expiry = vars(challenge).get("created_at"), vars(challenge).get("expires_at")
    if not (_utc_clock(issued) and _utc_clock(expiry) and _utc_clock(event)):
        return "invalid"
    ceiling = (
        LIMITS.reset_token_seconds
        if challenge.purpose == "reset_password"
        else LIMITS.verification_token_seconds
    )
    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling) or event < issued:
        return "invalid"
    return "elapsed" if event >= expiry else "valid"


@dataclass(frozen=True, slots=True)
class Delivery:
    """An internal message for the separately admitted sender: neutral link + body-only code."""

    mailbox_ref: str
    link: str
    code: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Grant:
    """A newly issued credential: the secret is shown exactly once, plus safe metadata."""

    secret: str = field(repr=False)
    metadata: dict[str, Any] = field(default_factory=dict)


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


ProofVerifier = Callable[[str, str, str], bool]  # (principal_id, proof_kind, proof_ref) -> ok


class IdentityAuthority:
    """Sole current principal/membership/credential/challenge authority (in-process store).

    ``origin`` is the configured canonical HTTPS origin for neutral links (never a caller Host).
    ``control`` is the current-control witness; the default ``CONTROL_UNAVAILABLE`` denies.
    ``proof_verifier`` checks enrolled recovery codes/second factors/reviewed prior evidence;
    no mechanism is selected yet (G5), so the default accepts nothing.
    """

    def __init__(
        self,
        digest_key: DigestKey,
        *,
        origin: str,
        control: CurrentControl = CONTROL_UNAVAILABLE,
        proof_verifier: ProofVerifier | None = None,
    ) -> None:
        from .browser import parse_origin

        if parse_origin(origin, allow_local_http=True) is None:
            raise ValueError("origin must be the configured canonical HTTPS origin")
        self._key = digest_key
        self._origin = origin.rstrip("/")
        self.control = control
        self._proof_verifier = proof_verifier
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

    # ----- signup and mailbox verification -------------------------------------------------

    def begin_signup(self, mailbox_ref: str, now: datetime, client_key: str) -> Delivery | None:
        """Generic outcome: the caller always shows the same response; ``Delivery`` is internal.

        Before mailbox proof there is no password or tenant authority. Restricted redemption
        can set the holder's password. Token-only redemption requires a separate reset. A new
        signup for a still-pending mailbox cancels its earlier codes and sends a fresh one
        (throttled), so a pending principal cannot be squatted. An active mailbox gets nothing.
        The pending principal has no tenant, entitlement or messaging authority.
        """
        now = _utc(now)
        with self._lock:
            if self._sends_exceeded(f"verify:{mailbox_ref}", client_key, now):
                return None
            existing = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            if existing is not None:
                if existing.state != "pending_verification":
                    return None
                self._cancel_challenges(existing)
                return self._challenge(existing.principal_id, "verify_email", mailbox_ref, now,
                                       client_key)  # fmt: skip
            principal_id = new_identifier("prn")
            self._principals[principal_id] = _Principal(
                principal_id, "pending_verification", 0, now, mailbox_ref
            )
            self._by_mailbox[mailbox_ref] = principal_id
            return self._challenge(principal_id, "verify_email", mailbox_ref, now, client_key)

    def request_signup(
        self,
        mailbox_ref: str,
        password: str,
        current_terms: tuple[str, str, str, str],
        request_key: str,
        preauth_session: str,
        now: datetime,
        client_key: str,
    ) -> tuple[str, Delivery | None]:
        """Accept a server-checked terms binding, discard the password and deduplicate delivery.

        The form owner resolves the current declaration on every request. No password or
        password-derived value is retained as part of this request's identity.
        """
        now = _utc(now)
        try:
            passwords.validate_password(password)
        except passwords.PasswordPolicyError as exc:
            raise _refuse(str(exc), 400) from None
        key = (self._key.digest("signup:session", preauth_session), request_key)
        with self._lock:
            while self._signups:
                first = next(iter(self._signups))
                if self._signups[first][3] > now:
                    break
                del self._signups[first]
            previous = self._signups.get(key)
            if previous is not None:
                if previous[:2] != (mailbox_ref, current_terms):
                    raise _refuse("already_processed", 409)
                return previous[2], None
            if len(self._signups) >= 4096:
                raise _refuse("throttled", 429)
            request_id = new_identifier("req")
            delivery = self.begin_signup(mailbox_ref, now, client_key)
            if delivery is not None:
                challenge = self._redeemable(delivery.code, "verify_email", now)
                challenge.accepted_terms = current_terms
                challenge.public_request_id = request_id
            expiry = now + timedelta(seconds=LIMITS.session_absolute_seconds)
            self._signups[key] = (mailbox_ref, current_terms, request_id, expiry)
            return request_id, delivery

    def verify_mailbox(
        self, code: str, password: str, request_key: str, now: datetime
    ) -> dict[str, str]:
        """Redeem a verification code once: set the password, activate, create one tenant + owner.

        A replay with the same code AND ``request_key`` returns the prior effect; any other
        redemption of a used, expired, wrong-purpose or unknown code gets the same safe refusal.
        """
        if not isinstance(password, str):
            raise _refuse("password_invalid", 400)
        return self._verify_mailbox(code, password, request_key, now)

    def _verify_mailbox(
        self, code: str, password: str | None, request_key: str, now: datetime
    ) -> dict[str, str]:
        with self._lock:  # cheap code check first: no hashing for garbage codes
            prior = self._prior_account_effect(code, "verify_email", request_key, now)
            if prior is not None:
                return prior
            self._pending_owner(self._redeemable(code, "verify_email", now))
        password_hash = _hash(password) if password is not None else None
        with self._lock:
            replay_key = self._effect_key(code, "verify_email", request_key)
            prior = self._prior_account_effect(code, "verify_email", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "verify_email", now)
            principal = self._pending_owner(challenge)
            require_transition("principal", principal.state, "active")
            evidence_id = new_identifier("mbv")
            tenant_id = new_identifier("tnt")
            membership_id = new_identifier("mem")
            evidence = {
                "principal_id": principal.principal_id,
                "mailbox_ref": challenge.mailbox_ref,
                "method": "single_use_mailbox_challenge",
                "challenge_id": challenge.request_id,
            }
            tenant = _Tenant(tenant_id, 0, "pending")
            membership = _Membership(
                membership_id, principal.principal_id, tenant_id, "tenant_owner", "active", 0, now
            )
            result = {
                "principal_id": principal.principal_id,
                "tenant_id": tenant_id,
                "membership_id": membership_id,
            }
            self._consume(challenge, now, "existing_mailbox", challenge.request_id)
            self._mailbox_evidence[evidence_id] = evidence
            principal.password_hash = password_hash
            principal.state, principal.verified_email_ref = "active", evidence_id
            principal.pending_mailbox_ref = None
            principal.security_generation += 1
            challenge.committed_generation = principal.security_generation
            self._tenants[tenant_id] = tenant
            self._memberships[membership_id] = membership
            self._effects[replay_key] = ("verify_email", result)
            return dict(result)

    def _pending_owner(self, challenge: _Challenge) -> _Principal:
        principal = self._principals.get(challenge.principal_id)
        if (
            type(principal) is not _Principal
            or vars(principal).get("principal_id") != challenge.principal_id
            or vars(principal).get("state") != "pending_verification"
            or type(vars(principal).get("pending_mailbox_ref")) is not str
            or principal.pending_mailbox_ref != challenge.mailbox_ref
            or self._by_mailbox.get(challenge.mailbox_ref) != challenge.principal_id
        ):
            raise _refuse("invalid_code", 400)
        return principal

    def _proof_row(self, code: str, purpose: str) -> _Challenge | None:
        """Resolve the index and verify the row, independent of freshness or receipt state."""
        digest = self._key.digest(f"challenge:{purpose}", code)
        request_id = self._challenge_by_verifier.get(digest)
        if type(request_id) is not str or not request_id:
            return None
        challenge = self._challenges.get(request_id)
        if type(challenge) is not _Challenge:
            return None
        facts = vars(challenge)
        for name in ("request_id", "purpose", "principal_id", "mailbox_ref", "state"):
            if type(facts.get(name)) is not str or not facts[name]:
                return None
        verifier = facts.get("verifier")
        if (
            challenge.request_id != request_id
            or challenge.purpose != purpose
            or type(verifier) is not str
            or not verifier.isascii()
            or not digests_equal(verifier, digest)
        ):
            return None
        return challenge

    def _wire_challenge(
        self, code: str, purpose: str, request_key: str, now: datetime, *, public: bool = True
    ) -> _Challenge:
        """Caller holds the authority lock. Preserve the safe wire diagnostics at this adapter."""
        if not well_formed_secret(code):
            raise _refuse("invalid_request", 400)
        challenge = self._proof_row(code, purpose)
        if challenge is None:
            raise _refuse("proof_required", 403)
        principal = self._principals.get(challenge.principal_id)
        if (
            type(principal) is not _Principal
            or vars(principal).get("principal_id") != challenge.principal_id
        ):
            raise _refuse("proof_required", 403)
        if not _utc_clock(now):
            raise _refuse("proof_required", 403)
        if challenge.state == "consumed":
            if self._effect_key(code, purpose, request_key) not in self._effects:
                raise _refuse("already_processed", 409)
            if (
                _proof_event(challenge, vars(challenge).get("consumed_at")) != "valid"
                or vars(challenge).get("proof_ref") != challenge.request_id
                or vars(challenge).get("proof_kind") != "existing_mailbox"
                or vars(principal).get("state") != "active"
                or self.verified_mailbox(principal.principal_id) != challenge.mailbox_ref
                or self._eligible_owner(principal) is None
            ):
                raise _refuse("proof_required", 403)
        else:
            timing = _proof_event(challenge, now) if challenge.state == "pending" else None
            if challenge.state == "expired" or timing == "elapsed":
                raise _refuse("expired", 410)
            if (
                timing == "invalid"
                or not _generation(vars(principal).get("security_generation"))
                or not _generation(vars(challenge).get("expected_principal_generation"))
            ):
                raise _refuse("proof_required", 403)
            if principal.security_generation != challenge.expected_principal_generation:
                raise _refuse("stale_generation", 409)
            if challenge.state != "pending":
                raise _refuse("proof_required", 403)
        if public:
            generation = (
                vars(challenge).get("committed_generation")
                if challenge.state == "consumed"
                else principal.security_generation + 1
            )
            if not _public_result_supported(vars(challenge).get("public_request_id"), generation):
                raise _refuse("proof_required", 403)
        return challenge

    def _prior_account_effect(
        self, code: str, purpose: str, request_key: str, now: datetime
    ) -> dict[str, str] | None:
        prior = self._effects.get(self._effect_key(code, purpose, request_key))
        if prior is None:
            return None
        # A historical result still needs the current holder's disclosure authority.
        if prior[0] != purpose:
            raise _refuse("proof_required", 403)
        self._committed_challenge(code, purpose, request_key, now, public=False)
        return dict(prior[1])

    def _committed_challenge(
        self, code: str, purpose: str, request_key: str, now: datetime, *, public: bool = True
    ) -> _Challenge:
        challenge = self._wire_challenge(code, purpose, request_key, now, public=public)
        if challenge.state != "consumed" or not _generation(
            vars(challenge).get("committed_generation")
        ):
            raise _refuse("proof_required", 403)
        return challenge

    def _acknowledge(
        self, code: str, purpose: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        with self._lock:
            ch = self._committed_challenge(code, purpose, request_key, now)
            assert ch.committed_generation is not None
            return {
                "request_id": ch.public_request_id,
                "state": "active",
                "generation": ch.committed_generation,
            }

    def verify_mailbox_token(
        self, code: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        """Public token-only redemption; its restricted effect is shared with verify_mailbox."""
        with self._lock:
            self._wire_challenge(code, "verify_email", request_key, now)
            self._verify_mailbox(code, None, request_key, now)
            return self._acknowledge(code, "verify_email", request_key, now)

    def request_ordinary_reset(
        self, mailbox_ref: str, now: datetime, client_key: str
    ) -> tuple[str, Delivery | None]:
        """Publish an existence-independent acceptance ID. Keep the challenge ID restricted."""
        with self._lock:
            public_id = new_identifier("req")
            message = self.request_password_reset(mailbox_ref, now, client_key)
            if message is not None:
                self._redeemable(message.code, "reset_password", now).public_request_id = public_id
            return public_id, message

    def reset_password_token(
        self, code: str, password: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        self._complete_password_reset(code, password, request_key, now, public=True)
        return self._acknowledge(code, "reset_password", request_key, now)

    def verified_mailbox(self, principal_id: str) -> str | None:
        """The mailbox an active principal's ``verified_email_ref`` actually resolves to."""
        with self._lock:
            p = self._principals.get(principal_id)
            if (
                type(p) is not _Principal
                or vars(p).get("principal_id") != principal_id
                or type(p.verified_email_ref) is not str
            ):
                return None
            ev = self._mailbox_evidence.get(p.verified_email_ref)
            if type(ev) is not dict or ev.get("principal_id") != principal_id:
                return None
            mailbox = ev.get("mailbox_ref")
            request_id = ev.get("challenge_id")
            if (
                ev.get("method") != "single_use_mailbox_challenge"
                or type(mailbox) is not str
                or not mailbox
                or type(request_id) is not str
            ):
                return None
            proof = self._challenges.get(request_id)
            if type(proof) is not _Challenge:
                return None
            # Verify the historical proof represented by this owner record. Its original
            # generation and expiry need not be current when checking the mailbox today.
            facts = vars(proof)
            if (
                facts.get("request_id") != request_id
                or facts.get("principal_id") != principal_id
                or facts.get("mailbox_ref") != mailbox
                or facts.get("purpose") not in ("verify_email", "change_email")
                or facts.get("state") != "consumed"
                or _proof_event(proof, facts.get("consumed_at")) != "valid"
                or facts.get("proof_kind") != "existing_mailbox"
                or facts.get("proof_ref") != request_id
            ):
                return None
            verifier = facts.get("verifier")
            if type(verifier) is not str or self._challenge_by_verifier.get(verifier) != request_id:
                return None
            return mailbox

    # ----- sessions -------------------------------------------------------------------------

    def login(self, mailbox_ref: str, password: str, now: datetime, client_key: str) -> Grant:
        """Password login -> a new session. Every failure is the same ``unauthenticated``.

        Unknown accounts still run one bounded hash. Failures are throttled per account and per
        client (sliding windows), checked before any expensive work.
        """
        now = _utc(now)
        with self._lock:
            self._reserve_attempt(mailbox_ref, client_key, now)
            principal = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            encoded = None
            if principal is not None and self._eligible_owner(principal, mailbox_ref) is not None:
                encoded = principal.password_hash
        upgraded: list[str] = []
        ok = passwords.verify_password(password, encoded, upgraded.append)  # outside the lock
        with self._lock:
            membership = self._eligible_owner(principal, mailbox_ref) if principal else None
            if (
                not ok
                or principal is None
                or membership is None
                or principal.password_hash != encoded
            ):
                raise _refuse()  # keep the failed attempt reservation
            if upgraded:
                principal.password_hash = upgraded[0]
            self._release_attempt(mailbox_ref, client_key, now)
            return self._new_session(principal, membership, now, authenticated_at=now)

    def _reserve_attempt(self, account_key: str, client_key: str, now: datetime) -> None:
        """Count the attempt as a failure *before* any hashing (no check-then-act window), so
        concurrent guesses cannot exceed the limit; a success releases its reservation."""
        if self._login_account.exceeded(account_key, now) or self._login_ip.exceeded(
            client_key, now
        ):
            raise _refuse("throttled", 429)
        self._login_account.record(account_key, now)
        self._login_ip.record(client_key, now)

    def _release_attempt(self, account_key: str, client_key: str, now: datetime) -> None:
        self._login_account.release(account_key, now)
        self._login_ip.release(client_key, now)

    def reauthenticate(
        self, session_secret: str, password: str, now: datetime, client_key: str
    ) -> Grant:
        """Step-up: verify the password again (login's failure throttle); rotate the session."""
        now = _utc(now)
        with self._lock:
            cred = self._live_credential(session_secret, SESSION, now)
            principal = self._principals[cred.principal_id]
            account_key = self.verified_mailbox(principal.principal_id) or principal.principal_id
            self._reserve_attempt(account_key, client_key, now)
            encoded = principal.password_hash
        ok = passwords.verify_password(password, encoded)  # outside the lock
        with self._lock:
            cred = self._live_credential(session_secret, SESSION, now)
            principal = self._principals[cred.principal_id]
            if not ok or principal.password_hash != encoded:
                raise _refuse()
            self._release_attempt(account_key, client_key, now)
            membership = self._memberships[cred.membership_id]
            self._revoke(cred, now)
            assert cred.authenticated_at is not None
            return self._new_session(
                principal, membership, now, authenticated_at=cred.authenticated_at,
                reauthenticated_at=now, absolute_expiry=cred.expires_at,
            )  # fmt: skip

    def logout(self, session_secret: str, now: datetime) -> None:
        now = _utc(now)
        with self._lock:
            cred_id = self._by_verifier.get(self._key.digest("credential:session", session_secret))
            cred = self._credentials.get(cred_id or "")
            if cred is not None and cred.state == "active":
                self._revoke(cred, now)

    def authenticate_session(self, session_secret: object, now: datetime) -> SecurityContext:
        return self._authenticate(session_secret, SESSION, _utc(now))

    def authenticate_api_key(self, api_secret: object, now: datetime) -> SecurityContext:
        return self._authenticate(api_secret, API_KEY, _utc(now))

    # ----- API credentials ------------------------------------------------------------------

    def issue_api_key(
        self,
        context: SecurityContext,
        scopes: frozenset[str],
        now: datetime,
        *,
        lifetime_seconds: int = LIMITS.api_key_default_seconds,
    ) -> Grant:
        """Owner-issued, tenant-bound, explicitly scoped key; reveal once, store a digest.

        Needs an owner session with recent reauthentication. Scopes must be api_key scopes the
        current membership holds. ``subscription.cancel`` records an owner_delegation_ref bound
        to this recent reauthentication; a caller cannot supply one.
        """
        now = _utc(now)
        with self._lock:
            cred, membership = self._owner_step_up(context, now)
            secret, key = self._prepare_api_key(cred, membership, scopes, now, lifetime_seconds)
            return self._store_credential(secret, key)

    def _prepare_api_key(
        self,
        acting: _Credential,
        membership: _Membership,
        scopes: frozenset[str],
        now: datetime,
        lifetime_seconds: int,
    ) -> tuple[str, _Credential]:
        if (
            not scopes
            or not scopes <= API_KEY_SCOPES
            or not scopes <= ROLE_PERMISSIONS[membership.role]
            or not 0 < lifetime_seconds <= LIMITS.api_key_default_seconds
        ):
            raise _refuse("invalid_request", 400)
        delegation = None
        if "subscription.cancel" in scopes:
            delegation = new_identifier("dlg") + ":" + (acting.reauthentication_ref or "")
        return self._prepare_credential(
            API_KEY,
            self._principals[membership.principal_id],
            membership,
            scopes,
            now,
            now + timedelta(seconds=lifetime_seconds),
            owner_delegation_ref=delegation,
        )

    def rotate_api_key(
        self, context: SecurityContext, credential_id: str, overlap_seconds: int, now: datetime
    ) -> Grant:
        """New key with the same scopes; the old one ends after at most 24 hours (0 = now)."""
        now = _utc(now)
        if not 0 <= overlap_seconds <= LIMITS.api_key_overlap_max_seconds:
            raise _refuse("invalid_request", 400)
        with self._lock:
            acting, membership = self._owner_step_up(context, now)
            old = self._own_credential(context, credential_id, API_KEY)
            if old.state != "active" or now >= old.expires_at:
                raise _refuse("not_found", 404)  # a revoked/expired key is never revived
            remaining = int((old.expires_at - now).total_seconds())
            secret, replacement = self._prepare_api_key(
                acting,
                membership,
                old.scopes,
                now,
                min(LIMITS.api_key_default_seconds, max(remaining, 1)),
            )
            if overlap_seconds == 0:
                principal = self._principals[context.principal_id]
                tenant = self._tenants[context.tenant_id]
                with self._advance(principal, tenant):
                    self._revoke(old, now)
                # The prepared replacement is first issued at the committed generations.
                replacement.principal_generation = principal.security_generation
                replacement.tenant_generation = tenant.auth_generation
            else:
                old.expires_at = min(old.expires_at, now + timedelta(seconds=overlap_seconds))
            return self._store_credential(secret, replacement)

    def list_credentials(self, context: SecurityContext, now: datetime) -> list[dict[str, Any]]:
        """Safe metadata of the owner's credentials: an owner session with credentials.manage."""
        with self._lock:
            self._require_current(context, _utc(now))
            membership = self._memberships[context.membership_id]
            if (
                context.credential_kind != SESSION
                or membership.role != "tenant_owner"
                or "credentials.manage" not in context.scopes
            ):
                raise _refuse("forbidden", 403)
            return [
                self._metadata(c)
                for c in self._credentials.values()
                if c.principal_id == context.principal_id and c.tenant_id == context.tenant_id
            ]

    # ----- account actions (AccountAction) --------------------------------------------------

    def apply_account_action(
        self,
        context: SecurityContext,
        action: str,
        *,
        expected_auth_generation: int,
        expected_principal_generation: int,
        idempotency_key: str,
        now: datetime,
        target_credential_id: str | None = None,
        new_password: str | None = None,
    ) -> tuple[dict[str, Any], Grant | None]:
        """Commit one account action atomically against expected generations, or conflict.

        Returns the AccountAction record and, for a password change, the rotated session.
        ``change_mfa``/``change_membership`` are refused: no MFA mechanism is selected (G5) and
        the initial one-owner flow has no membership endpoint.
        """
        now = _utc(now)
        with self._lock:
            if not is_minted(context):
                raise _refuse()
            if not _generation(expected_auth_generation) or not _generation(
                expected_principal_generation
            ):
                raise _refuse("invalid_request", 400)
            if (
                type(idempotency_key) is not str
                or not 1 <= len(idempotency_key) <= 256
                or any(0xD800 <= ord(char) <= 0xDFFF for char in idempotency_key)
            ):
                raise _refuse("invalid_request", 400)
            if type(action) is not str or action not in ACCOUNT_ACTIONS:
                raise _refuse("invalid_request", 400)
            action_key = (context.principal_id, idempotency_key)
            prior = self._actions.get(action_key)
            if prior is not None:
                # Only the same credential that committed may read back its own record.
                if prior["action"] != action or prior["_actor"] != context.credential_id:
                    raise _refuse("invalid_request", 400)
                return {k: v for k, v in prior.items() if k != "_actor"}, None
            cred, membership = self._owner_step_up(context, now)
            tenant = self._tenants[context.tenant_id]
            principal = self._principals[context.principal_id]
            record: dict[str, Any] = {
                "action_id": new_identifier("act"),
                "tenant_id": tenant.tenant_id,
                "principal_id": principal.principal_id,
                "action": action,
                "expected_auth_generation": expected_auth_generation,
                "expected_principal_generation": expected_principal_generation,
                "reauthentication_ref": cred.reauthentication_ref,
                "idempotency_key": idempotency_key,
                "state": "proposed",
                "committed_at": None,
                "result_auth_generation": None,
                "result_principal_generation": None,
            }
            # issue_key is recorded only through issue_api_key; nothing else is committed here.
            if action in UNSUPPORTED_ACTIONS or action not in ADVANCING:
                return {**record, "state": "refused"}, None
            if (
                tenant.auth_generation != expected_auth_generation
                or principal.security_generation != expected_principal_generation
            ):
                return {**record, "state": "conflict"}, None
            record.update(
                state="committed",
                committed_at=now,
                result_auth_generation=tenant.auth_generation + 1,
                result_principal_generation=principal.security_generation + 1,
            )
            replay = {**record, "_actor": context.credential_id}
            rotated = self._mutate(action, principal, membership, cred, now,
                                   target_credential_id, new_password)  # fmt: skip
            self._actions[action_key] = replay
            return record, rotated

    def suspend_principal(self, principal_id: str, now: datetime, *, basis: str = "policy") -> None:
        """Immediate containment (``basis`` "policy" or "compromise"), independent of billing.

        A policy suspension is never lifted by a customer recovery proof.
        """
        now = _utc(now)
        if basis not in ("policy", "compromise"):
            raise ValueError("basis is policy or compromise")
        with self._lock:
            principal = self._principals[principal_id]
            require_transition("principal", principal.state, "suspended")
            with self._advance(principal, None):
                principal.state, principal.suspension = "suspended", basis
                self._revoke_everything(principal, now, sessions=True, keys=True)

    # ----- recovery -------------------------------------------------------------------------

    def request_password_reset(
        self, mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery | None:
        """Identical outcome for unknown/known accounts; never changes account privilege."""
        now = _utc(now)
        with self._lock:
            principal = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            if self._sends_exceeded(f"recovery:{mailbox_ref}", client_key, now):
                return None
            if (
                principal is None
                or principal.state != "active"
                or self._eligible_owner(principal) is None
                or self.verified_mailbox(principal.principal_id) != mailbox_ref
            ):
                return None
            return self._challenge(principal.principal_id, "reset_password", mailbox_ref, now,
                                   client_key)  # fmt: skip

    def complete_password_reset(
        self, code: str, new_password: str, request_key: str, now: datetime
    ) -> dict[str, str]:
        """Consume a reset code once, set the password, revoke sessions and other reset codes.

        No automatic login: the result carries no session; use normal login afterwards.
        """
        return self._complete_password_reset(code, new_password, request_key, now, public=False)

    def _complete_password_reset(
        self, code: str, new_password: str, request_key: str, now: datetime, *, public: bool
    ) -> dict[str, str]:
        with self._lock:  # cheap code check first: no hashing for garbage codes
            if public:
                self._wire_challenge(code, "reset_password", request_key, now)
            prior = self._prior_account_effect(code, "reset_password", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "reset_password", now)
            self._require_reset_owner(self._principals[challenge.principal_id], challenge)
        password_hash = _hash(new_password)  # policy check + hash outside the lock
        with self._lock:
            replay_key = self._effect_key(code, "reset_password", request_key)
            if public:
                self._wire_challenge(code, "reset_password", request_key, now)
            prior = self._prior_account_effect(code, "reset_password", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "reset_password", now)
            principal = self._principals[challenge.principal_id]
            self._require_reset_owner(principal, challenge)
            advance = self._prepare_advance(principal, None)
            self._consume(challenge, now, "existing_mailbox", challenge.request_id)
            principal.password_hash = password_hash
            self._revoke_everything(principal, now, sessions=True, keys=False)
            advance.apply()
            challenge.committed_generation = principal.security_generation
            result = {"principal_id": principal.principal_id, "outcome": "password_reset"}
            self._effects[replay_key] = ("reset_password", result)
            return dict(result)

    def _require_reset_owner(self, principal: _Principal, challenge: _Challenge) -> None:
        if self.verified_mailbox(principal.principal_id) != challenge.mailbox_ref:
            raise _refuse("invalid_code", 400)
        if self._eligible_owner(principal) is None:
            raise _refuse("proof_required", 403)

    def recover_compromise(
        self, principal_id: str, proof_kind: str, proof_ref: str, now: datetime, client_key: str
    ) -> dict[str, Any]:
        """Compromise/MFA recovery: mailbox-only or new-mailbox proof is never enough.

        Accepted proof (enrolled recovery code/second factor or reviewed prior independent
        evidence, checked by ``proof_verifier``) revokes sessions, API keys and outstanding
        codes, advances generations and lifts only a compromise suspension. A refused attempt
        changes nothing (recovery initiation never changes account privilege) and is throttled
        per principal and client. Unknown and known principals get the same refused record
        shape. Returns the RecoveryRequest record: ``token_secret`` is null and ``proof_ref`` is
        a digest of the proof, never the proof itself.
        """
        now = _utc(now)
        with self._lock:
            principal = self._principals.get(principal_id)
            proof_digest = self._key.digest("recovery_proof", f"{principal_id}|{proof_ref}")
            request = _Challenge(
                new_identifier("rcv"), principal_id, "recover_compromise", "", 0, "pending", now,
                now + timedelta(seconds=LIMITS.reset_token_seconds), verifier="",
            )  # fmt: skip
            throttled = self._login_account.exceeded(f"recover:{principal_id}", now) or (
                self._login_ip.exceeded(client_key, now)
            )
            accepted = (
                not throttled
                and principal is not None
                and principal.state in ("active", "suspended")
                and proof_kind
                in ("enrolled_recovery_code", "enrolled_second_factor",
                    "reviewed_prior_independent_evidence")
                and bool(proof_ref)
                and self._proof_verifier is not None
                and self._proof_verifier(principal_id, proof_kind, proof_ref)
            )  # fmt: skip
            if not accepted or principal is None:
                self._login_account.record(f"recover:{principal_id}", now)
                self._login_ip.record(client_key, now)
                request.state = "refused"
                return self._recovery_record(request)
            request.expected_principal_generation = principal.security_generation
            request.state = "proof_verified"
            with self._advance(principal, None):
                self._consume(request, now, proof_kind, proof_digest)
                self._revoke_everything(principal, now, sessions=True, keys=True)
                if principal.state == "suspended" and principal.suspension == "compromise":
                    principal.state, principal.suspension = "active", None
                self._challenges[request.request_id] = request
            return {**self._recovery_record(request), "review_required": True}

    @staticmethod
    def neutral_link(origin: str, purpose: str) -> str:
        """``/verify`` or ``/recover`` on the configured origin: no code, id, mailbox or query."""
        path = {"verify_email": "/verify", "change_email": "/verify"}.get(purpose, "/recover")
        return origin.rstrip("/") + path

    # ----- authorization --------------------------------------------------------------------

    def authorize(
        self,
        context: SecurityContext,
        operation_id: str,
        request: ReleaseRequest,
        now: datetime,
    ) -> Decision:
        """ReleaseCheck against the authoritative state as it is *now* (re-read every call)."""
        now = _utc(now)
        with self._lock:
            return evaluate(context, operation_id, request, self._current(context), self.control,
                            now)  # fmt: skip

    def current_authority(self, context: SecurityContext) -> CurrentAuthority:
        with self._lock:
            return self._current(context)

    # ----- internals ------------------------------------------------------------------------

    def _current(self, context: SecurityContext) -> CurrentAuthority:
        p = self._principals.get(context.principal_id)
        m = self._memberships.get(context.membership_id)
        c = self._credentials.get(context.credential_id)
        t = self._tenants.get(context.tenant_id)
        if p is None or self._eligible_owner(p) is not m:
            m = None
        if c is not None and (c.principal_id, c.membership_id, c.tenant_id) != (
            context.principal_id, context.membership_id, context.tenant_id,
        ):  # fmt: skip
            c = None
        return CurrentAuthority(
            readable=True,
            principal_state=p.state if p else None,
            principal_generation=p.security_generation if p else None,
            membership_state=m.state if m else None,
            membership_role=m.role if m else None,
            membership_tenant_id=m.tenant_id if m else None,
            credential_state=c.state if c else None,
            credential_kind=c.kind if c else None,
            credential_expires_at=c.expires_at if c else None,
            credential_principal_generation=c.principal_generation if c else None,
            credential_tenant_generation=c.tenant_generation if c else None,
            credential_owner_delegation_ref=c.owner_delegation_ref if c else None,
            tenant_auth_generation=t.auth_generation if t else None,
            credential_reauthenticated_at=c.reauthenticated_at if c else None,
            credential_authenticated_at=(c.authenticated_at or c.issued_at) if c else None,
            idle_deadline=(
                c.last_seen_at + timedelta(seconds=LIMITS.session_idle_seconds)
                if c and c.kind == SESSION and c.last_seen_at is not None
                else None
            ),
            effective_scopes=self._effective(c, m)[1] if c and m else None,
            effective_role=self._effective(c, m)[0] if c and m else None,
            principal_scope_ref=(
                self._scope_ref(c, m, self._effective(c, m)[1]) if c and m else None
            ),
        )

    @staticmethod
    def _effective(cred: _Credential, membership: _Membership) -> tuple[str, frozenset[str]]:
        """Role and scopes a credential currently carries (never above the membership)."""
        if cred.kind == SESSION:
            return membership.role, ROLE_PERMISSIONS[membership.role]
        scopes = cred.scopes & ROLE_PERMISSIONS["tenant_api"] & ROLE_PERMISSIONS[membership.role]
        return "tenant_api", frozenset(scopes)

    def _authenticate(self, secret: object, kind: str, now: datetime) -> SecurityContext:
        with self._lock:
            cred = self._live_credential(secret, kind, now)
            principal = self._principals[cred.principal_id]
            membership = self._memberships[cred.membership_id]
            tenant = self._tenants[cred.tenant_id]
            if kind == SESSION:
                cred.last_seen_at = now
            # No API-key permission can exceed the current active membership.
            role, scopes = self._effective(cred, membership)
            idle = timedelta(seconds=LIMITS.session_idle_seconds)
            expires = min(cred.expires_at, now + idle) if kind == SESSION else cred.expires_at
            return _mint(
                principal_id=principal.principal_id,
                tenant_id=tenant.tenant_id,
                membership_id=membership.membership_id,
                credential_id=cred.credential_id,
                credential_kind=kind,
                principal_scope_ref=self._scope_ref(cred, membership, scopes),
                principal_generation=principal.security_generation,
                auth_generation=tenant.auth_generation,
                role=role,
                scopes=frozenset(scopes),
                authenticated_at=cred.authenticated_at or cred.issued_at,
                reauthenticated_at=cred.reauthenticated_at,
                expires_at=expires,
                owner_delegation_ref=cred.owner_delegation_ref,
            )

    def _scope_ref(self, cred: _Credential, m: _Membership, scopes: frozenset[str]) -> str:
        subject = "|".join((m.membership_id, cred.credential_id, str(m.scope_revision),
                            ",".join(sorted(scopes))))  # fmt: skip
        return "psr_" + self._key.digest("principal_scope", subject)[:48]

    def _live_credential(self, secret: object, kind: str, now: datetime) -> _Credential:
        if not well_formed_secret(secret):
            raise _refuse()
        assert isinstance(secret, str)
        digest = self._key.digest(f"credential:{kind}", secret)
        cred = self._credentials.get(self._by_verifier.get(digest, ""))
        if cred is None or cred.kind != kind or not digests_equal(cred.verifier, digest):
            raise _refuse()
        if cred.state == "active" and now >= cred.expires_at:
            cred.state = "expired"
        if (
            kind == SESSION
            and cred.state == "active"
            and cred.last_seen_at is not None
            and now - cred.last_seen_at >= timedelta(seconds=LIMITS.session_idle_seconds)
        ):
            cred.state = "expired"
        principal = self._principals.get(cred.principal_id)
        membership = self._memberships.get(cred.membership_id)
        tenant = self._tenants.get(cred.tenant_id)
        if (
            cred.state != "active"
            or principal is None
            or principal.state != "active"
            or membership is None
            or self._eligible_owner(principal) is not membership
            or membership.tenant_id != cred.tenant_id
            or tenant is None
            or tenant.state == "closed"
            or cred.principal_generation != principal.security_generation
            or cred.tenant_generation != tenant.auth_generation
        ):
            raise _refuse()
        return cred

    def _require_current(self, context: SecurityContext, now: datetime) -> None:
        if context_problem(context, self._current(context), now) is not None:
            raise _refuse()

    def _owner_step_up(
        self, context: SecurityContext, now: datetime
    ) -> tuple[_Credential, _Membership]:
        self._require_current(context, now)
        cred = self._credentials[context.credential_id]
        membership = self._memberships[context.membership_id]
        if context.credential_kind != SESSION or membership.role != "tenant_owner":
            raise _refuse("forbidden", 403)
        if cred.reauthenticated_at != context.reauthenticated_at or not recent_reauthentication(
            context, now
        ):
            raise _refuse("reauthentication_required", 403)
        return cred, membership

    def _own_credential(
        self, context: SecurityContext, credential_id: str, kind: str
    ) -> _Credential:
        cred = self._credentials.get(credential_id)
        if (
            cred is None
            or cred.kind != kind
            or cred.tenant_id != context.tenant_id
            or cred.principal_id != context.principal_id
        ):
            raise _refuse("not_found", 404)
        return cred

    def _sole_membership(self, principal: _Principal) -> _Membership | None:
        current = []
        for membership in self._memberships.values():
            if membership.principal_id != principal.principal_id or membership.state != "active":
                continue
            tenant = self._tenants.get(membership.tenant_id)
            if tenant is None:
                return None
            if tenant.state != "closed":
                current.append(membership)
        return current[0] if len(current) == 1 else None

    def _eligible_owner(
        self, principal: _Principal, expected_mailbox: str | None = None
    ) -> _Membership | None:
        """Caller holds the lock through the effect or the current-authority snapshot."""
        mailbox = self.verified_mailbox(principal.principal_id)
        if (
            self._principals.get(principal.principal_id) is not principal
            or principal.state != "active"
            or not mailbox
            or self._by_mailbox.get(mailbox) != principal.principal_id
            or (expected_mailbox is not None and mailbox != expected_mailbox)
        ):
            return None
        membership = self._sole_membership(principal)
        return membership if membership is not None and membership.role == "tenant_owner" else None

    def _new_session(
        self,
        principal: _Principal,
        membership: _Membership,
        now: datetime,
        *,
        authenticated_at: datetime,
        reauthenticated_at: datetime | None = None,
        absolute_expiry: datetime | None = None,
    ) -> Grant:
        secret, cred = self._prepare_session(
            principal,
            membership,
            now,
            authenticated_at=authenticated_at,
            reauthenticated_at=reauthenticated_at,
            absolute_expiry=absolute_expiry,
        )
        return self._store_credential(secret, cred)

    def _prepare_session(
        self,
        principal: _Principal,
        membership: _Membership,
        now: datetime,
        *,
        authenticated_at: datetime,
        reauthenticated_at: datetime | None = None,
        absolute_expiry: datetime | None = None,
    ) -> tuple[str, _Credential]:
        expires = absolute_expiry or now + timedelta(seconds=LIMITS.session_absolute_seconds)
        secret, cred = self._prepare_credential(
            SESSION, principal, membership, ROLE_PERMISSIONS[membership.role], now, expires
        )
        cred.authenticated_at, cred.last_seen_at = authenticated_at, now
        if reauthenticated_at is not None:
            cred.reauthenticated_at = reauthenticated_at
            cred.reauthentication_ref = new_identifier("rea")
        return secret, cred

    def _prepare_credential(
        self,
        kind: str,
        principal: _Principal,
        membership: _Membership,
        scopes: frozenset[str],
        now: datetime,
        expires_at: datetime,
        *,
        owner_delegation_ref: str | None = None,
    ) -> tuple[str, _Credential]:
        secret = new_secret()
        digest = self._key.digest(f"credential:{kind}", secret)
        tenant = self._tenants[membership.tenant_id]
        cred = _Credential(
            new_identifier("crd"), principal.principal_id, tenant.tenant_id,
            membership.membership_id, kind, "active", frozenset(scopes),
            principal.security_generation, tenant.auth_generation, now, expires_at, digest,
            owner_delegation_ref=owner_delegation_ref, authenticated_at=now,
        )  # fmt: skip
        return secret, cred

    def _store_credential(self, secret: str, cred: _Credential) -> Grant:
        self._credentials[cred.credential_id] = cred
        self._by_verifier[cred.verifier] = cred.credential_id
        return Grant(secret, self._metadata(cred))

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

    def _revoke(self, cred: _Credential, now: datetime) -> None:
        if cred.state != "revoked":
            cred.state, cred.revoked_at = "revoked", now

    def _revoke_everything(
        self, principal: _Principal, now: datetime, *, sessions: bool, keys: bool,
        keep: str | None = None,
    ) -> None:  # fmt: skip
        for c in self._credentials.values():
            if c.principal_id != principal.principal_id or c.credential_id == keep:
                continue
            if (c.kind == SESSION and sessions) or (c.kind == API_KEY and keys):
                self._revoke(c, now)
        for ch in self._challenges.values():
            if ch.principal_id == principal.principal_id and ch.state == "pending":
                ch.state = "refused"

    def _generation_tenant(self, tenant_id: str) -> _Tenant:
        tenant = self._tenants.get(tenant_id)
        if (
            tenant is None
            or tenant.tenant_id != tenant_id
            or type(tenant.auth_generation) is not int
            or tenant.auth_generation < 0
        ):
            raise _refuse("proof_required", 403)
        return tenant

    def _generation_principal(self, principal_id: str) -> _Principal:
        principal = self._principals.get(principal_id)
        if (
            principal is None
            or principal.principal_id != principal_id
            or type(principal.security_generation) is not int
            or principal.security_generation < 0
        ):
            raise _refuse("proof_required", 403)
        return principal

    def _prepare_advance(self, principal: _Principal, tenant: _Tenant | None) -> _GenerationAdvance:
        """Resolve every affected row under the caller's lock, including former memberships."""
        tenant_ids = {
            m.tenant_id
            for m in self._memberships.values()
            if m.principal_id == principal.principal_id
        }
        if tenant is not None:
            tenant_ids.add(tenant.tenant_id)
        if self._generation_principal(principal.principal_id) is not principal:
            raise _refuse("proof_required", 403)
        next_generation = principal.security_generation + 1
        increments = []
        for tenant_id in tenant_ids:
            target = self._generation_tenant(tenant_id)
            increments.append((target, target.auth_generation + 1))
        bindings = []
        for cred in self._credentials.values():
            if cred.state != "active":
                continue
            own = cred.principal_id == principal.principal_id
            affected_tenant = cred.tenant_id in tenant_ids
            if own or affected_tenant:
                owner_generation = self._generation_principal(cred.principal_id).security_generation
                tenant_generation = self._generation_tenant(cred.tenant_id).auth_generation
                if (
                    type(cred.principal_generation) is not int
                    or cred.principal_generation != owner_generation
                    or type(cred.tenant_generation) is not int
                    or cred.tenant_generation != tenant_generation
                ):
                    raise _refuse("proof_required", 403)
                bindings.append(
                    (
                        cred,
                        next_generation if own else owner_generation,
                        tenant_generation + int(affected_tenant),
                    )
                )
        return _GenerationAdvance(principal, next_generation, tuple(increments), tuple(bindings))

    @contextmanager
    def _advance(self, principal: _Principal, tenant: _Tenant | None) -> Iterator[None]:
        """Resolve generations first, then bind only credentials surviving the locked mutation."""
        advance = self._prepare_advance(principal, tenant)
        yield
        advance.apply()

    def _mutate(
        self,
        action: str,
        principal: _Principal,
        membership: _Membership,
        acting: _Credential,
        now: datetime,
        target_credential_id: str | None,
        new_password: str | None,
    ) -> Grant | None:
        tenant = self._tenants[membership.tenant_id]
        if action == "issue_key":
            return None
        if action == "revoke_key":
            if target_credential_id is None:
                raise _refuse("invalid_request", 400)
            ctx_cred = self._credentials.get(target_credential_id)
            if ctx_cred is None or (ctx_cred.tenant_id, ctx_cred.principal_id) != (
                tenant.tenant_id, principal.principal_id,
            ):  # fmt: skip
                raise _refuse("not_found", 404)
            with self._advance(principal, tenant):
                self._revoke(ctx_cred, now)
            return None
        if action == "change_password":
            password_hash = _hash(new_password or "")
            assert acting.authenticated_at is not None
            advance = self._prepare_advance(principal, tenant)
            secret, replacement = self._prepare_session(
                principal, membership, now, authenticated_at=acting.authenticated_at
            )
            replacement.principal_generation = advance.principal_generation
            replacement.tenant_generation = tenant.auth_generation + 1
            grant = Grant(secret, self._metadata(replacement))
            sessions = [
                c
                for c in self._credentials.values()
                if c.principal_id == principal.principal_id and c.kind == SESSION
            ]
            pending = [
                ch
                for ch in self._challenges.values()
                if ch.principal_id == principal.principal_id and ch.state == "pending"
            ]
            principal.password_hash = password_hash
            for session in sessions:
                self._revoke(session, now)
            for challenge in pending:
                challenge.state = "refused"
            advance.apply()
            self._credentials[replacement.credential_id] = replacement
            self._by_verifier[replacement.verifier] = replacement.credential_id
            return grant
        if action == "change_email":
            raise _refuse("invalid_request", 400)  # use request/complete_email_change
        with self._advance(principal, tenant):
            if action == "suspend":
                require_transition("principal", principal.state, "suspended")
                principal.state, principal.suspension = "suspended", "policy"
            elif action == "request_erasure":
                require_transition("principal", principal.state, "erasure_pending")
                principal.state = "erasure_pending"
            elif action == "close":
                tenant.state = "closed"
            self._revoke_everything(principal, now, sessions=True, keys=True)
            for c in self._credentials.values():
                if c.tenant_id == tenant.tenant_id:
                    self._revoke(c, now)
        return None

    def request_email_change(
        self, context: SecurityContext, new_mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery | None:
        """Recent-auth owner asks to move to a new mailbox; proof of that mailbox is required."""
        now = _utc(now)
        with self._lock:
            self._owner_step_up(context, now)
            if new_mailbox_ref in self._by_mailbox:
                return None
            if self._sends_exceeded(f"email:{context.principal_id}", client_key, now):
                return None
            return self._challenge(context.principal_id, "change_email", new_mailbox_ref, now,
                                   client_key)  # fmt: skip

    def complete_email_change(self, code: str, request_key: str, now: datetime) -> dict[str, str]:
        """Prove the new mailbox once; cancel stale reset codes; notice goes to the prior one.

        Ownership never transfers by request email: the principal stays the same.
        """
        with self._lock:
            replay_key = self._effect_key(code, "change_email", request_key)
            prior = self._effects.get(replay_key)
            if not _utc_clock(now):
                raise _refuse("invalid_code", 400)
            if prior is not None:
                return dict(prior[1])
            challenge = self._redeemable(code, "change_email", now)
            principal = self._principals[challenge.principal_id]
            if principal.state != "active" or challenge.mailbox_ref in self._by_mailbox:
                raise _refuse("invalid_code", 400)
            old_mailbox = self.verified_mailbox(principal.principal_id)
            if old_mailbox is None or self._by_mailbox.get(old_mailbox) != principal.principal_id:
                raise _refuse("invalid_code", 400)
            evidence_id = new_identifier("mbv")
            with self._advance(principal, None):
                self._consume(challenge, now, "existing_mailbox", challenge.request_id)
                self._mailbox_evidence[evidence_id] = {
                    "principal_id": principal.principal_id,
                    "mailbox_ref": challenge.mailbox_ref,
                    "method": "single_use_mailbox_challenge",
                    "challenge_id": challenge.request_id,
                }
                del self._by_mailbox[old_mailbox]
                self._by_mailbox[challenge.mailbox_ref] = principal.principal_id
                principal.verified_email_ref = evidence_id
                for ch in self._challenges.values():
                    if ch.principal_id == principal.principal_id and ch.state == "pending":
                        ch.state = "refused"
            result = {"principal_id": principal.principal_id, "notice_to": old_mailbox}
            self._effects[replay_key] = ("change_email", result)
            return dict(result)

    def _cancel_challenges(self, principal: _Principal) -> None:
        for ch in self._challenges.values():
            if ch.principal_id == principal.principal_id and ch.state == "pending":
                ch.state = "refused"

    def _sends_exceeded(self, account_key: str, client_key: str, now: datetime) -> bool:
        if self._send_account.exceeded(account_key, now) or self._send_ip.exceeded(client_key, now):
            return True
        self._send_account.record(account_key, now)
        self._send_ip.record(client_key, now)
        return False

    def _challenge(
        self, principal_id: str, purpose: str, mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery:
        del client_key
        code = new_secret()
        digest = self._key.digest(f"challenge:{purpose}", code)
        seconds = (
            LIMITS.verification_token_seconds
            if purpose in ("verify_email", "change_email")
            else LIMITS.reset_token_seconds
        )
        principal = self._principals[principal_id]
        ch = _Challenge(
            new_identifier("chl"), principal_id, purpose, mailbox_ref,
            principal.security_generation, "pending", now, now + timedelta(seconds=seconds),
            digest,
        )  # fmt: skip
        self._challenges[ch.request_id] = ch
        self._challenge_by_verifier[digest] = ch.request_id
        return Delivery(mailbox_ref, self.neutral_link(self._origin, purpose), code)

    def _effect_key(self, code: object, purpose: str, request_key: str) -> str:
        """Replay binds the exact code AND request key: a key alone never returns an effect."""
        code_part = code if well_formed_secret(code) else ""
        return self._key.digest(f"effect:{purpose}", f"{code_part}|{request_key}")

    def _redeemable(self, code: object, purpose: str, now: datetime) -> _Challenge:
        if not well_formed_secret(code):
            raise _refuse("invalid_code", 400)
        assert isinstance(code, str)
        ch = self._proof_row(code, purpose)
        if ch is None:
            raise _refuse("invalid_code", 400)
        timing = _proof_event(ch, now) if ch.state == "pending" else None
        if timing == "elapsed":
            ch.state = "expired"
        principal = self._principals.get(ch.principal_id)
        if (
            timing != "valid"
            or type(principal) is not _Principal
            or vars(principal).get("principal_id") != ch.principal_id
            or not _generation(vars(principal).get("security_generation"))
            or not _generation(vars(ch).get("expected_principal_generation"))
            or principal.security_generation != ch.expected_principal_generation
        ):
            raise _refuse("invalid_code", 400)
        return ch

    def _consume(self, ch: _Challenge, now: datetime, proof_kind: str, proof_ref: str) -> None:
        if ch.state == "pending":
            require_transition("recovery", "pending", "proof_verified")
            require_transition("recovery", "proof_verified", "consumed")
        else:
            require_transition("recovery", ch.state, "consumed")
        ch.state, ch.consumed_at = "consumed", now
        ch.proof_kind, ch.proof_ref = proof_kind, proof_ref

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

    def tenant_generation(self, tenant_id: str) -> int | None:
        with self._lock:
            t = self._tenants.get(tenant_id)
            return None if t is None else t.auth_generation


__all__ = [
    "ADVANCING",
    "UNSUPPORTED_ACTIONS",
    "Delivery",
    "Grant",
    "IdentityAuthority",
    "ProofVerifier",
    "RateWindow",
    "SafeFailure",
]
