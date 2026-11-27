"""Bounded time for tests (``tests/support/deadlines.py``): ``time_limit`` turns a body that runs
too long into ``TimeoutError`` and leaves no interrupt behind, a real ``KeyboardInterrupt``
propagates, and ``output_after_ready`` reads a child's output after its ``ready`` line within a
5 s budget, killing and reaping a stalled child.

The ``time_limit`` controls run in a fresh interpreter, so a broken watchdog fails the test by the
child's own timeout instead of hanging the session or interrupting it.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap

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
