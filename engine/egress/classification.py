"""Response classification: the bounded decision for one response (G3 section 6, G3-SEC-07).

``classify_response`` returns exactly one decision:

* ``StopAct`` for 401, 403, an authentication challenge header, or a login, challenge or captcha
  body, whatever the status. The act stops: no retry, no alternate host, profile or route.
  Alternate hosts the response suggests (``Location``, ``Content-Location``, ``Link``,
  ``Alt-Svc``, ``Refresh`` or URLs in the body that are not the plan host) are ignored and
  recorded, never followed.
* ``RetryAfter(seconds)`` for 429 with a valid delta-seconds ``Retry-After`` no longer than the
  plan admits, only while ``retries_left > 0``; a longer wait is a failure, never an earlier
  retry, and an HTTP-date form is not honoured.
* ``Redirect`` for 301/302/303/307/308 (decided by ``redirect_decision``), ``NotModified`` for
  304 (a conditional revalidation), ``Proceed`` for 2xx.
* ``Failed`` for every other status, with the status as its safe counter. Whether a 5xx is
  retryable is the acquisition owner's policy, not decided here.

Retry and budget accounting stay with the acquisition owner and the job owner; this returns the
decision only. Login and challenge recognition is deliberately broad: a false stop fails closed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from .plans import EgressPlan
from .redirects import REDIRECT_STATUSES

BODY_HEAD_BYTES: Final = 65536
CHALLENGE_MARKERS: Final = (
    b"captcha",
    b"cf-chl",
    b"challenge-platform",
    b"verify you are human",
    b"are you a robot",
    b"unusual traffic",
)
LOGIN_MARKERS: Final = (b'type="password"', b"type='password'", b"sign in", b"log in", b"login")
ALTERNATE_HEADERS: Final = ("location", "content-location", "link", "alt-svc", "refresh")
_URL_HOST: Final = re.compile(rb"(?i)\b(?:https?|wss?|ftp)://([a-z0-9.\-\[\]:]+)")
_ALT_SVC_HOST: Final = re.compile(rb'="([^":]*):[0-9]+"')
_DELTA_SECONDS: Final = re.compile(r"[0-9]{1,9}")


@dataclass(frozen=True, slots=True)
class Proceed:
    status: int


@dataclass(frozen=True, slots=True)
class NotModified:
    status: int = 304


@dataclass(frozen=True, slots=True)
class Redirect:
    status: int


@dataclass(frozen=True, slots=True)
class StopAct:
    """The act stops. ``reason`` names why; ``ignored_alternates`` records suggested hosts."""

    status: int
    reason: str
    ignored_alternates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RetryAfter:
    seconds: int


@dataclass(frozen=True, slots=True)
class Failed:
    status: int
    reason: str
    ignored_alternates: tuple[str, ...] = ()


type ResponseDecision = Proceed | NotModified | Redirect | StopAct | RetryAfter | Failed


def classify_response(
    plan: EgressPlan,
    status: int,
    headers: tuple[tuple[str, str], ...],
    body_head: bytes,
    retries_left: int,
) -> ResponseDecision:
    """The one bounded decision for this response (module docstring)."""
    if type(status) is not int or not 100 <= status <= 599:
        return Failed(0, "invalid_status")
    head = bytes(body_head[:BODY_HEAD_BYTES])
    alternates = _alternates(plan, headers, head)
    if status in (401, 403):
        return StopAct(status, f"status_{status}", alternates)
    challenge = _challenge(headers, head)
    if challenge is not None:
        return StopAct(status, challenge, alternates)
    if 200 <= status <= 299:
        return Proceed(status)
    if status == 304:
        return NotModified()
    if status in REDIRECT_STATUSES:
        return Redirect(status)
    if status == 429:
        return _retry(plan, headers, retries_left, alternates)
    return Failed(status, "status", alternates)


def _retry(
    plan: EgressPlan,
    headers: tuple[tuple[str, str], ...],
    retries_left: int,
    alternates: tuple[str, ...],
) -> ResponseDecision:
    effective = plan.effective
    if type(retries_left) is not int or not 0 < retries_left <= effective.retries:
        return Failed(429, "no_retry_budget", alternates)
    values = [v.strip() for k, v in headers if k.lower() == "retry-after"]
    if len(values) != 1 or not _DELTA_SECONDS.fullmatch(values[0]):
        return Failed(429, "retry_after_invalid", alternates)
    seconds = int(values[0])
    if seconds > effective.retry_after_seconds:
        return Failed(429, "retry_after_beyond_plan", alternates)
    return RetryAfter(seconds)


def _challenge(headers: tuple[tuple[str, str], ...], head: bytes) -> str | None:
    names = {k.lower(): v.lower() for k, v in headers}
    if "www-authenticate" in names or "proxy-authenticate" in names:
        return "authentication_challenge"
    if names.get("cf-mitigated") == "challenge":
        return "challenge"
    folded = head.lower()
    if any(marker in folded for marker in CHALLENGE_MARKERS):
        return "challenge"
    html = names.get("content-type", "").startswith(("text/html", "application/xhtml"))
    if (html or folded.lstrip().startswith(b"<")) and any(m in folded for m in LOGIN_MARKERS):
        return "login"
    return None


def _alternates(
    plan: EgressPlan, headers: tuple[tuple[str, str], ...], head: bytes
) -> tuple[str, ...]:
    found: list[str] = []
    texts = [v.encode("latin-1", "replace") for k, v in headers if k.lower() in ALTERNATE_HEADERS]
    for text in [*texts, head]:
        for match in _URL_HOST.finditer(text):
            found.append(match.group(1).decode("ascii", "replace").lower())
    for k, v in headers:
        if k.lower() == "alt-svc":
            for match in _ALT_SVC_HOST.finditer(v.encode("latin-1", "replace")):
                found.append(match.group(1).decode("ascii", "replace").lower() or plan.host)
    hosts = [h.rsplit(":", 1)[0] if h.count(":") == 1 else h for h in found]
    return tuple(dict.fromkeys(h for h in hosts if h and h != plan.host))


__all__ = [
    "ALTERNATE_HEADERS",
    "BODY_HEAD_BYTES",
    "CHALLENGE_MARKERS",
    "LOGIN_MARKERS",
    "Failed",
    "NotModified",
    "Proceed",
    "Redirect",
    "ResponseDecision",
    "RetryAfter",
    "StopAct",
    "classify_response",
]
