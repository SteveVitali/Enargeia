"""Bounded time for tests: an in-process time limit and the bounded read of a child's output.

``time_limit(seconds)`` turns a body that runs too long into a ``TimeoutError`` instead of a hung
test. It is portable (no POSIX timer signal): a watchdog thread interrupts the main thread with
``_thread.interrupt_main`` when the limit passes, and the context manager converts that interrupt
into the ``TimeoutError``. The interruption reaches the main thread between bytecodes, as a signal
handler would, so a body stuck inside one long C call is interrupted when that call returns. The
watchdog is stopped when the body ends; an interrupt that it sent just as the body ended is
absorbed before ``TimeoutError`` is raised, so no stray ``KeyboardInterrupt`` reaches later code.
A real ``KeyboardInterrupt`` (one the watchdog did not send) propagates unchanged. It changes no
signal handler and no process-wide timer.

``output_after_ready(process, subject)`` reads a child's ``ready`` line, then gives the child 5 s
to finish (killing and reaping it otherwise) and returns the rest of its output.
"""

from __future__ import annotations

import _thread
import signal
import subprocess
import threading
import time
from types import TracebackType
from typing import Literal

import pytest

# How long the context manager waits for an interrupt the watchdog has already sent.
_ABSORB_SECONDS = 1.0


def time_limit(seconds: float) -> TimeLimit:
    """A context manager raising ``TimeoutError`` when its body runs longer than ``seconds``."""
    return TimeLimit(seconds)


class TimeLimit:
    """The watchdog behind ``time_limit`` (one use per instance)."""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self._lock = threading.Lock()
        self._done = False
        self._fired = False
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True

    def _expire(self) -> None:
        with self._lock:
            if not self._done:
                self._fired = True
                _thread.interrupt_main()

    def _stop(self) -> bool:
        """Stop the watchdog; whether it has interrupted the main thread."""
        with self._lock:
            self._done = True
            fired = self._fired
        self._timer.cancel()
        return fired

    def __enter__(self) -> TimeLimit:
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError("time_limit interrupts the main thread; use it there")
        if not callable(signal.getsignal(signal.SIGINT)):
            raise RuntimeError("time_limit needs a Python SIGINT handler to interrupt the body")
        self._timer.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        interrupted = exc_type is not None and issubclass(exc_type, KeyboardInterrupt)
        fired = False
        while True:
            try:
                fired = self._stop()
                if fired and not interrupted:
                    time.sleep(_ABSORB_SECONDS)  # the pending interrupt ends this sleep
                break
            except KeyboardInterrupt:
                interrupted = True  # the watchdog's interrupt arrived here
        if fired:
            raise TimeoutError(f"did not terminate within {self.seconds} s") from None
        return False


def output_after_ready(process: subprocess.Popen[str], subject: str) -> str:
    """The output a child prints after its ``ready`` line; fails if it does not finish in 5 s."""
    assert process.stdout is not None
    assert process.stdout.readline().strip() == "ready"  # imports and the validator build
    # Only a few short result lines follow. Keep the same reader: readline can already have
    # buffered those lines, while timed communicate reads directly from the descriptor.
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        pytest.fail(f"{subject} was not refused within 5 s")
    assert process.returncode == 0
    return process.stdout.read()
