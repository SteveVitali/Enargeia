"""Closed no-JavaScript form adapters to the seven existing account operations.

Each form POST is checked field by field against its operation's pinned request shape before any
identity effect; the workbench session holds the credential, the realm and a preauthentication
nonce that binds the signed recovery intents.
"""

from __future__ import annotations

import json
import re
import secrets
from datetime import timedelta
from typing import Any

from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpRequest
from django.middleware.csrf import rotate_token
from django.utils import timezone
from django.utils.crypto import salted_hmac

from engine.codec import CodecError, parse
from engine.schemas import InstanceError, json_instance
from engine.security import (
    LIMITS,
    ROLE_PERMISSIONS,
    SafeFailure,
    SecurityContext,
    new_identifier,
)
from engine.security.passwords import MAX_LENGTH, MIN_LENGTH

from .account_operations import account_operations, valid_signup_reference
from .routes import BINDINGS, MODULES
from .runtime import Runtime
from .terms import FIXTURE_TERMS, TERMS_TEXT

SESSION = "workbench_credential"
REALM = "workbench_realm"
NONCE = "workbench_preauth"
# Two quotes and at most two six-character JSON surrogate escapes per owner character.
MAX_ESCAPED_LENGTH = 2 + 12 * MAX_LENGTH


class PasswordEntryError(SafeFailure):
    def __init__(self) -> None:
        super().__init__("invalid_request", 400)


def escaped_entry(request: HttpRequest) -> bool:
    modes = request.GET.getlist("entry")
    if not modes:
        return False
    if modes != ["escaped"] or request.path_info not in (
        "/signup",
        "/signin",
        "/recover",
        "/workbench/reauth",
    ):
        raise SafeFailure("invalid_request", 400)
    return True


def _decoded_password(text: str) -> str:
    if len(text) > MAX_ESCAPED_LENGTH or not text.isascii() or text.strip() != text:
        raise PasswordEntryError()
    try:
        value = parse(text.encode("ascii"))
    except CodecError:
        raise PasswordEntryError() from None
    if not isinstance(value, str) or not MIN_LENGTH <= len(value) <= MAX_LENGTH:
        raise PasswordEntryError()
    return value


def preauth(request: HttpRequest) -> str:
    if NONCE not in request.session:
        request.session[NONCE] = secrets.token_urlsafe(32)
        request.session.set_expiry(
            timezone.now() + timedelta(seconds=LIMITS.session_absolute_seconds)
        )
    return str(request.session[NONCE])


def owner(request: HttpRequest, rt: Runtime) -> SecurityContext:
    try:
        if request.session.get(REALM) != rt.realm:
            raise SafeFailure("unauthenticated", 401)
        ctx = rt.identity.authenticate_session(request.session.get(SESSION), rt.now())
    except SafeFailure:
        if SESSION in request.session:
            request.session.flush()
            rotate_token(request)
        raise
    if ctx.role != "tenant_owner" or "account.manage" not in ctx.scopes:
        raise SafeFailure("proof_required", 403)
    return ctx


def intent(request: HttpRequest, operation: str) -> str:
    session_binding = salted_hmac(
        "workbench-form-session", preauth(request), algorithm="sha256"
    ).hexdigest()
    return str(
        signing.dumps(
            [request.path_info, session_binding, operation], salt="workbench/recovery-form"
        )
    )


def _operation(request: HttpRequest, rt: Runtime) -> tuple[str, dict[str, str]]:
    if request.content_type != "application/x-www-form-urlencoded":
        raise SafeFailure("invalid_request", 400)
    fields = request.POST
    if any(len(values) != 1 for _, values in fields.lists()):
        raise SafeFailure("invalid_request", 400)
    path = request.path_info
    allowed = BINDINGS[path, request.method].operations
    if len(allowed) == 1:
        operation = allowed[0]
    else:
        try:
            saved = signing.loads(
                fields.get("intent", ""), salt="workbench/recovery-form", max_age=43200
            )
        except signing.BadSignature:
            raise SafeFailure("invalid_request", 400) from None
        expected = salted_hmac(
            "workbench-form-session", preauth(request), algorithm="sha256"
        ).hexdigest()
        if (
            not isinstance(saved, list)
            or len(saved) != 3
            or saved[:2] != [path, expected]
            or saved[2] not in allowed
        ):
            raise SafeFailure("invalid_request", 400)
        operation = saved[2]
    # The error summary returns to the same fixed recovery form even on field validation failure.
    request.workbench_account_operation = operation
    binding = account_operations()[operation]
    controls = {"csrfmiddlewaretoken"} | ({"intent"} if len(allowed) > 1 else set())
    names = binding.form_fields
    escaped = escaped_entry(request)
    password = "new_password" if "new_password" in names else "password"
    if escaped:
        if password not in names:
            raise SafeFailure("invalid_request", 400)
        names = (names - {password}) | {"password_json"}
    if set(fields) != names | controls:
        raise SafeFailure("invalid_request", 400)
    if (
        operation in ("requestSignup", "requestRecovery")
        and binding.proof not in ROLE_PERMISSIONS["anonymous"]
    ):
        raise SafeFailure("proof_required", 403)
    if binding.owner_required:
        owner(request, rt)
    elif SESSION in request.session:
        owner(request, rt)  # A revoked session is flushed; this POST is never replayed.
        raise SafeFailure("proof_required", 403)
    data = {f: fields[f] for f in names}
    if escaped:
        data[password] = _decoded_password(data.pop("password_json"))
    if "request_key" in data and not 16 <= len(data["request_key"]) <= 128:
        raise SafeFailure("invalid_request", 400)
    if "token" in data and not 32 <= len(data["token"]) <= 512:
        raise SafeFailure("invalid_request", 400)
    if "email" in data:
        email = data["email"]
        try:
            validate_email(email)
        except ValidationError:
            raise SafeFailure("invalid_request", 400) from None
        if len(email) > 254:
            raise SafeFailure("invalid_request", 400)
        local, domain = email.rsplit("@", 1)
        data["email"] = local + "@" + domain.lower()
    for key in ("password", "new_password"):
        if key in data and not 1 <= len(data[key]) <= 1024:
            raise SafeFailure("invalid_request", 400)
    if data.get("otp"):
        if not re.fullmatch(r"[0-9]{6,8}", data["otp"]):
            raise SafeFailure("invalid_request", 400)
        # No enrolled factor mechanism is available at this milestone.
        raise SafeFailure("authentication_failed", 401)
    return operation, data


def _declared_reference(terms: tuple[str, str, str, str] | None) -> dict[str, str] | None:
    if not isinstance(terms, tuple) or len(terms) != 4:
        return None
    ref = dict(zip(("kind", "id", "version", "digest"), terms, strict=True))
    if not valid_signup_reference(ref) or ref["kind"] != "privacy_terms":
        return None
    # This mount has one disclosure body. Its digest can be declared under another ID or version.
    return ref if ref["digest"] == FIXTURE_TERMS[3] else None


def _terms(value: str, rt: Runtime) -> tuple[str, str, str, str]:
    terms = rt.terms
    if terms is None:
        raise SafeFailure("current_authority_unavailable", 503)
    try:
        ref = json_instance(parse(value.encode()))
    except (CodecError, InstanceError, ValueError, UnicodeError):
        raise SafeFailure("invalid_request", 400) from None
    declaration = _declared_reference(terms)
    if declaration is None:
        raise SafeFailure("current_authority_unavailable", 503)
    if not valid_signup_reference(ref):
        raise SafeFailure("invalid_request", 400)
    if ref != declaration:
        raise SafeFailure("proof_required", 403)
    return terms


def act(request: HttpRequest, rt: Runtime) -> tuple[str, dict[str, Any], int]:
    operation, data = _operation(request, rt)
    identity, now = rt.identity, rt.now()
    success = account_operations()[operation].success_status
    client = str(request.META.get("REMOTE_ADDR") or "local")
    request_id = new_identifier("req")
    if operation in ("requestSignup", "requestRecovery"):
        if operation == "requestSignup":
            request_id, delivery = identity.request_signup(
                data["email"],
                data["password"],
                _terms(data["privacy_terms_ref"], rt),
                data["request_key"],
                preauth(request),
                now,
                client,
            )
        else:
            request_id, delivery = identity.request_ordinary_reset(data["email"], now, client)
        if delivery:
            rt.deliveries.append(delivery)
        return operation, {"request_id": request_id, "state": "accepted"}, success
    if operation == "verifyMailbox":
        return (
            operation,
            identity.verify_mailbox_token(data["token"], data["request_key"], now),
            success,
        )
    if operation == "completeRecovery":
        return (
            operation,
            identity.reset_password_token(
                data["token"], data["new_password"], data["request_key"], now
            ),
            success,
        )
    if operation == "endSession":
        ctx = owner(request, rt)
        identity.logout(request.session[SESSION], now)
        request.session.flush()
        rotate_token(request)
        return (
            operation,
            {
                "request_id": request_id,
                "state": "session_ended",
                "generation": ctx.principal_generation,
            },
            success,
        )
    if operation == "reauthenticate":
        grant = identity.reauthenticate(request.session[SESSION], data["password"], now, client)
        state = "reauthenticated"
    else:
        grant = identity.login(data["email"], data["password"], now, client)
        state = "active"
    request.session.cycle_key()
    request.session.pop(NONCE, None)
    request.session.set_expiry(grant.metadata["expires_at"])
    request.session[SESSION] = grant.secret
    request.session[REALM] = rt.realm
    rotate_token(request)
    return (
        operation,
        {
            "request_id": request_id,
            "state": state,
            "generation": grant.metadata["principal_generation"],
        },
        success,
    )


def safe_return(path: str | None) -> str:
    return (
        path
        if path in {"/workbench", *(f"/workbench/{key}" for key in MODULES)} and path is not None
        else "/workbench"
    )


def form_data(request: HttpRequest, rt: Runtime) -> dict[str, Any]:
    path = request.path_info
    if not path.startswith("/workbench/"):
        preauth(request)
    declaration = _declared_reference(rt.terms)
    return {
        "path": path,
        "password_pattern": rf"[\s\S]{{{MIN_LENGTH},{MAX_LENGTH}}}",
        "max_escaped_length": MAX_ESCAPED_LENGTH,
        # JSON null carries no declaration. Its unedited submission reaches the
        # configuration check after parsing, including when settings change mid-form.
        "terms_ref": json.dumps(declaration),
        "terms_text": TERMS_TEXT if declaration is not None else "",
        "request_key": secrets.token_urlsafe(24),
        "request_intent": intent(request, "requestRecovery") if path == "/recover" else "",
        "complete_intent": intent(request, "completeRecovery") if path == "/recover" else "",
    }
