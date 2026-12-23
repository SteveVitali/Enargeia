"""The sandbox child's bootstrap: limits first, then the fixture audit control, then the parse.

Run by ``runner.run_sandboxed`` as ``python -I -B -S bootstrap.py <config>`` in a fresh session,
with an empty environment and its scratch directory as the working directory. It is a script,
not an engine import: it uses the standard library only and imports nothing from the engine
before its limits are set. ``-S`` keeps ``site`` (and every ``.pth`` file) from running before
the limits.

1. It sets ``RLIMIT_CPU``, ``RLIMIT_AS`` (where the OS accepts it), ``RLIMIT_FSIZE`` (a per-file
   bound), ``RLIMIT_NOFILE``, ``RLIMIT_CORE = 0`` and ``RLIMIT_NPROC = 0`` (no new process or,
   on Linux, thread) itself, reads each one back with ``getrlimit``, probes the process limit
   with one ``fork`` attempt (an OS that enforces it refuses the fork) and writes the read-back
   values and the probe to the report descriptor.
2. It replaces ``sys.path`` with the configured roots plus the standard library (no site
   packages) and installs an audit hook (plus a first meta-path finder, which
   ``importlib.import_module`` cannot skip) that refuses, at the first occurrence:

   * socket or DNS use, subprocess, ``os.system``/``exec*``/``spawn``/``fork``, signals,
     ``ctypes`` and pickle loads;
   * a write or file change outside scratch. Every path argument of a path event is checked
     (both ends of a rename or link, a symlink's location and its target resolved from the
     link's own directory), each resolved through symlinks; a ``dir_fd`` argument, a change
     through a file descriptor, opening a directory (so no directory descriptor exists to
     resolve a relative path against) and changing the working directory are refused;
   * a read outside scratch, the input, the standard library, the allowed packages'
     directories and the entry point's own module file (no other file of the checkout, such
     as a secret or held file), resolved through symlinks;
   * listing or ``stat`` of a directory outside those (plus the configured ``sys.path``
     entries themselves, which the import system lists), so no other file name of the
     checkout is visible. ``stat``, ``lstat``, ``access`` and ``readlink`` raise no audit
     event; they are wrapped in ``os`` only, which ``posix.stat`` called directly bypasses;
   * an import outside the allowlist;
   * once the parse has begun, any new code: source compilation, ``exec``/``eval`` of a code
     object, ``marshal`` loads and code-object construction.

   A refusal is written to the report descriptor first, through ``os.write`` and ``json.dumps``
   captured before the entry point was imported, and then ends the process through the captured
   ``os._exit``; the runner treats any recorded refusal as ``Rejected`` whatever the exit code.
   This is an engineered fixture control, **not an isolation boundary**: an audit hook runs
   inside the process it watches and can be bypassed by code in that process (for example by
   reaching the hook's state through ``gc`` or frame objects, or racing a check from a second
   thread). The OS sandbox is the deployment's (OPS04).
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
import stat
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
    "process_count": resource.RLIMIT_NPROC,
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
    "os.chdir",
    "ctypes.",
    "pickle.",
    "_posixsubprocess.",
    "sys.addaudithook",
    "sys.remote_exec",
    "webbrowser.",
    "shutil.unpack_archive",
    "shutil.make_archive",
)
# Events refused once the parse has begun: no new code may be loaded or built during it.
CALL_PHASE_EVENTS = frozenset(
    {"compile", "exec", "marshal.load", "marshal.loads", "code.__new__", "function.__new__"}
)
# Path events: (argument positions changed inside scratch, positions read, dir_fd positions).
# A changed path is judged where it is (its parent resolved) and where it leads (fully resolved).
PATH_EVENTS: dict[str, tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]] = {
    "os.remove": ((0,), (), (1,)),
    "os.rmdir": ((0,), (), (1,)),
    "os.mkdir": ((0,), (), (2,)),
    "os.rename": ((0, 1), (), (2, 3)),
    "os.link": ((0, 1), (), (2, 3)),
    "os.symlink": ((1,), (), (2,)),
    "os.chmod": ((0,), (), (2,)),
    "os.chown": ((0,), (), (3,)),
    "os.utime": ((0,), (), (3,)),
    "os.chflags": ((0,), (), ()),
    "os.lchflags": ((0,), (), ()),
    "os.truncate": ((0,), (), ()),
    "os.setxattr": ((0,), (), ()),
    "os.removexattr": ((0,), (), ()),
    "os.getxattr": ((), (0,), ()),
    "os.listxattr": ((), (0,), ()),
    "os.fwalk": ((), (), (4,)),
    "glob.glob/2": ((), (), (3,)),
    "shutil.rmtree": ((0,), (), (1,)),
    "shutil.move": ((0, 1), (), ()),
    "shutil.copyfile": ((1,), (0,), ()),
    "shutil.copymode": ((1,), (0,), ()),
    "shutil.copystat": ((1,), (0,), ()),
    "shutil.copytree": ((1,), (0,), ()),
    "shutil.chown": ((0,), (), ()),
    "tempfile.mkstemp": ((0,), (), ()),
    "tempfile.mkdtemp": ((0,), (), ()),
}
# Changes a file descriptor may make (it was opened for writing, so it is inside scratch).
FD_CHANGES = frozenset({"os.truncate"})
LISTING_EVENTS = frozenset({"os.listdir", "os.scandir", "os.walk", "os.fwalk"})
# Functions that raise no audit event, wrapped in ``os`` only (``posix`` bypasses them): they
# reveal (``stat``) or create (``mkfifo``, ``mknod``) a path.
STAT_FUNCTIONS = ("stat", "lstat", "access", "readlink")
CREATE_FUNCTIONS = ("mkfifo", "mknod")
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
_MAX_LINKS = 40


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


def _probe_process_limit() -> str:
    """One ``fork`` attempt before the hook exists: ``refused`` when the OS enforces the process
    limit, ``forked`` (the probe child exits at once) when it does not."""
    try:
        pid = os.fork()
    except OSError:
        return "refused"
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)
    return "forked"


def _realpath(path: str, lstat: Any, readlink: Any) -> str | None:
    """``path`` (absolute) with every existing symlink resolved, missing components kept as
    written (``os.path.realpath``'s non-strict reading), using the captured ``lstat`` and
    ``readlink`` so a wrapper installed in ``os`` cannot recurse. ``None`` on a link loop."""
    pending = [part for part in path.split("/") if part][::-1]
    done, links = "", 0
    while pending:
        name = pending.pop()
        if name == ".":
            continue
        if name == "..":
            done = done.rpartition("/")[0]
            continue
        candidate = f"{done}/{name}"
        try:
            mode = lstat(candidate).st_mode
        except OSError:
            done = candidate
            continue
        if not stat.S_ISLNK(mode):
            done = candidate
            continue
        links += 1
        if links > _MAX_LINKS:
            return None
        target = readlink(candidate)
        if target.startswith("/"):
            done = ""
        pending.extend([part for part in target.split("/") if part][::-1])
    return done or "/"


def main(argv: list[str]) -> None:
    config = json.loads(argv[1])
    report_fd = int(config["report_fd"])
    # Captured before any entry-point code runs: rebinding os._exit, os.write or json.dumps
    # later changes nothing here.
    write, exit_now, dumps, suppress = os.write, os._exit, json.dumps, contextlib.suppress
    lstat, stat_now, readlink, fsdecode = os.lstat, os.stat, os.readlink, os.fsdecode

    def emit(record: dict[str, object]) -> None:
        with suppress(OSError):
            write(report_fd, (dumps(record) + "\n").encode())

    read_back = _set_limits({name: int(value) for name, value in config["limits"].items()})
    emit({"limits": read_back, "probes": {"process_count": _probe_process_limit()}})

    allowed = tuple(config["allowed_imports"])
    stdlib = frozenset(sys.stdlib_module_names)
    # The standard library only: under the interpreter's base prefix, never site packages.
    base = os.path.realpath(sys.base_prefix) + os.sep
    stdlib_paths = [
        p for p in sys.path if os.path.realpath(p).startswith(base) and "-packages" not in p
    ]
    sys.path[:] = [*config["path"], *stdlib_paths]
    state = {"phase": "import"}

    def real(path: str) -> str | None:
        return _realpath(os.path.abspath(path), lstat, readlink)

    scratch = real(config["scratch"]) or "/nonexistent"
    tops = {name.split(".")[0] for name in allowed}
    tag = sys.implementation.cache_tag
    trees = [
        scratch,
        *(real(p) for p in stdlib_paths),
        *(real(os.path.join(root, top)) for root in config["path"] for top in tops),
    ]
    files = [
        real(config["input"]),
        *(real(os.path.join(root, f"{top}.py")) for root in config["path"] for top in tops),
        *(
            real(os.path.join(root, "__pycache__", f"{top}.{tag}.pyc"))
            for root in config["path"]
            for top in tops
        ),
    ]
    readable_trees = [tree for tree in trees if tree is not None]
    readable_files = {path for path in files if path is not None}
    listable_dirs = {
        path for path in (*map(real, config["path"]), *map(real, stdlib_paths)) if path
    }

    def refuse(event: str, detail: object) -> None:
        emit({"refused": event, "detail": str(detail)[:200]})
        exit_now(EXIT_REFUSED)

    def under(path: str | None, tree: str | None) -> bool:
        return (
            path is not None
            and tree is not None
            and (path == tree or path.startswith(tree.rstrip("/") + "/"))
        )

    def absolute(path: object) -> str | None:
        """The absolute text of a path argument, from the pinned working directory. It is not
        normalized: ``..`` after a symlink is resolved after the link, as the kernel does."""
        if not isinstance(path, str | bytes | os.PathLike):
            return None
        text = fsdecode(path)
        if not text or "\x00" in text:
            return None
        return os.path.join(scratch, text)

    def resolved(path: object) -> str | None:
        full = absolute(path)
        return None if full is None else _realpath(full, lstat, readlink)

    def in_scratch(path: object) -> bool:
        """Where the path is (its parent resolved) and where it leads are both in scratch."""
        full = absolute(path)
        if full is None:
            return False
        head, _, name = full.rstrip("/").rpartition("/")
        if name in ("", ".", ".."):
            located = _realpath(full, lstat, readlink)
        else:
            parent = _realpath(head or "/", lstat, readlink)
            located = None if parent is None else f"{parent.rstrip('/')}/{name}"
        return under(located, scratch) and under(resolved(path), scratch)

    def readable(path: object) -> bool:
        if isinstance(path, int):
            return True
        target = resolved(path)
        return target in readable_files or any(under(target, tree) for tree in readable_trees)

    def listable(path: object) -> bool:
        if path is None or isinstance(path, int):
            return True
        return readable(path) or resolved(path) in listable_dirs

    def is_directory(path: str | None) -> bool:
        if path is None:
            return False
        try:
            return stat.S_ISDIR(stat_now(path).st_mode)
        except OSError:
            return False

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

    def check_open(path: object, mode: object, flags: object) -> None:
        if isinstance(path, int):
            return
        writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int) and flags & _WRITE_FLAGS
        )
        directory = isinstance(flags, int) and flags & getattr(os, "O_DIRECTORY", 0)
        if directory or is_directory(resolved(path)):
            refuse("open_directory", path)
        if writes and not in_scratch(path):
            refuse("open", path)
        if not writes and not readable(path):
            refuse("read", path)

    def check_path_event(event: str, args: tuple[Any, ...]) -> None:
        changed, read, dir_fds = PATH_EVENTS[event]
        for index in dir_fds:
            if index < len(args) and args[index] not in (None, -1):
                refuse(event, "dir_fd")
        for index in changed:
            if index >= len(args):
                continue
            if isinstance(args[index], int):
                if event not in FD_CHANGES:
                    refuse(event, "a change through a file descriptor")
            elif not in_scratch(args[index]):
                refuse(event, args[index])
        for index in read:
            if index < len(args) and not readable(args[index]):
                refuse(event, args[index])
        if event == "os.symlink":
            link = absolute(args[1])
            target = absolute(os.path.join(os.path.dirname(link or "/"), fsdecode(args[0])))
            if link is None or target is None or not in_scratch(target):
                refuse(event, f"link target {args[0]!r} outside scratch")

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event.startswith(DENIED_EVENTS):
            refuse(event, args[:1])
        if event == "import" and not import_allowed(str(args[0])):
            refuse(event, args[0])
        if event == "open":
            path, mode, flags = ((*args, None, None, None))[:3]
            check_open(path, mode, flags)
        elif event in PATH_EVENTS:
            check_path_event(event, args)
        if event in LISTING_EVENTS and args and not listable(args[0]):
            refuse("list", args[0])
        globbed = event in ("glob.glob", "glob.glob/2") and len(args) > 2
        if globbed and args[2] is not None and not listable(args[2]):
            refuse("list", args[2])
        if event in CALL_PHASE_EVENTS and state["phase"] == "call":
            refuse(event, "new code during the parse")

    def guarded(original: Any) -> Any:
        def visible_only(path: Any, *args: Any, **kwargs: Any) -> Any:
            if kwargs.get("dir_fd") not in (None, -1):
                refuse("stat", "dir_fd")
            if not listable(path):
                refuse("stat", path)
            return original(path, *args, **kwargs)

        return visible_only

    def scratch_only(original: Any) -> Any:
        def created_in_scratch(path: Any, *args: Any, **kwargs: Any) -> Any:
            if kwargs.get("dir_fd") not in (None, -1) or not in_scratch(path):
                refuse("create", path)
            return original(path, *args, **kwargs)

        return created_in_scratch

    class ImportGuard:
        """A first meta-path finder: ``importlib.import_module`` raises no ``import`` audit
        event, but every import consults the meta path, so it is refused here too."""

        @staticmethod
        def find_spec(name: str, path: object = None, target: object = None) -> None:
            if not import_allowed(name):
                refuse("import", name)

    for name in STAT_FUNCTIONS:
        setattr(os, name, guarded(getattr(os, name)))
    for name in CREATE_FUNCTIONS:
        if hasattr(os, name):
            setattr(os, name, scratch_only(getattr(os, name)))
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
        exit_now(EXIT_MEMORY)
    except BaseException as exc:  # reported by name only: no traceback, no source compilation
        if isinstance(exc, OSError) and exc.errno == errno.EFBIG:
            exit_now(EXIT_FILE_SIZE)
        refusals = sys.modules.get("engine.parser_sandbox.refusals")
        refused = refusals is not None and isinstance(exc, refusals.ContentRefusal)
        record = {"content_refused": getattr(exc, "code", "")} if refused else {}
        emit({**record, "error": type(exc).__name__})
        exit_now(EXIT_CONTENT_REFUSED if refused else EXIT_ERROR)
    if type(result) is not bytes:
        exit_now(EXIT_BAD_RESULT)
    sys.stdout.buffer.write(result)
    sys.stdout.buffer.flush()
    emit({"done": True})
    exit_now(0)


if __name__ == "__main__":
    main(sys.argv)
