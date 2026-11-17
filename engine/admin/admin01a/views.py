"""The mounted shell and registry views (115a deliverables 4-6).

Every response is either the authenticated shell HTML, a neutral pre-auth page, a form
redirect, static asset bytes, or a typed E201 ``Problem`` JSON body. The engine routes
never fabricate a handler: a registered operation with no injected provider answers 503
``dependency_unavailable`` naming its owning ticket (and producer capability where it
differs); only a test-injected provider can produce a positive response.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import redirect

from engine.foundation.fund03.identity import IdentityAuthority, SafeFailure

from .capabilities import CapabilityRegistry, OperationBinding, RegistryError
from .identity_mount import (
    begin_session,
    client_key,
    end_session,
    mail_sink,
    rebind_session,
    resolve_context,
    session_secret,
    utcnow,
)
from .problems import Problem, problem, problem_response
from .routes import ASSET_PREFIX


def _authority() -> IdentityAuthority:
    authority: IdentityAuthority = settings.ENARGEIA_IDENTITY_AUTHORITY
    return authority


def _registry() -> CapabilityRegistry:
    registry: CapabilityRegistry = settings.ENARGEIA_REGISTRY
    return registry


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _page(request: Any, title: str, body: str) -> HttpResponse:
    """The CSP-safe page frame; the CSRF meta tag carries the masked token."""
    token = get_token(request)
    nonce = getattr(request, "csp_nonce", "")
    document = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{_esc(title)}</title>"
        f'<meta name="csrf-token" content="{_esc(token)}">'
        f'<meta name="csp-nonce" content="{_esc(nonce)}">'
        "</head><body>"
        f'<main id="workbench" data-shell="enargeia">{body}</main>'
        "</body></html>"
    )
    return HttpResponse(document, content_type="text/html; charset=utf-8")


def _nav(registry: CapabilityRegistry) -> str:
    links = "".join(
        f'<li><a href="{_esc(route)}">{_esc(module)}</a></li>'
        for module, route in registry.shell_modules()
    )
    return (
        '<nav aria-label="modules"><ul>'
        '<li><a href="/workbench">workbench</a></li>'
        f"{links}</ul></nav>"
    )


def _csrf_input(request: Any) -> str:
    return f'<input type="hidden" name="csrfmiddlewaretoken" value="{_esc(get_token(request))}">'


# ----- shell HTML ---------------------------------------------------------------


def shell(request: Any, **_kwargs: Any) -> HttpResponse:
    """GET /workbench and each module route: the authenticated shell, else the neutral
    sign-in/sign-up page. The bootstrap exposes only principal + security data."""
    registry = _registry()
    context = resolve_context(request)
    nav = _nav(registry)
    if context is None:
        body = (
            f"<h1>Enargeia workbench</h1>{nav}"
            '<section aria-label="sign in"><h2>Sign in</h2>'
            '<form method="post" action="/workbench/login">'
            f"{_csrf_input(request)}"
            '<label>Mailbox <input name="mailbox" type="email" required></label>'
            '<label>Password <input name="password" type="password" required></label>'
            '<button type="submit">Sign in</button></form>'
            '<p><a href="/recover">Recover access</a></p></section>'
            '<section aria-label="sign up"><h2>Sign up</h2>'
            '<form method="post" action="/workbench/signup">'
            f"{_csrf_input(request)}"
            '<label>Mailbox <input name="mailbox" type="email" required></label>'
            '<button type="submit">Sign up</button></form></section>'
        )
        return _page(request, "Enargeia workbench", body)
    body = (
        f"<h1>Enargeia workbench</h1>{nav}"
        '<section aria-label="session">'
        f"<p>Principal: {_esc(context.principal_id)}</p>"
        f"<p>Role: {_esc(context.role)}</p>"
        '<form method="post" action="/workbench/logout">'
        f"{_csrf_input(request)}"
        '<button type="submit">Sign out</button></form></section>'
    )
    return _page(request, "Enargeia workbench", body)


def verify_page(request: Any) -> HttpResponse:
    """GET /verify: the neutral mailbox-verification destination."""
    body = (
        "<h1>Verify mailbox</h1>"
        '<form method="post" action="/workbench/verify">'
        f"{_csrf_input(request)}"
        '<label>Code <input name="code" required></label>'
        '<label>New password <input name="password" type="password" required></label>'
        '<input type="hidden" name="request_key" value="verify-1">'
        '<button type="submit">Verify</button></form>'
    )
    return _page(request, "Verify mailbox", body)


def recover_page(request: Any) -> HttpResponse:
    """GET /recover: the neutral recovery destination (request + complete)."""
    body = (
        "<h1>Recover access</h1>"
        '<form method="post" action="/workbench/recovery-request">'
        f"{_csrf_input(request)}"
        '<label>Mailbox <input name="mailbox" type="email" required></label>'
        '<button type="submit">Send recovery code</button></form>'
        '<form method="post" action="/workbench/recovery-complete">'
        f"{_csrf_input(request)}"
        '<label>Code <input name="code" required></label>'
        '<label>New password <input name="new_password" type="password" required></label>'
        '<input type="hidden" name="request_key" value="recover-1">'
        '<button type="submit">Reset password</button></form>'
    )
    return _page(request, "Recover access", body)


# ----- account form posts --------------------------------------------------------


def _form_error(request: Any, failure: SafeFailure, *, retry: str = "/workbench") -> Any:
    """A safe form failure: the generic page at the failure's safe status."""
    response = _page(
        request,
        "Enargeia workbench",
        f"<h1>Request failed</h1><p>{_esc(failure.code)}</p>"
        f'<p><a href="{_esc(retry)}">Back</a></p>',
    )
    response.status_code = failure.status
    return response


def _send(delivery: Any | None, request: Any) -> None:
    if delivery is not None:
        mail_sink(request).send(delivery)


def signup_post(request: Any) -> HttpResponse:
    """POST /workbench/signup: generic outcome; the Delivery goes to the MailSink."""
    mailbox = request.POST.get("mailbox", "")
    delivery = _authority().begin_signup(mailbox, utcnow(), client_key(request))
    _send(delivery, request)
    return _page(
        request,
        "Enargeia workbench",
        "<h1>Check your mailbox</h1><p>If the address can register, a code is on its way.</p>",
    )


def verify_post(request: Any) -> HttpResponse:
    """POST /workbench/verify: redeem the mailbox code once and set the password."""
    try:
        _authority().verify_mailbox(
            request.POST.get("code", ""),
            request.POST.get("password", ""),
            request.POST.get("request_key", ""),
            utcnow(),
        )
    except SafeFailure as failure:
        return _form_error(request, failure, retry="/verify")
    return redirect("/workbench")


def login_post(request: Any) -> HttpResponse:
    """POST /workbench/login: FUND03 login → bind grant → rotate key + CSRF."""
    try:
        grant = _authority().login(
            request.POST.get("mailbox", ""),
            request.POST.get("password", ""),
            utcnow(),
            client_key(request),
        )
    except SafeFailure as failure:
        return _form_error(request, failure)
    begin_session(request, grant)
    return redirect("/workbench")


def reauthenticate_post(request: Any) -> HttpResponse:
    """POST /workbench/reauthenticate: step-up; replaces the session grant."""
    secret = session_secret(request)
    if secret is None:
        return _form_error(request, SafeFailure("unauthenticated", 401))
    try:
        grant = _authority().reauthenticate(
            secret, request.POST.get("password", ""), utcnow(), client_key(request)
        )
    except SafeFailure as failure:
        return _form_error(request, failure)
    rebind_session(request, grant)
    return redirect("/workbench")


def logout_post(request: Any) -> HttpResponse:
    """POST /workbench/logout: IdentityAuthority.logout + session.flush()."""
    end_session(request)
    return redirect("/workbench")


def recovery_request_post(request: Any) -> HttpResponse:
    """POST /workbench/recovery-request: generic outcome; Delivery → MailSink."""
    delivery = _authority().request_password_reset(
        request.POST.get("mailbox", ""), utcnow(), client_key(request)
    )
    _send(delivery, request)
    return _page(
        request,
        "Recover access",
        "<h1>Check your mailbox</h1><p>If the address can recover, a code is on its way.</p>",
    )


def recovery_complete_post(request: Any) -> HttpResponse:
    """POST /workbench/recovery-complete: consume the reset code once."""
    try:
        _authority().complete_password_reset(
            request.POST.get("code", ""),
            request.POST.get("new_password", ""),
            request.POST.get("request_key", ""),
            utcnow(),
        )
    except SafeFailure as failure:
        return _form_error(request, failure, retry="/recover")
    return redirect("/workbench")


# ----- workbench JSON ------------------------------------------------------------


def _unauthenticated() -> Any:
    return problem_response(problem("unauthenticated", "sign in required"))


def bootstrap(request: Any) -> Any:
    """GET /v1/workbench/bootstrap: principal + security bootstrap data only."""
    context = resolve_context(request)
    if context is None:
        return _unauthenticated()
    registry = _registry()
    return JsonResponse(
        {
            "principal_id": context.principal_id,
            "tenant_id": context.tenant_id,
            "membership_id": context.membership_id,
            "credential_id": context.credential_id,
            "role": context.role,
            "modules": [{"module": m, "ui_route": r} for m, r in registry.shell_modules()],
            "csrf_header": "X-CSRF-Token",
            "denominator": registry.capabilities_view()["denominator"],
        }
    )


def capabilities(request: Any) -> Any:
    """GET /v1/workbench/capabilities: the whole closed denominator."""
    if resolve_context(request) is None:
        return _unauthenticated()
    return JsonResponse(_registry().capabilities_view())


def capability(request: Any, id: str = "") -> Any:
    """GET /v1/workbench/capabilities/{id}: one declared entry, honest states."""
    if resolve_context(request) is None:
        return _unauthenticated()
    capability_id = id or request.path_info.rsplit("/", 1)[-1]
    registry = _registry()
    try:
        return JsonResponse(registry.capability_view(capability_id))
    except RegistryError:
        return problem_response(problem("absent", f"capability {capability_id} is not declared"))


# ----- engine operation dispatch -------------------------------------------------


def engine_dispatch(request: Any, **_kwargs: Any) -> Any:
    """Every registered engine route: provider dispatch or a typed owner-named 503."""
    context = resolve_context(request)
    if context is None:
        return _unauthenticated()
    registry = _registry()
    binding = registry.resolve(request.method, request.path_info)
    if binding is None:  # unreachable: the RouteTable already closed the surface
        return problem_response(problem("absent", "route is not registered"))
    return dispatch_binding(binding, request, context)


def dispatch_binding(binding: OperationBinding, request: Any, context: Any) -> Any:
    """One binding: injected provider, else the fixed owner-named unavailable Problem."""
    if binding.provider is None:
        return problem_response(_dependency_unavailable(binding))
    result = binding.provider.dispatch(binding, context, request)
    if isinstance(result, Problem):
        return problem_response(result)
    if isinstance(result, dict):
        status = int(result.get("status", 200))
        return JsonResponse(result.get("body", {}), status=status)
    if isinstance(result, HttpResponse):
        return result
    return problem_response(
        problem(
            "outcome_unknown",
            f"provider for {binding.operation.operation_id} returned an unknown outcome",
            operation_id=binding.operation.operation_id,
        )
    )


def _dependency_unavailable(binding: OperationBinding) -> Problem:
    """The 503 every unlanded operation answers: owner named, producer where different."""
    owner = binding.owner_ticket
    producer = binding.producer_capability_id
    if producer and producer != owner:
        detail = (
            f"operation {binding.operation.operation_id} is registered but its owning "
            f"ticket {owner} (producer {producer}) has not landed"
        )
    else:
        detail = (
            f"operation {binding.operation.operation_id} is registered but its owning "
            f"ticket {owner} has not landed"
        )
    return problem(
        "dependency_unavailable",
        detail,
        operation_id=binding.operation.operation_id,
    )


# ----- static assets --------------------------------------------------------------


def _manifest_at(root: Path) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return {"assets": {}}
    try:
        manifest: dict[str, Any] = json.loads(manifest_path.read_bytes())
    except (OSError, json.JSONDecodeError):
        return {"assets": {}}
    return manifest if isinstance(manifest, dict) else {"assets": {}}


def asset_paths(asset_root: str | Path) -> tuple[str, ...]:
    """The concrete asset routes the manifest declares (empty manifest → no routes)."""
    return tuple(
        f"{ASSET_PREFIX}{name}" for name in _manifest_at(Path(asset_root)).get("assets", {})
    )


def asset(request: Any, **_kwargs: Any) -> Any:
    """GET /workbench/assets/{name}: manifest-listed files only, realpath-contained."""
    name = request.path_info[len(ASSET_PREFIX) :]
    root = Path(settings.ENARGEIA_ASSET_ROOT)
    manifest = _manifest_at(root).get("assets", {})
    entry = manifest.get(name)
    root = Path(settings.ENARGEIA_ASSET_ROOT).resolve()
    if entry is None:
        return problem_response(problem("absent", f"asset {name} is not declared"))
    root = root.resolve()
    try:
        target = (root / entry["path"]).resolve()
    except (OSError, TypeError, KeyError):
        return problem_response(problem("absent", f"asset {name} is not declared"))
    if root not in target.parents and target != root:
        return problem_response(problem("absent", f"asset {name} is not declared"))
    if not target.is_file():
        return problem_response(problem("absent", f"asset {name} is not present"))
    return HttpResponse(
        target.read_bytes(),
        content_type=entry.get("content_type", "application/octet-stream"),
    )


__all__ = [
    "asset",
    "asset_paths",
    "bootstrap",
    "capabilities",
    "capability",
    "dispatch_binding",
    "engine_dispatch",
    "login_post",
    "logout_post",
    "reauthenticate_post",
    "recover_page",
    "recovery_complete_post",
    "recovery_request_post",
    "shell",
    "signup_post",
    "verify_page",
    "verify_post",
]
