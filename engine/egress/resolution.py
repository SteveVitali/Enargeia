"""Resolution through the approved resolver and destination pinning (G3 section 6).

``resolve_and_pin`` asks the injected approved resolver once for the A and AAAA answers of the
plan host (or of an admitted redirect hop's host) and either pins one validated address or
refuses. The whole answer set is refused when it is empty, when the resolver fails, when it is
ambiguous (an entry that is not exactly one address, a zone index, a repeated entry) or when
**any** answer is prohibited (``addresses.prohibition``), even if others are public: a mixed
set is a rebinding or split-horizon signal, not a choice. A host resolving to a prohibited
address is marked for quarantine.

The ``PinnedPeer`` is what a connection dials and what its retries reuse. A new connection calls
``resolve_and_pin`` again and revalidates; there is no other lookup path in this package, so a
second, unchecked lookup cannot happen here. The resolver is the deployment's (OPS04 qualifies
the approved resolver); tests inject stubs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from .addresses import Address, parse_address, prohibition
from .plans import PORT, EgressPlan
from .refusals import ResolutionRefused
from .urls import CheckedUrl, check_url

MAX_ANSWERS: Final = 64


class Resolver(Protocol):
    """The approved resolver: the A and AAAA answers for one host, as address text. It raises
    on a resolution error; it never returns a partial answer as success."""

    def resolve(self, host: str) -> Sequence[str]: ...


@dataclass(frozen=True, slots=True)
class PinnedPeer:
    """One validated destination: the original host (for SNI and certificate checks), the
    address the connection must reach, the port, the connect bound and the plan it serves."""

    host: str
    address: Address
    port: int
    connect_seconds: int
    plan_digest: str


def resolve_and_pin(
    plan: EgressPlan, resolver: Resolver, target: CheckedUrl | None = None
) -> PinnedPeer:
    """Resolve the plan host (or ``target``'s admitted host) once and pin it (module docstring)."""
    effective = plan.effective
    effective.require("connect_seconds")
    host = plan.host if target is None else target.host
    if host != plan.host and host not in {hop.host for hop in plan.redirects}:
        raise ResolutionRefused("host_not_in_plan", f"{host!r} is not a plan or hop host")
    try:
        answers = resolver.resolve(host)
    except Exception as exc:  # a resolver failure of any kind refuses, never falls back
        raise ResolutionRefused("resolver_error", type(exc).__name__) from exc
    if not isinstance(answers, list | tuple):
        raise ResolutionRefused("ambiguous_answer", "the answer set is not a sequence")
    if not answers:
        raise ResolutionRefused("empty_answer", f"no A or AAAA answer for {host!r}")
    if len(answers) > MAX_ANSWERS or not all(type(answer) is str for answer in answers):
        raise ResolutionRefused("ambiguous_answer", "too many answers, or one is not text")
    if len(set(answers)) != len(answers):
        raise ResolutionRefused("ambiguous_answer", "a repeated answer")
    addresses: list[Address] = []
    for answer in answers:
        try:
            addresses.append(parse_address(answer))
        except (TypeError, ValueError) as exc:
            raise ResolutionRefused("ambiguous_answer", f"{answer!r} is not one address") from exc
    for address in addresses:
        reason = prohibition(address, plan.denied_networks)
        if reason is not None:
            raise ResolutionRefused(
                "prohibited_answer", f"{host!r} resolved to {address} ({reason})", quarantine=True
            )
    return PinnedPeer(host, addresses[0], PORT, effective.connect_seconds, plan.digest)


def pin_url(plan: EgressPlan, text: object, resolver: Resolver) -> PinnedPeer:
    """``check_url`` then ``resolve_and_pin``: a refused URL never reaches the resolver."""
    return resolve_and_pin(plan, resolver, check_url(plan, text))


__all__ = ["MAX_ANSWERS", "PinnedPeer", "Resolver", "pin_url", "resolve_and_pin"]
