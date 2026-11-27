"""Sign-in navigation belongs to the submitted form, including after an ordinary retry."""

from html.parser import HTMLParser
from urllib.parse import urlencode

import pytest

from .test_mount import MAILBOX, PASSWORD, Fields, post


class SignInPage(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.action = None
        self.continuation = None
        self.fields = Fields(response.content).forms
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "form" and attributes.get("id") == "account-form":
            self.action = attributes["action"]
        if tag == "a" and attributes.get("href", "").startswith("/workbench"):
            self.continuation = attributes["href"]


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (["/workbench/knowledge"], "/workbench/knowledge"),
        (["/workbench/evaluation"], "/workbench/evaluation"),
        (["https://other.invalid/workbench"], "/workbench"),
        (["/workbench/logout"], "/workbench"),
        (["/workbench/access", "/workbench/meaning"], "/workbench"),
    ],
)
def test_originating_form_keeps_safe_destination_across_retry(mount, client, requested, expected):
    now = mount.now()
    proof = mount.identity.begin_signup(MAILBOX, now, "fixture")
    mount.identity.verify_mailbox(proof.code, PASSWORD, "signup", now)
    page = SignInPage(client.get("/signin?" + urlencode({"next": requested}, doseq=True)))
    assert client.get("/signin?next=/workbench/operations").status_code == 200
    assert page.action is not None
    retry = post(client, page.action, {**page.fields[0], "email": MAILBOX, "password": "incorrect"})
    assert retry.status_code == 401
    form = SignInPage(retry)
    assert form.action is not None
    result = post(client, form.action, {**form.fields[0], "email": MAILBOX, "password": PASSWORD})
    assert result.status_code == 200
    assert SignInPage(result).continuation == expected
