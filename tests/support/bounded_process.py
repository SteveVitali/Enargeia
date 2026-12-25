"""A hard memory and time bound for a test that reproduces a runaway fault.

``@bounded(seconds=..., max_rss_mib=...)`` runs the decorated test in a child pytest process (the
same node id, the same fixtures, the same repository) and bounds it three ways, so it never runs
unbounded even against code that expands a shared rule once per citation or recurses without a
depth bound (ADR-196 §12, ADR-198 §7):

- **The parent polls** the resident set of the child and every descendant (``ps``) every 50 ms
  and its run time. Past either bound it kills the child's process group and every descendant it
  found (so a grandchild that left the group dies too). A resident set ``ps`` cannot measure is a
  breach (fail closed), never a zero.
- **The child guards itself** (``tests.support.bounded_child``, loaded with ``-p``): a watchdog
  thread kills the child's whole group when its parent is gone (end of file on a parent-death
  pipe, so the child can never be left orphaned), when its own peak resident set passes the bound
  (its own: never the resident set Linux carries over from this session across ``fork`` and
  ``execve``, ADR-201), or past its deadline; ``faulthandler`` ends the process at the deadline
  even when one long C call holds the interpreter lock. Before it kills, it appends the reason to
  the outcome file, which this side reads (pytest's capture holds the child's descriptor 2 while a
  test runs).
  On Linux the kernel also delivers ``SIGKILL`` on parent death (``PR_SET_PDEATHSIG``).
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
switch single bounds off or loosen them to prove each one stops a runaway on its own.
"""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.util
import functools
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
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
CHILD_STOPPED: Final = "bounded child stopped: "
PASSED_ONE: Final = "passed 1"
OUTPUT_CAP: Final = 1 << 20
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
    parent-death and deadline checks always run). ``parent_poll``: whether the parent polls the
    resident set."""

    kernel_factor: int | None = 4
    child_factor: int | None = 1
    parent_poll: bool = True


ALL_GUARDS: Final = Guards()


def _node_id() -> str:
    current = os.environ.get("PYTEST_CURRENT_TEST", "")
    node = current.rsplit(" (", 1)[0]
    if not node:
        raise RuntimeError("a bounded test runs only under pytest")
    return node


def _ps_listing() -> str | None:
    """``ps``'s ``pid ppid rss`` listing of every process, or ``None`` when it cannot answer
    (it fails, prints nothing or cannot even be started)."""
    try:
        done = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    return done.stdout


def _tree(pid: int) -> tuple[list[int], dict[int, int]] | None:
    """``pid`` and its descendants with their resident bytes, or ``None`` when ``ps`` cannot
    answer or does not list ``pid``."""
    listing = _ps_listing()
    if listing is None:
        return None
    children: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) == 3 and all(f.isdigit() for f in fields):
            child, parent, kib = (int(f) for f in fields)
            children.setdefault(parent, []).append(child)
            rss[child] = kib * 1024
    if pid not in rss:
        return None
    found, pending = [], [pid]
    while pending:
        current = pending.pop()
        found.append(current)
        pending.extend(children.get(current, ()))
    return found, rss


def _resident_bytes(pid: int) -> int | None:
    """The resident set of ``pid`` and its descendants, or ``None`` when it cannot be measured
    (a caller treats that as a breach unless ``pid`` has already exited)."""
    tree = _tree(pid)
    if tree is None:
        return None
    pids, rss = tree
    return sum(rss.get(p, 0) for p in pids)


def _kill(child: subprocess.Popen[bytes]) -> None:
    """``SIGKILL`` to every descendant ``ps`` lists (one that left the group included), then to
    the child's whole process group."""
    tree = _tree(child.pid)
    for pid in [] if tree is None else tree[0][1:]:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
    with contextlib.suppress(ProcessLookupError):
        os.killpg(child.pid, signal.SIGKILL)


def _death_signal() -> Callable[[], int] | None:
    """Linux's ``prctl`` bound before the fork (nothing is resolved in the forked child)."""
    if not sys.platform.startswith("linux"):
        return None
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    prctl = libc.prctl

    def apply() -> int:
        return int(prctl(_PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0))

    return apply


def _preexec(max_bytes: int, guards: Guards) -> Callable[[], None] | None:
    if not sys.platform.startswith("linux"):
        return None
    death = _death_signal()
    parent = os.getpid()
    factor = guards.kernel_factor

    def apply() -> None:
        import resource

        if death is not None:
            death()
            if os.getppid() != parent:  # the parent died before the signal was armed
                os._exit(70)
        if factor is not None:
            resource.setrlimit(resource.RLIMIT_AS, (factor * max_bytes, factor * max_bytes))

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
    import resource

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
    try:
        while child.poll() is None:
            if time.monotonic() - started > seconds:
                breach = f"ran longer than {seconds} s"
            elif guards.parent_poll:
                resident = _resident_bytes(child.pid)
                last_resident = resident if resident is not None else last_resident
                if resident is None:
                    if child.poll() is not None:
                        break  # it exited between the two looks
                    breach = "parent poll: resident set not measurable (fail closed)"
                elif resident > max_bytes:
                    found = f"resident set {resident >> 20} MiB"
                    breach = f"parent poll: {found} above {max_rss_mib} MiB"
            if breach:
                _kill(child)
                break
            time.sleep(_POLL_SECONDS)
    finally:
        if child.poll() is None:
            _kill(child)
        os.close(death_write)  # end of file: a child still alive stops itself
        try:
            child.wait(timeout=_REAP_SECONDS)
        except subprocess.TimeoutExpired:
            breach = breach or "the child could not be reaped"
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
