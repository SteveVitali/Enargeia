"""The child half of ``tests.support.bounded_process``: a pytest plugin (``-p
tests.support.bounded_child``) the bounded child loads before anything else.

Its watchdog thread stops the child's whole process group (``SIGKILL``, after one line naming why
on its stderr, which the parent reads) when the parent-death pipe reaches end of file (the parent
is gone: the child is never left running orphaned), when the child's own peak resident set passes
its bound, or past its deadline; ``faulthandler`` ends the process at the deadline too, even while
one long C call holds the interpreter lock. At the end of the session it writes the outcome
(``passed 1`` only when exactly one test ran its call phase and passed, and nothing failed or was
skipped) to the file the parent named, so a skipped or deselected child never counts as passed.

Outside a bounded child (no ``ENARGEIA_BOUNDED_DEATH_FD``) the plugin does nothing.
"""

from __future__ import annotations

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


def _peak_bytes() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024  # macOS bytes, Linux KiB


def _stop(why: str) -> None:
    try:
        os.write(2, f"\n{CHILD_STOPPED}{why}\n".encode())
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
        if max_bytes and (peak := _peak_bytes()) > max_bytes:
            _stop(f"child watchdog: peak resident set {peak >> 20} MiB above {max_bytes >> 20} MiB")


def pytest_configure(config: Any) -> None:
    descriptor = os.environ.get(DEATH_FD)
    if descriptor is None:
        return
    seconds = float(os.environ[DEADLINE])
    faulthandler.dump_traceback_later(seconds, exit=True)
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
