"""Bounded time for tests: an in-process time limit and the bounded read of a child's output.

``time_limit(seconds)`` turns a body that runs too long into a ``TimeoutError`` instead of a hung
test. It uses no interval timer (no ``SIGALRM``): a watchdog thread sends ``SIGINT`` to the main
thread with ``signal.pthread_kill`` when the limit passes, and a ``SIGINT`` handler installed
while a limit is armed turns that signal into the limit's ``TimeoutError``.

- Delivery. The signal wakes a blocking system call (``time.sleep``, a read) as ``SIGALRM`` did;
  a body inside one long C call (a regular expression, ``sum`` of a range) is interrupted when
  that call returns, as with any Python signal handler.
- The exit path cannot leak or lose an interrupt. A signal that arrives while the context manager
  is entering or leaving (the handler sees ``__enter__``/``__exit__`` in the interrupted frame
  chain) is only recorded; the context manager finishes its bookkeeping (stops the watchdog,
  waits for a signal its watchdog already sent, restores the previous disposition when the last
  limit ends) and then raises what the recorded signals mean. So a limit that fires as its body ends
  raises its ``TimeoutError``, never a ``KeyboardInterrupt``, and no signal reaches later code.
- A real interrupt propagates. A ``SIGINT`` the watchdogs did not send is passed to the handler
  that was installed before the first limit (normally ``KeyboardInterrupt``), also when it arrives
  during the exit path. When ``SIGINT`` was ignored before the first limit (``SIG_IGN``, as for a
  job a non-interactive shell starts with ``&``), a real one is dropped, as it would have been.
  At most one watchdog signal is in flight at a time; a real ``SIGINT`` that arrives while it is
  in flight can be counted as it (the operating system may merge the two), and the watchdog's
  then as the real one, so the real interrupt still propagates (or is dropped when ignored).
- Nested limits. Each limit reports its own ``TimeoutError``. A signal is attributed to the
  outermost limit that has fired, so an outer limit firing in an inner body or during an inner
  limit's exit surfaces as the outer ``TimeoutError``.

It is used on the main thread only (refused elsewhere). Before the first limit ``SIGINT`` must
have a Python handler or be ignored (``SIG_IGN``); ``SIG_DFL`` or a handler not installed from
Python is refused. The previous disposition (handler or ``SIG_IGN``) is restored when the last
limit ends. The frame-chain test
relies on CPython running signal handlers between bytecodes with the interrupted frame.

``output_after_ready(process, subject)`` reads a child's ``ready`` line, then gives the child 5 s
to finish (killing and reaping it otherwise) and returns the rest of its output.
"""

from __future__ import annotations

import signal
import subprocess
import threading
import time
from collections.abc import Callable
from types import FrameType, TracebackType
from typing import ClassVar, Literal

import pytest

# How long an exiting limit waits for the signal its watchdog has already sent (a defensive
# bound: an unblocked signal sent to the main thread is delivered at its next system call return).
_ABSORB_SECONDS = 5.0

_Handler = Callable[[int, FrameType | None], object]
# What SIGINT did before the first limit: a Python handler, or ignored (``SIG_IGN``).
_Previous = _Handler | Literal[signal.Handlers.SIG_IGN]


class _Armed:
    """State shared by the armed limits (main thread, except ``lock`` and ``signal_sent``)."""

    lock = threading.Lock()  # orders the watchdogs against ``TimeLimit._stop`` and attribution
    active: ClassVar[list[TimeLimit]] = []  # outermost first
    previous: _Previous | None = None  # the SIGINT disposition before the first limit
    signal_sent = False  # a watchdog's SIGINT is in flight (not yet attributed)
    recorded: ClassVar[list[FrameType | None]] = []  # signals that arrived during enter/exit


def time_limit(seconds: float) -> TimeLimit:
    """A context manager raising ``TimeoutError`` when its body runs longer than ``seconds``."""
    return TimeLimit(seconds)


def _in_enter_or_exit(frame: FrameType | None) -> bool:
    while frame is not None:
        if frame.f_code in _PROTECTED_CODE:
            return True
        frame = frame.f_back
    return False


def _attribute() -> TimeoutError | None:
    """The ``TimeoutError`` a received signal means, or ``None`` for a real interrupt."""
    with _Armed.lock:
        if not _Armed.signal_sent:
            return None
        _Armed.signal_sent = False
        fired = [limit for limit in _Armed.active if limit.fired and not limit.raised]
        for limit in fired:
            limit.raised = True
    return fired[0].error if fired else None


def _on_sigint(signum: int, frame: FrameType | None) -> None:
    if _in_enter_or_exit(frame):
        _Armed.recorded.append(frame)  # handled when that enter or exit has finished
        return
    error = _attribute()
    if error is not None:
        raise error
    previous = _Armed.previous
    if callable(previous):
        previous(signum, frame)
    # SIG_IGN before the first limit: a real interrupt is dropped, as it would have been.


class TimeLimit:
    """The watchdog behind ``time_limit`` (one use per instance)."""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.error = TimeoutError(f"did not terminate within {seconds} s")
        self.fired = False  # the watchdog has sent (or joined) a signal
        self.raised = False  # a received signal has been attributed to this limit
        self._done = False
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True

    def _expire(self) -> None:
        with _Armed.lock:
            if self._done:
                return
            self.fired = True
            if not _Armed.signal_sent:
                _Armed.signal_sent = True
                signal.pthread_kill(threading.main_thread().ident or 0, signal.SIGINT)

    def _stop(self) -> None:
        with _Armed.lock:
            self._done = True
        self._timer.cancel()

    def _disarm(self) -> list[TimeoutError | FrameType | None]:
        """Stop, take this limit's own signal, release the handler; what the signals meant."""
        self._stop()
        outcomes = _drain()
        deadline = time.monotonic() + _ABSORB_SECONDS
        while self.fired and not self.raised and time.monotonic() < deadline:
            time.sleep(0.001)  # its signal ends this sleep and is recorded
            outcomes += _drain()
        if self.fired and not self.raised:
            self.raised = True
            outcomes.append(self.error)
        _Armed.active.remove(self)
        previous = _Armed.previous
        if not _Armed.active and previous is not None:
            signal.signal(signal.SIGINT, previous)
            _Armed.previous = None
        outcomes += _drain()
        return outcomes

    def __enter__(self) -> TimeLimit:
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError("time_limit interrupts the main thread; use it there")
        if not _Armed.active:
            previous = signal.getsignal(signal.SIGINT)
            if not callable(previous) and previous is not signal.SIG_IGN:
                raise RuntimeError(
                    "time_limit needs a Python SIGINT handler or SIG_IGN to interrupt the body"
                )
            _Armed.previous = previous
            signal.signal(signal.SIGINT, _on_sigint)
        _Armed.active.append(self)
        self._timer.start()
        if _Armed.recorded:  # a signal arrived while arming: undo, then deliver it
            previous = _Armed.previous or signal.default_int_handler
            _deliver(self._disarm(), previous)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        previous = _Armed.previous or signal.default_int_handler
        outcomes = self._disarm()
        if outcomes:
            _deliver(outcomes, previous)
        return False


def _drain() -> list[TimeoutError | FrameType | None]:
    """Attribute the signals recorded during enter/exit: a ``TimeoutError`` or the frame of a
    real interrupt."""
    outcomes: list[TimeoutError | FrameType | None] = []
    while _Armed.recorded:
        frame = _Armed.recorded.pop(0)
        error = _attribute()
        outcomes.append(frame if error is None else error)
    return outcomes


def _deliver(outcomes: list[TimeoutError | FrameType | None], previous: _Previous) -> None:
    """Raise what the recorded signals meant: a real interrupt first (dropped when ``SIGINT``
    was ignored before the first limit), then a limit's timeout."""
    for outcome in outcomes:
        if not isinstance(outcome, TimeoutError) and callable(previous):
            previous(signal.SIGINT, outcome)
    for outcome in outcomes:
        if isinstance(outcome, TimeoutError):
            raise outcome from None


_PROTECTED_CODE = frozenset({TimeLimit.__enter__.__code__, TimeLimit.__exit__.__code__})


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
