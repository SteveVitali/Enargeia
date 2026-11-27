"""Bounded time for tests (``tests/support/deadlines.py``): ``time_limit`` turns a body that runs
too long into ``TimeoutError`` and leaves no interrupt behind, a real ``KeyboardInterrupt``
propagates, and ``output_after_ready`` reads a child's output after its ``ready`` line within a
5 s budget, killing and reaping a stalled child.

The ``time_limit`` controls run in a fresh interpreter, so a broken watchdog fails the test by the
child's own timeout instead of hanging the session or interrupting it. The exit-path controls each
run in their own child pytest session, where an escaping ``KeyboardInterrupt`` aborts the session
("no tests ran", exit 2) and so fails the control (ADR-092). Each child session starts with an
explicit ``SIGINT`` disposition (the default handler, or ignored as for a job a non-interactive
shell starts with ``&``), so a control does not depend on how the outer session was started
(ADR-097).
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from typing import Literal

import pytest

from tests.support.deadlines import output_after_ready
from tests.support.paths import REPO_ROOT


def _run(body: str) -> list[str]:
    """Run ``body`` in a fresh interpreter (``time_limit`` imported) and return its output lines."""
    script = "from tests.support.deadlines import time_limit\n" + textwrap.dedent(body)
    completed = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
        cwd=REPO_ROOT,
    )
    return completed.stdout.splitlines()


def test_an_endless_body_is_stopped_with_timeout_error() -> None:
    """Removal-sensitive control: without the watchdog's interrupt the endless loop never ends and
    the child's 60 s timeout fails the test."""
    lines = _run(
        """
        import time
        start = time.monotonic()
        try:
            with time_limit(0.2):
                while True:
                    pass
        except TimeoutError as exc:
            print("timeout", str(exc), round(time.monotonic() - start, 1) < 5)
        """
    )
    assert lines == ["timeout did not terminate within 0.2 s True"]


def test_a_body_that_finishes_in_time_leaves_no_interrupt_behind() -> None:
    """Removal-sensitive control: a stopped watchdog never fires, so nothing interrupts the code
    after the body (without the stop, a ``KeyboardInterrupt`` arrives during the sleep)."""
    lines = _run(
        """
        import time
        with time_limit(0.2):
            time.sleep(0.01)
        time.sleep(0.6)
        print("finished")
        """
    )
    assert lines == ["finished"]


def test_a_limit_reached_as_the_body_ends_raises_timeout_error_and_nothing_else() -> None:
    """Bodies ending around the limit either finish or raise ``TimeoutError``; no interrupt
    escapes the context or arrives later."""
    lines = _run(
        """
        import time
        outcomes = {"finished": 0, "timeout": 0}
        for i in range(200):
            try:
                with time_limit(0.002):
                    time.sleep(0.002 * (i % 3) / 2)
                outcomes["finished"] += 1
            except TimeoutError:
                outcomes["timeout"] += 1
        time.sleep(0.5)
        print(sorted(outcomes.items()))
        """
    )
    assert len(lines) == 1 and "('finished'" in lines[0] and "('timeout'" in lines[0]


def test_a_real_keyboard_interrupt_propagates() -> None:
    """Removal-sensitive control: a ``KeyboardInterrupt`` the watchdog did not send is the
    body's own and propagates unchanged."""
    lines = _run(
        """
        try:
            with time_limit(5):
                raise KeyboardInterrupt
        except KeyboardInterrupt:
            print("propagated")
        """
    )
    assert lines == ["propagated"]


def test_time_limit_refuses_a_thread_other_than_the_main_thread() -> None:
    lines = _run(
        """
        import json
        import threading
        seen = []
        def body():
            try:
                with time_limit(1):
                    pass
            except RuntimeError as exc:
                seen.append(str(exc))
        worker = threading.Thread(target=body)
        worker.start()
        worker.join()
        print(json.dumps(seen))
        """
    )
    assert json.loads(lines[0]) == ["time_limit interrupts the main thread; use it there"]


_SESSION_PREAMBLE = """\
import os
import signal
import time

import pytest

from tests.support import deadlines
from tests.support.deadlines import time_limit

PREVIOUS = signal.getsignal(signal.SIGINT)


def disarmed():
    \"\"\"No limit is left armed and the previous SIGINT handler is back.\"\"\"
    armed = getattr(deadlines, "_Armed", None)  # absent in the interrupt_main version
    return signal.getsignal(signal.SIGINT) is PREVIOUS and not (armed and armed.active)

"""


# Sets the child's SIGINT disposition (SIG_DFL, so the interpreter installs its default
# handler, or SIG_IGN, which an exec keeps ignored as a shell's ``&`` job inherits it), then execs.
_LAUNCH = (
    "import os, signal, sys; signal.signal(signal.SIGINT, getattr(signal, sys.argv[1])); "
    "os.execv(sys.argv[2], sys.argv[2:])"
)


def _session(tmp_path, body: str, sigint: Literal["default", "ignored"] = "default") -> None:
    """Run ``body`` (one test, the preamble above it) in a child pytest session, started with
    ``SIGINT`` at its default handler or ignored, and require that session to pass: a
    ``KeyboardInterrupt`` escaping the limit aborts it, failing the control."""
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    test_file = tmp_path / "test_child_limit.py"
    test_file.write_text(_SESSION_PREAMBLE + textwrap.dedent(body), encoding="utf-8")
    disposition = {"default": "SIG_DFL", "ignored": "SIG_IGN"}[sigint]
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            _LAUNCH,
            disposition,
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-c",
            str(tmp_path / "pytest.ini"),
            "--rootdir",
            str(tmp_path),
            str(test_file),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=REPO_ROOT,
    )
    report = completed.stdout + completed.stderr
    assert completed.returncode == 0 and "1 passed" in report, report


@pytest.mark.parametrize(
    "call",
    [
        pytest.param("sum(range(10**8))", id="sum-of-a-range"),
        pytest.param("re.match(r'(a+)+$', 'a' * 25 + 'b')", id="backtracking-regex"),
    ],
)
def test_a_limit_firing_inside_a_c_call_that_ends_the_body_raises_timeout_error(
    tmp_path, call: str
) -> None:
    """Removal-sensitive control (review MAJOR): the signal is handled when the C call returns,
    at the first check of ``__exit__``; it becomes this limit's ``TimeoutError`` (with the
    interrupt_main version it escaped as ``KeyboardInterrupt`` and aborted the session)."""
    _session(
        tmp_path,
        f"""
        import re

        def test_c_call():
            with pytest.raises(TimeoutError, match="within 0.05 s"):
                with time_limit(0.05):
                    {call}
            assert disarmed()
            time.sleep(0.3)
        """,
    )


def test_a_blocking_sleep_is_woken_by_the_limit(tmp_path) -> None:
    """Removal-sensitive control: the watchdog's signal ends a blocking system call, so the
    5 s sleep stops at the 0.2 s limit (``interrupt_main`` waited for the whole sleep)."""
    _session(
        tmp_path,
        """
        def test_sleep():
            start = time.monotonic()
            with pytest.raises(TimeoutError, match="within 0.2 s"):
                with time_limit(0.2):
                    time.sleep(5)
            assert time.monotonic() - start < 2
            assert disarmed()
        """,
    )


def test_a_real_sigint_during_an_armed_body_propagates(tmp_path) -> None:
    """Removal-sensitive control: a ``SIGINT`` no watchdog sent goes to the previous handler
    (``KeyboardInterrupt``), not to the limit."""
    _session(
        tmp_path,
        """
        def test_real_sigint():
            with pytest.raises(KeyboardInterrupt):
                with time_limit(5):
                    os.kill(os.getpid(), signal.SIGINT)
                    time.sleep(1)
            assert disarmed()
        """,
    )


def test_a_real_sigint_during_the_exit_propagates(tmp_path) -> None:
    """Removal-sensitive control (review MINOR b): a real ``SIGINT`` arriving while the limit
    stops its watchdog is delivered after the exit's bookkeeping, as ``KeyboardInterrupt``
    (the interrupt_main version swallowed it)."""
    _session(
        tmp_path,
        """
        def test_real_sigint_in_exit(monkeypatch):
            stop = deadlines.TimeLimit._stop

            def stop_with_a_real_interrupt(self):
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.05)
                return stop(self)

            monkeypatch.setattr(deadlines.TimeLimit, "_stop", stop_with_a_real_interrupt)
            with pytest.raises(KeyboardInterrupt):
                with time_limit(5):
                    pass
            assert disarmed()
        """,
    )


def test_nested_limits_each_report_their_own_timeout(tmp_path) -> None:
    """The inner limit's ``TimeoutError`` (caught in the outer body) and then the outer's."""
    _session(
        tmp_path,
        """
        def test_nested():
            seen = []
            try:
                with time_limit(0.4):
                    try:
                        with time_limit(0.05):
                            while True:
                                pass
                    except TimeoutError as exc:
                        seen.append(str(exc))
                    assert not disarmed()
                    while True:
                        pass
            except TimeoutError as exc:
                seen.append(str(exc))
            assert seen == ["did not terminate within 0.05 s", "did not terminate within 0.4 s"]
            assert disarmed()
        """,
    )


def test_an_outer_limit_firing_during_an_inner_exit_surfaces_as_the_outer_timeout(
    tmp_path,
) -> None:
    """Removal-sensitive control: the outer watchdog fires while the inner limit is stopping;
    the signal is recorded and the inner exit raises the outer limit's ``TimeoutError`` once
    its bookkeeping is done, leaving nothing armed."""
    _session(
        tmp_path,
        """
        def test_outer_in_inner_exit(monkeypatch):
            stop = deadlines.TimeLimit._stop

            def slow_inner_stop(self):
                if self.seconds == 10:
                    time.sleep(0.6)  # the outer 0.2 s limit fires here
                return stop(self)

            monkeypatch.setattr(deadlines.TimeLimit, "_stop", slow_inner_stop)
            with pytest.raises(TimeoutError, match="within 0.2 s"):
                with time_limit(0.2):
                    with time_limit(10):
                        pass
            assert disarmed()
            time.sleep(0.3)
        """,
    )


@pytest.mark.parametrize("kind", ["sleep", "c-call"])
def test_limits_reached_as_the_body_ends_never_leak_an_interrupt(tmp_path, kind: str) -> None:
    """300 bodies ending around the limit (0.5 to 2.5 times it), blocked in ``time.sleep`` or
    inside one C call: each finishes or raises its ``TimeoutError``, nothing stays armed and no
    interrupt arrives later (an escaping one aborts the child session). The C call holds the
    GIL, so its watchdog runs, and fires, only when the call returns: at the end of the body."""
    _session(
        tmp_path,
        f"""
        def test_boundary():
            timings = []
            for _ in range(5):
                start = time.perf_counter()
                sum(range(10**5))
                timings.append(time.perf_counter() - start)
            per_call = max(min(timings), 1e-6)
            outcomes = {{"finished": 0, "timeout": 0}}
            for i in range(300):
                scale = (i % 5) / 2 + 0.5  # 0.5 to 2.5 limits
                try:
                    with time_limit(0.01):
                        if {kind!r} == "sleep":
                            time.sleep(0.01 * scale)
                        else:
                            sum(range(int(10**5 * 0.01 * scale / per_call)))
                    outcomes["finished"] += 1
                except TimeoutError as exc:
                    assert str(exc) == "did not terminate within 0.01 s"
                    outcomes["timeout"] += 1
                assert disarmed()
            time.sleep(0.5)
            assert sum(outcomes.values()) == 300 and outcomes["timeout"] > 0, outcomes
        """,
    )


def test_an_ignored_sigint_still_lets_the_limit_fire_and_stays_ignored_after(tmp_path) -> None:
    """Removal-sensitive control (ADR-097): with ``SIGINT`` ignored before the first limit (a
    shell's ``&`` job), the limit installs its handler while armed, so a blocking sleep and an
    endless loop each end in their ``TimeoutError``; afterwards ``SIGINT`` is ignored again (a
    ``SIGINT`` sent then is dropped by the operating system, not raised)."""
    _session(
        tmp_path,
        """
        def test_ignored_sigint():
            assert PREVIOUS is signal.SIG_IGN
            start = time.monotonic()
            with pytest.raises(TimeoutError, match="within 0.2 s"):
                with time_limit(0.2):
                    time.sleep(5)
            assert time.monotonic() - start < 2
            assert disarmed()
            with pytest.raises(TimeoutError, match="within 0.05 s"):
                with time_limit(0.05):
                    while True:
                        pass
            assert disarmed()
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(0.2)
            assert disarmed()
        """,
        sigint="ignored",
    )


def test_an_ignored_sigint_drops_a_real_sigint_in_the_body(tmp_path) -> None:
    """Removal-sensitive control (ADR-097): with ``SIGINT`` ignored before the limit, a real
    ``SIGINT`` during the armed body is dropped (as it would have been), not raised; the body
    runs to its end and ``SIG_IGN`` is back."""
    _session(
        tmp_path,
        """
        def test_real_sigint_ignored():
            assert PREVIOUS is signal.SIG_IGN
            reached = []
            with time_limit(5):
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.2)
                reached.append(True)
            assert reached == [True]
            assert disarmed()
        """,
        sigint="ignored",
    )


def test_an_ignored_sigint_drops_a_real_sigint_during_the_exit(tmp_path) -> None:
    """Removal-sensitive control (ADR-097): a real ``SIGINT`` recorded during the exit path is
    dropped when ``SIGINT`` was ignored before the limit; the exit finishes its bookkeeping and
    restores ``SIG_IGN``."""
    _session(
        tmp_path,
        """
        def test_real_sigint_in_exit_ignored(monkeypatch):
            stop = deadlines.TimeLimit._stop

            def stop_with_a_real_interrupt(self):
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.05)
                return stop(self)

            monkeypatch.setattr(deadlines.TimeLimit, "_stop", stop_with_a_real_interrupt)
            assert PREVIOUS is signal.SIG_IGN
            with time_limit(5):
                pass
            assert disarmed()
        """,
        sigint="ignored",
    )


def test_time_limit_still_refuses_a_default_sigint_disposition() -> None:
    """``SIG_DFL`` (no Python handler, not ignored) is refused before anything is armed."""
    lines = _run(
        """
        import json
        import signal
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        try:
            with time_limit(1):
                pass
        except RuntimeError as exc:
            print(json.dumps([str(exc), signal.getsignal(signal.SIGINT) is signal.SIG_DFL]))
        """
    )
    assert json.loads(lines[0]) == [
        "time_limit needs a Python SIGINT handler or SIG_IGN to interrupt the body",
        True,
    ]


def test_ready_child_output_is_preserved_when_the_writer_finishes_first() -> None:
    """Force the pipe's readiness and both result lines to be available in the same read."""
    with subprocess.Popen(
        [sys.executable, "-c", "print('ready'); print('first'); print('second')"],
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        process.wait(timeout=30)  # Only this tiny capture fixture runs to completion up front.
        assert output_after_ready(process, "a 40-level shared value").splitlines() == [
            "first",
            "second",
        ]


@pytest.mark.parametrize("slow_setup", [True, False])
def test_child_timeout_starts_at_readiness_and_reaps_a_stall(slow_setup, monkeypatch):
    """The 5 s budget starts at the ``ready`` line (a slow setup before it is not charged), and a
    child that stalls after it is killed and reaped."""
    script = (
        "import time; time.sleep(5.2); print('ready', flush=True); print('finished')"
        if slow_setup
        else "import time; print('ready', flush=True); time.sleep(15)"
    )
    with subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True) as p:
        waits = []
        wait = p.wait

        def observed_wait(timeout=None):
            waits.append(timeout)
            return wait(timeout=timeout)

        monkeypatch.setattr(p, "wait", observed_wait)
        if slow_setup:
            assert output_after_ready(p, "fixture").splitlines() == ["finished"]
            assert waits == [5]
        else:
            with pytest.raises(pytest.fail.Exception, match="within 5 s"):
                output_after_ready(p, "fixture")
            assert waits == [5, None]  # real bounded wait, then reap the killed child
            assert p.returncode is not None and p.returncode < 0
