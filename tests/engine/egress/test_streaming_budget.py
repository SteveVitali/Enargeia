"""The streaming budget stops chunked and compressed bodies at their bound, with safe counters
and never a truncated success (AC4, G3-SEC-06)."""

from __future__ import annotations

import gzip
import hashlib
import zlib
from collections.abc import Iterator

import pytest

from engine.egress import (
    AdmittedLimits,
    BodyRefused,
    BoundedBody,
    BudgetExceeded,
    EffectiveLimits,
    read_bounded,
)
from tests.support.egress import FakeClock, egress_plan

ADMITTED = AdmittedLimits(
    wire_bytes=4096, decoded_bytes=8192, connect_seconds=5, request_seconds=20, expansion_ratio=20
)
GZIP = frozenset({"identity", "gzip", "deflate"})
# A JSON body that compresses only a few times over (well below the 20:1 ratio).
VARIED = ('{"rows": [' + ",".join(str(i * 7919 % 100003) for i in range(300)) + "]}").encode()
# Incompressible bytes: their gzip is about as long as they are.
NOISE = b"".join(hashlib.sha256(str(i).encode()).digest() for i in range(300))


def limits(**changes: object) -> EffectiveLimits:
    values = {**{name: getattr(ADMITTED, name) for name in ADMITTED.__slots__}, **changes}
    return egress_plan(limits=AdmittedLimits(**values), encodings=GZIP).effective  # type: ignore[arg-type]


def chunked(data: bytes, size: int = 512) -> Iterator[bytes]:
    """A chunked body: no Content-Length, delivered in pieces."""
    for start in range(0, len(data), size):
        yield data[start : start + size]


@pytest.mark.threat("G3-SEC-06")
@pytest.mark.parametrize(
    ("body", "coding", "limit"),
    [
        pytest.param(b"x" * 5000, None, "wire_bytes", id="chunked-identity-over-wire"),
        pytest.param(gzip.compress(b"0" * 9000), "gzip", "expansion_ratio",
                     id="gzip-bomb-ratio"),
        pytest.param(gzip.compress(NOISE), "gzip", "decoded_bytes",
                     id="gzip-over-decoded"),
        pytest.param(zlib.compress(b"\x00" * 100_000), "deflate", "expansion_ratio",
                     id="deflate-bomb"),
    ],
)  # fmt: skip
def test_an_over_budget_body_stops_at_its_bound(
    body: bytes, coding: str | None, limit: str
) -> None:
    """Wire, decoded and ratio budgets stop a body with no Content-Length at the bound: a
    ``BudgetExceeded`` with counters, never a body."""
    roomy_wire = limits(wire_bytes=100_000) if limit == "decoded_bytes" else limits()
    outcome = read_bounded(chunked(body), coding, roomy_wire, FakeClock())
    assert isinstance(outcome, BudgetExceeded)
    assert outcome.limit == limit
    assert not hasattr(outcome, "body")
    assert outcome.counters.wire_bytes <= roomy_wire.wire_bytes + 512
    assert outcome.counters.decoded_bytes <= 8192 + 1


def test_a_bomb_is_never_inflated_past_its_bound() -> None:
    """``max_length`` bounds each decompression step: a 1 GiB-of-zeros gzip stops after at
    most the decoded bound plus one byte, without allocating the whole expansion."""
    bomb = gzip.compress(b"\x00" * (64 * 1024 * 1024), compresslevel=9)
    roomy = limits(expansion_ratio=None, wire_bytes=1_000_000, decoded_bytes=8192)
    outcome = read_bounded(chunked(bomb, 65536), "gzip", roomy, FakeClock())
    assert isinstance(outcome, BudgetExceeded) and outcome.limit == "decoded_bytes"
    assert outcome.counters.decoded_bytes == 8193


@pytest.mark.threat("G3-SEC-06")
def test_the_request_time_bound_stops_a_slow_body() -> None:
    """A body still streaming past the whole-request bound (injected clock) stops there."""
    outcome = read_bounded(chunked(b"y" * 3000, 100), None, limits(), FakeClock(step=1.0))
    assert isinstance(outcome, BudgetExceeded)
    assert (outcome.limit, outcome.bound) == ("request_seconds", 20)


def test_the_time_bound_counts_from_the_request_start() -> None:
    """``started_at`` makes the bound cover the whole request, not only the body."""
    outcome = read_bounded([b"{}"], None, limits(), FakeClock(now=100.0), started_at=79.0)
    assert isinstance(outcome, BudgetExceeded) and outcome.limit == "request_seconds"


@pytest.mark.threat("G3-SEC-06")
@pytest.mark.parametrize(
    ("body", "coding"),
    [
        pytest.param(VARIED, None, id="identity"),
        pytest.param(gzip.compress(VARIED), "gzip", id="gzip"),
        pytest.param(zlib.compress(VARIED), "deflate", id="deflate"),
    ],
)
def test_the_same_format_within_all_limits_is_accepted(body: bytes, coding: str | None) -> None:
    """Positive control: chunked identity, gzip and deflate bodies within every bound decode
    completely."""
    outcome = read_bounded(chunked(body, 64), coding, limits(), FakeClock())
    assert isinstance(outcome, BoundedBody)
    assert outcome.body == VARIED
    assert outcome.counters.wire_bytes == len(body)


@pytest.mark.threat("G3-SEC-06")
@pytest.mark.parametrize(
    ("body", "coding", "reason"),
    [
        pytest.param(b"x", "br", "encoding_not_measurable", id="brotli"),
        pytest.param(b"x", "gzip, gzip", "encoding_not_measurable", id="stacked"),
        pytest.param(b"x", "compress", "encoding_not_measurable", id="compress"),
        pytest.param(gzip.compress(b"{}")[:-4], "gzip", "truncated_encoding", id="truncated"),
        pytest.param(gzip.compress(b"{}") + b"junk", "gzip", "trailing_data", id="trailing"),
        pytest.param(b"not gzip at all", "gzip", "malformed_encoding", id="malformed"),
    ],
)
def test_an_unmeasurable_or_malformed_coding_is_refused(
    body: bytes, coding: str, reason: str
) -> None:
    """A coding this guard cannot measure, or a truncated, trailing or malformed one, is
    refused with no body: a partial decode is never success."""
    outcome = read_bounded([body], coding, limits(), FakeClock())
    assert isinstance(outcome, BodyRefused) and outcome.reason == reason


def test_a_measurable_coding_the_plan_does_not_admit_is_refused() -> None:
    """gzip is refused under a plan that admits identity only."""
    identity_only = egress_plan(limits=ADMITTED).effective
    outcome = read_bounded([gzip.compress(b"{}")], "gzip", identity_only, FakeClock())
    assert isinstance(outcome, BodyRefused) and outcome.reason == "encoding_not_admitted"


def test_a_zero_admitted_budget_disables_the_read() -> None:
    """A zero admitted wire or time budget disables reading anything."""
    outcome = read_bounded([b"{}"], None, limits(wire_bytes=0), FakeClock())
    assert isinstance(outcome, BodyRefused) and outcome.reason == "operation_disabled"


def test_the_effective_limits_are_the_minimum_of_admitted_and_g3() -> None:
    """Admitted values above the G3 ceilings are cut to them: 16 MiB wire, 32 MiB decoded,
    20:1, 10 s connect, 30 s request, 1,000 rows."""
    huge = AdmittedLimits(
        wire_bytes=2**40,
        decoded_bytes=2**40,
        connect_seconds=999,
        request_seconds=999,
        rows=10**6,
        expansion_ratio=999,
        retained_bytes=7,
        retries=3,
        retry_after_seconds=9,
    )
    effective = egress_plan(limits=huge).effective
    assert (effective.wire_bytes, effective.decoded_bytes) == (16 * 2**20, 32 * 2**20)
    assert (effective.expansion_ratio, effective.connect_seconds) == (20, 10)
    assert (effective.request_seconds, effective.rows) == (30, 1000)
    assert (effective.retained_bytes, effective.retries, effective.retry_after_seconds) == (7, 3, 9)


@pytest.mark.threat("G3-SEC-06")
@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"wire_bytes": 10**12}, id="wire"),
        pytest.param({"decoded_bytes": 2**40}, id="decoded"),
        pytest.param({"expansion_ratio": 1000}, id="ratio"),
        pytest.param({"request_seconds": 3600}, id="request"),
        pytest.param({"connect_seconds": 60}, id="connect"),
        pytest.param({"rows": 10**6}, id="rows"),
        pytest.param({"encodings": frozenset({"identity", "br"})}, id="unmeasurable-encoding"),
    ],
)
def test_effective_limits_above_the_g3_ceilings_cannot_be_built_or_read(
    changes: dict[str, object],
) -> None:
    """``EffectiveLimits`` refuses a value above its G3 ceiling at construction, and
    ``read_bounded`` re-checks one rewritten afterwards: a 40 MiB identity body is never
    accepted under a forged 1 TB wire bound."""
    from engine.egress import PlanRefused

    good = limits()
    values = {name: getattr(good, name) for name in good.__slots__}
    with pytest.raises(PlanRefused):
        EffectiveLimits(**{**values, **changes})  # type: ignore[arg-type]
    ((name, value),) = changes.items()
    object.__setattr__(good, name, value)
    outcome = read_bounded(chunked(b"x" * (40 * 2**20), 2**20), None, good, FakeClock())
    assert isinstance(outcome, BodyRefused) and outcome.reason == "invalid_limits"
