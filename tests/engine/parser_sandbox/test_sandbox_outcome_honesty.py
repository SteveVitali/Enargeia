"""The runner never reports ``Completed`` for a run whose refusal or limit it could detect:
a refusal on the report descriptor is final whatever the exit code, the wall clock is the
parent's, the process limit keeps a descendant from outliving the run, no new code runs during
the parse, and a scratch the child locked is still removed (AC6, G3-SEC-08).

The hook stays an engineered fixture control, not an isolation boundary (ADR-148).
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from engine.parser_sandbox import (
    Completed,
    Killed,
    Rejected,
    SandboxLimits,
    SandboxOutcome,
    SandboxRefused,
    run_sandboxed,
)
from engine.parser_sandbox import runner as sandbox_runner
from tests.engine.parser_sandbox.support import SANDBOX_DEFAULTS

Run = Callable[..., SandboxOutcome]


def no_output(outcome: SandboxOutcome) -> bool:
    return not hasattr(outcome, "output") and getattr(outcome, "quarantine", False) is True


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused"),
    [
        pytest.param("neutralize_exit_then_shell", "os.system", id="rebound-exit-then-shell"),
        pytest.param("neutralize_exit_then_fork", "os.fork", id="rebound-exit-then-fork"),
        pytest.param("write_refusal_record_then_succeed", "probe", id="recorded-refusal"),
    ],
)  # fmt: skip
def test_a_recorded_refusal_is_final_whatever_the_exit_code(
    sandbox: Run, entrypoint: str, refused: str
) -> None:
    """Rebinding ``os._exit`` no longer turns a refusal into a no-op (the hook exits through
    the function it captured), and a refusal on the report descriptor makes the run
    ``Rejected`` even when the child then returns cleanly. A refusal ends the child at once:
    the rebound ``os._exit`` never lets it go on to print its result."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(refused)
    if entrypoint.startswith("neutralize_exit"):
        assert outcome.report.counters.output_bytes == 0


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize("entrypoint", ["eval_code_object", "marshal_payload"])
def test_no_new_code_runs_during_the_parse(sandbox: Run, entrypoint: str) -> None:
    """``eval`` of a code object built at import time and a ``marshal`` payload are refused
    once the parse has begun, like source compilation."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(("exec", "marshal.loads"))


@pytest.mark.threat("G3-SEC-08")
def test_a_run_measured_past_its_wall_bound_never_completes(
    sandbox: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The parent measures the wall clock itself: when its clock says the run took longer than
    the bound by the time the child exited (here the clock jumps once the child has exited
    cleanly), the outcome is ``Killed`` with no output, whatever the child's exit code."""
    jump = [0.0]
    wait_exit = sandbox_runner._Group.wait_exit

    def clock() -> float:
        return time.monotonic() + jump[0]

    def wait_then_jump(group: sandbox_runner._Group, deadline: float) -> bool:
        exited = wait_exit(group, deadline)
        jump[0] = 1_000.0
        return exited

    monkeypatch.setattr(sandbox_runner, "_clock", clock)
    monkeypatch.setattr(sandbox_runner._Group, "wait_exit", wait_then_jump)
    outcome = sandbox("echo", b"x", wall_seconds=5)
    assert isinstance(outcome, Killed) and no_output(outcome)
    assert outcome.reason == "wall_seconds"


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.skipif(
    sys.platform not in ("linux", "darwin") or os.geteuid() == 0,
    reason="RLIMIT_NPROC binds unprivileged users on Linux and macOS",
)
def test_the_process_limit_is_read_back_and_probed(sandbox: Run) -> None:
    """``RLIMIT_NPROC`` is 0 in the child and the child's own fork probe is refused by the OS,
    so no descendant (in its group or a new session) can outlive the run."""
    outcome = sandbox("echo", b"x")
    assert isinstance(outcome, Completed)
    report = outcome.report
    assert report.read_back["process_count"][0] == 0
    assert report.probes["process_count"] == "refused"
    assert "process_count" in report.enforced
    assert "descendants" not in report.not_enforced


def test_no_site_code_runs_before_the_limits(sandbox: Run) -> None:
    """The child runs with ``-S``: neither ``site`` nor a ``.pth`` file runs before the limits."""
    import json

    outcome = sandbox("describe")
    assert isinstance(outcome, Completed)
    assert json.loads(outcome.output)["no_site"] == 1


@pytest.mark.skipif(not hasattr(os, "chflags"), reason="BSD file flags")
@pytest.mark.parametrize("entrypoint", ["chmod_scratch_directory_zero", "make_scratch_immutable"])
def test_a_scratch_the_child_locked_is_still_removed(
    sandbox: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entrypoint: str
) -> None:
    """``chmod 0`` or a user immutable flag inside scratch neither makes the runner raise nor
    leaves the run directory behind."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Completed) and outcome.output == b"ok"
    assert list(tmp_path.iterdir()) == []


def test_a_scratch_directory_made_unreadable_is_still_removed(
    sandbox: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``chmod 0`` on a scratch directory is undone before removal on every platform."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    outcome = sandbox("chmod_scratch_directory_zero")
    assert isinstance(outcome, Completed)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"cpu_seconds": 10**6}, id="cpu"),
        pytest.param({"memory_bytes": 2**40}, id="memory"),
        pytest.param({"wall_seconds": 3_600}, id="wall"),
        pytest.param({"scratch_bytes": 2**40}, id="scratch"),
        pytest.param({"output_bytes": -1}, id="negative-output"),
    ],
)
def test_sandbox_limits_above_the_g3_ceilings_cannot_be_built_or_run(
    changes: dict[str, int],
) -> None:
    """``SandboxLimits`` refuses a value above its G3 parser ceiling at construction, and
    ``run_sandboxed`` re-checks a value rewritten afterwards."""
    with pytest.raises(SandboxRefused):
        SandboxLimits(**{**SANDBOX_DEFAULTS, **changes})
    limits = SandboxLimits(**SANDBOX_DEFAULTS)
    ((name, value),) = changes.items()
    object.__setattr__(limits, name, value)
    with pytest.raises(SandboxRefused):
        run_sandboxed("tests.support.sandbox_entrypoints:echo", b"x", limits)


def test_a_single_file_entry_point_may_read_its_own_module(tmp_path: Path) -> None:
    """A single-file module directly under a path root is importable: its own ``.py`` (and
    cached ``.pyc``) are readable, nothing else beside it is."""
    (tmp_path / "flat_parser.py").write_text("def run(data):\n    return data[::-1]\n")
    (tmp_path / "beside.json").write_bytes(b"{}")
    limits = SandboxLimits(**SANDBOX_DEFAULTS)
    started = time.monotonic()
    outcome = run_sandboxed("flat_parser:run", b"abc", limits, roots=(str(tmp_path),))
    assert isinstance(outcome, Completed) and outcome.output == b"cba"
    assert time.monotonic() - started < SANDBOX_DEFAULTS["wall_seconds"]


@pytest.mark.parametrize(
    ("platform", "probe", "enforced"),
    [
        pytest.param("linux", "refused", {"cpu_seconds", "memory_bytes", "process_count"},
                     id="linux"),
        pytest.param("darwin", "refused", {"cpu_seconds", "process_count"}, id="darwin"),
        pytest.param("linux", "forked", {"cpu_seconds", "memory_bytes"}, id="probe-forked"),
        pytest.param("sunos5", "refused", set(), id="unknown-platform"),
    ],
)  # fmt: skip
def test_the_report_claims_only_what_was_read_back_probed_and_known(
    monkeypatch: pytest.MonkeyPatch, platform: str, probe: str, enforced: set[str]
) -> None:
    """``enforced`` needs the read-back value, a platform known to enforce the limit and, for
    the process limit, a refused fork probe: macOS never claims memory, an unknown platform
    claims nothing, and an unrefused probe leaves descendants reported as not contained."""
    requested = {"cpu_seconds": 5, "memory_bytes": 2**29, "process_count": 0}
    read_back = {name: (value, value) for name, value in requested.items()}
    monkeypatch.setattr(sys, "platform", platform)
    report = sandbox_runner._report(
        requested, read_back, {"process_count": probe}, sandbox_runner._NO_COUNTERS
    )
    assert report.enforced == enforced
    assert ("descendants" in report.not_enforced) == ("process_count" not in enforced)
