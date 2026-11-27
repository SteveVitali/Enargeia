"""CODEORG12A differential: drive one workbench tree through Django test clients.

Run once per tree with that tree first on ``sys.path`` (``PYTHONPATH=<tree>``) and
``PYTHONHASHSEED=0``; the argument names the tree's modules (``base`` = ``engine.admin.admin01a1``
at 248e4345, ``head`` = ``engine.workbench``). Randomness (``os.urandom``, the ``random`` module's
system source) and the clocks (``time.time``, ``django.utils.timezone.now`` and the runtime clock)
are fixed, so two trees that make the same draws in the same order produce byte-identical
exchanges. It prints one JSON document: every request (route x method x authentication state,
CSRF/Origin/Fetch-Metadata/engine-key/host/multi-process variants, the account flows with their
error states, the registration release matrix incl. buffered and streamed release points) with
its status, headers and body, plus the rendered templates. Compare two outputs with ``cmp``.
"""

import json
import os
import random
import sys
import time
from datetime import UTC, datetime
from urllib.parse import urlencode

TREE = sys.argv[1]
NAMES = {
    "base": {
        "settings": "engine.admin.admin01a1.settings",
        "registration": "engine.admin.admin01a1.reader",
        "runtime": "engine.admin.admin01a1.runtime",
        "catalog": "engine.admin.admin01a1.catalog",
        "operations": "engine.admin.admin01a1.account_contract",
        "server": "tests.engine.admin.admin01a1.browser_fixture",
    },
    "head": {
        "settings": "engine.workbench.settings",
        "registration": "engine.workbench.registration",
        "runtime": "engine.workbench.runtime",
        "catalog": "engine.workbench.capability_catalog",
        "operations": "engine.workbench.account_operations",
        "server": "tests.support.workbench_server",
    },
}[TREE]

_stream = random.Random(20261127)


def _urandom(n: int) -> bytes:
    return _stream.randbytes(n)


os.urandom = _urandom
random._urandom = _urandom  # SystemRandom (and so ``secrets``) draws from here
FIXED = 1_800_000_000.0
time.time = lambda: FIXED
T0 = datetime.fromtimestamp(FIXED, UTC)

os.environ["DJANGO_SETTINGS_MODULE"] = NAMES["settings"]
os.environ["ENARGEIA_WORKBENCH_PORT"] = "8000"
import importlib  # noqa: E402

import django  # noqa: E402
from django.utils import timezone  # noqa: E402

timezone.now = lambda: T0
django.setup()
from dataclasses import replace  # noqa: E402

from django.template.loader import render_to_string  # noqa: E402
from django.test import Client  # noqa: E402

import engine  # noqa: E402

registration = importlib.import_module(NAMES["registration"])
runtime_module = importlib.import_module(NAMES["runtime"])
server = importlib.import_module(NAMES["server"])
catalog = importlib.import_module(NAMES["catalog"]).catalog
operations = importlib.import_module(NAMES["operations"]).account_operations

RT = runtime_module.runtime()
RT.now = lambda: T0
ORIGIN = "http://localhost:8000"
MAILBOX = "owner@example.invalid"
PASSWORD = "fixture-only owner password"
NEW = "fixture-only holder password"
out: dict[str, object] = {"engine": os.path.relpath(engine.__file__, sys.argv[2])}
log: list[dict[str, object]] = []


def client(remote: str = "127.0.0.1") -> Client:
    """A browser-like client; a distinct ``remote`` address has its own sign-in rate window."""
    return Client(
        enforce_csrf_checks=True,
        HTTP_HOST="localhost:8000",
        REMOTE_ADDR=remote,
        **{"wsgi.multiprocess": False},
    )


def record(label: str, response) -> object:
    entry: dict[str, object] = {
        "label": label,
        "status": response.status_code,
        "headers": sorted((k, v) for k, v in response.items()),
        "cookies": sorted((k, m.OutputString()) for k, m in response.cookies.items()),
    }
    if response.streaming:
        entry["chunks"] = [c.decode("utf-8", "replace") for c in response.streaming_content]
    else:
        entry["body"] = response.content.decode("utf-8", "replace")
    log.append(entry)
    return response


def csrf(c: Client, path: str = "/signin") -> str:
    body = c.get(path).content.decode()
    return body.split('name="csrf-token" content="', 1)[1].split('"', 1)[0]


def form_fields(c: Client, path: str, index: int = 0) -> dict[str, str]:
    """The hidden and prefilled fields of the ``index``th form of ``path``."""
    from html.parser import HTMLParser

    class Parse(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.forms: list[dict[str, str]] = []

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "form":
                self.forms.append({})
            elif tag == "input" and self.forms and a.get("type") == "hidden":
                self.forms[-1][a["name"]] = a.get("value") or ""

    p = Parse()
    p.feed(record(f"form {path}", c.get(path)).content.decode())
    return p.forms[index] if index < len(p.forms) else {}


def post(c: Client, label: str, path: str, fields: dict[str, str], **headers: str):
    return record(
        label,
        c.post(
            path,
            urlencode(fields),
            content_type="application/x-www-form-urlencoded",
            HTTP_ORIGIN=headers.pop("origin", ORIGIN),
            **headers,
        ),
    )


def delivery_code() -> str:
    return RT.deliveries[-1].code


# --- anonymous: every route x method, then transport variants --------------------------------
routes = sorted(
    {
        path
        for path, _ in importlib.import_module(
            NAMES["settings"].rsplit(".", 1)[0] + ".routes"
        ).BINDINGS
    }
)
extra = [
    "/",
    "/workbench/",
    "/workbench/nope",
    "/signup/",
    "/admin",
    "/workbench/assets/missing.js",
]
anon = client()
for path in routes + extra:
    for method in ("get", "post", "put", "delete", "head", "options", "patch"):
        record(f"anon {method} {path}", getattr(anon, method)(path))
token = csrf(anon)
for name, headers in {
    "cross-origin": {"HTTP_ORIGIN": "http://evil.example", "HTTP_X_CSRF_TOKEN": token},
    "same-origin": {"HTTP_ORIGIN": ORIGIN, "HTTP_X_CSRF_TOKEN": token},
    "cross-site-fetch": {
        "HTTP_ORIGIN": ORIGIN,
        "HTTP_SEC_FETCH_SITE": "cross-site",
        "HTTP_X_CSRF_TOKEN": token,
    },
    "no-token": {"HTTP_ORIGIN": ORIGIN},
    "engine-key": {
        "HTTP_ORIGIN": ORIGIN,
        "HTTP_X_CSRF_TOKEN": token,
        "HTTP_X_ENARGEIA_ENGINE_KEY": "k",
    },
    "bad-host": {"HTTP_HOST": "evil.example:8000"},
    "multiprocess": {"wsgi.multiprocess": True},
    "referer-only": {"HTTP_REFERER": ORIGIN + "/workbench", "HTTP_X_CSRF_TOKEN": token},
}.items():
    record(f"anon registration {name}", anon.get("/workbench/registration", **headers))
    record(f"anon workbench {name}", anon.get("/workbench", **headers))
    record(f"anon signin-get {name}", anon.get("/signin", **headers))
    fields = form_fields(anon, "/signin")
    record(
        f"anon signin-post {name}",
        anon.post(
            "/signin",
            urlencode({**fields, "email": "probe@example.invalid", "password": PASSWORD}),
            content_type="application/x-www-form-urlencoded",
            **{"HTTP_ORIGIN": ORIGIN, **headers},
        ),
    )
for query in (
    "?entry=escaped",
    "?entry=other",
    "?entry=escaped&entry=escaped",
    "?next=/workbench/knowledge",
    "?next=https://evil.example",
    "?next=/workbench&next=/workbench/catalog",
    "?entry=escaped&next=/workbench/meaning",
):
    for path in ("/signup", "/signin", "/recover", "/verify"):
        record(f"anon get {path}{query}", anon.get(path + query))

# --- account flow with every page state ------------------------------------------------------
c = client()
f = form_fields(c, "/signup")
post(c, "signup bad email", "/signup", {**f, "email": "not-an-email", "password": PASSWORD})
post(
    c,
    "signup bad terms",
    "/signup",
    {
        **form_fields(c, "/signup"),
        "email": MAILBOX,
        "password": PASSWORD,
        "privacy_terms_ref": "{}",
    },
)
post(
    c,
    "signup extra field",
    "/signup",
    {**form_fields(c, "/signup"), "email": MAILBOX, "password": PASSWORD, "x": "1"},
)
record("signup multipart", c.post("/signup", {"email": MAILBOX}, HTTP_ORIGIN=ORIGIN))
post(
    c,
    "signup escaped bad json",
    "/signup?entry=escaped",
    {**form_fields(c, "/signup?entry=escaped"), "email": MAILBOX, "password_json": "not json"},
)
post(
    c, "signup ok", "/signup", {**form_fields(c, "/signup"), "email": MAILBOX, "password": PASSWORD}
)
post(c, "verify bad", "/verify", {**form_fields(c, "/verify"), "token": "x" * 40})
post(c, "verify ok", "/verify", {**form_fields(c, "/verify"), "token": delivery_code()})
post(c, "recover request", "/recover", {**form_fields(c, "/recover"), "email": MAILBOX})
post(
    c,
    "recover complete bad",
    "/recover",
    {**form_fields(c, "/recover", 1), "token": "y" * 40, "new_password": PASSWORD},
)
post(
    c,
    "recover complete ok",
    "/recover",
    {**form_fields(c, "/recover", 1), "token": delivery_code(), "new_password": PASSWORD},
)
post(
    c,
    "signin wrong",
    "/signin",
    {**form_fields(c, "/signin"), "email": MAILBOX, "password": "wrong password for fixture"},
)
post(
    c,
    "signin otp",
    "/signin",
    {**form_fields(c, "/signin"), "email": MAILBOX, "password": PASSWORD, "otp": "123456"},
)
post(
    c,
    "signin ok",
    "/signin?next=/workbench/knowledge",
    {**form_fields(c, "/signin?next=/workbench/knowledge"), "email": MAILBOX, "password": PASSWORD},
)
for path in routes + extra:
    record(f"owner get {path}", c.get(path))
token = csrf(c, "/workbench")
H = {"HTTP_ORIGIN": ORIGIN, "HTTP_X_CSRF_TOKEN": token}
record("owner registration no provider", c.get("/workbench/registration", **H))
record(
    "owner registration engine key",
    c.get("/workbench/registration", HTTP_X_ENARGEIA_ENGINE_KEY="k", **H),
)
record(
    "owner registration cross-site",
    c.get("/workbench/registration", HTTP_SEC_FETCH_SITE="cross-site", **H),
)
grant = RT.identity.login(MAILBOX, PASSWORD, T0, "fixture")
RT.identity.logout(grant.secret, T0)
RT.identity.control = server.Control()
RT.provider = server.Provider(grant.metadata)
record("owner registration buffered", c.get("/workbench/registration", **H))
for name in ("knowledge", "catalog"):
    record(f"owner module {name} with provider", c.get(f"/workbench/{name}"))
limits = registration.LIMITS
registration.LIMITS = replace(limits, release_chunk_bytes=64)
record("owner registration streamed", c.get("/workbench/registration", **H))
streamed = c.get("/workbench/registration", **H)
parts = iter(streamed.streaming_content)
first = next(parts)
RT.provider.allow_registration = False
log.append(
    {
        "label": "owner registration revoked mid-stream",
        "status": streamed.status_code,
        "chunks": [first.decode(), *(p.decode() for p in parts)],
    }
)
RT.provider.allow_registration = True
registration.LIMITS = limits
RT.provider.show_capabilities = False
record("owner registration hidden capabilities", c.get("/workbench/registration", **H))
RT.provider.show_capabilities = True
RT.provider.allow_registration = False
record("owner registration denied", c.get("/workbench/registration", **H))
RT.provider.allow_registration = True
RT.provider.expired = True
record("owner registration expired", c.get("/workbench/registration", **H))
RT.provider.expired = False
control = RT.identity.control
RT.identity.control = object()
record("owner registration no control", c.get("/workbench/registration", **H))
RT.identity.control = control
for query in ("", "?entry=escaped", "?entry=bad"):
    record(f"owner reauth get{query}", c.get("/workbench/reauth" + query))
post(
    c,
    "owner reauth wrong",
    "/workbench/reauth",
    {**form_fields(c, "/workbench/reauth"), "password": "wrong password for fixture"},
)
post(
    c,
    "owner reauth ok",
    "/workbench/reauth",
    {**form_fields(c, "/workbench/reauth"), "password": PASSWORD},
)
post(
    c,
    "owner reauth escaped",
    "/workbench/reauth?entry=escaped",
    {**form_fields(c, "/workbench/reauth?entry=escaped"), "password_json": json.dumps(PASSWORD)},
)
post(
    c,
    "owner signup while signed in",
    "/signup",
    {**form_fields(c, "/signup"), "email": "x@example.invalid", "password": PASSWORD},
)
record("owner signin get with session", c.get("/signin"))
c2 = client("127.0.0.2")
post(
    c2,
    "second signin ok",
    "/signin",
    {**form_fields(c2, "/signin"), "email": MAILBOX, "password": PASSWORD},
)
post(c2, "logout ok", "/workbench/logout", {**form_fields(c2, "/workbench/logout")})
record("after logout workbench", c2.get("/workbench"))
record(
    "after logout registration",
    c2.get("/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=csrf(c2)),
)
record("after logout reauth", c2.get("/workbench/reauth"))
# A session revoked elsewhere: the reauth POST reports lost access.
c3 = client("127.0.0.3")
post(
    c3,
    "third signin ok",
    "/signin",
    {**form_fields(c3, "/signin"), "email": MAILBOX, "password": PASSWORD},
)
fields = form_fields(c3, "/workbench/reauth")
if "workbench_credential" in c3.session:
    RT.identity.logout(c3.session["workbench_credential"], T0)
post(c3, "reauth after revocation", "/workbench/reauth", {**fields, "password": PASSWORD})
RT.terms = None
record("signup without terms", client().get("/signup"))
RT.terms = runtime_module.FIXTURE_TERMS
# --- templates and pinned documents ------------------------------------------------------------
out["render_ack"] = render_to_string(
    "account.html", {"done": True, "request_id": "req_A", "generation": 3}
)
out["catalog"] = {
    stage: [
        catalog(stage).version,
        catalog(stage).manifest(),
        catalog(stage).http_metadata(),
        catalog(stage).guard_definitions(),
        catalog(stage).study_enforcement(),
        catalog(stage).kind_permissions(),
        catalog(stage).bootstrap(),
        {
            k: [
                catalog(stage).operation(k).binding(),
                catalog(stage).operation(k).http(),
                catalog(stage).operation(k).handler,
            ]
            for k in catalog(stage).operation_ids
        },
    ]
    for stage in ("original", "O207", "O208")
}
out["account_operations"] = {k: repr(v) for k, v in operations().items()}
out["exchanges"] = log
print(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=False))
