"""The collector: one page request of a run, through the one egress guard only (D-SEC01-2 (b)).

``Collector.fetch`` performs exactly one request, in this order, and refuses at the first step
that refuses (nothing falls back: no other host, credential, method, browser or library retry):

1. ``NativeContracts.egress_plan`` afresh for the run's stream and capability, at the run's
   exact stream version: the stream's qualification and its use review are judged again now, and
   the plan is never cached across requests (ADR-151 §3);
2. ``build_request`` from a typed plan template and parameters (a URL a page, document or model
   names is never a request);
3. one request token of the plan's origin from the one shared origin budget authority (no
   authority, or none left: no request);
4. ``resolve_and_pin`` and ``open_connection`` to the pinned peer only;
5. the exchange (the HTTP framing seam) over that connection, with the plan's fixed headers and
   the run's own range headers; ``Connection.limit_next_read`` with the time left of the whole
   request before **every** read, the response head included;
6. ``read_bounded`` within the plan's effective limits (a ``BudgetExceeded`` or ``BodyRefused``
   carries no body: never a truncated one);
7. ``classify_response`` on the decoded head; a redirect only through ``RedirectChain`` built
   from the request and the headers it was sent with (a qualified plan admits no hop yet, so the
   chain refuses).

The fresh plan must still be the route the run was planned under (``route_digest``: host,
scheme, port, typed templates and admitted codings; ``route_changed`` otherwise), so a cursor or
offset is never sent to another host or path; the per-act limits the run enforces itself (rows
and retained bytes) are those of the fresh plan, returned with the result (``FetchResult.limits``).
The framing headers the collector reads are read once: a repeated ``Content-Type``,
``Content-Range``, ``Content-Length`` or ``ETag`` is refused before the body is read, and every
``Content-Encoding`` line goes to ``read_bounded`` joined as the one list RFC 9110 makes of them
(so a repeated coding is SEC01's ``encoding_not_measurable``, never read as identity). A read that
fails mid-body (a timeout or a reset) is a ``failed`` result with the bytes counted so far, never
an escaping exception.

Retry accounting stays with the run (``retries_left`` is the partition's remaining retries; a
``RetryAfter`` within the plan is returned, never waited for here). The resolver, dialer, TLS
wrapper and exchange are injected: fixtures in tests; the real ones are qualified with the
runtime (H101, OPS04; D-SEC01-1).
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.codec import encode
from engine.egress import (
    BodyRefused,
    BoundedBody,
    BudgetExceeded,
    Connection,
    Dialer,
    EgressPlan,
    EgressRefusal,
    Failed,
    NotModified,
    Proceed,
    Redirect,
    RedirectChain,
    ResolutionRefused,
    Resolver,
    ResponseHead,
    RetryAfter,
    StopAct,
    TlsWrapper,
    build_request,
    classify_response,
    open_connection,
    read_bounded,
    request_headers,
    resolve_and_pin,
)
from engine.native_contracts import ContractRef, ContractRefusal, NativeContracts

from .checkpoints import content_coding
from .documents import text_digest
from .records import AcquisitionRefusal, Exchange, OriginBudget

BODY_HEAD: Final = 65536
# The response headers a fetch attempt keeps (by digest reference): no cookie, no credential.
KEPT_HEADERS: Final = (
    "content-type",
    "content-encoding",
    "content-length",
    "content-range",
    "etag",
    "last-modified",
    "retry-after",
)
# The framing headers the collector and the run read as one value each: repeated, refused.
SINGLE_HEADERS: Final = ("content-type", "content-range", "content-length", "etag")


def route_digest(plan: EgressPlan) -> str:
    """The identity of the admitted route a plan reaches: its scheme, host, port, typed path
    templates and admitted content codings (never its limits, which the act's fresh plan may
    tighten, nor its ``plan_ref``). A run binds it at planning; a later fetch whose fresh plan
    reaches another route is refused ``route_changed`` before any request."""
    document = {
        "scheme": plan.scheme,
        "host": plan.host,
        "port": plan.port,
        "templates": [t.document() for t in plan.templates],
        "encodings": sorted(plan.encodings),
    }
    return hashlib.sha256(encode(document)).hexdigest()  # type: ignore[arg-type]


def act_limits(plan: EgressPlan) -> dict[str, int]:
    """The per-act bounds of a fresh plan the run enforces itself (rows per page and retained
    bytes) and the read bounds a byte-range window is cut to."""
    effective = plan.effective
    return {
        "rows": effective.rows,
        "retained_bytes": effective.retained_bytes,
        "wire_bytes": effective.wire_bytes,
        "decoded_bytes": effective.decoded_bytes,
    }


@dataclass(frozen=True, slots=True)
class FetchResult:
    """One request's outcome. ``outcome`` is ``body`` (a complete 2xx body within every
    limit), ``stopped`` (401/403/challenge: the route is suspended), ``retry_after``,
    ``failed`` (a status, a refused redirect, an egress refusal), ``budget`` (a read limit was
    hit; no body), ``refused_body`` (unmeasurable or malformed coding; no body) or
    ``quarantined`` (a prohibited answer). ``reason`` names why."""

    outcome: str
    reason: str | None
    status: int | None
    headers: tuple[tuple[str, str], ...]
    body: bytes | None = field(repr=False)
    wire_bytes: int
    decoded_bytes: int
    elapsed_seconds: float
    request_digest: str
    plan_digest: str | None
    retry_after: int | None = None
    redirect_chain: tuple[str, ...] = ()
    limits: Mapping[str, int] = field(default_factory=dict)  # the fresh plan's ``act_limits``


def _refused(kind: str, code: str) -> AcquisitionRefusal:
    known = {"absent", "conflict", "forbidden", "invalid", "unavailable"}
    return AcquisitionRefusal(kind if kind in known else "invalid", code)  # type: ignore[arg-type]


class Collector:
    """Performs one page request of a run (module docstring)."""

    def __init__(
        self,
        contracts: NativeContracts,
        resolver: Resolver,
        dialer: Dialer,
        tls: TlsWrapper,
        exchange: Exchange,
        origins: OriginBudget | None,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._contracts = contracts
        self._resolver = resolver
        self._dialer = dialer
        self._tls = tls
        self._exchange = exchange
        self._origins = origins
        self._clock = monotonic

    def plan(
        self,
        realm: str,
        stream_id: str,
        capability: str,
        now: datetime,
        tenant_id: str,
        expected: ContractRef,
    ) -> EgressPlan:
        """A fresh egress plan of the stream's exact version (``AcquisitionRefusal`` with the
        native-contract code when the stream is no longer qualified, its use review no longer
        permits, or no route is admitted)."""
        try:
            return self._contracts.egress_plan(
                realm, stream_id, capability, now, tenant_id=tenant_id, expected=expected
            )
        except ContractRefusal as refusal:
            raise _refused(refusal.kind, refusal.code) from None

    def fetch(
        self,
        realm: str,
        tenant_id: str,
        stream_id: str,
        capability: str,
        expected: ContractRef,
        template: str,
        params: dict[str, object],
        extra_headers: tuple[tuple[str, str], ...],
        retries_left: int,
        now: datetime,
        route: str | None = None,
    ) -> FetchResult:
        """One request (module docstring). Refusals before any request raise
        ``AcquisitionRefusal``; everything after the origin token is a ``FetchResult``.
        ``route`` is the ``route_digest`` the run was planned under (``None``: not bound)."""
        plan = self.plan(realm, stream_id, capability, now, tenant_id, expected)
        if route is not None and route_digest(plan) != route:
            raise AcquisitionRefusal("conflict", "route_changed")
        limits = act_limits(plan)
        try:
            request = build_request(plan, template, params)
        except EgressRefusal as refusal:
            raise AcquisitionRefusal("invalid", f"request_refused:{refusal.code}") from None
        digest = text_digest(request.url)
        if self._origins is None:
            raise AcquisitionRefusal("unavailable", "origin_budget_unavailable")
        try:
            reserved = self._origins.reserve(plan.origin, tenant_id, now)
        except Exception:  # an unanswered authority is no token
            raise AcquisitionRefusal("unavailable", "origin_budget_unavailable") from None
        if reserved is not True:
            raise AcquisitionRefusal("exhausted", "origin_budget_exhausted")

        def result(outcome: str, reason: str | None, **values: Any) -> FetchResult:
            return FetchResult(
                outcome,
                reason,
                status=values.get("status"),
                headers=values.get("headers", ()),
                body=values.get("body"),
                wire_bytes=values.get("wire_bytes", 0),
                decoded_bytes=values.get("decoded_bytes", 0),
                elapsed_seconds=values.get("elapsed_seconds", 0.0),
                request_digest=digest,
                plan_digest=plan.digest,
                retry_after=values.get("retry_after"),
                limits=limits,
            )

        try:
            peer = resolve_and_pin(plan, self._resolver, request.target)
            connection = open_connection(peer, self._dialer, self._tls)
        except ResolutionRefused as refusal:
            return result(
                "quarantined" if refusal.quarantine else "failed", f"egress:{refusal.code}"
            )
        except EgressRefusal as refusal:
            return result("failed", f"egress:{refusal.code}")
        try:
            return self._exchange_once(
                plan, request, connection, extra_headers, retries_left, result
            )
        finally:
            connection.stream.close()

    def _exchange_once(
        self,
        plan: EgressPlan,
        request: object,
        connection: Connection,
        extra: tuple[tuple[str, str], ...],
        retries_left: int,
        result: Callable[..., FetchResult],
    ) -> FetchResult:
        effective = plan.effective
        started = self._clock()

        def remaining() -> float:
            return effective.request_seconds - (self._clock() - started)

        sent = (*request_headers(plan), *extra)
        try:
            connection.limit_next_read(remaining())
            start = self._exchange.send(connection, request, sent)  # type: ignore[arg-type]
        except EgressRefusal as refusal:
            return result("failed", f"egress:{refusal.code}")
        except Exception as exc:  # a broken exchange is a failed attempt, never a retry here
            return result("failed", f"exchange:{type(exc).__name__}")
        status, headers = start.status, tuple(start.headers)
        kept = tuple((k.lower(), v) for k, v in headers if k.lower() in KEPT_HEADERS)
        names = [k.lower() for k, _ in headers]
        repeated = next((n for n in SINGLE_HEADERS if names.count(n) > 1), None)
        if repeated is not None:  # never one value chosen of several
            return result(
                "refused_body",
                f"body:header_repeated:{repeated}",
                status=status,
                headers=kept,
                elapsed_seconds=self._clock() - started,
            )
        read_so_far = [0]

        def reads() -> Iterator[bytes]:
            chunks = iter(start.chunks)
            while True:
                connection.limit_next_read(remaining())
                try:
                    chunk = next(chunks)
                except StopIteration:
                    return
                read_so_far[0] += len(chunk) if type(chunk) is bytes else 0
                yield chunk

        try:
            read = read_bounded(
                reads(),
                content_coding(headers),
                effective,
                self._clock,
                started_at=started,
            )
        except EgressRefusal as refusal:
            return result(
                "failed",
                f"egress:{refusal.code}",
                status=status,
                headers=kept,
                wire_bytes=read_so_far[0],
                elapsed_seconds=self._clock() - started,
            )
        except Exception as exc:  # a timeout or reset mid-body: a failed attempt, never escaping
            return result(
                "failed",
                f"exchange:{type(exc).__name__}",
                status=status,
                headers=kept,
                wire_bytes=read_so_far[0],
                elapsed_seconds=self._clock() - started,
            )
        counters = read.counters
        values: dict[str, object] = {
            "status": status,
            "headers": kept,
            "wire_bytes": counters.wire_bytes,
            "decoded_bytes": counters.decoded_bytes,
            "elapsed_seconds": counters.elapsed_seconds,
        }
        if isinstance(read, BudgetExceeded):
            return result("budget", f"budget:{read.limit}", **values)
        if isinstance(read, BodyRefused):
            return result("refused_body", f"body:{read.reason}", **values)
        body = read.body if isinstance(read, BoundedBody) else b""
        decision = classify_response(plan, status, headers, body[:BODY_HEAD], retries_left)
        if isinstance(decision, Proceed):
            return result("body", None, body=body, **values)
        if isinstance(decision, StopAct):
            return result("stopped", decision.reason, **values)
        if isinstance(decision, RetryAfter):
            return result("retry_after", "retry_after", retry_after=decision.seconds, **values)
        if isinstance(decision, Redirect):
            chain = RedirectChain(plan, request, headers=sent)  # type: ignore[arg-type]
            try:
                chain.follow(ResponseHead(status, headers), self._resolver)
            except EgressRefusal as refusal:
                return result("failed", f"redirect:{refusal.code}", **values)
            # A qualified plan admits no hop yet (G3 redirects_initial = 0): a hop it did admit
            # is not followed by this collector either.
            return result("failed", "redirect:not_followed", **values)
        if isinstance(decision, NotModified):
            return result("failed", "not_modified_unrequested", **values)
        reason = decision.reason if isinstance(decision, Failed) else "unclassified"
        return result("failed", f"status:{reason}", **values)
