"""The parser and renderer sandbox runner (G3 section 6 "Parser", G3-SEC-08).

``run_sandboxed`` runs one entry point (``"package.module:function"``, a function from bytes to
bytes) over one input in a fresh child process:

* ``sys.executable -I -B -S`` running the stdlib-only ``bootstrap`` script, with an explicit
  ``sys.path`` (the configured roots plus the standard library, never site packages, and no
  ``site`` or ``.pth`` code), an empty environment (no secrets), a new session (its own process
  group) and, as working directory, a fresh 0700 scratch directory; the input is a separate
  read-only (0400) file;
* the child sets its own ``RLIMIT_CPU``, ``RLIMIT_AS``, ``RLIMIT_FSIZE``, ``RLIMIT_NOFILE``,
  ``RLIMIT_CORE = 0`` and ``RLIMIT_NPROC = 0`` before importing the entry point (no
  ``preexec_fn``, which is unsafe in a threaded parent), reports what ``getrlimit`` reads back
  and probes the process limit with one ``fork`` attempt;
* the parent measures the wall clock itself: it kills the whole process group at the bound (or
  when the output exceeds its cap) while the exited leader is still unreaped, so the group id
  cannot be reused; a run measured past its bound is ``Killed`` whatever its exit code, and so
  is a run whose pipes are still held after the child exited (a descendant escaped the group).
  It reads every pipe with a cap and, after exit, measures the scratch directory's total size:
  an overshoot is ``limit_exceeded``. The total scratch bound is checked after the run and is
  reported as not OS-enforced during it.

Only ``Completed`` carries output, and only for exit 0, a completion record carrying this run's
token (written to a pipe the bootstrap reads and closes before the entry point is imported) and
no refusal record, within every limit. Any refusal the child's hook recorded on the report
descriptor, and any report line that is not a JSON object, makes the run ``Rejected`` whatever
the exit code. The token makes a completion record that the entry point writes itself (it can
write to the report descriptor) count for nothing unless it reads the token out of the
bootstrap's frames: a hook-state bypass, not a guarantee (ADR-149). ``Killed``,
``LimitExceeded``, ``Rejected`` and ``Crashed`` carry no output (killed jobs cannot publish),
a quarantine mark and counters. The run directory the runner created is removed afterwards
(made writable again first, so a ``chmod 0`` or ``chflags`` in scratch cannot keep it); nothing
else is touched.

``SandboxReport.enforced`` lists only the limits the OS actually enforces on this platform: a
limit counts when the child's read-back equals the request, the platform is one known to
enforce it (``ENFORCING_PLATFORMS``; an unknown platform enforces nothing) and, for the process
limit, the child's fork probe was refused (macOS does not enforce ``RLIMIT_AS``, so memory is
reported not enforced there, never claimed). The audit-hook controls are listed separately as
engineered fixture controls, not an isolation boundary, each stating what it judges and naming
the bypass classes it does not stop (``FIXTURE_CONTROLS``, ``FIXTURE_BYPASSES``); a Python
timeout is never presented as isolation. The OS sandbox (unprivileged UID, read-only runtime,
no network or DNS, seccomp or equivalent) is OPS04's (DEFERRALS D-SEC01-1).
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import stat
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
        "network": "audit hook refuses the audited socket and DNS events (fixture control)",
        "subprocess": "audit hook refuses subprocess, os.system, exec, spawn, fork and a new "
        "interpreter (fixture control)",
        "writes_outside_scratch": "audit hook refuses audited writes and file changes outside "
        "scratch, judging exact str/bytes path arguments resolved through symlinks; dir_fd, "
        "directory opens, descriptor changes and other path types refused (fixture control; "
        "an unaudited primitive or a bypass class in FIXTURE_BYPASSES is not stopped)",
        "reads_outside_roots": "audit hook refuses audited reads, listings and the wrapped "
        "stat-like calls outside scratch, the input, the standard library (never its "
        "site-packages) and the allowed packages (fixture control; FIXTURE_BYPASSES are not "
        "stopped)",
        "imports": "audit hook, first meta-path finder and wrapped _imp factories refuse "
        "imports outside a strict allowlist that covers the standard library; pwd and grp reach "
        "their ImportError (fixture control; modules loaded before the hook are reachable)",
        "eval": "audit hook refuses compilation, exec of code objects and marshal loads during "
        "the parse (fixture control)",
        "pickle": "audit hook refuses pickle loads (fixture control)",
    }
)
# What the fixture controls do not stop (ADR-149): code in the child can do any of these, and a
# run that leaves no trace the parent sees can still end Completed. Stopping them is the OS
# sandbox's (OPS04, D-SEC01-1).
FIXTURE_BYPASSES: Final = (
    "reaching the hook's state through closures, frames, generator frames or tracebacks "
    "(for example to rewrite its tables or read the completion token)",
    "racing a check from a second thread (macOS lets one start under RLIMIT_NPROC = 0)",
    "patching a standard-library function or class a module the parser imports relies on, "
    "or removing the meta-path finder before the parse to load an unlisted pure-Python module",
    "using a module loaded before the hook (posix, _imp, marshal, _io, _thread, _signal, "
    "zipimport and the others in sys.modules at that point) in a way that raises no event",
    "an operation with no audit event that is not wrapped, or an unaudited call on a file "
    "descriptor the child legitimately holds",
    "a path the hook judged that changes before the kernel resolves it (another process, "
    "or a pure-Python event whose os.PathLike returns another path the second time; the "
    "audited operations beneath it are judged again)",
)
# The limits each platform is known to enforce once setrlimit reads them back. A platform not
# listed is known to enforce nothing, so nothing is claimed there.
ENFORCING_PLATFORMS: Final = MappingProxyType(
    {
        "linux": frozenset(
            {"cpu_seconds", "memory_bytes", "file_bytes", "open_files", "core_bytes",
             "process_count"}
        ),
        "darwin": frozenset(
            {"cpu_seconds", "file_bytes", "open_files", "core_bytes", "process_count"}
        ),
    }
)  # fmt: skip
_ENTRYPOINT: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*:[A-Za-z_]\w*")


# G3 names no output ceiling; the parent buffers at most this much (the parser memory bound).
OUTPUT_CEILING: Final = LIMITS.parser_memory_bytes
_SANDBOX_CEILINGS: Final[Mapping[str, int]] = MappingProxyType(
    {
        "cpu_seconds": LIMITS.parser_cpu_seconds,
        "memory_bytes": LIMITS.parser_memory_bytes,
        "wall_seconds": LIMITS.parser_wall_seconds,
        "scratch_bytes": LIMITS.parser_scratch_bytes,
        "output_bytes": OUTPUT_CEILING,
    }
)


@dataclass(frozen=True, slots=True)
class SandboxLimits:
    """Effective sandbox limits: each the minimum of the admitted value and the G3 parser
    ceiling (``output_bytes``, which G3 does not bound, at most ``OUTPUT_CEILING``, the parser
    memory bound, since the parent buffers it). A zero value disables the run. A value above its
    ceiling is refused at construction and again by ``run_sandboxed``."""

    cpu_seconds: int
    memory_bytes: int
    wall_seconds: int
    scratch_bytes: int
    output_bytes: int

    def __post_init__(self) -> None:
        self.check()

    def check(self) -> None:
        """Refuse (``SandboxRefused``) a value that is not a non-negative ``int`` or is above
        its G3 ceiling."""
        for name, ceiling in _SANDBOX_CEILINGS.items():
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise SandboxRefused("invalid_limits", f"{name} is a non-negative integer")
            if value > ceiling:
                raise SandboxRefused("invalid_limits", f"{name} {value} is above {ceiling} (G3)")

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
            "output_bytes": (output_bytes, OUTPUT_CEILING),
        }
        bounded: dict[str, int] = {}
        for name, (value, ceiling) in values.items():
            if type(value) is not int or value < 0:
                raise SandboxRefused("invalid_limits", f"{name} is a non-negative integer")
            bounded[name] = min(value, ceiling)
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
    probes: Mapping[str, str]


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
    the entry point's own module is always importable, and so readable, whether it is a package
    module or a single-file module directly under a path root. The child's ``sys.path`` is the
    directory the engine package is imported from, then ``roots``, then the standard library.
    It never raises for anything the child did: a run directory the child made impossible to
    remove is reported as ``Rejected("cleanup_failed: ...")``."""
    if type(entrypoint) is not str or not _ENTRYPOINT.fullmatch(entrypoint):
        raise SandboxRefused("invalid_entrypoint", "an entry point is 'package.module:function'")
    if type(input_bytes) is not bytes:
        raise SandboxRefused("not_bytes", "the input is bytes")
    if not isinstance(limits, SandboxLimits):
        raise SandboxRefused("invalid_limits", "limits are SandboxLimits")
    limits.check()
    requested = {
        "cpu_seconds": limits.cpu_seconds,
        "memory_bytes": limits.memory_bytes,
        "file_bytes": limits.scratch_bytes,
        "open_files": OPEN_FILES,
        "core_bytes": 0,
        "process_count": 0,
    }
    if (
        min(limits.cpu_seconds, limits.memory_bytes, limits.wall_seconds) <= 0
        or min(limits.scratch_bytes, limits.output_bytes) <= 0
    ):
        return Rejected("operation_disabled", _report(requested, {}, {}, _NO_COUNTERS))
    module = entrypoint.partition(":")[0]
    run_dir = Path(tempfile.mkdtemp(prefix="enargeia-sandbox-"))
    try:
        path = [_engine_root(), *roots]
        outcome = _run(
            entrypoint, module, input_bytes, limits, requested, allowed_imports, path, run_dir
        )
    finally:
        left = _remove_owned(run_dir)
    if left is not None:
        return Rejected(f"cleanup_failed: {left}", outcome.report)
    return outcome


_NO_COUNTERS: Final = SandboxCounters(0, 0, 0, 0)
# Seams: the parent's clock and how long it waits for a reader after the child exits.
_clock: Callable[[], float] = time.monotonic
READER_GRACE_SECONDS: Final = 2.0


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
    token = secrets.token_hex(16)
    token_read, token_write = os.pipe()
    try:
        os.write(token_write, token.encode("ascii"))
    finally:
        os.close(token_write)
    config = {
        "report_fd": report_write,
        "token_fd": token_read,
        "limits": requested,
        "scratch": str(scratch),
        "input": str(input_path),
        "entrypoint": entrypoint,
        "allowed_imports": [*allowed_imports, module],
        "path": path,
    }
    started = _clock()
    killed: list[str] = []
    exited_at = started
    with resources.as_file(resources.files(__package__) / "bootstrap.py") as script:
        try:
            child = subprocess.Popen(
                [sys.executable, "-I", "-B", "-S", str(script), json.dumps(config)],
                stdin=subprocess.DEVNULL,
                stdout=out_write,
                stderr=err_write,
                cwd=scratch,
                env={},
                pass_fds=(report_write, token_read),
                start_new_session=True,
                close_fds=True,
            )
        finally:
            for fd in (report_write, out_write, err_write, token_read):
                os.close(fd)
        group = _Group(child)

        def kill(reason: str) -> None:
            if not killed:
                killed.append(reason)
            group.kill()

        output = _Capped(limits.output_bytes, lambda: kill("output_bytes"))
        stderr, report = _Capped(STDERR_CAP), _Capped(REPORT_CAP)
        readers = [
            threading.Thread(target=output.drain, args=(out_read,), daemon=True),
            threading.Thread(target=stderr.drain, args=(err_read,), daemon=True),
            threading.Thread(target=report.drain, args=(report_read,), daemon=True),
        ]
        for reader in readers:
            reader.start()
        deadline = started + limits.wall_seconds
        if not group.wait_exit(deadline):
            kill("wall_seconds")
        exited_at = _clock()
        # The group leader has exited but is not yet reaped, so its group id cannot be reused:
        # every process left in its group is killed before the leader is reaped.
        group.kill()
        returncode = group.reap()
        finish = max(_clock(), deadline) + READER_GRACE_SECONDS
        for reader in readers:
            reader.join(timeout=max(0.0, finish - _clock()))
        if any(reader.is_alive() for reader in readers):
            # Something outside the child's group still holds its pipes: a descendant escaped
            # the group kill. Nothing it wrote is published.
            kill("descendant_held_pipes")
    elapsed = exited_at - started
    if elapsed > limits.wall_seconds and not killed:
        # Measured by the parent: a run that took longer than its bound never completes.
        killed.append("wall_seconds")
    records = _records(bytes(report.data))
    first = records[0] if records else {}
    limits_record = first.get("limits")
    read_back = (
        {str(k): (int(v[0]), int(v[1])) for k, v in limits_record.items()}
        if isinstance(limits_record, dict)
        else {}
    )
    probes_record = first.get("probes")
    probes = (
        {str(k): str(v) for k, v in probes_record.items()}
        if isinstance(probes_record, dict)
        else {}
    )
    scratch_total = _tree_bytes(scratch)
    counters = SandboxCounters(elapsed, output.total, scratch_total, stderr.total)
    result = _report(requested, read_back, probes, counters)
    return _outcome(returncode, killed, records, output, scratch_total, limits, result, token)


class _Group:
    """The child's session and process group, waited on without reaping the leader (so its
    group id stays reserved until every member is killed), then reaped."""

    def __init__(self, child: subprocess.Popen[bytes]) -> None:
        self.child = child
        self.exited = False

    def wait_exit(self, deadline: float) -> bool:
        """Whether the child exited before ``deadline`` (it is left unreaped)."""
        pid = self.child.pid
        pause = 0.001
        while True:
            try:
                status = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)
            except ChildProcessError:
                status = None
                self.exited = True
            if status is not None:
                self.exited = True
            if self.exited:
                return True
            remaining = deadline - _clock()
            if remaining <= 0:
                return False
            time.sleep(min(pause, remaining))
            pause = min(pause * 2, 0.05)

    def kill(self) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self.child.pid, signal.SIGKILL)

    def reap(self) -> int:
        return self.child.wait()


def _outcome(
    returncode: int,
    killed: list[str],
    records: list[dict[str, object]],
    output: _Capped,
    scratch_total: int,
    limits: SandboxLimits,
    report: SandboxReport,
    token: str,
) -> SandboxOutcome:
    if killed:
        reason = killed[0]
        return LimitExceeded(reason, report) if reason == "output_bytes" else Killed(reason, report)
    refusals = [record for record in records if "refused" in record]
    if refusals or returncode == bootstrap.EXIT_REFUSED:
        # A refusal the hook recorded is final, whatever the exit code says. The hook writes a
        # fixed-format marker first and then, when it can, a record with the detail.
        event = refusals[0].get("refused", "refused") if refusals else "refused"
        details = [r.get("detail") for r in refusals if r.get("refused") == event]
        detail = next((d for d in details if isinstance(d, str) and d), "")
        return Rejected(f"{event}: {detail}" if detail else str(event), report)
    merged: dict[str, object] = {}
    for record in records:
        for key, value in record.items():
            merged.setdefault(key, value)
    if returncode == bootstrap.EXIT_CONTENT_REFUSED:
        return Rejected(f"content_refused: {merged.get('content_refused', '')}", report)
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
    completed = any(record.get("done") == token for record in records)
    if returncode != 0 or not completed:
        return Crashed(returncode, report)
    if scratch_total > limits.scratch_bytes:
        return LimitExceeded("scratch_bytes", report)
    if output.exceeded:
        return LimitExceeded("output_bytes", report)
    return Completed(bytes(output.data), report)


def _report(
    requested: Mapping[str, int],
    read_back: Mapping[str, tuple[int, int]],
    probes: Mapping[str, str],
    counters: SandboxCounters,
) -> SandboxReport:
    platform = sys.platform
    known = ENFORCING_PLATFORMS.get(platform, frozenset())
    enforced: set[str] = set()
    not_enforced: dict[str, str] = {}
    for name, value in requested.items():
        got = read_back.get(name)
        if got is None:
            not_enforced[name] = "not read back by the child"
        elif got[0] != value:
            not_enforced[name] = f"read back {got[0]}, requested {value}"
        elif name not in known:
            not_enforced[name] = f"{platform} is not known to enforce this limit"
        elif name == "process_count" and probes.get(name) != "refused":
            not_enforced[name] = f"the fork probe was not refused ({probes.get(name, 'absent')})"
        else:
            enforced.add(name)
    not_enforced["scratch_bytes"] = "total checked by the runner after exit, not during the run"
    if "process_count" not in enforced:
        not_enforced["descendants"] = (
            "the process limit is not enforced: a descendant in a new session survives the "
            "group kill (a descendant still holding the child's pipes makes the run Killed)"
        )
    return SandboxReport(
        platform=platform,
        requested=MappingProxyType(dict(requested)),
        read_back=MappingProxyType(dict(read_back)),
        enforced=frozenset(enforced),
        not_enforced=MappingProxyType(not_enforced),
        parent_enforced=frozenset({"wall_seconds", "output_bytes", "scratch_bytes"}),
        fixture_controls=FIXTURE_CONTROLS,
        counters=counters,
        probes=MappingProxyType(dict(probes)),
    )


UNREADABLE_REPORT: Final = "report_unreadable"


def _records(data: bytes) -> list[dict[str, object]]:
    """Every line the child wrote to its report descriptor, in order, as a JSON object; a
    non-empty line that is not one (a marker it cannot parse, or text the entry point wrote) is
    a refusal record (``UNREADABLE_REPORT``)."""
    records: list[dict[str, object]] = []
    for line in data.splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            record = None
        records.append(record if isinstance(record, dict) else {"refused": UNREADABLE_REPORT})
    return records


def _engine_root() -> str:
    """The directory the ``engine`` package is imported from (the child's first path entry)."""
    spec = importlib.util.find_spec("engine")
    if spec is None or spec.origin is None:
        raise SandboxRefused("engine_not_found", "the engine package has no file location")
    return os.path.dirname(os.path.dirname(spec.origin))


def _tree_bytes(root: Path) -> int:
    total = 0
    for directory, _dirs, files in os.walk(root, followlinks=False):
        for name in files:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(directory, name)).st_size
    return total


def _remove_owned(run_dir: Path) -> str | None:
    """Remove the run directory this runner created; ``None`` when it is gone, else why not.

    Never follows a symlink out of it and never raises: every directory is first made
    traversable and writable again and every BSD file flag cleared (the child may have run
    ``chmod 0`` or ``chflags`` inside scratch), then the tree is removed."""
    problems: list[str] = []
    _unlock(run_dir)

    def record(_function: Callable[..., object], path: str, exc: BaseException) -> None:
        problems.append(f"{type(exc).__name__} at {os.path.basename(path)}")

    with contextlib.suppress(OSError):
        shutil.rmtree(run_dir, onexc=record)
    if os.path.lexists(run_dir):
        return problems[0] if problems else "the run directory remains"
    return None


def _unlock(root: Path) -> None:
    pending = [str(root)]
    while pending:
        current = pending.pop()
        try:
            info = os.lstat(current)
        except OSError:
            continue
        if getattr(info, "st_flags", 0) and hasattr(os, "lchflags"):
            with contextlib.suppress(OSError):
                os.lchflags(current, 0)
        if stat.S_ISDIR(info.st_mode):
            with contextlib.suppress(OSError):
                os.chmod(current, 0o700)
            try:
                names = os.listdir(current)
            except OSError:
                continue
            pending.extend(os.path.join(current, name) for name in names)


__all__ = [
    "ENFORCING_PLATFORMS",
    "ENGINE_IMPORTS",
    "FIXTURE_BYPASSES",
    "FIXTURE_CONTROLS",
    "OUTPUT_CEILING",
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
