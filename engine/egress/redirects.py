"""Redirects and browser or renderer subrequests (G3 section 6).

A redirect is never followed automatically. ``redirect_decision`` admits hop ``n`` only when
the plan lists at least ``n`` exact hops (none by default, so hop 1 is refused before the
``Location`` is even read), and then revalidates the target completely: the URL through the
same character and parser rules, exact hop scheme, host, port and path, then a fresh resolution
and pin of the hop host. ``Authorization``, ``Cookie`` and ``Proxy-Authorization`` never cross
an origin, and TLS is never downgraded (a hop is ``https`` only).

``authorize_subrequest`` applies the plan URL check and a fresh pin to each subrequest a
browser or renderer asks for, recording every decision in a ``SubrequestLog``: a denied
subrequest makes the result partial; it is never silently skipped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from .connection import without_credentials
from .plans import EgressPlan
from .refusals import EgressRefusal, RedirectRefused
from .resolution import PinnedPeer, Resolver, pin_url, resolve_and_pin
from .urls import CheckedUrl, check_hop

REDIRECT_STATUSES: Final = frozenset({301, 302, 303, 307, 308})


@dataclass(frozen=True, slots=True)
class ResponseHead:
    """A response's status and headers, in order, as the client received them."""

    status: int
    headers: tuple[tuple[str, str], ...] = ()

    def values(self, name: str) -> list[str]:
        wanted = name.lower()
        return [value for key, value in self.headers if key.lower() == wanted]


@dataclass(frozen=True, slots=True)
class FollowRedirect:
    """An admitted, revalidated redirect: the checked target, its fresh pin and the headers the
    next request may carry (credentials removed when the origin changes)."""

    target: CheckedUrl
    peer: PinnedPeer
    headers: tuple[tuple[str, str], ...]
    hop: int


def redirect_decision(
    plan: EgressPlan,
    response: ResponseHead,
    hop: int,
    resolver: Resolver,
    *,
    current: CheckedUrl,
    headers: tuple[tuple[str, str], ...] = (),
) -> FollowRedirect:
    """Whether the redirect ``response`` to the request for ``current`` may be followed as
    hop number ``hop`` (1-based), and how (module docstring). Refusals raise."""
    if response.status not in REDIRECT_STATUSES:
        raise RedirectRefused("not_a_redirect", f"status {response.status}")
    if type(hop) is not int or not 1 <= hop <= plan.effective.redirects:
        raise RedirectRefused(
            "redirect_not_admitted", f"hop {hop}; the plan admits {plan.effective.redirects}"
        )
    locations = response.values("location")
    if len(locations) != 1:
        raise RedirectRefused("ambiguous_location", f"{len(locations)} Location headers")
    target = check_hop(plan, locations[0], hop)
    peer = resolve_and_pin(plan, resolver, target)
    same_origin = (target.host, target.port) == (current.host, current.port)
    forwarded = headers if same_origin else without_credentials(headers)
    return FollowRedirect(target, peer, forwarded, hop)


@dataclass
class SubrequestLog:
    """Every subrequest decision of one browser or renderer result, in order."""

    allowed: list[tuple[str, PinnedPeer]] = field(default_factory=list)
    denied: list[tuple[str, str]] = field(default_factory=list)

    @property
    def partial(self) -> bool:
        """True when any subrequest was denied: the result is incomplete, never complete."""
        return bool(self.denied)


def authorize_subrequest(
    plan: EgressPlan, url: object, resolver: Resolver, log: SubrequestLog
) -> PinnedPeer | None:
    """Check and pin one subrequest; record the decision in ``log``. ``None`` when denied."""
    try:
        peer = pin_url(plan, url, resolver)
    except EgressRefusal as refusal:
        log.denied.append((str(url), refusal.code))
        return None
    log.allowed.append((str(url), peer))
    return peer


__all__ = [
    "REDIRECT_STATUSES",
    "FollowRedirect",
    "ResponseHead",
    "SubrequestLog",
    "authorize_subrequest",
    "redirect_decision",
]
