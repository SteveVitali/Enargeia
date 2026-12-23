"""Fixtures for the egress guard tests: the network-free harness, the plan and the doubles."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from engine.egress import EgressPlan
from tests.support.egress import (
    PUBLIC_V4,
    SocketpairDialer,
    StubResolver,
    TlsSpy,
    egress_plan,
)
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every egress test runs with real DNS and non-UNIX connects failing the test."""
    forbid_network(monkeypatch)


@pytest.fixture
def plan() -> EgressPlan:
    return egress_plan()


@pytest.fixture
def resolver() -> StubResolver:
    """A resolver answering with one globally routable address."""
    return StubResolver([[PUBLIC_V4]])


@pytest.fixture
def dialer() -> Iterator[SocketpairDialer]:
    fake = SocketpairDialer()
    yield fake
    fake.close()


@pytest.fixture
def tls_spy() -> TlsSpy:
    return TlsSpy()
