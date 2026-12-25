"""The hard bound of ``tests/support/bounded_process.py``: a child test whose memory grows past the
bound, or that runs past its time, is killed with its process group and fails the test; a child
test that passes passes and one that fails fails. Each bound stops a runaway on its own (the
parent's poll, on macOS and Linux alike; the child's own watchdog); a resident set that cannot be
measured fails closed; a grandchild dies with the child, inside its group or out of it; the child
dies with its parent; a skipped child fails; a talkative child never blocks on its pipe; a child is
not charged this session's peak memory and every failure names its exit status (ADR-198 §7,
ADR-201); a grandchild dies when its child passes and when the child's parent dies, each stop
channel alone carries the reason, and a failing or blinded watchdog stops the child (ADR-202 §3);
the child's exit sweep, the parent's listing and its group stop each alone kill a grandchild that
left the group and that no poll recorded, a failing descendant pass never spares the group, and on
Linux a double-forked grandchild is adopted by the child and swept (ADR-205 §1); an interrupted
listing or sweep leaves no process stopped, a failed exit-sweep listing fails the test, and the
tests that need the parent to stop a running child trigger it by memory growth that starts in the
test body, so a slow start-up never decides them; every process they start carries a marker, so a
check finds each one, written down or not (ADR-208).
Each control's child is a throwaway test file in ``tmp_path`` (no repository conftest),
allocating slowly so a bound sees it grow."""

from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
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
# the grandchild carries the run's marker; growth begins once it is running, so the parent's
# poll stops the child a fixed amount of work after the test body starts, however long start-up was
SPAWNING_GROWING = """
import os
import subprocess
import sys
import time

def test_spawns_and_grows():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)", os.environ["BOUNDED_MARKER"]],
        start_new_session=os.environ["BOUNDED_GRANDCHILD_NEW_SESSION"] == "1",
    )
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
    held = []
    for _ in range(200):  # the parent's poll stops it near the bound, long before 1.6 GB
        held.append(b"\\x01" * (8 * 1024 * 1024))
        time.sleep(0.05)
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
SPAWNING_AT_ONCE = """
import os
import subprocess
import sys

def test_spawns_and_passes_at_once():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)"], start_new_session=True
    )
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
"""
DOUBLE_FORKING = """
import os
import subprocess
import sys

DAEMON = (
    "import os, subprocess, sys\\n"
    "detached = subprocess.Popen(\\n"
    "    [sys.executable, '-c', 'import time; time.sleep(300)'], start_new_session=True\\n"
    ")\\n"
    "with open(os.environ['BOUNDED_PID_FILE'], 'w', encoding='utf-8') as written:\\n"
    "    written.write(str(detached.pid))\\n"
    "os._exit(0)\\n"
)

def test_double_forks_and_passes():
    assert subprocess.run([sys.executable, "-c", DAEMON], check=False).returncode == 0
"""
SPAWNING_STEADILY = """
import os
import subprocess
import sys
import time

# marked sleeps started back to back, so one is nearly always being started when the sweep stops
# the spawner; it keeps at most 40 alive (killing and reaping its oldest) and grows 1 MiB per
# start, so the parent's poll stops the child while processes are still being started (at most
# 600 starts and 600 MiB, whatever the poll does)
LOOP = (
    "import collections, os, subprocess, time\\n"
    "marker = os.environ['BOUNDED_MARKER']\\n"
    "alive, held = collections.deque(), []\\n"
    "with open(os.environ['BOUNDED_PID_FILE'], 'a', encoding='utf-8') as written:\\n"
    "    for _ in range(600):\\n"
    "        spawned = subprocess.Popen(['sleep', '60.' + marker], start_new_session=True)\\n"
    "        written.write(f'{spawned.pid}\\\\n')\\n"
    "        written.flush()\\n"
    "        alive.append(spawned)\\n"
    "        if len(alive) > 40:\\n"
    "            oldest = alive.popleft()\\n"
    "            oldest.kill()\\n"
    "            oldest.wait()\\n"
    "        held.append(b'\\\\x01' * (1024 * 1024))\\n"
    "time.sleep(300)\\n"
)

def test_spawns_steadily():
    if os.environ["BOUNDED_SPAWNER"] == "child":
        exec(LOOP)
        return
    marker = os.environ["BOUNDED_MARKER"]
    spawner = subprocess.Popen([sys.executable, "-c", LOOP, marker], start_new_session=True)
    with open(os.environ["BOUNDED_PID_FILE"], "a", encoding="utf-8") as written:
        written.write(f"{spawner.pid}\\n")
    time.sleep(300)
"""
SPAWNING_QUITTING = """
import os
import subprocess
import sys
import time

def test_spawns_and_quits():
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(300)"], start_new_session=True
    )
    with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
        written.write(str(grandchild.pid))
    time.sleep(2)  # long enough for the parent's 50 ms poll to record the grandchild
    os._exit(3)  # no exit sweep: only the parent's record finds the grandchild
"""
SPAWNING_WAITING = """
import os
import subprocess
import sys
import time

def test_spawns_and_waits():
    if os.environ.get("BOUNDED_BREAK_SWEEP") == "1":
        guard = sys.modules["tests.support.bounded_child"]

        def broken(*args):
            raise MemoryError("the descendant pass broke")

        # every listing the stop's descendant pass makes raises, whichever name it lists by
        guard.stop_descendants = broken
        guard.process_table = broken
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
BLINDING_ITS_EXIT_SWEEP = """
import os
import sys

def test_blinds_its_exit_sweep():
    harness = sys.modules["tests.support.bounded_process"]
    if os.environ["BOUNDED_LISTING"] == "silent":
        harness._ps_listing = lambda: None  # ``ps`` answers nothing at the exit sweep
    else:
        def broken():
            raise RuntimeError("the listing broke")

        harness._ps_listing = broken
"""
HOLDING = """
import os
import subprocess
import sys
import time

held = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(300)", os.environ["BOUNDED_MARKER"]],
    start_new_session=True,
)
with open(os.environ["BOUNDED_PID_FILE"], "w", encoding="utf-8") as written:
    written.write(str(held.pid))
time.sleep(300)
"""
# bounded by the other two guards when the one under test is removed (a mutant never grows the
# host past them): the kernel limit at 16 times the bound on Linux, the child's own at 4 times
POLL_ONLY = Guards(kernel_factor=16, child_factor=4, parent_poll=True)
CHILD_ONLY = Guards(kernel_factor=16, child_factor=1, parent_poll=False)
# the parent records no descendant, so only a sweep that lists (or the group kill) finds one
UNRECORDED = Guards(record_descendants=False)
# the parent's poll alone stops a growing child (no memory check in the child, whose own stop
# would sweep first; the kernel limit at 16 times the bound on Linux)
POLL_STOPS = Guards(kernel_factor=16, child_factor=None, parent_poll=True)
# and with recording off, so only the parent's listing sweep finds a descendant
POLL_STOPS_UNRECORDED = replace(POLL_STOPS, record_descendants=False)
POLL_STOPPED = "parent poll: resident set"


@pytest.fixture
def marker(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A random digit string every process the test starts carries in its arguments
    (``BOUNDED_MARKER``), so a check finds each one, its pid written down or not; every marked
    process still there at the end is killed."""
    token = f"{secrets.randbelow(10**12):012d}"
    monkeypatch.setenv("BOUNDED_MARKER", token)
    try:
        yield token
    finally:
        for pid in _marked(token):
            _cleanup(pid)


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


def _marked(token: str) -> list[int]:
    """Every live process (not a zombie) whose arguments contain ``token``."""
    listing = subprocess.run(
        ["ps", "-A", "-o", "pid=,stat=,args="],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout
    found = []
    for line in listing.splitlines():
        fields = line.split(None, 2)
        live = len(fields) == 3 and fields[0].isdigit() and not fields[1].startswith("Z")
        if live and token in fields[2]:
            found.append(int(fields[0]))
    return found


def _marked_left(token: str, seconds: float) -> list[int]:
    """The marked processes still alive after waiting up to ``seconds`` for them to go."""
    deadline = time.monotonic() + seconds
    while (left := _marked(token)) and time.monotonic() < deadline:
        time.sleep(0.1)
    return left


def _written_pids(path: Path) -> list[int]:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return [int(line) for line in text.split() if line.isdigit()]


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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str, new_session: bool
) -> None:
    # ADR-208 §4: the parent stops the running child on growth that begins in the test body (it
    # stopped it at a 5 s run time measured from the spawn, which a slow start-up could use up)
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    monkeypatch.setenv("BOUNDED_GRANDCHILD_NEW_SESSION", "1" if new_session else "0")
    node = _node(tmp_path, "spawns", SPAWNING_GROWING, "test_spawns_and_grows")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=192, guards=POLL_STOPS)
    assert POLL_STOPPED in str(failed.value)
    assert _written_pids(pid_file)
    assert _marked_left(marker, 15) == []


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


@pytest.mark.parametrize("recorded", [True, False])
def test_a_grandchild_that_left_the_group_dies_when_the_child_passes_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recorded: bool
) -> None:
    # re-review round 3 MINOR-1 (a): the child passes within one poll of starting a grandchild in
    # a new session, so no poll need see it; the child's exit sweep kills it while it is still
    # its ancestor (``recorded=False``: that sweep alone)
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    node = _node(tmp_path, "spawns", SPAWNING_AT_ONCE, "test_spawns_and_passes_at_once")
    guards = bounded_process.ALL_GUARDS if recorded else UNRECORDED
    grandchild: int | None = None
    try:
        run_bounded(node, seconds=60, max_rss_mib=512, guards=guards)
        grandchild = _pid_from(pid_file, 1)
        assert _gone_within(grandchild, 15)
    finally:
        _cleanup(grandchild or next(iter(_written_pids(pid_file)), None))


def test_the_parent_sweep_lists_the_descendants_of_a_running_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str
) -> None:
    # re-review round 3 (Y4-descendants survived): a grandchild in a new session that no poll
    # recorded is killed only by the parent's listing (the child is killed by its group, so it
    # never sweeps; on Linux the grandchild is then adopted by init). ADR-208 §4: the stop is
    # growth in the test body, not a run time a slow start-up could use up
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    monkeypatch.setenv("BOUNDED_GRANDCHILD_NEW_SESSION", "1")
    node = _node(tmp_path, "spawns", SPAWNING_GROWING, "test_spawns_and_grows")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=192, guards=POLL_STOPS_UNRECORDED)
    assert POLL_STOPPED in str(failed.value)
    assert _written_pids(pid_file)
    assert _marked_left(marker, 15) == []


@pytest.mark.parametrize("spawner", ["child", "grandchild"])
def test_the_parent_sweep_stops_the_group_before_it_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str, spawner: str
) -> None:
    # re-review round 3 MINOR-1 (c): a process that keeps starting others in new sessions while
    # the parent lists would start some after the last listing. The child's group is stopped
    # first (``child``), and a spawner outside it is stopped and listed again until a listing
    # finds nothing new (``grandchild``), so every process started is listed and killed. ADR-208
    # §4: the stop is growth while spawning, and the check finds every marked process, also one
    # started too late for its pid to be written
    pid_file = tmp_path / "spawned.pids"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    monkeypatch.setenv("BOUNDED_SPAWNER", spawner)
    node = _node(tmp_path, "spawns", SPAWNING_STEADILY, "test_spawns_steadily")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=192, guards=POLL_STOPS_UNRECORDED)
    assert POLL_STOPPED in str(failed.value)
    assert _written_pids(pid_file)
    assert _marked_left(marker, 15) == []


def test_a_failing_descendant_pass_never_spares_the_group(tmp_path: Path) -> None:
    # re-review round 3 NIT-1: the child's stop kills its group even when its descendant pass
    # raises (a ``MemoryError`` near the address-space limit), so with the parent gone a
    # grandchild in the group still dies
    pid_file, grandchild_file = tmp_path / "child.pid", tmp_path / "grandchild.pid"
    node = _node(tmp_path, "spawns", SPAWNING_WAITING, "test_spawns_and_waits")
    script = (
        "from tests.support.bounded_process import run_bounded\n"
        f"run_bounded({node!r}, seconds=300, max_rss_mib=512)\n"
    )
    environment = os.environ | {
        "BOUNDED_PID_FILE": str(pid_file),
        "BOUNDED_GRANDCHILD_FILE": str(grandchild_file),
        "BOUNDED_GRANDCHILD_NEW_SESSION": "0",
        "BOUNDED_BREAK_SWEEP": "1",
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


@pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="Linux only: macOS has no child subreaper (the harness's stated residual)",
)
def test_a_double_forked_grandchild_is_adopted_by_the_child_and_swept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # re-review round 3 MINOR-1 (b): a daemonizing double fork whose middle process exits at
    # once is never listed under the child unless the child adopts its orphan (the subreaper)
    pid_file = tmp_path / "detached.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    node = _node(tmp_path, "forks", DOUBLE_FORKING, "test_double_forks_and_passes")
    detached: int | None = None
    try:
        run_bounded(node, seconds=60, max_rss_mib=512, guards=UNRECORDED)
        detached = _pid_from(pid_file, 1)
        assert _gone_within(detached, 15)
    finally:
        _cleanup(detached or next(iter(_written_pids(pid_file)), None))


def test_a_recorded_grandchild_dies_when_the_child_quits_without_its_sweep(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # ADR-205 §1: a child that ends by ``os._exit`` runs no exit sweep, and its grandchild in a new
    # session is no longer listed under it once it has exited; the parent's record of it is what
    # kills it
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("BOUNDED_PID_FILE", str(pid_file))
    node = _node(tmp_path, "quits", SPAWNING_QUITTING, "test_spawns_and_quits")
    grandchild: int | None = None
    try:
        with pytest.raises(pytest.fail.Exception) as failed:
            run_bounded(node, seconds=60, max_rss_mib=512)
        assert "failed in its child (exit code 3)" in str(failed.value)
        grandchild = _pid_from(pid_file, 1)
        assert _gone_within(grandchild, 15)
    finally:
        _cleanup(grandchild or next(iter(_written_pids(pid_file)), None))


def test_a_listing_never_lists_its_own_ps() -> None:
    # ADR-205 §1: the ``ps`` that lists is its caller's child, and once reaped its pid may be
    # another process's, so a sweep must never take it for a descendant
    script = (
        "import os\n"
        "from tests.support.bounded_process import descendants, process_table\n"
        "table = process_table()\n"
        "assert table is not None\n"
        "print(descendants(table, os.getpid()))\n"
    )
    listed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert listed.stdout.strip() == "[]"


@pytest.mark.parametrize("listing", ["silent", "raising"])
def test_a_failed_exit_sweep_listing_fails_the_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listing: str
) -> None:
    # re-review 4 MINOR-3 (a), NIT-2: a child whose exit sweep could not list its descendants
    # (``ps`` silent, or the listing raising) fails closed: never a pass with them unchecked,
    # never a pytest INTERNALERROR
    monkeypatch.setenv("BOUNDED_LISTING", listing)
    node = _node(tmp_path, "blinds", BLINDING_ITS_EXIT_SWEEP, "test_blinds_its_exit_sweep")
    with pytest.raises(pytest.fail.Exception) as failed:
        run_bounded(node, seconds=60, max_rss_mib=512)
    expected = {
        "silent": "child exit sweep: ps did not answer (fail closed)",
        "raising": "child exit sweep failed: RuntimeError: the listing broke",
    }[listing]
    assert str(failed.value).startswith(f"bounded test {node} stopped: {expected}")


def _holder(tmp_path: Path, marker: str) -> tuple[subprocess.Popen[bytes], int]:
    """A process in its own session holding a marked sleeper in another new session: the sleeper
    is the holder's only descendant, and no listing that this test makes can see anything else."""
    pid_file = tmp_path / "held.pid"
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDING],  # the holder itself is unmarked
        env=os.environ | {"BOUNDED_PID_FILE": str(pid_file), "BOUNDED_MARKER": marker},
        start_new_session=True,
    )
    return holder, _pid_from(pid_file, 60)


def _stopped(pid: int) -> bool:
    state = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False
    ).stdout.strip()
    return state.startswith("T")


@pytest.mark.parametrize("error", [KeyboardInterrupt, MemoryError])
def test_an_interrupted_listing_leaves_no_process_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str, error: type[BaseException]
) -> None:
    # re-review 4 MINOR-1: the second listing raises after the first stopped the sleeper; the
    # sleeper is killed before the exception propagates, never left stopped in its new session
    holder, held = _holder(tmp_path, marker)
    real, calls = bounded_process.process_table, []

    def interrupted() -> dict[int, bounded_process.Listed] | None:
        calls.append(1)
        if len(calls) == 2:
            assert _stopped(held)  # the first listing stopped it
            raise error("the second listing was interrupted")
        return real()

    monkeypatch.setattr(bounded_process, "process_table", interrupted)
    try:
        with pytest.raises(error):
            bounded_process.stop_descendants([holder.pid])
        assert len(calls) == 2
        assert _marked_left(marker, 15) == []
    finally:
        holder.kill()
        holder.wait(timeout=30)


def test_an_interrupted_sweep_leaves_no_recorded_process_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str
) -> None:
    # re-review 4 MINOR-1: the parent's sweep stops a recorded descendant, then its descendant
    # pass is interrupted; the recorded one and the whole group are still killed
    holder, held = _holder(tmp_path, marker)
    table = bounded_process.process_table()
    assert table is not None and held in table

    def interrupted(roots: object) -> tuple[dict[int, str], bool]:
        assert _stopped(held)  # the sweep stopped the recorded descendant first
        raise KeyboardInterrupt("the descendant pass was interrupted")

    monkeypatch.setattr(bounded_process, "stop_descendants", interrupted)
    try:
        with pytest.raises(KeyboardInterrupt):
            bounded_process._sweep(holder.pid, {held: table[held].started})
        assert _marked_left(marker, 15) == []
        assert holder.wait(timeout=30) == -signal.SIGKILL
    finally:
        if holder.poll() is None:
            holder.kill()
            holder.wait(timeout=30)
