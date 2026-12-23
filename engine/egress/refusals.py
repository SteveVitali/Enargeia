"""The egress guard's refusals: one error base, one subclass per guarded step.

Every refusal carries a stable ``code`` (the reason a test or a caller's failure record names)
and a ``detail`` for humans. A refusal never carries a response body, a credential or a resolver
answer beyond the address it judged, so it is safe to record as a counter-bearing failure.
"""

from __future__ import annotations


class EgressRefusal(Exception):
    """A fetch step refused, fail-closed. ``code`` names the rule that refused it."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class PlanRefused(EgressRefusal, ValueError):
    """An ``EgressPlan`` (or one of its parts) cannot be built from the values given."""


class LimitDisabled(EgressRefusal):
    """The admitted value of a limit is zero or unset, so the operation it bounds is disabled."""


class UrlRefused(EgressRefusal):
    """A URL is not a request capability of the plan. Raised before any resolver or dial call."""


class ResolutionRefused(EgressRefusal):
    """The approved resolver's answer cannot be pinned.

    ``quarantine`` is true when the host resolved to a prohibited address: the source host is
    reported for quarantine, never allowlisted. An empty, failed or ambiguous answer is refused
    without the quarantine mark (no address was judged prohibited).
    """

    def __init__(self, code: str, detail: str = "", *, quarantine: bool = False) -> None:
        super().__init__(code, detail)
        self.quarantine = quarantine


class ConnectionRefused(EgressRefusal):
    """The dialled connection is not the pinned peer, or its TLS is below the floor."""


class RedirectRefused(EgressRefusal):
    """A redirect is not followed: not admitted at this hop, or its target fails revalidation."""


__all__ = [
    "ConnectionRefused",
    "EgressRefusal",
    "LimitDisabled",
    "PlanRefused",
    "RedirectRefused",
    "ResolutionRefused",
    "UrlRefused",
]
