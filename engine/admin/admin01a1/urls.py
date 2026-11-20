"""Same-origin isolated workbench. Each route resolves to its own fixed callable."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import path, resolve

from engine.foundation.fund03.identity import SafeFailure
from engine.foundation.fund03.opaque import new_identifier

from . import accounts
from .catalog import catalog
from .reader import ReadFailure, read_registration
from .routes import ACCOUNT, BINDINGS, MODULES
from .runtime import runtime

ASSETS = Path(__file__).resolve().parents[3] / "frontend/dist"
TITLES = {
    "/signup": "Create your account",
    "/signin": "Sign in",
    "/verify": "Verify your mailbox",
    "/recover": "Set or reset your password",
    "/workbench/reauth": "Confirm your password",
    "/workbench/logout": "Sign out",
}
MESSAGES = {
    "requestSignup": "If this address can be used, the fixture inbox has the next steps.",
    "verifyMailbox": "Mailbox verified. Request a separate password-setting code, then sign in.",
    "requestRecovery": "If this address can be used, the fixture inbox has the next steps.",
    "completeRecovery": "Password set. Sign in with the password you chose.",
    "createSession": "Signed in.",
    "reauthenticate": "Password confirmed.",
    "endSession": "Signed out.",
}
ERRORS = {
    "invalid_request": "Check the form fields and try again.",
    "authentication_failed": (
        "We could not sign you in. Check your details or use account recovery."
    ),
    "proof_required": "This request cannot be completed. Request a new code or sign in.",
    "expired": "This link cannot be used. Request a new link or sign in.",
    "already_processed": "This request was already processed. Check your account status.",
    "stale_generation": "Your account changed. Sign in again.",
    "rate_limited": "Too many attempts. Wait before trying again.",
    "current_authority_unavailable": "Current authority is unavailable. Try again later.",
}
SAFE_ERRORS = {
    400: "invalid_request",
    401: "authentication_failed",
    403: "proof_required",
    409: "already_processed",
    410: "expired",
    429: "rate_limited",
    503: "current_authority_unavailable",
}


def _problem(code: str, status: int) -> Any:
    return JsonResponse(
        {
            "type": "urn:enargeia:engine:error",
            "status": status,
            "code": code,
            "detail": "The requested workbench read is unavailable.",
            "request_id": new_identifier("req"),
            "operation_id": "arch_c01_4",
            "retryable": False,
            "next_operation_ids": [],
            "field_errors": [],
        },
        status=status,
        content_type="application/problem+json",
    )


def _account(request: Any) -> Any:
    rt = runtime()
    path_info = request.path_info
    values: dict[str, Any] = {"title": TITLES[path_info], "path": path_info}
    if path_info == "/signin":
        destinations = request.GET.getlist("next")
        if destinations:
            values["return_to"] = accounts.safe_return(
                destinations[0] if len(destinations) == 1 else None
            )
    status = 200
    try:
        if (
            path_info == "/signin"
            and request.method == "GET"
            and accounts.SESSION in request.session
        ):
            # A fresh neutral sign-in form replaces the lost session.
            with suppress(SafeFailure):
                accounts.owner(request, rt)
        if path_info.startswith("/workbench/"):
            accounts.owner(request, rt)
        values["escaped_entry"] = accounts.escaped_entry(request)
        if request.method == "POST":
            op, result, status = accounts.act(request, rt)
            values.update(result, message=MESSAGES[op], done=True)
            if op == "createSession":
                values["destination"] = values.get("return_to", "/workbench")
    except SafeFailure as error:
        status = error.status
        if (
            path_info.startswith("/workbench/")
            and status == 401
            and accounts.SESSION not in request.session
        ):
            values["access_lost"] = True
        code = error.code if error.code in ERRORS else SAFE_ERRORS.get(status, "invalid_request")
        target = "account-form"
        if values.get("access_lost"):
            target = "sign-in-again"
        elif getattr(request, "workbench_account_operation", None) == "completeRecovery":
            target = "password-form"
        if isinstance(error, accounts.PasswordEntryError):
            target = "account-password"
            values["password_entry_error"] = True
        values.update(
            error=(
                "Check the quoted password and its escapes, then enter it again."
                if values.get("password_entry_error")
                else ERRORS[code]
            ),
            code=code,
            request_id=new_identifier("req"),
            error_target=target,
        )
    if not values.get("done"):
        values.update(accounts.form_data(request, rt))
        navigation = {"next": values["return_to"]} if "return_to" in values else {}
        ordinary = path_info + ("?" + urlencode(navigation) if navigation else "")
        escaped = path_info + "?" + urlencode({**navigation, "entry": "escaped"})
        values["password_action"] = escaped if values.get("escaped_entry") else ordinary
        values["entry_switch"] = ordinary if values.get("escaped_entry") else escaped
    if (
        request.method == "POST"
        and values.get("error")
        and request.content_type == "application/x-www-form-urlencoded"
    ):
        # Preserve nonsecret input and original retry identity only on this no-store form.
        email = request.POST.getlist("email")
        if len(email) == 1 and len(email[0]) <= 254:
            values["entered_email"] = email[0]
        keys = request.POST.getlist("request_key")
        if len(keys) == 1 and 16 <= len(keys[0]) <= 128:
            values["request_key"] = keys[0]
    return render(request, "account.html", values, status=status)


def _view(route: str) -> Callable[[Any], Any]:
    def bound(request: Any) -> Any:
        actual = BINDINGS.get((request.path_info, request.method))
        if (
            request.path_info != route
            or actual is None
            or getattr(request, "enargeia_route", None) is not actual.route
            or resolve(request.path_info).func is not bound
        ):
            return _problem("method_not_allowed", 405)
        request.get_host()  # Django's configured host allowlist applies even to direct navigation.
        if request.META.get("wsgi.multiprocess", False):
            return _problem("dependency_unavailable", 503)
        if "HTTP_X_ENARGEIA_ENGINE_KEY" in request.META:
            if route == "/workbench/registration":
                return _problem("forbidden", 403)
            return JsonResponse({"code": "ambiguous_authentication"}, status=400)
        if route in ACCOUNT:
            return _account(request)
        if route.startswith("/workbench/assets/"):
            file = ASSETS / route.rsplit("/", 1)[1]
            if not file.is_file():
                return HttpResponse(
                    "Workbench assets have not been built.", status=503, content_type="text/plain"
                )
            mime = "text/css" if file.suffix == ".css" else "text/javascript"
            return FileResponse(file.open("rb"), content_type=mime)
        rt = runtime()
        try:
            context = accounts.owner(request, rt)
        except SafeFailure:
            if route == "/workbench/registration":
                return _problem("unauthenticated", 401)
            return redirect("/signin?next=" + route)
        if route == "/workbench/registration":
            try:
                return read_registration(
                    rt.identity,
                    context,
                    rt.realm,
                    rt.provider,
                    rt.now,
                    lambda: (rt.identity, rt.realm, rt.provider),
                ).response()
            except ReadFailure as error:
                return _problem(error.code, error.status)
        registration = catalog()
        module = route.rsplit("/", 1)[-1]
        return render(
            request,
            "workbench.html",
            {
                "title": MODULES.get(module, "Engineering workbench"),
                "modules": MODULES,
                "module": module,
                "realm": rt.realm,
                "scope": context.principal_scope_ref,
                "catalog_stage": registration.stage,
                "catalog_version": registration.version,
                "control_missing": rt.provider is None,
            },
        )

    return bound


urlpatterns = [
    path(route[1:], _view(route)) for route in dict.fromkeys(route for route, _ in BINDINGS)
]
