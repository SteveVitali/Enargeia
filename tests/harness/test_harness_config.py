"""The local harness and CI test the same pinned server and the same commands."""

from __future__ import annotations

import re
from pathlib import Path

from tests.support import postgres
from tests.support.paths import REPO_ROOT

IMAGE = re.compile(r"postgis/postgis:[\w.-]+@sha256:[0-9a-f]{64}")


def test_ci_service_uses_the_harness_image() -> None:
    harness = set(IMAGE.findall(Path(postgres.__file__).read_text()))
    ci = set(IMAGE.findall((REPO_ROOT / ".github/workflows/ci.yml").read_text()))
    assert len(harness) == 1
    assert harness == {postgres.PG_IMAGE}
    assert ci == harness


def test_ci_runs_the_makefile_targets() -> None:
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    for target in ("make setup", "make lint", "make test"):
        assert f"run: {target}" in workflow
    assert "ENARGEIA_TEST_PG_DSN" in workflow


def test_every_action_is_pinned_by_commit() -> None:
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    uses = re.findall(r"uses:\s*(\S+)", workflow)
    assert uses
    assert all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses), uses


def test_each_pr_head_is_checked_once() -> None:
    """pull_request covers every branch; push is limited to main (ADR-004)."""
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    triggers = workflow.split("\non:\n", 1)[1].split("\n\n", 1)[0]
    assert triggers == "  pull_request:\n  push:\n    branches: [main]"
