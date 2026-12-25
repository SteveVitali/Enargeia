"""The child half of ``tests.support.bounded_process``: a pytest plugin (``-p
tests.support.bounded_child``) the bounded child loads before anything else.

Its watchdog thread stops the child when the parent-death pipe reaches end of file (the parent is
gone: the child is never left running orphaned), when the child's own peak resident set passes
its bound, or past its deadline; an exception in the watchdog itself is a stop too (fail closed).
On Linux the parent-death signal (``bounded_process.DEATH_SIGNAL``, catchable) runs the same stop,
so the kernel never ends the child before its group is killed. A stop stops and kills every
descendant of the child ``ps`` lists (``bounded_process.stop_descendants``: one that left the
group included, and on Linux, where the child is a subreaper, one whose own parent exited), then
the child's whole process group (the child itself included, ``SIGKILL``); each step runs whatever
the one before it raised (a ``MemoryError`` near the address-space limit included). When pytest
ends in the child (``pytest_unconfigure``: a pass, a failure or an interrupt) the child stops and
kills every descendant listed under it the same way, while it is still their ancestor, so one
that left the group does not outlive it unseen; a listing there that ``ps`` did not answer, or a
sweep that raised, is reported as a stop line, so the test fails (ADR-208 §2). Nothing a sweep
stopped is left stopped, whatever raises (ADR-208 §1). ``faulthandler`` ends the process at the
deadline too, even while one long C call holds the interpreter lock (the parent's sweep then kills
the group). The parent-death signal's handler runs only when the main thread next runs Python
code: a long C call delays it until that deadline, which ends the child without killing its group
(ADR-205 §1).

Before it kills, a stop reports one line naming why on each channel the parent named
(``bounded_process.CHANNELS``; both by default, each enough alone): it appends it to the outcome
file (pytest's own capture holds file descriptor 2 while a test runs, so a line written there dies
with the process), and writes it to the stderr the child started with (duplicated when this plugin
is imported, before pytest starts capturing), which is the parent's output pipe. At the end of the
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

from .bounded_process import (
    CHANNELS,
    CHILD_STOPPED,
    DEADLINE,
    DEATH_FD,
    DEATH_SIGNAL,
    MAX_BYTES,
    OUTCOME,
    PASSED_ONE,
    STOP_CHANNELS,
    kill_all,
    stop_descendants,
)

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


def _channels() -> frozenset[str]:
    named = os.environ.get(CHANNELS)
    return frozenset(STOP_CHANNELS if named is None else named.split(","))


def _record(why: str) -> None:
    """Append the stop line to the outcome file, then write it to the original stderr, each when
    its channel is named (best effort: module docstring)."""
    line = f"\n{CHILD_STOPPED}{why}\n".encode()
    channels = _channels()
    path = os.environ.get(OUTCOME)
    if path is not None and "outcome" in channels:
        with contextlib.suppress(OSError):
            descriptor = os.open(path, os.O_WRONLY | os.O_APPEND)
            try:
                os.write(descriptor, line)
            finally:
                os.close(descriptor)
    if "stderr" in channels:
        with contextlib.suppress(OSError):
            os.write(_STDERR, line)


def _sweep_descendants() -> bool:
    """Stop, then kill, every descendant ``ps`` lists under this child (one that left the group
    too); whether ``ps`` answered every listing. What the listing missed is the module
    docstring's residual. Nothing it stopped is left stopped, whatever raises (ADR-208 §1)."""
    stopped, answered = stop_descendants([os.getpid()])
    kill_all(stopped)
    return answered


def _stop(why: str) -> None:
    """Report ``why``, kill every descendant of the child, then its whole group (the child
    included), each step whatever the one before raised; the process never outlives this call."""
    try:
        with contextlib.suppress(BaseException):
            _record(why)
        with contextlib.suppress(BaseException):
            _sweep_descendants()
        with contextlib.suppress(BaseException):
            os.killpg(os.getpgrp(), signal.SIGKILL)  # the child and every process of its group
    finally:
        os._exit(70)


def _on_death_signal(signum: int, frame: Any) -> None:
    _stop("child watchdog: the parent is gone (death signal)")


def _watch(death_fd: int, deadline: float, max_bytes: int) -> None:
    """The watchdog thread: any exception it raises is a stop (fail closed)."""
    try:
        _guard(death_fd, deadline, max_bytes)
    except BaseException as error:
        _stop(f"child watchdog failed: {type(error).__name__}: {error}")


def _guard(death_fd: int, deadline: float, max_bytes: int) -> None:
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
    signal.signal(DEATH_SIGNAL, _on_death_signal)  # Linux arms it before ``execve``
    faulthandler.dump_traceback_later(seconds, exit=True, file=_STDERR)
    watchdog = threading.Thread(
        target=_watch,
        args=(int(descriptor), time.monotonic() + seconds, int(os.environ[MAX_BYTES])),
        name="bounded-child-watchdog",
        daemon=True,
    )
    watchdog.start()


def pytest_unconfigure(config: Any) -> None:
    """The child's exit sweep: pytest is ending in a bounded child, which is still the ancestor
    of every descendant it started (module docstring). A listing ``ps`` did not answer, or a
    sweep that raised, is reported as a stop line the parent reads, so the test fails closed
    rather than pass with its descendants unchecked (ADR-208 §2)."""
    if os.environ.get(DEATH_FD) is None:
        return
    try:
        answered = _sweep_descendants()
    except BaseException as error:  # never a pytest INTERNALERROR: reported, the run fails
        _record(f"child exit sweep failed: {type(error).__name__}: {error}")
        return
    if not answered:
        _record("child exit sweep: ps did not answer (fail closed)")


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
