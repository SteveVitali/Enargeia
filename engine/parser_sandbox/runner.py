"""The parser and renderer sandbox runner (G3 section 6 "Parser", G3-SEC-08).

``run_sandboxed`` runs one entry point (``"package.module:function"``, a function from bytes to
bytes) over one input in a fresh child process:

* ``sys.executable -I -B`` running the stdlib-only ``bootstrap`` script, with an explicit
  ``sys.path`` (the configured roots plus the standard library, never site packages), an empty
  environment (no secrets), a new session (its own process group) and, as working directory, a
  fresh 0700 scratch directory; the input is a separate read-only (0400) file;
* the child sets its own ``RLIMIT_CPU``, ``RLIMIT_AS``, ``RLIMIT_FSIZE``, ``RLIMIT_NOFILE`` and
  ``RLIMIT_CORE = 0`` before importing the entry point (no ``preexec_fn``, which is unsafe in a
  threaded parent) and reports what ``getrlimit`` reads back;
* the parent kills the whole process group at the wall-clock bound or when the output exceeds
  its cap, reads every pipe with a cap, and after exit measures the scratch directory's total
  size: an overshoot is ``limit_exceeded``. The total scratch bound is checked after the run and
  is reported as not OS-enforced during it.

Only ``Completed`` carries output, and only for exit 0 within every limit. ``Killed``,
``LimitExceeded``, ``Rejected`` and ``Crashed`` carry no output (killed jobs cannot publish), a
quarantine mark and counters. The run directory the runner created is removed afterwards;
nothing else is touched.

``SandboxReport.enforced`` lists only the limits the OS actually enforces on this platform: a
limit counts when the child's read-back equals the request and the platform is not known to
ignore it (macOS does not enforce ``RLIMIT_AS``, so memory is reported not enforced there,
never claimed). The audit-hook controls are listed separately as engineered fixture controls,
not an isolation boundary; a Python timeout is never presented as isolation. The OS sandbox
(unprivileged UID, read-only runtime, no network or DNS, seccomp or equivalent) is OPS04's
(DEFERRALS D-SEC01-1).
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from types import MappingProxyType
from typing import Final

from engine.security import LIMITS

from . import bootstrap
from .refusals import SandboxRefused

OPEN_FILES: Final = 32
STDERR_CAP: Final = 65536
REPORT_CAP: Final = 65536
# Engine packages a parser entry point may import in the child (besides its own module).
ENGINE_IMPORTS: Final = (
    "engine.codec",
    "engine.control",
    "engine.parser_sandbox",
    "engine.security",
)
FIXTURE_CONTROLS: Final = MappingProxyType(
    {
        "network": "audit hook refuses socket and DNS use (engineered fixture control)",
        "subprocess": "audit hook refuses subprocess, os.system, exec and spawn (fixture control)",
        "writes_outside_scratch": "audit hook refuses writes outside scratch (fixture control)",
        "imports": "audit hook refuses imports outside the allowlist (fixture control)",
        "eval": "audit hook refuses source compilation during the parse (fixture control)",
        "pickle": "audit hook refuses pickle loads (fixture control)",
    }
)
# (platform, limit) pairs the OS is known not to enforce even when setrlimit reads back.
KNOWN_UNENFORCED: Final = frozenset({("darwin", "memory_bytes")})
_ENTRYPOINT: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*:[A-Za-z_]\w*")


@dataclass(frozen=True, slots=True)
class SandboxLimits:
    """Effective sandbox limits: each the minimum of the admitted value and the G3 parser
    ceiling (``output_bytes`` has no G3 ceiling). A zero value disables the run."""

    cpu_seconds: int
    memory_bytes: int
    wall_seconds: int
    scratch_bytes: int
    output_bytes: int

    @classmethod
    def effective(
        cls,
        *,
        cpu_seconds: int,
        memory_bytes: int,
        wall_seconds: int,
        scratch_bytes: int,
        output_bytes: int,
    ) -> SandboxLimits:
        values = {
            "cpu_seconds": (cpu_seconds, LIMITS.parser_cpu_seconds),
            "memory_bytes": (memory_bytes, LIMITS.parser_memory_bytes),
            "wall_seconds": (wall_seconds, LIMITS.parser_wall_seconds),
            "scratch_bytes": (scratch_bytes, LIMITS.parser_scratch_bytes),
            "output_bytes": (output_bytes, None),
        }
        bounded: dict[str, int] = {}
        for name, (value, ceiling) in values.items():
            if type(value) is not int or value < 0:
                raise SandboxRefused("invalid_limits", f"{name} is a non-negative integer")
            bounded[name] = value if ceiling is None else min(value, ceiling)
        return cls(**bounded)


@dataclass(frozen=True, slots=True)
class SandboxCounters:
    wall_seconds: float
    output_bytes: int
    scratch_bytes: int
    stderr_bytes: int


@dataclass(frozen=True, slots=True)
class SandboxReport:
    """What was asked, what the child read back, and what is actually enforced here."""

    platform: str
    requested: Mapping[str, int]
    read_back: Mapping[str, tuple[int, int]]
    enforced: frozenset[str]
    not_enforced: Mapping[str, str]
    parent_enforced: frozenset[str]
    fixture_controls: Mapping[str, str]
    counters: SandboxCounters


@dataclass(frozen=True, slots=True)
class Completed:
    output: bytes
    report: SandboxReport


@dataclass(frozen=True, slots=True)
class Killed:
    reason: str
    report: SandboxReport
    quarantine: bool = True


@dataclass(frozen=True, slots=True)
class LimitExceeded:
    limit: str
    report: SandboxReport
    quarantine: bool = True


@dataclass(frozen=True, slots=True)
class Rejected:
    reason: str
    report: SandboxReport
    quarantine: bool = True


@dataclass(frozen=True, slots=True)
class Crashed:
    returncode: int
    report: SandboxReport
    quarantine: bool = True


type SandboxOutcome = Completed | Killed | LimitExceeded | Rejected | Crashed


@dataclass
class _Capped:
    """One pipe read to a cap; ``on_exceed`` runs once when the cap is passed."""

    cap: int
    on_exceed: Callable[[], None] | None = None
    data: bytearray = field(default_factory=bytearray)
    total: int = 0
    exceeded: bool = False

    def drain(self, fd: int) -> None:
        with os.fdopen(fd, "rb", buffering=0) as pipe:
            while chunk := pipe.read(65536):
                self.total += len(chunk)
                room = self.cap - len(self.data)
                if room > 0:
                    self.data += chunk[:room]
                if self.total > self.cap and not self.exceeded:
                    self.exceeded = True
                    if self.on_exceed is not None:
                        self.on_exceed()


def run_sandboxed(
    entrypoint: str,
    input_bytes: bytes,
    limits: SandboxLimits,
    *,
    allowed_imports: tuple[str, ...] = ENGINE_IMPORTS,
    roots: tuple[str, ...] = (),
) -> SandboxOutcome:
    """Run ``entrypoint`` over ``input_bytes`` within ``limits`` (module docstring).

    ``allowed_imports`` names the packages (besides the standard library) the child may import;
    the entry point's own module is always allowed. The child's ``sys.path`` is the directory
    the engine package is imported from, then ``roots``, then the standard library."""
    if type(entrypoint) is not str or not _ENTRYPOINT.fullmatch(entrypoint):
        raise SandboxRefused("invalid_entrypoint", "an entry point is 'package.module:function'")
    if type(input_bytes) is not bytes:
        raise SandboxRefused("not_bytes", "the input is bytes")
    if not isinstance(limits, SandboxLimits):
        raise SandboxRefused("invalid_limits", "limits are SandboxLimits")
    requested = {
        "cpu_seconds": limits.cpu_seconds,
        "memory_bytes": limits.memory_bytes,
        "file_bytes": limits.scratch_bytes,
        "open_files": OPEN_FILES,
        "core_bytes": 0,
    }
    if (
        min(limits.cpu_seconds, limits.memory_bytes, limits.wall_seconds) <= 0
        or min(limits.scratch_bytes, limits.output_bytes) <= 0
    ):
        return Rejected("operation_disabled", _report(requested, {}, SandboxCounters(0, 0, 0, 0)))
    module = entrypoint.partition(":")[0]
    run_dir = Path(tempfile.mkdtemp(prefix="enargeia-sandbox-"))
    try:
        path = [_engine_root(), *roots]
        return _run(
            entrypoint, module, input_bytes, limits, requested, allowed_imports, path, run_dir
        )
    finally:
        _remove_owned(run_dir)


def _run(
    entrypoint: str,
    module: str,
    input_bytes: bytes,
    limits: SandboxLimits,
    requested: dict[str, int],
    allowed_imports: tuple[str, ...],
    path: list[str],
    run_dir: Path,
) -> SandboxOutcome:
    os.chmod(run_dir, 0o700)
    input_path = run_dir / "input"
    input_path.write_bytes(input_bytes)
    os.chmod(input_path, 0o400)
    scratch = run_dir / "scratch"
    scratch.mkdir(mode=0o700)
    report_read, report_write = os.pipe()
    out_read, out_write = os.pipe()
    err_read, err_write = os.pipe()
    config = {
        "report_fd": report_write,
        "limits": requested,
        "scratch": str(scratch),
        "input": str(input_path),
        "entrypoint": entrypoint,
        "allowed_imports": [*allowed_imports, module],
        "path": path,
    }
    started = time.monotonic()
    with resources.as_file(resources.files(__package__) / "bootstrap.py") as script:
        try:
            child = subprocess.Popen(
                [sys.executable, "-I", "-B", str(script), json.dumps(config)],
                stdin=subprocess.DEVNULL,
                stdout=out_write,
                stderr=err_write,
                cwd=scratch,
                env={},
                pass_fds=(report_write,),
                start_new_session=True,
                close_fds=True,
            )
        finally:
            for fd in (report_write, out_write, err_write):
                os.close(fd)
        killed: list[str] = []

        def kill(reason: str) -> None:
            if not killed:
                killed.append(reason)
            _kill_group(child.pid)

        output = _Capped(limits.output_bytes, lambda: kill("output_bytes"))
        stderr, report = _Capped(STDERR_CAP), _Capped(REPORT_CAP)
        readers = [
            threading.Thread(target=output.drain, args=(out_read,)),
            threading.Thread(target=stderr.drain, args=(err_read,)),
            threading.Thread(target=report.drain, args=(report_read,)),
        ]
        for reader in readers:
            reader.daemon = True
            reader.start()
        try:
            returncode = child.wait(timeout=limits.wall_seconds)
        except subprocess.TimeoutExpired:
            kill("wall_seconds")
            returncode = child.wait()
        _kill_group(child.pid)
        for reader in readers:
            reader.join(timeout=5)
    elapsed = time.monotonic() - started
    records = _records(bytes(report.data))
    limits_record = records.get("limits")
    read_back = (
        {str(k): (int(v[0]), int(v[1])) for k, v in limits_record.items()}
        if isinstance(limits_record, dict)
        else {}
    )
    scratch_total = _tree_bytes(scratch)
    counters = SandboxCounters(elapsed, output.total, scratch_total, stderr.total)
    result = _report(requested, read_back, counters)
    return _outcome(returncode, killed, records, output, scratch_total, limits, result)


def _outcome(
    returncode: int,
    killed: list[str],
    records: dict[str, object],
    output: _Capped,
    scratch_total: int,
    limits: SandboxLimits,
    report: SandboxReport,
) -> SandboxOutcome:
    if killed:
        reason = killed[0]
        return LimitExceeded(reason, report) if reason == "output_bytes" else Killed(reason, report)
    if returncode == bootstrap.EXIT_REFUSED:
        event, detail = records.get("refused", "refused"), records.get("detail", "")
        return Rejected(f"{event}: {detail}" if detail else str(event), report)
    if returncode == bootstrap.EXIT_CONTENT_REFUSED:
        return Rejected(f"content_refused: {records.get('content_refused', '')}", report)
    if returncode == bootstrap.EXIT_BAD_RESULT:
        return Rejected("result_not_bytes", report)
    if returncode in (bootstrap.EXIT_MEMORY, bootstrap.EXIT_FILE_SIZE):
        return LimitExceeded(bootstrap.EXIT_CODES[returncode], report)
    if returncode == -signal.SIGXCPU:
        return LimitExceeded("cpu_seconds", report)
    if returncode == -signal.SIGXFSZ:
        return LimitExceeded("file_bytes", report)
    if returncode < 0:
        return Killed(f"signal_{-returncode}", report)
    if returncode != 0 or records.get("done") is not True:
        return Crashed(returncode, report)
    if scratch_total > limits.scratch_bytes:
        return LimitExceeded("scratch_bytes", report)
    if output.exceeded:
        return LimitExceeded("output_bytes", report)
    return Completed(bytes(output.data), report)


def _report(
    requested: Mapping[str, int],
    read_back: Mapping[str, tuple[int, int]],
    counters: SandboxCounters,
) -> SandboxReport:
    platform = sys.platform
    enforced: set[str] = set()
    not_enforced: dict[str, str] = {}
    for name, value in requested.items():
        got = read_back.get(name)
        if got is None:
            not_enforced[name] = "not read back by the child"
        elif got[0] != value:
            not_enforced[name] = f"read back {got[0]}, requested {value}"
        elif (platform, name) in KNOWN_UNENFORCED:
            not_enforced[name] = f"{platform} does not enforce this limit"
        else:
            enforced.add(name)
    not_enforced["scratch_bytes"] = "total checked by the runner after exit, not during the run"
    return SandboxReport(
        platform=platform,
        requested=MappingProxyType(dict(requested)),
        read_back=MappingProxyType(dict(read_back)),
        enforced=frozenset(enforced),
        not_enforced=MappingProxyType(not_enforced),
        parent_enforced=frozenset({"wall_seconds", "output_bytes", "scratch_bytes"}),
        fixture_controls=FIXTURE_CONTROLS,
        counters=counters,
    )


def _records(data: bytes) -> dict[str, object]:
    merged: dict[str, object] = {}
    for line in data.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            for key, value in record.items():
                merged.setdefault(key, value)
    return merged


def _engine_root() -> str:
    """The directory the ``engine`` package is imported from (the child's first path entry)."""
    spec = importlib.util.find_spec("engine")
    if spec is None or spec.origin is None:
        raise SandboxRefused("engine_not_found", "the engine package has no file location")
    return os.path.dirname(os.path.dirname(spec.origin))


def _kill_group(pid: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal.SIGKILL)


def _tree_bytes(root: Path) -> int:
    total = 0
    for directory, _dirs, files in os.walk(root, followlinks=False):
        for name in files:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(directory, name)).st_size
    return total


def _remove_owned(run_dir: Path) -> None:
    """Remove the run directory this runner created (never follows a symlink out of it)."""

    def writable_then_retry(
        function: Callable[..., object], path: str, _exc: BaseException
    ) -> None:
        os.chmod(os.path.dirname(path), 0o700)
        function(path)

    shutil.rmtree(run_dir, onexc=writable_then_retry)


__all__ = [
    "ENGINE_IMPORTS",
    "FIXTURE_CONTROLS",
    "KNOWN_UNENFORCED",
    "Completed",
    "Crashed",
    "Killed",
    "LimitExceeded",
    "Rejected",
    "SandboxCounters",
    "SandboxLimits",
    "SandboxOutcome",
    "SandboxReport",
    "run_sandboxed",
]
