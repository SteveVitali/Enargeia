"""FUND03 — scoped identity and browser security (REQ-SEC-0001/0002).

The sole current implementation of the G3 security primitives, with the J1 effective-security
and E201 additions:

* ``catalog``: the closed permission/role/operation/purpose/lifecycle/limit catalog;
* ``context``: ``SecurityContext``, produced only by the trusted authenticator;
* ``authorization``: the ReleaseCheck/NoticeReleaseCheck over current authoritative state, with
  the current-control witness that denies until OPS01;
* ``identity``: principal/membership/credential/challenge generation, verification, recovery,
  revocation and generation advance (in-process restricted store);
* ``passwords``: password policy over Django's maintained hashers;
* ``opaque``: 256-bit opaque secrets and keyed verifier digests;
* ``browser``: fixed request classes, Origin/Referer/Sec-Fetch-Site/CSRF transport proof,
  mixed-auth rejection, response headers and the Django middleware;
* ``services``: separate per-function service credentials, capability envelopes, support grants
  and agent tool boundaries.

Database privilege isolation (runtime roles, PUBLIC revocations, CONNECT/TEMP boundary and the
transaction-local tenant context) is setup step 4 of ``engine.database``; it uses this package's
sealed ``Decision``, and nothing here imports the database package.

Library, test and migration entrypoints only (AC-DISABLED): nothing here mounts a route, sends a
message, writes the J1 tables, calls a provider or grants operational capability. Fixture
results are not runtime, browser, human or provider evidence (DEFERRALS D-FUND03-*).
"""

from . import authorization, browser, catalog, context, identity, opaque, passwords, services
from .authorization import (
    UNAVAILABLE_UNTIL_OPS01,
    CorrectionAuthority,
    CurrentAuthority,
    CurrentControl,
    Decision,
    NoticeCheck,
    ReleaseRequest,
    evaluate,
    evaluate_notice,
)
from .context import ContextShapeError, SecurityContext
from .identity import Delivery, Grant, IdentityAuthority, SafeFailure

__all__ = [
    "UNAVAILABLE_UNTIL_OPS01",
    "ContextShapeError",
    "CorrectionAuthority",
    "CurrentAuthority",
    "CurrentControl",
    "Decision",
    "Delivery",
    "Grant",
    "IdentityAuthority",
    "NoticeCheck",
    "ReleaseRequest",
    "SafeFailure",
    "SecurityContext",
    "authorization",
    "browser",
    "catalog",
    "context",
    "evaluate",
    "evaluate_notice",
    "identity",
    "opaque",
    "passwords",
    "services",
]
