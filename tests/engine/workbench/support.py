"""Shared values and builders of the workbench tests: the synthetic owner, the form transport, and
the fixture witness and provider behind the mounted registration read.

The account forms are driven through real Django transport: ``form`` reads a served form's
fields, ``post`` submits them as ``application/x-www-form-urlencoded`` with the workbench origin,
and ``active`` signs the synthetic owner in. ``ControlWitness`` and ``ScopedProvider`` are the
current-control witness and registration provider the ``registration_reader`` fixture installs;
``unavailable_snapshot`` replaces the identity snapshot lookup with an unreadable or failing one.
Conftest files declare fixtures only; tests import these names from here (conventions rule 23).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urlencode

from engine.security import CurrentAuthority
from engine.workbench.capability_catalog import catalog
from engine.workbench.registration import Evidence, Subject

ORIGIN = "http://localhost:8000"
# One synthetic credential clock for the process, a minute in the past so that Django's own
# session expiry (which reads the real clock) treats every credential issued at it as fresh.
T0 = datetime.now(UTC) - timedelta(minutes=1)
MAILBOX = "owner@example.invalid"
PASSWORD = "fixture-only owner password"
NEW = "fixture-only holder password"


class Fields(HTMLParser):
    """The input fields of each form of a served page, and its CSRF meta token."""

    def __init__(self, body):
        super().__init__()
        self.forms = []
        self.csrf = None
        self.feed(body.decode())

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "form":
            self.forms.append({})
        if tag == "input":
            self.forms[-1][attrs["name"]] = attrs.get("value", "")
        if tag == "meta" and attrs.get("name") == "csrf-token":
            self.csrf = attrs["content"]


def post(client, path, fields, **headers):
    """Submit ``fields`` as a urlencoded form POST from the workbench origin."""
    opts = {"HTTP_ORIGIN": ORIGIN, **headers}
    return client.post(
        path,
        urlencode(fields, doseq=True),
        content_type="application/x-www-form-urlencoded",
        **opts,
    )


def form(client, path, index=0):
    """The fields of form ``index`` on the page served at ``path``."""
    response = client.get(path)
    assert response.status_code == 200
    return Fields(response.content).forms[index]


def active(rt, client):
    """Create the verified synthetic owner and sign ``client`` in; returns its identifiers."""
    proof = rt.identity.begin_signup(MAILBOX, T0, "local")
    ids = rt.identity.verify_mailbox(proof.code, PASSWORD, "restricted", T0)
    data = form(client, "/signin")
    res = post(client, "/signin", {**data, "email": MAILBOX, "password": PASSWORD})
    assert res.status_code == 200
    return ids


class ControlWitness:
    """Fixture current-control witness answering ``allowed`` (any value, to test malformed ones)."""

    def __init__(self, allowed=True):
        self.allowed = allowed

    def available(self, tenant_id, now):
        return self.allowed


class ScopedProvider:
    """Fixture registration provider: answers ``scope`` (then ``second`` from the second call when
    set), shows ARCH-C01, records its metadata visits and serves per-operation subjects."""

    def __init__(self, scope):
        self.scope = scope
        self.second = None
        self.calls = 0
        self.visits = []
        self.subjects = {}
        self.proof = Evidence(
            capability_id="ARCH-C01",
            stage="O208",
            version=catalog().version,
            designed=True,
            implemented=False,
            bound=None,
            fixture_tested=True,
            runtime_verified=None,
            quality_demonstrated=None,
        )

    def current(self, context, realm, now):
        self.calls += 1
        return self.second if self.calls > 1 and self.second else self.scope

    def visible_capabilities(self, scope):
        self.visits.append("list")
        return frozenset({"ARCH-C01"})

    def subject(self, scope, key):
        return self.subjects.get(key, Subject())

    def evidence(self, scope, cap):
        return self.proof


class TextSubclass(str):
    """A ``str`` subclass: a value of the right shape but not the exact declared type."""


def unavailable_snapshot(signal):
    """An identity snapshot lookup that times out, loses its connection, or answers unreadable
    with ``signal`` as the credential state."""

    def lookup(_context):
        if signal == "timeout":
            raise TimeoutError("snapshot unavailable")
        if signal == "connection":
            raise ConnectionError("snapshot unavailable")
        return CurrentAuthority(readable=False, credential_state=signal)

    return lookup
