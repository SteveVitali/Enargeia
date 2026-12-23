"""The sandbox child's bootstrap: limits first, then the fixture audit control, then the parse.

Run by ``runner.run_sandboxed`` as ``python -I -B bootstrap.py <config>`` in a fresh session,
with an empty environment and its scratch directory as the working directory. It is a script,
not an engine import: it uses the standard library only and imports nothing from the engine
before its limits are set.

1. It sets ``RLIMIT_CPU``, ``RLIMIT_AS`` (where the OS accepts it), ``RLIMIT_FSIZE`` (a per-file
   bound), ``RLIMIT_NOFILE`` and ``RLIMIT_CORE = 0`` itself, reads each one back with
   ``getrlimit`` and writes the read-back values to the report descriptor.
2. It replaces ``sys.path`` with the configured roots plus the standard library (no site
   packages) and installs an audit hook that ends the process at the first socket or DNS use,
   subprocess or ``os.system``/``exec*``/``spawn``/``fork``, ``ctypes``, pickle load, write or
   file change outside scratch, import outside the allowlist (also checked by a first
   meta-path finder, which ``importlib.import_module`` cannot skip), or (once the parse has begun)
   compilation of source text (``eval``/``exec`` of a string). Files may be read only from
   scratch, the input, the standard library and the allowed packages' directories (no other
   file of the checkout, such as a secret or held file). This is an engineered fixture
   control, **not an isolation boundary**: an audit hook runs inside the process it watches and
   can be bypassed by code in that process. The OS sandbox is the deployment's (OPS04).
3. It imports the entry point, reads the read-only input, calls ``function(data) -> bytes`` and
   writes the bytes to standard output.

Exit codes name the outcome (``EXIT_CODES``); any other non-zero exit is a crash.
"""

from __future__ import annotations

import contextlib
import errno
import importlib
import json
import os
import resource
import sys
from typing import Any

EXIT_ERROR = 1
EXIT_CONTENT_REFUSED = 85
EXIT_REFUSED = 86
EXIT_MEMORY = 87
EXIT_FILE_SIZE = 88
EXIT_BAD_RESULT = 89
EXIT_CODES = {
    EXIT_CONTENT_REFUSED: "content_refused",
    EXIT_REFUSED: "refused",
    EXIT_MEMORY: "memory_bytes",
    EXIT_FILE_SIZE: "file_bytes",
    EXIT_BAD_RESULT: "result_not_bytes",
}

LIMIT_RESOURCES = {
    "cpu_seconds": resource.RLIMIT_CPU,
    "memory_bytes": resource.RLIMIT_AS,
    "file_bytes": resource.RLIMIT_FSIZE,
    "open_files": resource.RLIMIT_NOFILE,
    "core_bytes": resource.RLIMIT_CORE,
}

# Standard-library modules (and their submodules) the child may never import: network, DNS,
# processes, foreign functions, object deserialization and interactive or terminal control.
DENIED_MODULES = frozenset(
    {
        "_ctypes", "_multiprocessing", "_pickle", "_posixsubprocess", "_socket", "_ssl",
        "asyncio", "ctypes", "dbm", "ftplib", "http", "imaplib", "multiprocessing", "nntplib",
        "pickle", "pickletools", "poplib", "pty", "shelve", "smtplib", "socket",
        "socketserver", "ssl", "subprocess", "telnetlib", "tty", "urllib.request",
        "urllib.robotparser", "webbrowser", "xmlrpc", "concurrent", "select", "selectors",
        "mmap", "fcntl", "termios", "code", "codeop", "pdb", "runpy", "zipimport",
    }
)  # fmt: skip
DENIED_EVENTS = (
    "socket.",
    "subprocess.",
    "os.system",
    "os.exec",
    "os.posix_spawn",
    "os.spawn",
    "os.fork",
    "os.forkpty",
    "os.kill",
    "os.killpg",
    "os.startfile",
    "ctypes.",
    "pickle.",
    "_posixsubprocess.",
    "sys.addaudithook",
    "sys.remote_exec",
    "webbrowser.",
)
# Events whose first argument is a path the child changes: allowed inside scratch only.
PATH_EVENTS = frozenset(
    {
        "os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.link",
        "os.symlink", "os.truncate", "os.utime", "os.chflags", "os.lchflags", "shutil.rmtree",
        "shutil.move", "shutil.copyfile", "shutil.copytree",
    }
)  # fmt: skip
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def _set_limits(requested: dict[str, int]) -> dict[str, Any]:
    read_back: dict[str, Any] = {}
    for name, value in requested.items():
        which = LIMIT_RESOURCES[name]
        # CPU: the soft limit delivers SIGXCPU, the hard limit one second later SIGKILL.
        hard = value + 1 if name == "cpu_seconds" else value
        with contextlib.suppress(ValueError, OSError):
            resource.setrlimit(which, (value, hard))
        soft_now, hard_now = resource.getrlimit(which)
        read_back[name] = [soft_now, hard_now]
    return read_back


def main(argv: list[str]) -> None:
    config = json.loads(argv[1])
    report = os.fdopen(int(config["report_fd"]), "w", buffering=1)
    read_back = _set_limits({name: int(value) for name, value in config["limits"].items()})
    report.write(json.dumps({"limits": read_back}) + "\n")

    allowed = tuple(config["allowed_imports"])
    stdlib = frozenset(sys.stdlib_module_names)
    # The standard library only: under the interpreter's base prefix, never site packages
    # (nor a path an editable install's .pth file added there).
    base = os.path.realpath(sys.base_prefix) + os.sep
    stdlib_paths = [
        p for p in sys.path if os.path.realpath(p).startswith(base) and "-packages" not in p
    ]
    sys.path[:] = [*config["path"], *stdlib_paths]
    state = {"phase": "import"}

    def both(path: str) -> tuple[str, str]:
        """A path as given (absolute, normalized) and resolved: either spelling may be opened."""
        return os.path.normpath(os.path.abspath(path)), os.path.realpath(path)

    scratches = both(config["scratch"])

    def refuse(event: str, detail: object) -> None:
        report.write(json.dumps({"refused": event, "detail": str(detail)[:200]}) + "\n")
        report.flush()
        os._exit(EXIT_REFUSED)

    def inside(path: object) -> bool:
        if isinstance(path, int):
            return True
        if not isinstance(path, str | bytes | os.PathLike):
            return False
        full = os.path.normpath(os.path.join(os.getcwd(), os.fsdecode(path)))
        return any(full == root or full.startswith(root + os.sep) for root in scratches)

    inputs = both(config["input"])
    tops = {name.split(".")[0] for name in allowed}
    readable = (
        *scratches,
        *(form for p in stdlib_paths for form in both(p)),
        *(
            form
            for root in config["path"]
            for top in tops
            for form in both(os.path.join(root, top))
        ),
    )

    def readable_path(path: object) -> bool:
        if isinstance(path, int):
            return True
        if not isinstance(path, str | bytes | os.PathLike):
            return False
        full = os.path.normpath(os.path.join(os.getcwd(), os.fsdecode(path)))
        return full in inputs or any(
            full == root or full.startswith(root + os.sep) for root in readable
        )

    def import_allowed(module: str) -> bool:
        for denied in DENIED_MODULES:
            if module == denied or module.startswith(denied + "."):
                return False
        if module.split(".")[0] in stdlib:
            return True
        return any(
            module == name or module.startswith(name + ".") or name.startswith(module + ".")
            for name in allowed
        )

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event.startswith(DENIED_EVENTS):
            refuse(event, args[:1])
        if event == "import" and not import_allowed(str(args[0])):
            refuse(event, args[0])
        if event == "open":
            path, mode, flags = ((*args, None, None, None))[:3]
            writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & _WRITE_FLAGS
            )
            if writes and not inside(path):
                refuse(event, path)
            if not writes and not readable_path(path):
                refuse("read", path)
        if event in PATH_EVENTS and args and not inside(args[0]):
            refuse(event, args[0])
        if event == "compile" and state["phase"] == "call":
            refuse(event, "source compilation during the parse")

    class ImportGuard:
        """A first meta-path finder: ``importlib.import_module`` raises no ``import`` audit
        event, but every import consults the meta path, so it is refused here too."""

        @staticmethod
        def find_spec(name: str, path: object = None, target: object = None) -> None:
            if not import_allowed(name):
                refuse("import", name)

    sys.meta_path.insert(0, ImportGuard)
    sys.addaudithook(hook)
    module_name, _, function_name = config["entrypoint"].partition(":")
    function = getattr(importlib.import_module(module_name), function_name)
    with open(config["input"], "rb") as handle:
        data = handle.read()
    state["phase"] = "call"
    try:
        result = function(data)
    except MemoryError:
        os._exit(EXIT_MEMORY)
    except BaseException as exc:  # reported by name only: no traceback, no source compilation
        if isinstance(exc, OSError) and exc.errno == errno.EFBIG:
            os._exit(EXIT_FILE_SIZE)
        refusals = sys.modules.get("engine.parser_sandbox.refusals")
        refused = refusals is not None and isinstance(exc, refusals.ContentRefusal)
        record = {"content_refused": getattr(exc, "code", "")} if refused else {}
        report.write(json.dumps({**record, "error": type(exc).__name__}) + "\n")
        report.flush()
        os._exit(EXIT_CONTENT_REFUSED if refused else EXIT_ERROR)
    if type(result) is not bytes:
        os._exit(EXIT_BAD_RESULT)
    sys.stdout.buffer.write(result)
    sys.stdout.buffer.flush()
    report.write(json.dumps({"done": True}) + "\n")
    report.flush()
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv)
