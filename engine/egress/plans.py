"""The immutable admitted network plan a fetch runs under (``EgressPlan``, G3 section 6).

An ``EgressPlan`` is the only source of request capability. It names one exact canonical ASCII
host (lower-case LDH labels or A-labels, no trailing dot, no wildcard and no suffix match),
scheme ``https`` and port 443, server-owned path templates whose parameters are typed, an
explicit redirect allowance, the admitted limits and extra denied networks and host names. The
allowance is ``LIMITS.redirects_initial`` (zero) hops; a plan may list up to
``LIMITS.redirects_future_max`` exact hops only under ``fixture_activation()``, the explicit
test-only activation of that future path, which no production module uses
(``tests/engine/egress/test_library_boundary.py``). Nothing a customer, a page, a
document or a model says becomes part of a plan.

The plan owner (the connector planner) builds it from a qualified stream plan and names that
plan in ``plan_ref``; this module only defines and validates the type. Its ``digest`` is the
SHA-256 of the engine codec's canonical bytes of the plan document (``document()``), so two
plans with the same capability have one identity.

Every effective limit is the minimum of the admitted value and the G3 ceiling in
``engine.security.LIMITS`` (there is no second limits table). A zero or unset admitted value
disables the operation that limit bounds (``EffectiveLimits.require``). An ``EffectiveLimits``
above a ceiling cannot be built, and ``read_bounded`` re-checks the one it is given.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

from engine.codec import encode
from engine.security import LIMITS

from .addresses import Network, host_denied
from .refusals import LimitDisabled, PlanRefused

SCHEME: Final = "https"
PORT: Final = 443
PLAN_PROFILE: Final = "egress-plan/1"
# Content codings the streaming budget can measure both before and after decoding.
MEASURABLE_ENCODINGS: Final = frozenset({"identity", "gzip", "deflate"})

_LABEL: Final = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_UNRESERVED: Final = re.compile(r"[A-Za-z0-9._~-]+")
_PLACEHOLDER: Final = re.compile(r"\{([a-z][a-z0-9_]{0,31})\}")
_INTEGER: Final = re.compile(r"0|[1-9][0-9]*")
PARAMETER_KINDS: Final = frozenset({"integer", "token", "enum"})


def canonical_host(host: object) -> str:
    """``host`` when it is one exact canonical ASCII DNS name a plan may target, else refuse.

    Lower-case LDH labels (A-labels allowed and checked to decode), at least two labels, at most
    253 characters, no trailing dot, no wildcard, not all-numeric in its last label (which a URL
    parser may read as an IPv4 address) and not a local, metadata or infrastructure name.
    """
    if type(host) is not str or not host or len(host) > 253:
        raise PlanRefused("invalid_host", "a host is 1-253 ASCII characters")
    if not host.isascii() or host != host.lower() or host.endswith("."):
        raise PlanRefused("invalid_host", f"{host!r} is not canonical lower-case ASCII")
    labels = host.split(".")
    if len(labels) < 2 or not all(_LABEL.fullmatch(label) for label in labels):
        raise PlanRefused("invalid_host", f"{host!r} is not a dotted LDH name")
    if labels[-1].isdigit():
        raise PlanRefused("invalid_host", f"{host!r} ends in a numeric label")
    for label in labels:
        if label.startswith("xn--"):
            try:
                label.encode("ascii").decode("idna")
            except UnicodeError as exc:
                raise PlanRefused("invalid_host", f"{label!r} is not a valid A-label") from exc
        elif label[2:4] == "--":
            raise PlanRefused("invalid_host", f"{label!r} uses a reserved label form")
    if host_denied(host):
        raise PlanRefused("denied_host", f"{host!r} is a local or metadata name")
    return host


@dataclass(frozen=True, slots=True)
class ParameterType:
    """A typed path or query parameter: ``integer`` (a non-negative decimal without leading
    zeros, at most ``max_length`` digits), ``token`` (1..``max_length`` RFC 3986 unreserved
    characters, never ``.`` or ``..``) or ``enum`` (one of ``values``, each a token)."""

    kind: str
    max_length: int = 64
    values: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.kind not in PARAMETER_KINDS:
            raise PlanRefused("invalid_parameter", f"unknown parameter kind {self.kind!r}")
        if type(self.max_length) is not int or not 1 <= self.max_length <= 256:
            raise PlanRefused("invalid_parameter", "max_length is an integer in 1..256")
        values = frozenset(self.values)
        object.__setattr__(self, "values", values)
        if (self.kind == "enum") != bool(values):
            raise PlanRefused("invalid_parameter", "exactly an enum parameter lists values")
        for value in values:
            if not _token(value, self.max_length):
                raise PlanRefused("invalid_parameter", f"enum value {value!r} is not a token")

    def text(self, value: object) -> str | None:
        """The exact URL text of a typed value, or ``None`` when the value is not of this type."""
        if self.kind == "integer":
            # Bounded before rendering: str() of a huge integer would raise past the refusal.
            if type(value) is not int or not 0 <= value < 10**self.max_length:
                return None
            return str(value)
        if type(value) is not str:
            return None
        if self.kind == "enum":
            return value if value in self.values else None
        return value if _token(value, self.max_length) else None

    def accepts(self, text: str) -> bool:
        """Whether URL text is exactly the rendering of some value of this type."""
        if self.kind == "integer":
            return len(text) <= self.max_length and _INTEGER.fullmatch(text) is not None
        if self.kind == "enum":
            return text in self.values
        return _token(text, self.max_length)

    def document(self) -> dict[str, object]:
        return {"kind": self.kind, "max_length": self.max_length, "values": sorted(self.values)}


def _token(text: str, max_length: int) -> bool:
    return (
        0 < len(text) <= max_length
        and _UNRESERVED.fullmatch(text) is not None
        and text not in (".", "..")
    )


@dataclass(frozen=True, slots=True)
class PathTemplate:
    """A server-owned request template: an absolute path of literal segments and whole-segment
    ``{name}`` placeholders, then the query parameters in their fixed order.

    Literal segments are non-empty RFC 3986 unreserved text (no dot segments, no percent
    encoding), so every URL a template renders is already canonical. Every placeholder and query
    name has exactly one ``ParameterType`` in ``parameters``.
    """

    name: str
    path: str
    query: tuple[str, ...] = ()
    parameters: Mapping[str, ParameterType] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if type(self.name) is not str or not _token(self.name, 64):
            raise PlanRefused("invalid_template", "a template name is a token")
        if type(self.path) is not str or not self.path.startswith("/"):
            raise PlanRefused("invalid_template", f"{self.name}: the path is absolute")
        query = tuple(self.query)
        object.__setattr__(self, "query", query)
        parameters = MappingProxyType(dict(self.parameters))
        object.__setattr__(self, "parameters", parameters)
        named: list[str] = []
        for segment in self.path[1:].split("/"):
            placeholder = _PLACEHOLDER.fullmatch(segment)
            if placeholder:
                named.append(placeholder.group(1))
            elif not _token(segment, 256):
                raise PlanRefused("invalid_template", f"{self.name}: segment {segment!r}")
        for name in query:
            if type(name) is not str or _PLACEHOLDER.fullmatch("{" + name + "}") is None:
                raise PlanRefused("invalid_template", f"{self.name}: query name {name!r}")
        names = [*named, *query]
        if len(set(names)) != len(names) or set(names) != set(parameters):
            raise PlanRefused(
                "invalid_template", f"{self.name}: each placeholder and query name has one type"
            )
        for kind in parameters.values():
            if not isinstance(kind, ParameterType):
                raise PlanRefused("invalid_template", f"{self.name}: parameter types only")

    @property
    def segments(self) -> tuple[str, ...]:
        return tuple(self.path[1:].split("/"))

    def document(self) -> dict[str, object]:
        return {
            "name": self.name,
            "path": self.path,
            "query": list(self.query),
            "parameters": {key: kind.document() for key, kind in self.parameters.items()},
        }


@dataclass(frozen=True, slots=True)
class RedirectHop:
    """One explicitly admitted redirect target: exact scheme, host, port and path (no query)."""

    host: str
    path: str
    scheme: str = SCHEME
    port: int = PORT

    def __post_init__(self) -> None:
        canonical_host(self.host)
        if self.scheme != SCHEME or self.port != PORT or type(self.port) is not int:
            raise PlanRefused("invalid_redirect", "an admitted hop is https on port 443")
        if type(self.path) is not str or not self.path.startswith("/"):
            raise PlanRefused("invalid_redirect", "an admitted hop path is absolute")
        if not all(_token(segment, 256) for segment in self.path[1:].split("/")):
            raise PlanRefused("invalid_redirect", f"hop path {self.path!r} is not canonical")

    def document(self) -> dict[str, object]:
        return {"scheme": self.scheme, "host": self.host, "port": self.port, "path": self.path}


@dataclass(frozen=True, slots=True)
class AdmittedLimits:
    """The finite values the actual source plan admits. ``None`` (unset) or ``0`` disables the
    operation the value bounds; every value is a non-negative integer."""

    wire_bytes: int | None = None
    decoded_bytes: int | None = None
    retained_bytes: int | None = None
    rows: int | None = None
    connect_seconds: int | None = None
    request_seconds: int | None = None
    retries: int | None = None
    retry_after_seconds: int | None = None
    expansion_ratio: int | None = None

    def __post_init__(self) -> None:
        for name in self.__slots__:
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value < 0):
                raise PlanRefused("invalid_limit", f"{name} is a non-negative integer or unset")


@dataclass(frozen=True, slots=True)
class EffectiveLimits:
    """The minimum of the admitted values and the G3 ceilings (``engine.security.LIMITS``).

    ``0`` means disabled. ``retained_bytes``, ``rows``, ``retries`` and ``retry_after_seconds``
    are exposed for their owners (the acquisition owner enforces retained bytes and rows per
    selected page and owns retry accounting); this guard enforces the others.
    """

    wire_bytes: int
    decoded_bytes: int
    expansion_ratio: int
    connect_seconds: int
    request_seconds: int
    retained_bytes: int
    rows: int
    retries: int
    retry_after_seconds: int
    redirects: int
    encodings: frozenset[str]

    def __post_init__(self) -> None:
        self.check()

    def check(self) -> None:
        """Refuse (``PlanRefused``) a value that is not a non-negative ``int``, is above its G3
        ceiling, or encodings this guard cannot measure (or without ``identity``)."""
        for name, ceiling in _EFFECTIVE_CEILINGS.items():
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise PlanRefused("invalid_limit", f"{name} is a non-negative integer")
            if ceiling is not None and value > ceiling:
                raise PlanRefused("invalid_limit", f"{name} {value} is above {ceiling} (G3)")
        encodings = self.encodings
        if (
            type(encodings) is not frozenset
            or "identity" not in encodings
            or not encodings <= MEASURABLE_ENCODINGS
        ):
            raise PlanRefused("invalid_limit", "encodings are measurable and include identity")

    def require(self, *names: str) -> None:
        """Refuse with ``LimitDisabled`` when any named limit is zero (disabled)."""
        for name in names:
            if getattr(self, name) <= 0:
                raise LimitDisabled("operation_disabled", f"{name} is zero or unset")


_EFFECTIVE_CEILINGS: Final[Mapping[str, int | None]] = MappingProxyType(
    {
        "wire_bytes": LIMITS.fetch_wire_bytes,
        "decoded_bytes": LIMITS.fetch_decoded_bytes,
        "expansion_ratio": LIMITS.expansion_ratio,
        "connect_seconds": LIMITS.connect_seconds,
        "request_seconds": LIMITS.request_seconds,
        "retained_bytes": None,
        "rows": LIMITS.json_page_rows,
        "retries": None,
        "retry_after_seconds": None,
        "redirects": LIMITS.redirects_future_max,
    }
)


class FixtureActivation:
    """The explicit test-only activation of the future redirect-hop path. Its one instance comes
    from ``fixture_activation()``; no production module asks for it."""

    __slots__ = ()

    def __new__(cls) -> FixtureActivation:
        raise TypeError("use fixture_activation()")


_ACTIVATION: Final = object.__new__(FixtureActivation)


def fixture_activation() -> FixtureActivation:
    """The test-only activation that lets a plan list redirect hops (module docstring)."""
    return _ACTIVATION


def _bounded(admitted: int | None, ceiling: int | None) -> int:
    if not admitted:
        return 0
    return admitted if ceiling is None else min(admitted, ceiling)


@dataclass(frozen=True, slots=True)
class EgressPlan:
    """One immutable admitted network plan (module docstring)."""

    plan_ref: str
    host: str
    templates: tuple[PathTemplate, ...]
    limits: AdmittedLimits
    redirects: tuple[RedirectHop, ...] = ()
    denied_networks: tuple[Network, ...] = ()
    denied_hostnames: frozenset[str] = frozenset()
    encodings: frozenset[str] = frozenset({"identity"})
    scheme: str = SCHEME
    port: int = PORT
    activation: FixtureActivation | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if type(self.plan_ref) is not str or not 1 <= len(self.plan_ref) <= 512:
            raise PlanRefused("invalid_plan", "plan_ref names the qualified plan it was built from")
        canonical_host(self.host)
        if self.scheme != SCHEME or type(self.port) is not int or self.port != PORT:
            raise PlanRefused("invalid_plan", "an egress plan is https on port 443")
        templates = tuple(self.templates)
        object.__setattr__(self, "templates", templates)
        if not templates or not all(isinstance(t, PathTemplate) for t in templates):
            raise PlanRefused("invalid_plan", "a plan has at least one path template")
        if len({t.name for t in templates}) != len(templates):
            raise PlanRefused("invalid_plan", "template names are unique")
        if not isinstance(self.limits, AdmittedLimits):
            raise PlanRefused("invalid_plan", "limits are AdmittedLimits")
        redirects = tuple(self.redirects)
        object.__setattr__(self, "redirects", redirects)
        if not all(isinstance(hop, RedirectHop) for hop in redirects):
            raise PlanRefused("invalid_plan", "redirect hops are RedirectHop values")
        if len(redirects) > self.redirect_allowance:
            raise PlanRefused(
                "invalid_plan",
                f"at most {self.redirect_allowance} admitted redirect hops"
                + ("" if self.activation is _ACTIVATION else " (LIMITS.redirects_initial)"),
            )
        object.__setattr__(self, "denied_networks", _networks(self.denied_networks))
        denied = frozenset(self.denied_hostnames)
        object.__setattr__(self, "denied_hostnames", denied)
        for host in (self.host, *(hop.host for hop in redirects)):
            if host in denied:
                raise PlanRefused("denied_host", f"{host!r} is denied by the plan itself")
        encodings = frozenset(self.encodings)
        object.__setattr__(self, "encodings", encodings)
        if "identity" not in encodings or not encodings <= MEASURABLE_ENCODINGS:
            raise PlanRefused(
                "invalid_plan", f"encodings include identity, within {sorted(MEASURABLE_ENCODINGS)}"
            )

    @property
    def redirect_allowance(self) -> int:
        """``LIMITS.redirects_initial``, or the future maximum under the fixture activation."""
        if self.activation is _ACTIVATION:
            return LIMITS.redirects_future_max
        return LIMITS.redirects_initial

    @property
    def origin(self) -> str:
        return f"{self.scheme}://{self.host}"

    def template(self, name: str) -> PathTemplate:
        for template in self.templates:
            if template.name == name:
                return template
        raise PlanRefused("unknown_template", f"the plan has no template {name!r}")

    @property
    def effective(self) -> EffectiveLimits:
        """The effective limits (class docstring of ``EffectiveLimits``)."""
        admitted = self.limits
        return EffectiveLimits(
            wire_bytes=_bounded(admitted.wire_bytes, LIMITS.fetch_wire_bytes),
            decoded_bytes=_bounded(admitted.decoded_bytes, LIMITS.fetch_decoded_bytes),
            # The ratio is a G3 safety ceiling: unset takes the ceiling, zero disables decoding.
            expansion_ratio=_bounded(
                LIMITS.expansion_ratio
                if admitted.expansion_ratio is None
                else admitted.expansion_ratio,
                LIMITS.expansion_ratio,
            ),
            connect_seconds=_bounded(admitted.connect_seconds, LIMITS.connect_seconds),
            request_seconds=_bounded(admitted.request_seconds, LIMITS.request_seconds),
            retained_bytes=_bounded(admitted.retained_bytes, None),
            rows=_bounded(admitted.rows, LIMITS.json_page_rows),
            retries=_bounded(admitted.retries, None),
            retry_after_seconds=_bounded(admitted.retry_after_seconds, None),
            redirects=min(len(self.redirects), self.redirect_allowance),
            encodings=self.encodings,
        )

    def document(self) -> dict[str, object]:
        """The plan as a plain JSON document (the subject of ``digest``)."""
        admitted = self.limits
        return {
            "profile": PLAN_PROFILE,
            "plan_ref": self.plan_ref,
            "scheme": self.scheme,
            "host": self.host,
            "port": self.port,
            "templates": [t.document() for t in self.templates],
            "redirects": [hop.document() for hop in self.redirects],
            "limits": {name: getattr(admitted, name) for name in admitted.__slots__},
            "denied_networks": [str(n) for n in self.denied_networks],
            "denied_hostnames": sorted(self.denied_hostnames),
            "encodings": sorted(self.encodings),
        }

    @property
    def digest(self) -> str:
        """SHA-256 hex of the codec's canonical bytes of ``document()``."""
        return hashlib.sha256(encode(self.document())).hexdigest()  # type: ignore[arg-type]


def _networks(values: Iterable[object]) -> tuple[Network, ...]:
    networks: list[Network] = []
    for value in values:
        if isinstance(value, ipaddress.IPv4Network | ipaddress.IPv6Network):
            networks.append(value)
        elif type(value) is str:
            try:
                networks.append(ipaddress.ip_network(value))
            except ValueError as exc:
                raise PlanRefused("invalid_plan", f"denied network {value!r}") from exc
        else:
            raise PlanRefused("invalid_plan", "denied networks are networks or their text")
    return tuple(networks)


__all__ = [
    "MEASURABLE_ENCODINGS",
    "PARAMETER_KINDS",
    "PLAN_PROFILE",
    "PORT",
    "SCHEME",
    "AdmittedLimits",
    "EffectiveLimits",
    "EgressPlan",
    "FixtureActivation",
    "ParameterType",
    "PathTemplate",
    "RedirectHop",
    "canonical_host",
    "fixture_activation",
]
