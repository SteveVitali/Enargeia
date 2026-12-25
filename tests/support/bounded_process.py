"""A hard memory and time bound for a test that reproduces a runaway fault.

``@bounded(seconds=..., max_rss_mib=...)`` runs the decorated test in a child pytest process (the
same node id, the same fixtures, the same repository) and watches it from the parent: when the
child's resident set grows past ``max_rss_mib`` or it runs longer than ``seconds``, the parent kills
the child's whole process group and fails the test. On Linux the child also starts under an address
space limit (``RLIMIT_AS``) of four times the resident bound, so the kernel refuses a sudden
allocation the poll could miss; macOS does not enforce that limit, so there the poll is the bound.

The test body therefore never runs unbounded, even against code that expands a shared rule once
per citation or recurses without a depth bound: such a fault fails the test in bounded time and
memory instead of exhausting the host. A passing child is a passing test; any other outcome fails
with the tail of the child's report.
"""

from __future__ import annotations

import functools
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from typing import Any, TypeVar

import pytest

from .paths import REPO_ROOT

_CHILD = "ENARGEIA_BOUNDED_TEST_NODE"
_POLL_SECONDS = 0.05
_F = TypeVar("_F", bound=Callable[..., Any])


def _node_id() -> str:
    current = os.environ.get("PYTEST_CURRENT_TEST", "")
    node = current.rsplit(" (", 1)[0]
    if not node:
        raise RuntimeError("a bounded test runs only under pytest")
    return node


def _resident_bytes(pid: int) -> int:
    """The resident set of ``pid`` and its descendants (``ps``; 0 once they are gone)."""
    listing = subprocess.run(
        ["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True, check=False
    ).stdout
    children: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) == 3 and all(f.isdigit() for f in fields):
            child, parent, kib = (int(f) for f in fields)
            children.setdefault(parent, []).append(child)
            rss[child] = kib * 1024
    total, pending = 0, [pid]
    while pending:
        current = pending.pop()
        total += rss.get(current, 0)
        pending.extend(children.get(current, ()))
    return total


def _limit_address_space(max_bytes: int) -> Callable[[], None] | None:
    if not sys.platform.startswith("linux"):
        return None

    def apply() -> None:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (4 * max_bytes, 4 * max_bytes))

    return apply


def run_bounded(node: str, seconds: float, max_rss_mib: int) -> None:
    """Run the test ``node`` in a bounded child pytest process (module docstring)."""
    max_bytes = max_rss_mib * 1024 * 1024
    environment = os.environ | {_CHILD: node, "PYTHONDONTWRITEBYTECODE": "1"}
    environment.pop("PYTEST_ADDOPTS", None)
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-q",
        f"--rootdir={REPO_ROOT}",
        node,
    ]
    child = subprocess.Popen(
        command,
        cwd=REPO_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        preexec_fn=_limit_address_space(max_bytes),
    )
    started, breach = time.monotonic(), ""
    try:
        while child.poll() is None:
            elapsed = time.monotonic() - started
            if elapsed > seconds:
                breach = f"ran longer than {seconds} s"
            elif (resident := _resident_bytes(child.pid)) > max_bytes:
                breach = f"resident set {resident >> 20} MiB above {max_rss_mib} MiB"
            if breach:
                os.killpg(child.pid, signal.SIGKILL)
                break
            time.sleep(_POLL_SECONDS)
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
        output = child.communicate()[0].decode("utf-8", "replace")
    if breach:
        pytest.fail(f"bounded test {node} stopped: {breach}", pytrace=False)
    if child.returncode != 0:
        tail = "\n".join(output.splitlines()[-40:])
        pytest.fail(f"bounded test {node} failed in its child:\n{tail}", pytrace=False)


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
