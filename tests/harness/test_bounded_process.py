"""The hard bound of ``tests/support/bounded_process.py``: a child test whose memory grows past the
bound, or that runs past its time, is killed with its process group and fails the test; a child
test that passes passes and one that fails fails. Each control's child is a throwaway test file in
``tmp_path`` (no repository conftest), allocating slowly so the poll sees it grow."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from tests.support.bounded_process import run_bounded

GROWING = """
import time

def test_grows():
    held = []
    while True:
        held.append(bytearray(8 * 1024 * 1024))
        time.sleep(0.01)
"""
SLEEPING = """
import time

def test_sleeps():
    time.sleep(120)
"""
PASSING = """
def test_passes():
    assert True
"""
FAILING = """
def test_fails():
    assert 1 == 2, "the child's own failure"
"""


def _node(tmp_path: Path, name: str, body: str, test: str) -> str:
    path = tmp_path / f"test_{name}.py"
    path.write_text(body, encoding="utf-8")
    return f"{path}::{test}"


def test_a_child_growing_past_the_memory_bound_is_killed(tmp_path: Path) -> None:
    node = _node(tmp_path, "grows", GROWING, "test_grows")
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=192)
    assert time.monotonic() - started < 60
    message = str(failed.value)
    # the poll's kill, or (on Linux) the address-space limit's MemoryError in the child
    assert "above 192 MiB" in message or "MemoryError" in message


def test_a_child_running_past_its_time_is_killed(tmp_path: Path) -> None:
    node = _node(tmp_path, "sleeps", SLEEPING, "test_sleeps")
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=1, max_rss_mib=512)
    assert time.monotonic() - started < 30
    assert "ran longer than 1 s" in str(failed.value)


def test_the_child_outcome_is_the_test_outcome(tmp_path: Path) -> None:
    run_bounded(_node(tmp_path, "passes", PASSING, "test_passes"), seconds=60, max_rss_mib=512)
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(_node(tmp_path, "fails", FAILING, "test_fails"), seconds=60, max_rss_mib=512)
    assert "the child's own failure" in str(failed.value)
