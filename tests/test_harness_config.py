"""The local harness and CI test the same pinned server and the same commands."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = re.compile(r"postgis/postgis:[\w.-]+@sha256:[0-9a-f]{64}")


def test_ci_service_uses_the_harness_image() -> None:
    harness = set(IMAGE.findall((ROOT / "tests/conftest.py").read_text()))
    ci = set(IMAGE.findall((ROOT / ".github/workflows/ci.yml").read_text()))
    assert len(harness) == 1
    assert ci == harness


def test_ci_runs_the_makefile_targets() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    for target in ("make setup", "make lint", "make test"):
        assert f"run: {target}" in workflow
    assert "ENARGEIA_TEST_PG_DSN" in workflow


def test_every_action_is_pinned_by_commit() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    uses = re.findall(r"uses:\s*(\S+)", workflow)
    assert uses
    assert all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses), uses
