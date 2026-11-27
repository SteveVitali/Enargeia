"""User-visible copy describes the capability in domain words, never a build ticket.

The shell page says what is missing when no current-control service is connected, and no
rendered page or state carries a ticket identifier (conventions rule 31; finding APP-19). The
token is the one the module-name rule uses (``tests.support.ticket_ids.TICKET_TOKEN``).
"""

from __future__ import annotations

import pytest
from django.template.loader import render_to_string

from engine.workbench import account_forms, messages, routes
from tests.engine.workbench.support import MAILBOX, PASSWORD, T0, form, post
from tests.support.ticket_ids import TICKET_TOKEN

CONTROL_MISSING = "Current control is unavailable: the current-control service is not connected."
PUBLIC_PAGES = ["/signup", "/signin", "/verify", "/recover"]
SIGNED_IN_FORMS = ["/workbench/reauth", "/workbench/logout"]


def ticket_ids(page: str | bytes) -> list[str]:
    text = page.decode() if isinstance(page, bytes) else page
    return [match.group(0) for match in TICKET_TOKEN.finditer(text)]


def shell(**values: object) -> str:
    context = {"title": "Engineering workbench", "modules": routes.MODULES, **values}
    return render_to_string("workbench.html", context)


def test_the_shell_names_the_missing_current_control_service(workbench_mount):
    """Without a connected current-control service the shell says so in domain words."""
    page = shell(control_missing=True)
    assert CONTROL_MISSING in page
    assert ticket_ids(page) == []
    connected = shell(control_missing=False)
    assert CONTROL_MISSING not in connected
    assert "Check current access through the workbench reader." in connected
    assert ticket_ids(connected) == []


def test_no_copy_table_or_module_label_carries_a_ticket_identifier():
    """Every title, message, error and module label the views select from is ticket-free."""
    copy = [
        *messages.TITLES.values(),
        *messages.MESSAGES.values(),
        *messages.ERRORS.values(),
        messages.PASSWORD_ENTRY_ERROR,
        *routes.MODULES.values(),
    ]
    assert copy and all(isinstance(text, str) for text in copy)
    assert [text for text in copy if ticket_ids(text)] == []


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_no_account_page_carries_a_ticket_identifier(workbench_mount, workbench_client, path):
    """Each public account page, as served, is free of build-plan ticket identifiers."""
    response = workbench_client.get(path)
    assert response.status_code == 200
    assert ticket_ids(response.content) == []


def test_no_signed_in_page_or_state_carries_a_ticket_identifier(workbench_mount, workbench_client):
    """The signed-in states: every shell module page (real labels, no control service), the
    reauthentication and sign-out forms, the pages after each POST, the failed-password state
    and the lost-session state."""
    workbench_mount.identity.verify_mailbox(
        workbench_mount.identity.begin_signup(MAILBOX, T0, "local").code, PASSWORD, "restricted", T0
    )
    signin = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    signed_in = post(workbench_client, "/signin", signin)
    assert signed_in.status_code == 200
    served: dict[str, bytes] = {"signin done": signed_in.content}
    for module in routes.MODULES:
        response = workbench_client.get(f"/workbench/{module}")
        assert response.status_code == 200
        assert routes.MODULES[module].replace("&", "&amp;").encode() in response.content
        served[module] = response.content
    assert CONTROL_MISSING.encode() in served["catalog"]
    for path in SIGNED_IN_FORMS:
        response = workbench_client.get(path)
        assert response.status_code == 200
        served[path] = response.content
    wrong = post(
        workbench_client,
        "/workbench/reauth",
        {**form(workbench_client, "/workbench/reauth"), "password": "x"},
    )
    assert wrong.status_code == 401
    served["reauth refused"] = wrong.content
    confirmed = post(
        workbench_client,
        "/workbench/reauth",
        {**form(workbench_client, "/workbench/reauth"), "password": PASSWORD},
    )
    assert confirmed.status_code == 200 and messages.MESSAGES["reauthenticate"].encode() in (
        confirmed.content
    )
    served["reauth done"] = confirmed.content
    out = post(workbench_client, "/workbench/logout", form(workbench_client, "/workbench/logout"))
    assert out.status_code == 200 and messages.MESSAGES["endSession"].encode() in out.content
    served["logout done"] = out.content
    signin = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    assert post(workbench_client, "/signin", signin).status_code == 200
    fields = form(workbench_client, "/workbench/reauth")
    workbench_mount.identity.logout(workbench_client.session[account_forms.SESSION], T0)
    lost = post(workbench_client, "/workbench/reauth", {**fields, "password": PASSWORD})
    assert lost.status_code == 401 and b'id="sign-in-again"' in lost.content
    served["session lost"] = lost.content
    assert {name: ticket_ids(page) for name, page in served.items() if ticket_ids(page)} == {}


def test_no_public_page_after_a_post_carries_a_ticket_identifier(workbench_mount, workbench_client):
    """The public pages after a POST: the signup acknowledgement and the failed sign-in."""
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    signup = post(workbench_client, "/signup", fields)
    assert signup.status_code == 202
    assert messages.MESSAGES["requestSignup"].encode() in signup.content
    refused = post(
        workbench_client,
        "/signin",
        {**form(workbench_client, "/signin"), "email": MAILBOX, "password": "x" * 16},
    )
    assert refused.status_code == 401
    pages = {"signup": signup.content, "signin refused": refused.content}
    assert {name: ticket_ids(page) for name, page in pages.items() if ticket_ids(page)} == {}


def test_the_ticket_pattern_finds_the_former_copy():
    """Removal-sensitive control: the pattern matches the copy this page used to show."""
    assert ticket_ids("Current control is unavailable until OPS01.")
    assert ticket_ids("Common inspection panels are unavailable until ADMIN01A2.")
    # a prefix the former eleven-prefix pattern of this module missed
    assert ticket_ids("Source runs are unavailable until RUNTIME02.")
    assert ticket_ids(CONTROL_MISSING) == []
