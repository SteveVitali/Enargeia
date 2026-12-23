"""The fetch egress guard: every outbound source request is a capability of one admitted plan.

The one library through which acquisition (the connector planner and collector) and any browser
or renderer reaches a source host (G3 section 6, threat cases G3-SEC-01..07):

* ``plans``: ``EgressPlan``, the immutable, digest-identified admitted network plan (one exact
  canonical host, https/443, typed path templates, the redirect allowance, admitted limits and
  extra denied networks and names) and its ``EffectiveLimits`` (minimum of admitted and G3);
* ``urls``: ``build_request`` (URLs from the plan only) and ``check_url`` (two parsers that must
  agree, then the policy rules; pure, before any resolution);
* ``addresses``: the deny-range list and ``prohibition``;
* ``resolution``: ``resolve_and_pin`` through the injected approved resolver, refusing the
  whole answer set if any answer is prohibited, and ``PinnedPeer``;
* ``connection``: ``open_connection`` to the pinned peer only, with TLS bound to the original
  host, no proxy, identity encoding unless a measurable coding is admitted;
* ``redirects``: ``redirect_decision`` (never automatic; each admitted hop revalidated, no
  cross-origin credentials) and ``authorize_subrequest`` with its ``SubrequestLog``;
* ``budget``: ``read_bounded``, the streaming wire/decoded/ratio/time budget;
* ``classification``: ``classify_response``, the bounded decision set;
* ``refusals``: the error base ``EgressRefusal`` and one subclass per step.

Library and test entry points only: nothing here schedules a fetch, holds a real resolver or
dialer, or contacts a source. Fixture results are engineered evidence, not staging or live
egress evidence; the network namespace, approved resolver, TLS stack and captured connection
attempts are qualified at OPS04 (DEFERRALS D-SEC01-1). See ADR-147.
"""

from __future__ import annotations

from .addresses import (
    DENIED_HOST_SUFFIXES,
    DENIED_HOSTNAMES,
    DENIED_IPV4,
    DENIED_IPV6,
    host_denied,
    isatap_ipv4,
    parse_address,
    prohibition,
)
from .budget import (
    BodyRefused,
    BoundedBody,
    BudgetExceeded,
    ReadCounters,
    ReadOutcome,
    read_bounded,
)
from .classification import (
    Failed,
    NotModified,
    Proceed,
    Redirect,
    ResponseDecision,
    RetryAfter,
    StopAct,
    classify_response,
)
from .connection import (
    ACCEPTED_TLS_VERSIONS,
    CREDENTIAL_HEADERS,
    FORWARDED_HEADERS,
    TLS_MINIMUM,
    Connection,
    DialedSocket,
    Dialer,
    TlsStream,
    TlsWrapper,
    forwarded_headers,
    open_connection,
    request_headers,
    same_origin_headers,
    tls_context,
    without_credentials,
)
from .plans import (
    MEASURABLE_ENCODINGS,
    PLAN_PROFILE,
    AdmittedLimits,
    EffectiveLimits,
    EgressPlan,
    FixtureActivation,
    ParameterType,
    PathTemplate,
    RedirectHop,
    canonical_host,
    fixture_activation,
)
from .redirects import (
    REDIRECT_STATUSES,
    FollowRedirect,
    RedirectChain,
    ResponseHead,
    SubrequestLog,
    authorize_subrequest,
    redirect_decision,
)
from .refusals import (
    ConnectionRefused,
    EgressRefusal,
    LimitDisabled,
    PlanRefused,
    RedirectRefused,
    ResolutionRefused,
    UrlRefused,
)
from .resolution import PinnedPeer, Resolver, pin_url, resolve_and_pin
from .urls import (
    MAX_URL_LENGTH,
    CheckedUrl,
    PlannedRequest,
    UrlParts,
    build_request,
    check_hop,
    check_url,
    parse_rfc3986,
    parse_stdlib,
    read_url,
)

__all__ = [
    "ACCEPTED_TLS_VERSIONS",
    "CREDENTIAL_HEADERS",
    "DENIED_HOSTNAMES",
    "DENIED_HOST_SUFFIXES",
    "DENIED_IPV4",
    "DENIED_IPV6",
    "FORWARDED_HEADERS",
    "MAX_URL_LENGTH",
    "MEASURABLE_ENCODINGS",
    "PLAN_PROFILE",
    "REDIRECT_STATUSES",
    "TLS_MINIMUM",
    "AdmittedLimits",
    "BodyRefused",
    "BoundedBody",
    "BudgetExceeded",
    "CheckedUrl",
    "Connection",
    "ConnectionRefused",
    "DialedSocket",
    "Dialer",
    "EffectiveLimits",
    "EgressPlan",
    "EgressRefusal",
    "Failed",
    "FixtureActivation",
    "FollowRedirect",
    "LimitDisabled",
    "NotModified",
    "ParameterType",
    "PathTemplate",
    "PinnedPeer",
    "PlanRefused",
    "PlannedRequest",
    "Proceed",
    "ReadCounters",
    "ReadOutcome",
    "Redirect",
    "RedirectChain",
    "RedirectHop",
    "RedirectRefused",
    "ResolutionRefused",
    "Resolver",
    "ResponseDecision",
    "ResponseHead",
    "RetryAfter",
    "StopAct",
    "SubrequestLog",
    "TlsStream",
    "TlsWrapper",
    "UrlParts",
    "UrlRefused",
    "authorize_subrequest",
    "build_request",
    "canonical_host",
    "check_hop",
    "check_url",
    "classify_response",
    "fixture_activation",
    "forwarded_headers",
    "host_denied",
    "isatap_ipv4",
    "open_connection",
    "parse_address",
    "parse_rfc3986",
    "parse_stdlib",
    "pin_url",
    "prohibition",
    "read_bounded",
    "read_url",
    "redirect_decision",
    "request_headers",
    "resolve_and_pin",
    "same_origin_headers",
    "tls_context",
    "without_credentials",
]
