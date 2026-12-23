"""Fixtures for the parser sandbox tests: the network-free harness and a sandbox runner."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.parser_sandbox import SandboxLimits, SandboxOutcome, run_sandboxed
from tests.engine.parser_sandbox.support import SANDBOX_DEFAULTS
from tests.support.network_guard import forbid_network
from tests.support.paths import REPO_ROOT
from tests.support.sandbox_entrypoints import ENTRYPOINTS


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every sandbox test runs with real DNS and non-UNIX connects failing the test."""
    forbid_network(monkeypatch)


@pytest.fixture
def sandbox() -> Callable[..., SandboxOutcome]:
    """Run ``tests.support.sandbox_entrypoints:<name>`` (or a full ``module:function``) over
    ``data`` with the default limits changed by keyword."""

    def run(name: str, data: bytes = b"", **changes: Any) -> SandboxOutcome:
        entrypoint = name if ":" in name else f"{ENTRYPOINTS}:{name}"
        limits = SandboxLimits.effective(**{**SANDBOX_DEFAULTS, **changes})
        return run_sandboxed(entrypoint, data, limits, roots=(str(REPO_ROOT),))

    return run
