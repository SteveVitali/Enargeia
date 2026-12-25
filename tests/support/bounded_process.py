"""A hard memory and time bound for a test that reproduces a runaway fault.

``@bounded(seconds=..., max_rss_mib=...)`` runs the decorated test in a child pytest process (the
same node id, the same fixtures, the same repository) and bounds it three ways, so it never runs
unbounded even against code that expands a shared rule once per citation or recurses without a
depth bound (ADR-196 §12, ADR-198 §7, ADR-202 §3). It never leaves a descendant alive:

- **The parent polls** the resident set of the child and every descendant (``ps``, bounded by
  ``PS_SECONDS``) every 50 ms and its run time, and records every descendant it sees with its
  start time. Past either bound it stops the child. A resident set ``ps`` cannot measure is a
  breach (fail closed), never a zero. However the child ends (a pass, a failure, its own guard,
  a kill), the parent then **sweeps** before it reaps the child (``WNOWAIT``, so the unreaped
  child keeps its group id): ``SIGKILL`` to every descendant ``ps`` lists under the child and to
  every recorded one that is still the same process (a descendant that left the group, or was
  reparented once the child exited, included), then to the child's whole process group.
- **The child guards itself** (``tests.support.bounded_child``, loaded with ``-p``): a watchdog
  thread stops the child when its parent is gone (end of file on a parent-death pipe), when its
  own peak resident set passes the bound (its own: never the resident set Linux carries over
  from this session across ``fork`` and ``execve``, ADR-201), or past its deadline; an exception
  in the watchdog is a stop too (fail closed). A stop kills every descendant of the child, then
  its whole group (the child included). ``faulthandler`` ends the process at the deadline even
  when one long C call holds the interpreter lock. Before it kills, the guard reports the reason
  on two channels, each enough alone: it appends it to the outcome file this side reads (pytest's
  capture holds the child's descriptor 2 while a test runs), and writes it to the stderr the
  child started with, which reaches this side's output pipe.
  On Linux the kernel also signals the child on parent death (``PR_SET_PDEATHSIG``, its result
  checked) with ``DEATH_SIGNAL``, a catchable signal whose handler is that same stop, so the
  kernel never ends the child before its guard has killed the group.
- **On Linux the kernel limits** the child's address space (``RLIMIT_AS``) to four times the
  resident bound, so a sudden allocation the poll could miss is refused; macOS does not enforce
  that limit, so there the poll and the child's guard are the bound.

The child's output (its stdout and stderr, one pipe) is drained by a reader thread while it runs,
keeping at most the last ``OUTPUT_CAP`` bytes, so a talkative child never blocks on a full pipe.
A passing child is a passing test only when it reports exactly one passed test (a skipped or
deselected child fails); any other outcome fails with the tail of the child's report. Every
failure names the kill reason when there is one, the child's exit status (its exit code or the
signal that ended it) and a diagnostic line (platform, outcome file, last polled resident set,
this process's own peak), so a failure on a remote runner explains itself.

``Guards`` is a harness seam: the harness tests (``tests/harness/test_bounded_process.py``)
switch single bounds or stop channels off, or loosen them, to prove each one on its own.
"""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.util
import functools
import os
import resource
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, Final, TypeVar

import pytest

from .paths import REPO_ROOT

_CHILD: Final = "ENARGEIA_BOUNDED_TEST_NODE"
# read by ``tests.support.bounded_child`` in the child
DEATH_FD: Final = "ENARGEIA_BOUNDED_DEATH_FD"
DEADLINE: Final = "ENARGEIA_BOUNDED_DEADLINE"
MAX_BYTES: Final = "ENARGEIA_BOUNDED_MAX_BYTES"
OUTCOME: Final = "ENARGEIA_BOUNDED_OUTCOME"
CHANNELS: Final = "ENARGEIA_BOUNDED_CHANNELS"
CHILD_STOPPED: Final = "bounded child stopped: "
PASSED_ONE: Final = "passed 1"
OUTPUT_CAP: Final = 1 << 20
# Linux's parent-death signal: catchable, so the child's guard kills its whole group and every
# descendant first (``SIGKILL`` would end the child alone, orphaning its group: ADR-202 §3)
DEATH_SIGNAL: Final = signal.SIGUSR2
# the channels a child's stop reason reaches the parent by (``Guards.stop_channels``)
STOP_CHANNELS: Final = ("outcome", "stderr")
PS_SECONDS: Final = 5.0
_POLL_SECONDS: Final = 0.05
_REAP_SECONDS: Final = 10.0
_CHILD_GRACE_SECONDS: Final = 5.0
_PR_SET_PDEATHSIG: Final = 1
_F = TypeVar("_F", bound=Callable[..., Any])


@dataclass(frozen=True, slots=True)
class Guards:
    """Which bounds apply (module docstring). ``kernel_factor``: the ``RLIMIT_AS`` multiple of
    the resident bound (Linux; ``None``: no limit). ``child_factor``: the multiple of the resident
    bound the child's own watchdog stops at (``None``: no memory check in the child; its
    parent-death and deadline checks always run). ``parent_poll``: whether the parent judges the
    resident set it polls (it always records the descendants it sees). ``stop_channels``: the
    channels the child reports a stop by (a harness test names one to prove it alone)."""

    kernel_factor: int | None = 4
    child_factor: int | None = 1
    parent_poll: bool = True
    stop_channels: tuple[str, ...] = STOP_CHANNELS


ALL_GUARDS: Final = Guards()


def _node_id() -> str:
    current = os.environ.get("PYTEST_CURRENT_TEST", "")
    node = current.rsplit(" (", 1)[0]
    if not node:
        raise RuntimeError("a bounded test runs only under pytest")
    return node


def _ps_listing() -> str | None:
    """``ps``'s ``pid ppid rss lstart`` listing of every process, or ``None`` when it cannot
    answer within ``PS_SECONDS`` (it fails, prints nothing, hangs or cannot even be started)."""
    try:
        done = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid=,rss=,lstart="],
            capture_output=True,
            text=True,
            check=False,
            timeout=PS_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return done.stdout


@dataclass(frozen=True, slots=True)
class Listed:
    """One process ``ps`` lists: its parent, resident bytes and start time (which tells a
    process from a later one given the same pid)."""

    parent: int
    resident: int
    started: str


def process_table() -> dict[int, Listed] | None:
    """Every process ``ps`` lists, by pid, or ``None`` when ``ps`` cannot answer."""
    listing = _ps_listing()
    if listing is None:
        return None
    table: dict[int, Listed] = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) > 3 and all(f.isdigit() for f in fields[:3]):
            pid, parent, kib = (int(f) for f in fields[:3])
            table[pid] = Listed(parent, kib * 1024, " ".join(fields[3:]))
    return table


def descendants(table: Mapping[int, Listed], pid: int) -> list[int]:
    """Every descendant of ``pid`` in ``table`` (``pid`` itself excluded)."""
    children: dict[int, list[int]] = {}
    for child, listed in table.items():
        children.setdefault(listed.parent, []).append(child)
    found, pending = [], list(children.get(pid, ()))
    while pending:
        current = pending.pop()
        found.append(current)
        pending.extend(children.get(current, ()))
    return found


def kill_quietly(pid: int, *, group: bool = False) -> None:
    """``SIGKILL`` to ``pid`` (or its process group); already gone is not an error. macOS
    answers ``EPERM`` for a group whose only member is an unreaped zombie."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if group:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGKILL)


def _sweep(child: int, seen: dict[int, str]) -> bool:
    """Kill every descendant of the child, then its whole process group: those ``ps`` lists
    under it now and every one an earlier poll saw (a descendant reparented once the child
    exited is no longer listed under it), each only while it is still the same process (the
    same start time). The caller has not reaped the child, so its group id is still its own.
    ``False`` when ``ps`` could not answer (the recorded descendants could not be checked)."""
    table = process_table()
    if table is not None:
        for pid in descendants(table, child):
            seen.setdefault(pid, table[pid].started)
        for pid, started in seen.items():
            listed = table.get(pid)
            if listed is not None and listed.started == started:
                kill_quietly(pid)
    kill_quietly(child, group=True)
    return table is not None


def _exited(child: subprocess.Popen[bytes]) -> bool:
    """Whether the child has exited, without reaping it (``WNOWAIT``): an unreaped child keeps
    its pid, so its process group id stays its own until the final sweep."""
    try:
        state = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return True
    return state is not None


def _death_signal() -> Callable[[], int] | None:
    """Linux's ``prctl`` bound before the fork (nothing is resolved in the forked child)."""
    if not sys.platform.startswith("linux"):
        return None
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    prctl = libc.prctl

    def apply() -> int:
        return int(prctl(_PR_SET_PDEATHSIG, DEATH_SIGNAL, 0, 0, 0))

    return apply


def _preexec(max_bytes: int, guards: Guards) -> Callable[[], None] | None:
    """The forked child's Linux setup: the parent-death signal (its result checked: a failure
    stops the spawn, and ``Popen`` raises) and the address-space limit. Imports nothing."""
    if not sys.platform.startswith("linux"):
        return None
    death = _death_signal()
    parent = os.getpid()
    factor = guards.kernel_factor
    get_errno, set_limit, address_space = ctypes.get_errno, resource.setrlimit, resource.RLIMIT_AS

    def apply() -> None:
        if death is not None:
            if death() != 0:
                raise OSError(get_errno(), "prctl(PR_SET_PDEATHSIG) failed")
            if os.getppid() != parent:  # the parent died before the signal was armed
                os._exit(70)
        if factor is not None:
            set_limit(address_space, (factor * max_bytes, factor * max_bytes))

    return apply


class _Tail:
    """Drains a pipe on its own thread, keeping at most the last ``OUTPUT_CAP`` bytes."""

    def __init__(self, stream: IO[bytes]) -> None:
        self._stream = stream
        self._kept = bytearray()
        self._thread = threading.Thread(target=self._drain, daemon=True)
        self._thread.start()

    def _drain(self) -> None:
        while chunk := self._stream.read1(65536):  # type: ignore[attr-defined]
            self._kept += chunk
            if len(self._kept) > OUTPUT_CAP:
                del self._kept[: len(self._kept) - OUTPUT_CAP]

    def text(self, wait: float) -> str:
        self._thread.join(wait)  # a descendant that escaped and holds the pipe is not waited for
        return bytes(self._kept).decode("utf-8", "replace")


def exit_status(returncode: int | None) -> str:
    """The child's exit status in words: its exit code or the signal that ended it."""
    if returncode is None:
        return "not reaped"
    if returncode < 0:
        try:
            name = signal.Signals(-returncode).name
        except ValueError:
            name = "unknown signal"
        return f"killed by signal {-returncode} ({name})"
    return f"exit code {returncode}"


def _own_peak_mib() -> int:
    """This process's peak resident set (what Linux hands a forked child as its ``ru_maxrss``)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (peak if sys.platform == "darwin" else peak * 1024) >> 20


def _diagnostics(returncode: int | None, outcome: str, resident: int | None) -> str:
    polled = "never measured" if resident is None else f"{resident >> 20} MiB"
    return (
        f"[child {exit_status(returncode)}; platform {sys.platform}; outcome file "
        f"{outcome or '(empty)'!r}; last polled resident set {polled}; "
        f"this process's peak resident set {_own_peak_mib()} MiB]"
    )


def run_bounded(
    node: str, seconds: float, max_rss_mib: int, *, guards: Guards = ALL_GUARDS
) -> None:
    """Run the test ``node`` in a bounded child pytest process (module docstring)."""
    max_bytes = max_rss_mib * 1024 * 1024
    death_read, death_write = os.pipe()
    handle, outcome_path = tempfile.mkstemp(prefix="bounded-outcome-")
    os.close(handle)
    child_bytes = 0 if guards.child_factor is None else guards.child_factor * max_bytes
    environment = os.environ | {
        _CHILD: node,
        "PYTHONDONTWRITEBYTECODE": "1",
        DEATH_FD: str(death_read),
        DEADLINE: str(seconds + _CHILD_GRACE_SECONDS),
        MAX_BYTES: str(child_bytes),
        OUTCOME: outcome_path,
        CHANNELS: ",".join(guards.stop_channels),
    }
    environment.pop("PYTEST_ADDOPTS", None)
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-p",
        "tests.support.bounded_child",
        "-q",
        f"--rootdir={REPO_ROOT}",
        node,
    ]
    try:
        child = subprocess.Popen(
            command,
            cwd=REPO_ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            pass_fds=(death_read,),
            preexec_fn=_preexec(max_bytes, guards),
        )
    finally:
        os.close(death_read)
    assert child.stdout is not None
    tail = _Tail(child.stdout)
    started, breach, last_resident = time.monotonic(), "", None
    seen: dict[int, str] = {}  # every descendant a poll saw, with its start time
    try:
        while not _exited(child):
            if time.monotonic() - started > seconds:
                breach = f"ran longer than {seconds} s"
            else:
                table = process_table()
                listed = table is not None and child.pid in table
                if table is not None and listed:
                    tree = descendants(table, child.pid)
                    seen.update((pid, table[pid].started) for pid in tree if pid not in seen)
                    last_resident = sum(table[pid].resident for pid in [child.pid, *tree])
                if guards.parent_poll and not listed:
                    if _exited(child):
                        break  # it exited between the two looks
                    breach = "parent poll: resident set not measurable (fail closed)"
                elif guards.parent_poll and (last_resident or 0) > max_bytes:
                    found = f"resident set {(last_resident or 0) >> 20} MiB"
                    breach = f"parent poll: {found} above {max_rss_mib} MiB"
            if breach:
                break
            time.sleep(_POLL_SECONDS)
    finally:
        # always, before reaping: the child's whole group and every descendant it left behind,
        # whether it stopped on its own (a pass included), was stopped or this side raised
        checked = _sweep(child.pid, seen)
        os.close(death_write)  # end of file: a child still alive stops itself
        try:
            child.wait(timeout=_REAP_SECONDS)
        except subprocess.TimeoutExpired:
            breach = breach or "the child could not be reaped"
        if not checked and seen:
            breach = breach or "descendants not checked: ps did not answer (fail closed)"
        output = tail.text(_REAP_SECONDS)
        recorded = Path(outcome_path).read_text(encoding="utf-8", errors="replace")
        Path(outcome_path).unlink(missing_ok=True)
    lines = [line.strip() for line in recorded.splitlines() if line.strip()]
    # the child's watchdog appends its reason here (its stderr may be pytest's capture file)
    stopped = [line for line in lines if line.startswith(CHILD_STOPPED)]
    stopped += [line for line in output.splitlines() if line.startswith(CHILD_STOPPED)]
    outcome = "\n".join(line for line in lines if not line.startswith(CHILD_STOPPED))
    if not breach and stopped:
        breach = stopped[0].removeprefix(CHILD_STOPPED)
    tail_lines = output.splitlines()[-40:]
    report = "\n".join(tail_lines) if any(line.strip() for line in tail_lines) else "(no output)"
    found = _diagnostics(child.returncode, recorded.strip(), last_resident)
    if breach:
        pytest.fail(f"bounded test {node} stopped: {breach}\n{found}\n{report}", pytrace=False)
    if child.returncode != 0:
        pytest.fail(
            f"bounded test {node} failed in its child ({exit_status(child.returncode)}):\n"
            f"{found}\n{report}",
            pytrace=False,
        )
    if outcome != PASSED_ONE:
        pytest.fail(
            f"bounded test {node} did not pass in its child ({outcome or 'no outcome'}):\n"
            f"{found}\n{report}",
            pytrace=False,
        )


def bounded(*, seconds: float, max_rss_mib: int) -> Callable[[_F], _F]:
    """Run the decorated test only inside a memory- and time-bounded child (module docstring)."""

    def decorate(test: _F) -> _F:
        @functools.wraps(test)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            node = _node_id()
            if os.environ.get(_CHILD) == node:
                return test(*args, **kwargs)
            run_bounded(node, seconds, max_rss_mib)
            return None

        return wrapper  # type: ignore[return-value]

    return decorate
