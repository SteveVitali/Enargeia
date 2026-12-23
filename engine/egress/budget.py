"""The streaming response budget (G3 section 6, G3-SEC-06).

``read_bounded`` consumes a response body chunk by chunk (it never needs ``Content-Length``, so
chunked bodies are bounded the same way) and counts wire bytes and decoded bytes incrementally.
``gzip`` and ``deflate`` are decoded through ``zlib.decompressobj`` with ``max_length`` set to
what the decoded and ratio budgets still allow, so a decompression bomb is never inflated past
its bound. It enforces the effective wire, decoded, expansion-ratio and whole-request time
limits (``EffectiveLimits``, re-checked against the G3 ceilings) with an injected monotonic
clock; the connect bound is the connection's. The time bound is checked between chunks: a read
that blocks is bounded by the connection's per-read timeout, which the collector narrows to
the time left before each read (``Connection.limit_next_read``, ADR-148).

Exceeding any limit yields ``BudgetExceeded`` with safe counters and the limit hit; the bytes
read so far are dropped. A truncated body is never a success and an empty or partial read never
means absence. A coding this guard cannot measure, or one the plan does not admit, is refused
(``BodyRefused``) before anything is decoded.
"""

from __future__ import annotations

import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Final

from .plans import MEASURABLE_ENCODINGS, EffectiveLimits
from .refusals import PlanRefused

_WBITS: Final = {"gzip": 16 + zlib.MAX_WBITS, "deflate": zlib.MAX_WBITS}


@dataclass(frozen=True, slots=True)
class ReadCounters:
    """Safe counters of one read: no body bytes, only how much was read and for how long."""

    wire_bytes: int
    decoded_bytes: int
    chunks: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class BoundedBody:
    """The complete decoded body, read within every limit."""

    body: bytes
    counters: ReadCounters


@dataclass(frozen=True, slots=True)
class BudgetExceeded:
    """A limit was hit: ``limit`` names it, ``bound`` is its effective value. No body."""

    limit: str
    bound: int
    counters: ReadCounters


@dataclass(frozen=True, slots=True)
class BodyRefused:
    """The body cannot be measured or decoded (unmeasurable, unadmitted or malformed coding,
    a disabled operation, a non-bytes chunk). No body."""

    reason: str
    counters: ReadCounters


type ReadOutcome = BoundedBody | BudgetExceeded | BodyRefused


class _Exceeded(Exception):
    def __init__(self, limit: str, bound: int) -> None:
        self.limit, self.bound = limit, bound


class _Refused(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason


def read_bounded(
    chunks: Iterable[bytes],
    content_encoding: str | None,
    limits: EffectiveLimits,
    clock: Callable[[], float],
    *,
    started_at: float | None = None,
) -> ReadOutcome:
    """Read ``chunks`` within ``limits`` (module docstring). ``started_at`` is the clock reading
    when the request began (default: now), so the time bound covers the whole request."""
    start = clock() if started_at is None else started_at
    wire = decoded = count = 0
    parts: list[bytes] = []

    def counters() -> ReadCounters:
        return ReadCounters(wire, decoded, count, max(0.0, clock() - start))

    try:
        coding = _coding(content_encoding, limits)
        decoder = zlib.decompressobj(_WBITS[coding]) if coding != "identity" else None
        for chunk in chunks:
            if type(chunk) is not bytes:
                raise _Refused("not_bytes")
            count += 1
            wire += len(chunk)
            if wire > limits.wire_bytes:
                raise _Exceeded("wire_bytes", limits.wire_bytes)
            if clock() - start > limits.request_seconds:
                raise _Exceeded("request_seconds", limits.request_seconds)
            if decoder is None:
                decoded += len(chunk)
                _check_decoded(decoded, wire, limits)
                parts.append(chunk)
                continue
            data = chunk
            while data:
                if decoder.eof:
                    raise _Refused("trailing_data")
                allowance = min(
                    limits.decoded_bytes - decoded, limits.expansion_ratio * wire - decoded
                )
                try:
                    out = decoder.decompress(data, max(allowance, 0) + 1)
                except zlib.error as exc:
                    raise _Refused("malformed_encoding") from exc
                decoded += len(out)
                _check_decoded(decoded, wire, limits)
                parts.append(out)
                data = decoder.unconsumed_tail
            if decoder.eof and decoder.unused_data:
                raise _Refused("trailing_data")
        if decoder is not None and not decoder.eof:
            raise _Refused("truncated_encoding")
        if clock() - start > limits.request_seconds:
            raise _Exceeded("request_seconds", limits.request_seconds)
    except _Exceeded as hit:
        return BudgetExceeded(hit.limit, hit.bound, counters())
    except _Refused as refused:
        return BodyRefused(refused.reason, counters())
    return BoundedBody(b"".join(parts), counters())


def _coding(content_encoding: str | None, limits: EffectiveLimits) -> str:
    if not isinstance(limits, EffectiveLimits):
        raise _Refused("invalid_limits")
    try:
        limits.check()  # never above the G3 ceilings, whoever built or rewrote the value
    except PlanRefused as exc:
        raise _Refused("invalid_limits") from exc
    for name in ("wire_bytes", "decoded_bytes", "request_seconds", "expansion_ratio"):
        if getattr(limits, name) <= 0:
            raise _Refused("operation_disabled")
    coding = "identity" if content_encoding in (None, "") else str(content_encoding).lower()
    if coding not in MEASURABLE_ENCODINGS:
        raise _Refused("encoding_not_measurable")
    if coding not in limits.encodings:
        raise _Refused("encoding_not_admitted")
    return coding


def _check_decoded(decoded: int, wire: int, limits: EffectiveLimits) -> None:
    if decoded > limits.decoded_bytes:
        raise _Exceeded("decoded_bytes", limits.decoded_bytes)
    if decoded > limits.expansion_ratio * wire:
        raise _Exceeded("expansion_ratio", limits.expansion_ratio)


__all__ = [
    "BodyRefused",
    "BoundedBody",
    "BudgetExceeded",
    "ReadCounters",
    "ReadOutcome",
    "read_bounded",
]
