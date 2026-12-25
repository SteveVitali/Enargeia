"""The hard bound of ``tests/support/bounded_process.py``: a child test whose memory grows past the
bound, or that runs past its time, is killed with its process group and fails the test; a child
test that passes passes and one that fails fails. Each bound stops a runaway on its own (the
parent's poll, on macOS and Linux alike; the child's own watchdog); a resident set that cannot be
measured fails closed; a grandchild dies with the child, inside its group or out of it; the child
dies with its parent; a skipped child fails; a talkative child never blocks on its pipe; a child is
not charged this session's peak memory and every failure names its exit status (ADR-198 §7,
ADR-201); a grandchild dies when its child passes and when the child's parent dies, each stop
channel alone carries the reason, and a failing or blinded watchdog stops the child (ADR-202 §3).
Each control's child is a throwaway test file in ``tmp_path`` (no repository conftest),
allocating slowly so a bound sees it grow."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

from tests.support import bounded_process
from tests.support.bounded_process import Guards, run_bounded
from tests.support.paths import REPO_ROOT

GROWING = """
import time

def test_grows():
    held = []
    while True:
        held.append(bytearray(8 * 1024 * 1024))
        time.sleep(0.01)
"""
SLOW_GROWING = """
import time

def test_grows():
    held = []
    while True:
        held.append(bytearray(8 * 1024 * 1024))
        time.sleep(0.05)
"""
SLEEPING = """
import time

def test_sleeps():
    time.sleep(120)
"""
BRIEF = """
import time

def test_naps():
    time.sleep(2)
"""
PASSING = """
def test_passes():
    assert True
"""
FAILING = """
def test_fails():
    assert 1 == 2, "the child's own failure"
"""
SKIPPING = """
import pytest

def test_skips():
    pytest.skip("not here")
"""
TALKATIVE = """
import sys

def test_talks():
    sys.stdout.write(("y" * 79 + "\\n") * 50_000)  # 4 MB, printed in full with the failure
    assert False, "the child's loud failure"
"""
SPAWNING = """
import os
import subprocess
import sys
import time

def test_spawns():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)"],
        start_new_session=os.environ["BOUNDED_GRANDCHILD_NEW_SESSION"] == "1",
    )
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
    time.sleep(300)
"""
WAITING = """
import os
import time

def test_waits():
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(os.getpid()))
    time.sleep(300)
"""
SPAWNING_PASSING = """
import os
import subprocess
import sys
import time

def test_spawns_and_passes():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)"],
        start_new_session=os.environ["BOUNDED_GRANDCHILD_NEW_SESSION"] == "1",
    )
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
    time.sleep(2)  # long enough for the parent's 50 ms poll to see the grandchild
"""
SPAWNING_WAITING = """
import os
import subprocess
import sys
import time

def test_spawns_and_waits():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)"],
        start_new_session=os.environ["BOUNDED_GRANDCHILD_NEW_SESSION"] == "1",
    )
    with open(os.environ["BOUNDED_GRANDCHILD_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(os.getpid()))
    time.sleep(300)
"""
BREAKING_ITS_GUARD = """
import sys
import time

def test_breaks_its_guard():
    guard = sys.modules["tests.support.bounded_child"]

    def broken():
        raise RuntimeError("the probe broke")

    guard._peak_bytes = broken  # the watchdog's next tick raises
    time.sleep(5)
"""
BLINDING_ITS_GUARD = """
import sys
import time

def test_blinds_its_guard():
    guard = sys.modules["tests.support.bounded_child"]
    if sys.platform.startswith("linux"):
        guard._STATUS = "/nonexistent/bounded-child-status"  # VmHWM cannot be read
    else:
        guard._peak_bytes = lambda: None
    time.sleep(5)
"""
QUITTING = """
import os

def test_quits():
    os._exit(3)  # no report, no outcome: only the exit status says what happened
"""
# bounded by the other two guards when the one under test is removed (a mutant never grows the
# host past them): the kernel limit at 16 times the bound on Linux, the child's own at 4 times
POLL_ONLY = Guards(kernel_factor=16, child_factor=4, parent_poll=True)
CHILD_ONLY = Guards(kernel_factor=16, child_factor=1, parent_poll=False)


def _node(tmp_path: Path, name: str, body: str, test: str) -> str:
    path = tmp_path / f"test_{name}.py"
    path.write_text(body, encoding="utf-8")
    return f"{path}::{test}"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    state = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)],
        capture_output=True,
        text=True,
        check=False,
        timeout=bounded_process.PS_SECONDS,
    ).stdout.strip()
    return bool(state) and not state.startswith("Z")  # a zombie is gone, only not yet reaped


def _gone_within(pid: int, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not _alive(pid):
            return True
        time.sleep(0.1)
    return not _alive(pid)


def _pid_from(path: Path, seconds: float) -> int:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists() and path.read_text(encoding="utf-8").strip():
            return int(path.read_text(encoding="utf-8"))
        time.sleep(0.1)
    raise AssertionError(f"no pid written to {path} within {seconds} s")


def _cleanup(pid: int | None) -> None:
    if pid is not None and _alive(pid):
        os.kill(pid, signal.SIGKILL)


def test_a_child_growing_past_the_memory_bound_is_killed(tmp_path: Path) -> None:
    node = _node(tmp_path, "grows", GROWING, "test_grows")
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=192)
    assert time.monotonic() - started < 60
    message = str(failed.value)
    # the poll's kill, or (on Linux) the address-space limit's MemoryError in the child
    assert "above 192 MiB" in message or "MemoryError" in message


def test_the_parent_poll_alone_stops_a_growing_child(tmp_path: Path) -> None:
    # re-review MINOR-4: on Linux the address-space limit used to stop this child first, so a
    # poll that measured nothing went unnoticed; here only the poll is within reach
    node = _node(tmp_path, "grows", SLOW_GROWING, "test_grows")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=8, max_rss_mib=192, guards=POLL_ONLY)
    assert "parent poll: resident set" in str(failed.value)


def test_the_childs_own_watchdog_alone_stops_a_growing_child(tmp_path: Path) -> None:
    node = _node(tmp_path, "grows", SLOW_GROWING, "test_grows")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=8, max_rss_mib=192, guards=CHILD_ONLY)
    assert "child watchdog: peak resident set" in str(failed.value)


def test_an_unmeasurable_resident_set_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # the seam is ``bounded_process._ps_listing`` (conventions 26): ``ps`` answering nothing
    monkeypatch.setattr(bounded_process, "_ps_listing", lambda: None)
    node = _node(tmp_path, "naps", BRIEF, "test_naps")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=30, max_rss_mib=512)
    assert "resident set not measurable" in str(failed.value)


def test_a_child_running_past_its_time_is_killed(tmp_path: Path) -> None:
    node = _node(tmp_path, "sleeps", SLEEPING, "test_sleeps")
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=1, max_rss_mib=512)
    assert time.monotonic() - started < 30
    assert "ran longer than 1 s" in str(failed.value)


@pytest.mark.parametrize("new_session", [False, True])
def test_a_grandchild_dies_with_the_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_session: bool
) -> None:
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    monkeypatch.setenv("BOUNDED_GRANDCHILD_NEW_SESSION", "1" if new_session else "0")
    node = _node(tmp_path, "spawns", SPAWNING, "test_spawns")
    grandchild: int | None = None
    try:
        with pytest.raises(pytest.fail.Exception) as failed:
            run_bounded(node, seconds=5, max_rss_mib=512)
        assert "ran longer than 5 s" in str(failed.value)
        grandchild = _pid_from(pid_file, 1)
        assert _gone_within(grandchild, 15)
    finally:
        _cleanup(grandchild)


def test_a_child_dies_with_its_parent(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    node = _node(tmp_path, "waits", WAITING, "test_waits")
    script = (
        "from tests.support.bounded_process import run_bounded\n"
        f"run_bounded({node!r}, seconds=300, max_rss_mib=512)\n"
    )
    parent = subprocess.Popen(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        env=os.environ | {"BOUNDED_PID_FILE": str(pid_file)},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    child: int | None = None
    try:
        child = _pid_from(pid_file, 60)
        parent.kill()  # SIGKILL: the parent runs no cleanup at all
        parent.wait(timeout=30)
        assert _gone_within(child, 15)
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=30)
        _cleanup(child)


@pytest.mark.parametrize("new_session", [False, True])
def test_a_grandchild_dies_when_the_child_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_session: bool
) -> None:
    # re-review round 2 MINOR-C (1): a child that ends on its own (here, it passes) is swept
    # before it is reaped: its group, and a grandchild that left the group, die with it
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    monkeypatch.setenv("BOUNDED_GRANDCHILD_NEW_SESSION", "1" if new_session else "0")
    node = _node(tmp_path, "spawns", SPAWNING_PASSING, "test_spawns_and_passes")
    grandchild: int | None = None
    try:
        run_bounded(node, seconds=60, max_rss_mib=512)
        grandchild = _pid_from(pid_file, 1)
        assert _gone_within(grandchild, 15)
    finally:
        if grandchild is None and pid_file.exists() and pid_file.read_text(encoding="utf-8"):
            grandchild = int(pid_file.read_text(encoding="utf-8"))
        _cleanup(grandchild)


@pytest.mark.parametrize("new_session", [False, True])
def test_a_grandchild_dies_with_the_childs_parent(tmp_path: Path, new_session: bool) -> None:
    # re-review round 2 MINOR-C (2): when the parent dies, the child's guard kills its group and
    # every descendant before the child ends; on Linux the parent-death signal runs that guard
    # rather than ending the child alone (a ``SIGKILL`` there orphaned the group)
    pid_file, grandchild_file = tmp_path / "child.pid", tmp_path / "grandchild.pid"
    node = _node(tmp_path, "spawns", SPAWNING_WAITING, "test_spawns_and_waits")
    script = (
        "from tests.support.bounded_process import run_bounded\n"
        f"run_bounded({node!r}, seconds=300, max_rss_mib=512)\n"
    )
    environment = os.environ | {
        "BOUNDED_PID_FILE": str(pid_file),
        "BOUNDED_GRANDCHILD_FILE": str(grandchild_file),
        "BOUNDED_GRANDCHILD_NEW_SESSION": "1" if new_session else "0",
    }
    parent = subprocess.Popen(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    child: int | None = None
    grandchild: int | None = None
    try:
        child = _pid_from(pid_file, 60)
        grandchild = _pid_from(grandchild_file, 1)
        parent.kill()  # SIGKILL: the parent runs no cleanup at all
        parent.wait(timeout=30)
        assert _gone_within(grandchild, 15)
        assert _gone_within(child, 15)
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=30)
        _cleanup(grandchild)
        _cleanup(child)


@pytest.mark.parametrize("channel", ["outcome", "stderr"])
def test_each_stop_channel_alone_carries_the_reason(tmp_path: Path, channel: str) -> None:
    # re-review round 2 NIT-7: the outcome file and the stderr copy each suffice on their own
    node = _node(tmp_path, "grows", SLOW_GROWING, "test_grows")
    guards = replace(CHILD_ONLY, stop_channels=(channel,))
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=8, max_rss_mib=192, guards=guards)
    assert str(failed.value).startswith(
        f"bounded test {node} stopped: child watchdog: peak resident set"
    )


def test_a_failing_watchdog_stops_the_child(tmp_path: Path) -> None:
    # re-review round 2 NIT-7: an exception in the child's watchdog is a stop (fail closed),
    # never a guard that silently ends while the test runs on unguarded
    node = _node(tmp_path, "breaks", BREAKING_ITS_GUARD, "test_breaks_its_guard")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=30, max_rss_mib=512)
    assert str(failed.value).startswith(
        f"bounded test {node} stopped: child watchdog failed: RuntimeError: the probe broke"
    )


def test_an_unreadable_peak_stops_the_child(tmp_path: Path) -> None:
    # re-review round 2 H2: a peak the child cannot read stops it (on Linux, ``VmHWM`` unread)
    node = _node(tmp_path, "blinds", BLINDING_ITS_GUARD, "test_blinds_its_guard")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=30, max_rss_mib=512)
    assert str(failed.value).startswith(
        f"bounded test {node} stopped: child watchdog: peak resident set not measurable"
    )


def test_the_child_outcome_is_the_test_outcome(tmp_path: Path) -> None:
    run_bounded(_node(tmp_path, "passes", PASSING, "test_passes"), seconds=60, max_rss_mib=512)
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(_node(tmp_path, "fails", FAILING, "test_fails"), seconds=60, max_rss_mib=512)
    assert "the child's own failure" in str(failed.value)


def test_a_child_is_not_charged_this_sessions_peak_memory(tmp_path: Path) -> None:
    # ADR-201: on Linux a child forked from this process starts with this process's resident set
    # as its ``ru_maxrss`` (carried across ``execve``), so a watchdog reading it stopped every child
    # of a large session at once; the child's own peak (``VmHWM``) is what is bounded
    ballast = b"\x01" * (320 * 1024 * 1024)  # filled, so resident while the child is forked
    try:
        run_bounded(_node(tmp_path, "naps", BRIEF, "test_naps"), seconds=30, max_rss_mib=192)
    finally:
        del ballast


def test_every_child_failure_names_its_exit_status(tmp_path: Path) -> None:
    assert bounded_process.exit_status(-signal.SIGKILL) == "killed by signal 9 (SIGKILL)"
    assert bounded_process.exit_status(3) == "exit code 3"
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(_node(tmp_path, "quits", QUITTING, "test_quits"), seconds=60, max_rss_mib=512)
    message = str(failed.value)
    assert "failed in its child (exit code 3)" in message
    assert f"platform {sys.platform}" in message
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(_node(tmp_path, "sleeps", SLEEPING, "test_sleeps"), seconds=1, max_rss_mib=512)
    assert "child killed by signal 9 (SIGKILL)" in str(failed.value)


def test_a_skipped_child_is_not_a_pass(tmp_path: Path) -> None:
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(_node(tmp_path, "skips", SKIPPING, "test_skips"), seconds=60, max_rss_mib=512)
    assert "did not pass in its child" in str(failed.value)


def test_a_talkative_child_never_blocks_on_its_pipe(tmp_path: Path) -> None:
    # a failure report of several MiB, far more than a pipe holds: drained while the child runs
    node = _node(tmp_path, "talks", TALKATIVE, "test_talks")
    started = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=512)
    assert time.monotonic() - started < 60
    message = str(failed.value)
    assert "failed in its child" in message and "1 failed" in message
    assert "ran longer than" not in message
