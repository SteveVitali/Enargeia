"""The account pages: sign-up, mailbox verification, sign-in, recovery, reauthentication and
sign-out, each a fixed no-JavaScript form over one account operation (``account_forms``)."""

from __future__ import annotations

from contextlib import suppress
from types import MappingProxyType
from typing import Any, Final
from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from engine.security import SafeFailure, new_identifier

from .. import account_forms
from ..messages import ERRORS, MESSAGES, PASSWORD_ENTRY_ERROR, SAFE_ERRORS, TITLES
from ..runtime import Runtime

# The page template of each account route; each extends the shared ``account.html`` layout.
PAGES: Final = MappingProxyType(
    {
        "/signup": "account/signup.html",
        "/signin": "account/signin.html",
        "/verify": "account/verify.html",
        "/recover": "account/recover.html",
        "/workbench/reauth": "account/reauth.html",
        "/workbench/logout": "account/logout.html",
    }
)


def page(request: HttpRequest, rt: Runtime) -> HttpResponse:
    """The account page of ``request.path_info``: its form, the operation's result after a POST,
    or the form again with a safe error summary."""
    path_info = request.path_info
    values: dict[str, Any] = {"title": TITLES[path_info], "path": path_info}
    if path_info == "/signin":
        destinations = request.GET.getlist("next")
        if destinations:
            values["return_to"] = account_forms.safe_return(
                destinations[0] if len(destinations) == 1 else None
            )
    status = 200
    try:
        if (
            path_info == "/signin"
            and request.method == "GET"
            and account_forms.SESSION in request.session
        ):
            # A fresh neutral sign-in form replaces the lost session.
            with suppress(SafeFailure):
                account_forms.owner(request, rt)
        if path_info.startswith("/workbench/"):
            account_forms.owner(request, rt)
        values["escaped_entry"] = account_forms.escaped_entry(request)
        if request.method == "POST":
            op, result, status = account_forms.act(request, rt)
            values.update(result, message=MESSAGES[op], done=True)
            if op == "createSession":
                values["destination"] = values.get("return_to", "/workbench")
    except SafeFailure as error:
        status = error.status
        if (
            path_info.startswith("/workbench/")
            and status == 401
            and account_forms.SESSION not in request.session
        ):
            values["access_lost"] = True
        code = error.code if error.code in ERRORS else SAFE_ERRORS.get(status, "invalid_request")
        target = "account-form"
        if values.get("access_lost"):
            target = "sign-in-again"
        elif getattr(request, "workbench_account_operation", None) == "completeRecovery":
            target = "password-form"
        if isinstance(error, account_forms.PasswordEntryError):
            target = "account-password"
            values["password_entry_error"] = True
        values.update(
            error=PASSWORD_ENTRY_ERROR if values.get("password_entry_error") else ERRORS[code],
            code=code,
            request_id=new_identifier("req"),
            error_target=target,
        )
    if not values.get("done"):
        values.update(account_forms.form_data(request, rt))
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
    response: HttpResponse = render(request, PAGES[path_info], values, status=status)
    return response
