"""The child half of ``tests.support.bounded_process``: a pytest plugin (``-p
tests.support.bounded_child``) the bounded child loads before anything else.

Its watchdog thread stops the child's whole process group (``SIGKILL``) when the parent-death pipe
reaches end of file (the parent is gone: the child is never left running orphaned), when the
child's own peak resident set passes its bound, or past its deadline; ``faulthandler`` ends the
process at the deadline too, even while one long C call holds the interpreter lock. Before it
kills, the watchdog appends one line naming why to the outcome file the parent named (the channel
the parent relies on: pytest's own capture holds file descriptor 2 while a test runs, so a line
written there dies with the process) and, as a courtesy, to the stderr the child started with
(duplicated when this plugin is imported, before pytest starts capturing). At the end of the
session it writes the outcome (``passed 1`` only when exactly one test ran its call phase and
passed, and nothing failed or was skipped), so a skipped or deselected child never counts as
passed.

The peak resident set is the child's own (ADR-201): on Linux ``VmHWM`` of ``/proc/self/status``,
never ``getrusage``'s ``ru_maxrss``, which on Linux starts at the forking process's resident set
(``fork`` copies it into the child's memory map and ``execve`` keeps that map's high-water mark, so
a child of a large pytest session starts above its bound); on macOS ``ru_maxrss`` (bytes).
A peak that cannot be read stops the child (fail closed).

Outside a bounded child (no ``ENARGEIA_BOUNDED_DEATH_FD``) the plugin does nothing.
"""

from __future__ import annotations

import contextlib
import faulthandler
import os
import resource
import select
import signal
import sys
import threading
import time
from typing import Any, Final

from .bounded_process import CHILD_STOPPED, DEADLINE, DEATH_FD, MAX_BYTES, OUTCOME, PASSED_ONE

_TICK: Final = 0.05
_counts: dict[str, int] = {"passed": 0, "failed": 0, "skipped": 0}
_STATUS: Final = "/proc/self/status"


def _original_stderr() -> int:
    """The stderr the child started with (pytest has not started capturing when ``-p`` imports
    this plugin); descriptor 2 itself outside a bounded child or when it cannot be duplicated."""
    if os.environ.get(DEATH_FD) is None:
        return 2
    try:
        return os.dup(2)
    except OSError:
        return 2


_STDERR: Final = _original_stderr()


def _peak_bytes() -> int | None:
    """The child's own peak resident set, or ``None`` when it cannot be read (module docstring)."""
    if sys.platform.startswith("linux"):
        try:
            with open(_STATUS, encoding="ascii") as status:
                for line in status:
                    name, _, value = line.partition(":")
                    fields = value.split()
                    if name == "VmHWM" and len(fields) == 2 and fields[1] == "kB":
                        return int(fields[0]) * 1024 if fields[0].isdigit() else None
        except (OSError, ValueError):
            return None
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024  # macOS bytes, BSD KiB


def _record(why: str) -> None:
    """Append the stop line to the outcome file, then to the original stderr (best effort)."""
    line = f"\n{CHILD_STOPPED}{why}\n".encode()
    path = os.environ.get(OUTCOME)
    if path is not None:
        with contextlib.suppress(OSError):
            descriptor = os.open(path, os.O_WRONLY | os.O_APPEND)
            try:
                os.write(descriptor, line)
            finally:
                os.close(descriptor)
    with contextlib.suppress(OSError):
        os.write(_STDERR, line)


def _stop(why: str) -> None:
    try:
        _record(why)
        os.killpg(os.getpgrp(), signal.SIGKILL)  # the child and every process of its group
    finally:
        os._exit(70)


def _watch(death_fd: int, deadline: float, max_bytes: int) -> None:
    while True:
        ready, _, _ = select.select([death_fd], [], [], _TICK)
        if ready and not os.read(death_fd, 1):
            _stop("child watchdog: the parent is gone")
        if time.monotonic() > deadline:
            _stop("child watchdog: deadline passed")
        if not max_bytes:
            continue
        peak = _peak_bytes()
        if peak is None:
            _stop("child watchdog: peak resident set not measurable (fail closed)")
        elif peak > max_bytes:
            _stop(f"child watchdog: peak resident set {peak >> 20} MiB above {max_bytes >> 20} MiB")


def pytest_configure(config: Any) -> None:
    descriptor = os.environ.get(DEATH_FD)
    if descriptor is None:
        return
    seconds = float(os.environ[DEADLINE])
    faulthandler.dump_traceback_later(seconds, exit=True, file=_STDERR)
    watchdog = threading.Thread(
        target=_watch,
        args=(int(descriptor), time.monotonic() + seconds, int(os.environ[MAX_BYTES])),
        name="bounded-child-watchdog",
        daemon=True,
    )
    watchdog.start()


def pytest_runtest_logreport(report: Any) -> None:
    if report.failed:
        _counts["failed"] += 1
    elif report.skipped:
        _counts["skipped"] += 1
    elif report.when == "call" and report.passed:
        _counts["passed"] += 1


def pytest_sessionfinish(session: Any, exitstatus: int) -> None:
    path = os.environ.get(OUTCOME)
    if path is None:
        return
    clean = _counts["failed"] == 0 and _counts["skipped"] == 0 and exitstatus == 0
    counted = ", ".join(f"{name} {count}" for name, count in _counts.items())
    outcome = PASSED_ONE if clean and _counts["passed"] == 1 else counted
    with open(path, "w", encoding="utf-8") as written:
        written.write(outcome)
