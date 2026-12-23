"""The sandbox runner: a fresh isolated-mode child with its own limits, no secrets and no
network; only a clean exit within every limit publishes output (AC6, G3-SEC-08).

The audit-hook refusals exercised here are engineered fixture controls, not an isolation
boundary; the OS sandbox is OPS04's (D-SEC01-1).
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from engine.parser_sandbox import (
    FIXTURE_CONTROLS,
    STRICT_JSON,
    Completed,
    Crashed,
    Killed,
    LimitExceeded,
    Rejected,
    SandboxLimits,
    SandboxOutcome,
    SandboxRefused,
    run_sandboxed,
)
from tests.support.paths import REPO_ROOT

Run = Callable[..., SandboxOutcome]


def no_output(outcome: SandboxOutcome) -> bool:
    """A non-completed outcome has no output field at all and is quarantined."""
    return not hasattr(outcome, "output") and getattr(outcome, "quarantine", False) is True


@pytest.mark.threat("G3-SEC-08")
def test_strict_json_preserving_leading_zeros_and_null_succeeds(sandbox: Run) -> None:
    """Positive control: the strict JSON entry point parses in the child and keeps a
    leading-zero identifier and a native null (canonical output)."""
    outcome = sandbox(STRICT_JSON, b'{"ward_id": "007", "closed": null, "count": 12}')
    assert isinstance(outcome, Completed)
    assert json.loads(outcome.output) == {"ward_id": "007", "closed": None, "count": 12}


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("body", "code"),
    [
        pytest.param(b'{"a": 1, "a": 2}', "reject_duplicate_decoded_key", id="duplicate-key"),
        pytest.param(b"[" * 40 + b"]" * 40, "depth_exceeded", id="deep-nesting"),
        pytest.param(b'{"a": "\xff"}', "reject_invalid_utf8", id="invalid-utf8"),
        pytest.param(b'{"__reduce__": "os.system", "eval": "__import__(\\"os\\")"}', None,
                     id="eval-or-pickle-shaped-payload-is-data"),
    ],
)  # fmt: skip
def test_malformed_json_is_rejected_without_coercion(
    sandbox: Run, body: bytes, code: str | None
) -> None:
    """Malformed JSON is rejected in the child with no output; an eval- or pickle-shaped
    payload is only data (parsed as strings, never executed)."""
    outcome = sandbox(STRICT_JSON, body)
    if code is None:
        assert isinstance(outcome, Completed)
        assert json.loads(outcome.output)["__reduce__"] == "os.system"
        return
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason == f"content_refused: {code}"


@pytest.mark.threat("G3-SEC-08")
def test_the_child_has_no_environment_secrets_and_runs_isolated(
    sandbox: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The child runs ``-I -B`` in its own session with an empty environment (a parent secret
    is not visible), a 0700 scratch working directory, a 0400 input and no site packages; the
    run directory is removed afterwards."""
    monkeypatch.setenv("ENARGEIA_SOURCE_SECRET", "s3cret")
    outcome = sandbox("describe")
    assert isinstance(outcome, Completed)
    seen: dict[str, Any] = json.loads(outcome.output)
    assert "ENARGEIA_SOURCE_SECRET" not in seen["environ"]
    assert set(seen["environ"]) <= {"__CF_USER_TEXT_ENCODING", "LC_CTYPE"}
    assert (seen["isolated"], seen["dont_write_bytecode"], seen["session_leader"]) == (1, 1, True)
    assert (seen["cwd_mode"], seen["input_mode"]) == (0o700, 0o400)
    assert not any("-packages" in entry for entry in seen["path"])
    assert not Path(seen["cwd"]).exists()


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused"),
    [
        pytest.param("open_socket", "import: socket", id="network"),
        pytest.param("resolve_name", "import: socket", id="dns"),
        pytest.param("run_subprocess", "import: subprocess", id="subprocess"),
        pytest.param("run_shell", "os.system", id="os-system"),
        pytest.param("exec_program", "os.exec", id="exec"),
        pytest.param("fork_child", "os.fork", id="fork"),
        pytest.param("eval_payload", "compile", id="eval"),
        pytest.param("unpickle", "import: pickle", id="pickle"),
        pytest.param("load_ctypes", "import: ctypes", id="ctypes"),
        pytest.param("import_third_party", "import: django", id="third-party-import"),
        pytest.param("import_other_test_support", "import: tests.support.postgres",
                     id="import-outside-allowlist"),
        pytest.param("catch_refusal_and_succeed", "os.system", id="refusal-cannot-be-caught"),
    ],
)  # fmt: skip
def test_forbidden_acts_are_refused_by_the_fixture_audit_control(
    sandbox: Run, entrypoint: str, refused: str
) -> None:
    """Network, DNS, subprocess, shell, exec, fork, eval, pickle, ctypes and imports outside
    the allowlist end the child at once: ``Rejected`` with no output. This is an engineered
    fixture control, not an isolation boundary."""
    outcome = sandbox(entrypoint, b"1 + 1")
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(refused)
    assert set(outcome.report.fixture_controls) == set(FIXTURE_CONTROLS)


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize("entrypoint", ["write_outside", "remove_outside"])
def test_writes_outside_scratch_are_refused(sandbox: Run, tmp_path: Path, entrypoint: str) -> None:
    """A write or removal outside the child's scratch is refused and leaves the target alone."""
    target = tmp_path / "canonical.json"
    target.write_bytes(b"{}")
    outcome = sandbox(entrypoint, str(target).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert target.read_bytes() == b"{}"


@pytest.mark.threat("G3-SEC-08")
def test_reading_a_secret_file_outside_the_readable_roots_is_refused(
    sandbox: Run, tmp_path: Path
) -> None:
    """A file outside scratch, the input, the standard library and the allowed packages (a
    secret, a held file elsewhere in the checkout) cannot be read: ``Rejected``, no output."""
    secret = tmp_path / "credentials.json"
    secret.write_bytes(b'{"token": "s3cret"}')
    outcome = sandbox("read_file", str(secret).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith("read: ")
    checkout_file = REPO_ROOT / "pyproject.toml"
    outcome = sandbox("read_file", str(checkout_file).encode())
    assert isinstance(outcome, Rejected) and outcome.reason.startswith("read: ")


@pytest.mark.threat("G3-SEC-08")
def test_a_wall_clock_kill_returns_no_output(sandbox: Run) -> None:
    """A child that printed partial output and then hangs is killed at the wall bound, with
    its process group; nothing it printed is published (killed jobs cannot publish)."""
    outcome = sandbox("output_then_hang", wall_seconds=1)
    assert isinstance(outcome, Killed) and no_output(outcome)
    assert outcome.reason == "wall_seconds"
    assert outcome.report.counters.output_bytes == len(b"partial output")


@pytest.mark.threat("G3-SEC-08")
def test_the_cpu_limit_is_read_back_and_kills(sandbox: Run) -> None:
    """Probe: the child's RLIMIT_CPU reads back as requested and a busy loop is stopped by it."""
    outcome = sandbox("burn_cpu", cpu_seconds=1, wall_seconds=30)
    assert isinstance(outcome, LimitExceeded) and no_output(outcome)
    assert outcome.limit == "cpu_seconds"
    assert "cpu_seconds" in outcome.report.enforced
    assert outcome.report.read_back["cpu_seconds"][0] == 1


@pytest.mark.threat("G3-SEC-08")
def test_the_file_size_limit_is_read_back_and_stops_a_large_file(sandbox: Run) -> None:
    """Probe: RLIMIT_FSIZE reads back as the scratch bound and a larger file is refused."""
    outcome = sandbox("write_huge_file", str(2 * 1024 * 1024).encode())
    assert isinstance(outcome, LimitExceeded) and no_output(outcome)
    assert outcome.limit == "file_bytes"
    assert "file_bytes" in outcome.report.enforced


@pytest.mark.threat("G3-SEC-08")
def test_the_total_scratch_bound_is_checked_after_exit(sandbox: Run) -> None:
    """Three files each under the per-file bound but over the total: the runner measures the
    scratch after exit and refuses the output; the bound is reported as not OS-enforced."""
    outcome = sandbox("write_scratch_files", str(400 * 1024).encode())
    assert isinstance(outcome, LimitExceeded) and no_output(outcome)
    assert outcome.limit == "scratch_bytes"
    assert outcome.report.counters.scratch_bytes == 3 * 400 * 1024
    assert "scratch_bytes" not in outcome.report.enforced
    assert "scratch_bytes" in outcome.report.not_enforced


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is enforced on Linux only")
def test_the_memory_limit_is_read_back_and_stops_an_allocation_on_linux(sandbox: Run) -> None:
    """Probe (Linux): RLIMIT_AS reads back as requested and an allocation past it is stopped."""
    outcome = sandbox("allocate", str(1024 * 1024 * 1024).encode())
    assert isinstance(outcome, LimitExceeded) and no_output(outcome)
    assert outcome.limit == "memory_bytes"
    assert "memory_bytes" in outcome.report.enforced


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.skipif(sys.platform != "darwin", reason="macOS does not enforce RLIMIT_AS")
def test_memory_is_reported_not_enforced_on_macos(sandbox: Run) -> None:
    """On macOS the memory limit is reported as not enforced, never claimed."""
    outcome = sandbox("echo", b"x")
    assert isinstance(outcome, Completed)
    assert "memory_bytes" not in outcome.report.enforced
    assert "memory_bytes" in outcome.report.not_enforced


def test_the_report_derives_enforcement_from_read_back_values(sandbox: Run) -> None:
    """``enforced`` is exactly the requested limits the child read back unchanged (minus the
    platform's known exceptions); core dumps are off; the scratch total is parent-checked."""
    outcome = sandbox("echo", b"x")
    assert isinstance(outcome, Completed) and outcome.output == b"x"
    report = outcome.report
    matching = {k for k, v in report.requested.items() if report.read_back[k][0] == v}
    assert report.enforced <= matching
    assert {"cpu_seconds", "file_bytes", "open_files", "core_bytes"} <= report.enforced
    assert report.read_back["core_bytes"][0] == 0
    assert report.parent_enforced == {"wall_seconds", "output_bytes", "scratch_bytes"}


@pytest.mark.threat("G3-SEC-08")
def test_output_past_its_bound_is_refused(sandbox: Run) -> None:
    """Output larger than its cap kills the child; nothing is published."""
    outcome = sandbox("huge_output", str(4 * 1024 * 1024).encode(), output_bytes=1024)
    assert isinstance(outcome, LimitExceeded) and no_output(outcome)
    assert outcome.limit == "output_bytes"


@pytest.mark.parametrize(
    ("entrypoint", "kind"),
    [
        pytest.param("raise_error", Crashed, id="exception"),
        pytest.param("not_bytes", Rejected, id="result-not-bytes"),
        pytest.param("tests.support.sandbox_entrypoints:absent", Crashed, id="missing-function"),
    ],
)
def test_failures_inside_the_child_publish_nothing(
    sandbox: Run, entrypoint: str, kind: type[SandboxOutcome]
) -> None:
    """An exception, a non-bytes result or a missing function publishes nothing."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, kind) and no_output(outcome)


def test_a_zero_limit_disables_the_run_without_starting_a_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zero effective limit disables the run before any child or run directory exists."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    limits = SandboxLimits.effective(
        cpu_seconds=0, memory_bytes=1, wall_seconds=1, scratch_bytes=1, output_bytes=1
    )
    outcome = run_sandboxed(STRICT_JSON, b"{}", limits)
    assert isinstance(outcome, Rejected) and outcome.reason == "operation_disabled"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("entrypoint", ["echo", "raise_error", "output_then_hang"])
def test_the_run_directory_is_removed_whatever_the_outcome(
    sandbox: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entrypoint: str
) -> None:
    """Only the runner's own run directory (input and scratch) is created, and it is removed
    after a completed, crashed or killed run."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    sandbox(entrypoint, b"x", wall_seconds=1)
    assert list(tmp_path.iterdir()) == []


def test_limits_are_the_minimum_of_admitted_and_g3() -> None:
    """Admitted sandbox limits above the G3 parser ceilings are cut to 30 CPU s, 512 MiB,
    60 wall s and 64 MiB scratch."""
    limits = SandboxLimits.effective(
        cpu_seconds=999, memory_bytes=2**40, wall_seconds=999, scratch_bytes=2**40, output_bytes=7
    )
    assert (limits.cpu_seconds, limits.memory_bytes) == (30, 512 * 2**20)
    assert (limits.wall_seconds, limits.scratch_bytes, limits.output_bytes) == (60, 64 * 2**20, 7)


@pytest.mark.parametrize(
    "entrypoint",
    ["os:system", "no-colon", "a.b:c d", "../x:y", ":f", "m:"],
)
def test_an_entrypoint_is_a_dotted_module_and_function(entrypoint: str) -> None:
    """Only ``package.module:function`` names are run; the module must be importable under
    the allowlist (``os:system`` names a refused act, so it is refused in the child)."""
    limits = SandboxLimits.effective(
        cpu_seconds=5, memory_bytes=2**29, wall_seconds=5, scratch_bytes=2**20, output_bytes=2**20
    )
    if entrypoint == "os:system":
        outcome = run_sandboxed(entrypoint, b"true", limits)
        assert isinstance(outcome, Rejected) and outcome.reason.startswith("os.system")
        return
    with pytest.raises(SandboxRefused):
        run_sandboxed(entrypoint, b"", limits)
