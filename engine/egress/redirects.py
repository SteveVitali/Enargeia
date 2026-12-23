"""Redirects and browser or renderer subrequests (G3 section 6).

A redirect is never followed automatically. ``redirect_decision`` admits hop ``n`` only when
the plan lists at least ``n`` exact hops (none by default: ``LIMITS.redirects_initial`` is 0 and
a plan lists hops only under the fixture activation, so hop 1 is refused before the
``Location`` is even read), only as the hop after ``current`` (hop 1 from a plan request, hop
``n + 1`` from hop ``n``'s own target, both re-checked against the plan), and then revalidates
the target completely: the URL through the same character and parser rules, exact hop scheme,
host, port and path, then a fresh resolution and pin of the hop host. A ``Location`` must be
an absolute ``https`` URL: a relative one is refused (``unparseable``), never resolved against
the current URL. Across origins only ``connection.FORWARDED_HEADERS`` are forwarded (never
``Host``, a credential, a cookie or a custom header); on the same origin every header but
``Host`` is, and no value holding a control character, a line or paragraph separator is ever
forwarded. TLS is never downgraded (a hop is ``https`` only).

``RedirectChain`` is how a request follows redirects: it keeps the count itself (each hop of one
planned request is followed once, in order), closes at its first refusal and holds the original
request's headers and origin. Every hop's headers are derived from those original headers, never
from the caller on each hop; "same origin" means the original request's origin; and once any hop
has left it, only ``FORWARDED_HEADERS`` are forwarded for the rest of the chain, so credentials
never come back. ``redirect_decision`` alone cannot know the chain's history: it keeps the
caller's headers only for hop 1 on the current (the original) origin, and forwards only
``FORWARDED_HEADERS`` for any later hop.

``authorize_subrequest`` applies the plan URL check and a fresh pin to each subrequest a
browser or renderer asks for, recording every decision in a ``SubrequestLog``: a denied
subrequest makes the result partial; it is never silently skipped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from .connection import forwarded_headers, same_origin_headers
from .plans import EgressPlan
from .refusals import EgressRefusal, RedirectRefused
from .resolution import PinnedPeer, Resolver, pin_url, resolve_and_pin
from .urls import CheckedUrl, PlannedRequest, check_hop, check_url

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
    hop number ``hop`` (1-based), and how (module docstring). Refusals raise. Without the
    chain's history, only hop 1 on ``current``'s origin keeps the caller's headers; a request
    that follows redirects uses ``RedirectChain``."""
    origin = (current.host, current.port) if isinstance(current, CheckedUrl) else None
    return _decide(plan, response, hop, resolver, current, headers, origin, crossed=hop != 1)


def _decide(
    plan: EgressPlan,
    response: ResponseHead,
    hop: int,
    resolver: Resolver,
    current: CheckedUrl,
    headers: tuple[tuple[str, str], ...],
    origin: tuple[str, int] | None,
    *,
    crossed: bool,
) -> FollowRedirect:
    """The decision for hop ``hop``. ``origin`` is the original request's origin and
    ``crossed`` whether an earlier hop left it: the caller's headers (all but ``Host``) are kept
    only on that origin and only if no hop has left it."""
    if response.status not in REDIRECT_STATUSES:
        raise RedirectRefused("not_a_redirect", f"status {response.status}")
    if type(hop) is not int or not 1 <= hop <= plan.effective.redirects:
        raise RedirectRefused(
            "redirect_not_admitted", f"hop {hop}; the plan admits {plan.effective.redirects}"
        )
    _require_in_chain(plan, current, hop)
    locations = response.values("location")
    if len(locations) != 1:
        raise RedirectRefused("ambiguous_location", f"{len(locations)} Location headers")
    target = check_hop(plan, locations[0], hop)
    peer = resolve_and_pin(plan, resolver, target)
    if not crossed and (target.host, target.port) == origin:
        forwarded = same_origin_headers(headers)
    else:
        forwarded = forwarded_headers(headers)
    return FollowRedirect(target, peer, forwarded, hop)


def _require_in_chain(plan: EgressPlan, current: object, hop: int) -> None:
    """``current`` is a request of this plan and ``hop`` is the next hop after it."""
    if not isinstance(current, CheckedUrl):
        raise RedirectRefused("hop_not_in_chain", "current is the CheckedUrl just requested")
    previous = 0 if current.hop is None else current.hop
    if hop != previous + 1:
        raise RedirectRefused("hop_not_in_chain", f"hop {hop} cannot follow hop {previous}")
    try:
        again = (
            check_url(plan, current.url)
            if current.hop is None
            else check_hop(plan, current.url, current.hop)
        )
    except EgressRefusal as refusal:
        raise RedirectRefused("hop_not_in_chain", refusal.code) from refusal
    if again != current:
        raise RedirectRefused("hop_not_in_chain", "current is not what the plan admits")


class RedirectChain:
    """The redirects of one planned request, followed once each and in order.

    Built from the request as planned (``build_request``'s ``PlannedRequest`` or a plan
    ``CheckedUrl``) and the headers that request was sent with. ``follow`` decides the next hop
    from the last target followed; the hop number is the chain's, never the caller's, and so
    are the headers: each hop's are derived from the original ``headers``, kept (all but
    ``Host``) only while every hop has stayed on the original request's origin, and limited to
    ``FORWARDED_HEADERS`` from the first hop that leaves it. The chain closes at its first
    refusal (``chain_closed`` afterwards)."""

    __slots__ = ("_closed", "_crossed", "_current", "_headers", "_hops", "_origin", "plan")

    def __init__(
        self,
        plan: EgressPlan,
        request: PlannedRequest | CheckedUrl,
        *,
        headers: tuple[tuple[str, str], ...] = (),
    ) -> None:
        start = request.target if isinstance(request, PlannedRequest) else request
        if not isinstance(start, CheckedUrl) or start.hop is not None:
            raise RedirectRefused("hop_not_in_chain", "a chain starts from a planned request")
        if type(headers) is not tuple or not all(
            type(pair) is tuple and len(pair) == 2 for pair in headers
        ):
            raise RedirectRefused("invalid_headers", "headers are a tuple of (name, value) pairs")
        self.plan = plan
        self._current = start
        self._origin = (start.host, start.port)
        self._headers = headers
        self._crossed = False
        self._hops = 0
        self._closed = False

    @property
    def hops(self) -> int:
        return self._hops

    @property
    def current(self) -> CheckedUrl:
        return self._current

    @property
    def crossed_origin(self) -> bool:
        """Whether a hop has left the original request's origin."""
        return self._crossed

    def follow(self, response: ResponseHead, resolver: Resolver) -> FollowRedirect:
        """The next hop, revalidated as ``redirect_decision`` does, with the headers derived
        from the chain's original ones; a refusal closes the chain."""
        if self._closed:
            raise RedirectRefused("chain_closed", "this chain refused a redirect already")
        try:
            decision = _decide(
                self.plan, response, self._hops + 1, resolver, self._current, self._headers,
                self._origin, crossed=self._crossed,
            )  # fmt: skip
        except BaseException:
            self._closed = True
            raise
        self._hops = decision.hop
        self._current = decision.target
        if (decision.target.host, decision.target.port) != self._origin:
            self._crossed = True
        return decision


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
    "RedirectChain",
    "ResponseHead",
    "SubrequestLog",
    "authorize_subrequest",
    "redirect_decision",
]
