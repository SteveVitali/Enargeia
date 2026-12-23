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
   ``importlib.import_module`` cannot skip, and wrappers of the ``_imp`` primitives that create
   a module without an ``import`` event) that refuses, at the first occurrence it sees:

   * socket or DNS use, subprocess, ``os.system``/``exec*``/``spawn``/``fork``, signals,
     ``ctypes``, ``mmap``, ``sqlite3``, a new interpreter and pickle loads;
   * an import outside a strict allowlist: the named engine packages, the entry point's module
     and ``STDLIB_IMPORTS``, the few standard-library modules a strict-JSON or XML entry point
     imports (every other standard-library module, ``sqlite3``, ``dbm``, ``readline``,
     ``mmap``, ``ctypes`` and ``_posixshmem`` among them, is refused by not being listed);
   * a path argument that is not exactly ``str`` or ``bytes`` (an exact ``int`` descriptor
     where the event takes one; an ``os.PathLike`` only through ``os.fspath`` to an exact
     ``str`` or ``bytes``). No method of a caller's ``str`` or ``bytes`` subclass is called;
   * an audited write or file change outside scratch: every path argument of a path event
     (both ends of a rename or link, a symlink's location and its target resolved from the
     link's own directory), each resolved through symlinks; a ``dir_fd`` argument, a change
     through a file descriptor, opening a directory and changing the working directory;
   * an audited read outside scratch, the input, the standard library, the allowed packages'
     directories and the entry point's own module file, resolved through symlinks;
   * listing or ``stat`` of a directory outside those (plus the configured ``sys.path``
     entries themselves, which the import system lists). ``stat``, ``lstat``, ``access``,
     ``readlink``, ``statvfs``, ``pathconf``, ``mkfifo`` and ``mknod`` raise no audit event:
     they are wrapped in both ``os`` and ``posix``;
   * once the parse has begun, any new code: source compilation, ``exec``/``eval`` of a code
     object, ``marshal`` loads and code-object construction.

   A refusal first writes a fixed-format marker (``{"refused": "<event>"}``, the event name
   only, never a caller's text) through the ``os.write`` captured before the entry point was
   imported, then tries to write a detail record, and ends the process through the captured
   ``os._exit`` in a ``finally`` (so a detail that cannot be rendered never lets the child go
   on). The runner treats any refusal record, and any report line it cannot parse, as
   ``Rejected`` whatever the exit code. The completion record carries a per-run token the
   bootstrap reads from a pipe it closes before importing the entry point.

   This is an engineered fixture control, **not an isolation boundary** (ADR-149): it judges
   only the operations that raise an audit event or go through a wrapper, and code in the
   process can bypass it, for example by reaching the hook's state through closures, frames
   or generator frames, patching a standard-library function or class the checks call,
   racing a check from a second thread, using a module loaded before the hook, or acting
   through a descriptor it already holds. The OS sandbox is the deployment's (OPS04).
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
from types import MappingProxyType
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

# The standard-library modules the child may import once the hook is installed, by exact name:
# what the strict-JSON and XML entry points and their engine packages import (with the
# platform variants they try), plus the failed optional imports of those modules (``nt``,
# ``_winapi``), which must reach their ``ImportError``. Every other module is refused, including
# ``sqlite3``/``_sqlite3``, ``dbm``/``_dbm``, ``readline``, ``mmap``, ``ctypes``/``_ctypes``,
# ``_posixshmem``, ``multiprocessing``, ``socket``, ``pickle`` and ``subprocess``. A module
# loaded before the hook (``sys.modules`` at that point) raises no import event.
STDLIB_IMPORTS = frozenset(
    {
        "__future__", "_ast", "_bisect", "_blake2", "_bz2", "_compression", "_contextvars",
        "_datetime", "_decimal", "_hashlib", "_lzma", "_md5", "_opcode", "_opcode_metadata",
        "_pydatetime", "_pydecimal", "_random", "_sha1", "_sha2", "_sha3", "_struct", "_tokenize",
        "_typing", "_weakrefset", "_winapi", "ast", "base64", "binascii", "bisect", "bz2",
        "contextvars", "copy", "dataclasses", "datetime", "decimal", "dis", "fnmatch", "glob",
        "hashlib", "hmac", "importlib._abc", "importlib.machinery", "importlib.util",
        "inspect", "ipaddress", "linecache", "lzma", "math", "nt", "ntpath", "numbers", "opcode",
        "pathlib", "pathlib._abc", "pathlib._local", "pyexpat", "random", "secrets",
        "shutil", "struct", "threading", "token", "tokenize", "typing", "unicodedata", "urllib",
        "urllib.parse", "warnings", "weakref", "xml", "xml.parsers", "xml.parsers.expat", "zipfile",
        "zipfile._path", "zipfile._path.glob", "zlib",
    }
)  # fmt: skip
# The standard-library modules a shipped module imports optionally (``shutil``: the user and
# group databases) and which read host data with no audit event: they reach their
# ``ImportError`` in the child, never load (DEFERRALS D-SEC01-2 leg (c)).
UNAVAILABLE_IMPORTS = frozenset({"grp", "pwd"})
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
    "mmap.",
    "sqlite3.",
    "cpython.PyInterpreterState_New",
    "_interpreters.",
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
# Functions that raise no audit event, wrapped in both ``os`` and ``posix`` (the same objects
# under two names): they reveal (``stat``-like) or create (``mkfifo``, ``mknod``) a path.
STAT_FUNCTIONS = ("stat", "lstat", "access", "readlink", "statvfs", "pathconf")
CREATE_FUNCTIONS = ("mkfifo", "mknod")
# ``_imp`` primitives that create a module from a name without an ``import`` audit event.
MODULE_FACTORIES = ("create_builtin", "create_dynamic", "init_frozen", "get_frozen_object")
# The refusal marker's event name: these characters only, else a fixed name.
_MARKER_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._/")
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


def _read_token(fd: int) -> str:
    """The run's completion token, from a pipe the runner wrote and closed; the descriptor is
    closed here, before any entry-point code runs."""
    chunks = []
    try:
        while chunk := os.read(fd, 64):
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks).decode("ascii")


def main(argv: list[str]) -> None:
    """Set the limits, install the fixture controls and run the entry point (module docstring).

    Everything the hook uses is bound here, before any entry-point code runs, as locals of this
    function: built-ins, the tables above (copied), the ``os``, ``stat`` and ``json`` functions
    it calls and its own helpers. Rebinding a built-in, a module attribute or this script's
    globals (``import __main__``) afterwards changes nothing the hook reads; the hook's own
    closures stay reachable only through introspection (ADR-149's bypass classes)."""
    config = json.loads(argv[1])
    report_fd = int(config["report_fd"])
    token = _read_token(int(config["token_fd"]))
    # Built-ins and functions, captured: the hook never looks a name up in a module.
    kind_of, text, raw, integer, sequence = type, str, bytes, int, tuple
    atoms = (str, bytes, int, float, bool, type(None))
    every, some, length, attribute, render_repr = all, any, len, getattr, repr
    fold = str.casefold  # called only on exact ``str`` paths the hook itself produced
    oserror = OSError
    write, exit_now, dumps, suppress = os.write, os._exit, json.dumps, contextlib.suppress
    lstat, stat_now, readlink, fspath = os.lstat, os.stat, os.readlink, os.fspath
    is_link, is_dir = stat.S_ISLNK, stat.S_ISDIR
    fs_encoding, fs_errors = sys.getfilesystemencoding(), sys.getfilesystemencodeerrors()
    posix_module, imp_module = sys.modules[os.name], sys.modules["_imp"]
    directory_flag: int = attribute(os, "O_DIRECTORY", 0)
    write_flags, max_links = _WRITE_FLAGS, _MAX_LINKS
    exit_refused, exit_memory, exit_file_size = EXIT_REFUSED, EXIT_MEMORY, EXIT_FILE_SIZE
    # The tables, copied into objects only this function holds.
    stdlib_imports, denied_events, call_phase = STDLIB_IMPORTS, DENIED_EVENTS, CALL_PHASE_EVENTS
    unavailable_imports = UNAVAILABLE_IMPORTS
    path_events = MappingProxyType(dict(PATH_EVENTS))
    fd_changes, listing_events, marker_characters = FD_CHANGES, LISTING_EVENTS, _MARKER_CHARACTERS

    class Spec:
        """What an ``_imp`` module factory is handed instead of the caller's spec: the exact
        name (and origin) the hook judged, so a spec whose attributes change between reads
        cannot show the hook one module and the factory another."""

        __slots__ = ("name", "origin")

        def __init__(self, name: str, origin: str | None = None) -> None:
            self.name, self.origin = name, origin

    def realpath(path: str) -> str | None:
        """``path`` (absolute) with every existing symlink resolved, missing components kept
        as written (``os.path.realpath``'s non-strict reading), with the captured ``lstat``
        and ``readlink``. ``None`` on a link loop."""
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
            except oserror:
                done = candidate
                continue
            if not is_link(mode):
                done = candidate
                continue
            links += 1
            if links > max_links:
                return None
            target = readlink(candidate)
            if target.startswith("/"):
                done = ""
            pending.extend([part for part in target.split("/") if part][::-1])
        return done or "/"

    def emit(record: dict[str, object]) -> None:
        with suppress(OSError):
            write(report_fd, (dumps(record) + "\n").encode())

    read_back = _set_limits({name: int(value) for name, value in config["limits"].items()})
    emit({"limits": read_back, "probes": {"process_count": _probe_process_limit()}})

    allowed = tuple(config["allowed_imports"])
    # The standard library only: under the interpreter's base prefix, never site packages.
    base = os.path.realpath(sys.base_prefix) + os.sep
    stdlib_paths = [
        p for p in sys.path if os.path.realpath(p).startswith(base) and "-packages" not in p
    ]
    sys.path[:] = [*config["path"], *stdlib_paths]
    state = {"phase": "import"}

    def real(path: str) -> str | None:
        return realpath(os.path.abspath(path))

    scratch = real(config["scratch"]) or "/nonexistent"
    tops = {name.split(".")[0] for name in allowed}
    tag = sys.implementation.cache_tag
    # Where code may be loaded from: the standard library and the allowed packages, never
    # scratch or the input.
    code_trees = tuple(
        tree
        for tree in (
            *(real(p) for p in stdlib_paths),
            *(real(os.path.join(root, top)) for root in config["path"] for top in tops),
        )
        if tree is not None
    )
    files = [
        real(config["input"]),
        *(real(os.path.join(root, f"{top}.py")) for root in config["path"] for top in tops),
        *(
            real(os.path.join(root, "__pycache__", f"{top}.{tag}.pyc"))
            for root in config["path"]
            for top in tops
        ),
    ]
    readable_trees = (scratch, *code_trees)
    readable_files = frozenset(path for path in files if path is not None)
    # The installed packages under the standard library (its ``site-packages``) are not the
    # standard library: nothing there is read or loaded, except an allowed package itself.
    package_trees = tuple(
        tree
        for tree in (real(os.path.join(root, top)) for root in config["path"] for top in tops)
        if tree is not None
    )
    # Compared case-folded: on a case-insensitive volume ``SITE-PACKAGES`` is the same
    # directory, and a case-sensitive one only refuses more (ADR-159 §10).
    installed_trees = tuple(
        fold(tree)
        for tree in (real(os.path.join(p, "site-packages")) for p in stdlib_paths)
        if tree
    )
    folded_packages = tuple(fold(tree) for tree in package_trees)
    listable_dirs = frozenset(
        path for path in (*map(real, config["path"]), *map(real, stdlib_paths)) if path
    )

    def plain(value: object) -> bool:
        return some(kind_of(value) is atom for atom in atoms)

    def render(detail: Any) -> str:
        """A refusal's detail without calling a caller's method: exact text as itself, exact
        atoms (or a tuple of them) by their built-in ``repr``, anything else by a fixed text."""
        if kind_of(detail) is text:
            shown: str = detail
            return shown
        if plain(detail) or (kind_of(detail) is sequence and every(plain(i) for i in detail)):
            return render_repr(detail)
        return "an argument that is not exactly text"

    def refuse(event: Any, detail: object) -> None:
        """Record the refusal and end the process whatever building the record does: a
        fixed-format marker first (the event name only), then the detail, then ``os._exit``
        from a ``finally``."""
        try:
            name = "refused"
            if (
                kind_of(event) is text
                and 0 < length(event) <= 64
                and every(character in marker_characters for character in event)
            ):
                name = event
            write(report_fd, b'{"refused": "' + name.encode("ascii") + b'"}\n')
            detail_text = render(detail)[:200]
            write(report_fd, (dumps({"refused": name, "detail": detail_text}) + "\n").encode())
        finally:
            exit_now(exit_refused)

    def exact(path: Any, *, descriptor: bool = False) -> Any:
        """A path argument as an exact ``str`` or ``bytes`` (or an exact ``int`` descriptor
        when ``descriptor``); an ``os.PathLike`` only when ``os.fspath`` gives an exact
        ``str`` or ``bytes``; anything else, a ``str``/``bytes`` subclass included, is
        ``None``. No method of a ``str`` or ``bytes`` subclass is called."""
        if kind_of(path) is text or kind_of(path) is raw:
            return path
        if kind_of(path) is integer:
            return path if descriptor else None
        try:
            value = fspath(path)  # a str or bytes subclass comes back unchanged: refused
        except:  # noqa: E722  (no name lookup: a rebound BaseException cannot slip past)
            return None
        return value if kind_of(value) is text or kind_of(value) is raw else None

    def absent(fd: object) -> bool:
        return fd is None or (kind_of(fd) is integer and fd == -1)

    def under(path: str | None, tree: str | None) -> bool:
        return (
            path is not None
            and tree is not None
            and (path == tree or path.startswith(tree.rstrip("/") + "/"))
        )

    def absolute(path: object) -> str | None:
        """The absolute text of a path argument, from the pinned working directory. It is not
        normalized: ``..`` after a symlink is resolved after the link, as the kernel does."""
        value = exact(path)
        if value is None or kind_of(value) is integer:
            return None
        name = value if kind_of(value) is text else raw.decode(value, fs_encoding, fs_errors)
        if kind_of(name) is not text or not name or "\x00" in name:
            return None
        full: str = name if name.startswith("/") else f"{scratch}/{name}"
        return full

    def resolved(path: object) -> str | None:
        full = absolute(path)
        return None if full is None else realpath(full)

    def in_scratch(path: object) -> bool:
        """Where the path is (its parent resolved) and where it leads are both in scratch."""
        full = absolute(path)
        if full is None:
            return False
        head, _, name = full.rstrip("/").rpartition("/")
        if name in ("", ".", ".."):
            located = realpath(full)
        else:
            parent = realpath(head or "/")
            located = None if parent is None else f"{parent.rstrip('/')}/{name}"
        return under(located, scratch) and under(resolved(path), scratch)

    def installed(target: str | None) -> bool:
        if target is None:
            return False
        folded = fold(target)
        return some(under(folded, tree) for tree in installed_trees) and not some(
            under(folded, tree) for tree in folded_packages
        )

    def readable(path: object) -> bool:
        if kind_of(path) is integer:
            return True
        target = resolved(path)
        if target in readable_files:
            return True
        return not installed(target) and some(under(target, tree) for tree in readable_trees)

    def listable(path: object) -> bool:
        if path is None or kind_of(path) is integer:
            return True
        return readable(path) or resolved(path) in listable_dirs

    def is_directory(path: str | None) -> bool:
        if path is None:
            return False
        try:
            return is_dir(stat_now(path).st_mode)
        except oserror:
            return False

    def import_allowed(module: Any) -> bool:
        if kind_of(module) is not text:
            return False
        if module in stdlib_imports or module in unavailable_imports:
            return True  # an unavailable module reaches its ImportError at the meta path
        return some(
            module == name or module.startswith(name + ".") or name.startswith(module + ".")
            for name in allowed
        )

    def check_open(path: Any, mode: Any, flags: Any) -> None:
        if kind_of(path) is integer:
            return
        if not (mode is None or kind_of(mode) is text) or not (
            flags is None or kind_of(flags) is integer
        ):
            refuse("open", "a mode or flags argument that is not exactly text or an integer")
        writes = (kind_of(mode) is text and some(c in mode for c in "wax+")) or (
            kind_of(flags) is integer and flags & write_flags
        )
        directory = kind_of(flags) is integer and flags & directory_flag
        if directory or is_directory(resolved(path)):
            refuse("open_directory", path)
        if writes and not in_scratch(path):
            refuse("open", path)
        if not writes and not readable(path):
            refuse("read", path)

    def check_path_event(event: str, args: tuple[Any, ...]) -> None:
        changed, read, dir_fds = path_events[event]
        for index in dir_fds:
            if index < length(args) and not absent(args[index]):
                refuse(event, "dir_fd")
        for index in changed:
            if index >= length(args):
                continue
            if kind_of(args[index]) is integer:
                if event not in fd_changes:
                    refuse(event, "a change through a file descriptor")
            elif not in_scratch(args[index]):
                refuse(event, args[index])
        for index in read:
            if index < length(args) and not readable(args[index]):
                refuse(event, args[index])
        if event == "os.symlink":
            link, target = absolute(args[1]), exact(args[0])
            if link is None or target is None or kind_of(target) is integer:
                refuse(event, "a link or target that is not exactly text")
            name = target if kind_of(target) is text else raw.decode(target, fs_encoding, fs_errors)
            folder = (link or "/").rpartition("/")[0] or "/"
            joined = name if name.startswith("/") else f"{folder}/{name}"
            if not in_scratch(joined):
                refuse(event, f"link target {name!r} outside scratch")

    def inspect(event: str, args: tuple[Any, ...]) -> None:
        if event.startswith(denied_events):
            refuse(event, args[:1])
        if event == "import" and not (args and import_allowed(args[0])):
            refuse(event, args[0] if args else "")
        if event == "open":
            path, mode, flags = ((*args, None, None, None))[:3]
            check_open(path, mode, flags)
        elif event in path_events:
            check_path_event(event, args)
        if event in listing_events and args and not listable(args[0]):
            refuse("list", args[0])
        globbed = event in ("glob.glob", "glob.glob/2") and length(args) > 2
        if globbed and args[2] is not None and not listable(args[2]):
            refuse("list", args[2])
        if event in call_phase and state["phase"] == "call":
            refuse(event, "new code during the parse")

    def hook(event: str, args: tuple[Any, ...]) -> None:
        try:
            inspect(event, args)
        except:  # noqa: E722  (a check that cannot complete is a refusal, never a pass)
            refuse(event, "the check could not complete")

    def plain_keywords(kwargs: dict[str, Any]) -> bool:
        return every(kind_of(key) is text for key in kwargs) and absent(kwargs.get("dir_fd"))

    def guarded(original: Any) -> Any:
        def visible_only(path: Any, *args: Any, **kwargs: Any) -> Any:
            value = exact(path, descriptor=True)
            if not plain_keywords(kwargs):
                refuse("stat", "dir_fd")
            if value is None or not listable(value):
                refuse("stat", path)
            return original(value, *args, **kwargs)

        return visible_only

    def scratch_only(original: Any) -> Any:
        def created_in_scratch(path: Any, *args: Any, **kwargs: Any) -> Any:
            value = exact(path)
            if not plain_keywords(kwargs) or value is None or not in_scratch(value):
                refuse("create", path)
            return original(value, *args, **kwargs)

        return created_in_scratch

    def factory_allowed(name: Any) -> bool:
        """A module factory never creates an unavailable module: the meta path answers its
        ``import`` with ``ModuleNotFoundError``, and a direct ``find_spec``/``module_from_spec``
        reaches the factory, which refuses it (ADR-159 §10)."""
        return import_allowed(name) and name not in unavailable_imports

    def from_spec(original: Any) -> Any:
        def create(spec: Any, *args: Any) -> Any:
            name: Any = attribute(spec, "name", None)
            if not factory_allowed(name):
                refuse("import", name)
            return original(Spec(name), *args)

        return create

    def from_file(original: Any) -> Any:
        def create(spec: Any, *args: Any) -> Any:
            name: Any = attribute(spec, "name", None)
            origin: Any = attribute(spec, "origin", None)
            if not factory_allowed(name):
                refuse("import", name)
            located = resolved(origin) if kind_of(origin) is text else None
            stem = (located or "").rpartition("/")[2].partition(".")[0]
            if (
                installed(located)
                or not some(under(located, tree) for tree in code_trees)
                or (stem != name.rpartition(".")[2])
            ):
                refuse("import", "an extension module from outside the code directories")
            return original(Spec(name, origin), *args)

        return create

    def from_name(original: Any) -> Any:
        def create(name: Any, *args: Any, **kwargs: Any) -> Any:
            if not factory_allowed(name):
                refuse("import", name)
            return original(name, *args, **kwargs)

        return create

    class ImportGuard:
        """A first meta-path finder: ``importlib.import_module`` raises no ``import`` audit
        event, but every import consults the meta path, so it is refused here too."""

        @staticmethod
        def find_spec(name: str, path: object = None, target: object = None) -> None:
            if not import_allowed(name):
                refuse("import", name)
            if name in unavailable_imports:
                raise ModuleNotFoundError(name)

    for name in STAT_FUNCTIONS:
        if hasattr(posix_module, name):
            wrapper = guarded(getattr(posix_module, name))
            setattr(os, name, wrapper)
            setattr(posix_module, name, wrapper)
    for name in CREATE_FUNCTIONS:
        if hasattr(posix_module, name):
            wrapper = scratch_only(getattr(posix_module, name))
            setattr(os, name, wrapper)
            setattr(posix_module, name, wrapper)
    factories = {
        "create_builtin": from_spec,
        "create_dynamic": from_file,
        "init_frozen": from_name,
        "get_frozen_object": from_name,
    }
    for name in MODULE_FACTORIES:
        if hasattr(imp_module, name):
            setattr(imp_module, name, factories[name](getattr(imp_module, name)))
    sys.meta_path.insert(0, ImportGuard)
    sys.addaudithook(hook)
    module_name, _, function_name = config["entrypoint"].partition(":")
    try:
        function = getattr(importlib.import_module(module_name), function_name)
    except MemoryError:
        exit_now(exit_memory)
    except BaseException as exc:  # by name only: printing a traceback would import more
        emit({"error": type(exc).__name__})
        exit_now(EXIT_ERROR)
    with open(config["input"], "rb") as handle:
        data = handle.read()
    state["phase"] = "call"
    try:
        result = function(data)
    except MemoryError:
        exit_now(exit_memory)
    except BaseException as exc:  # reported by name only: no traceback, no source compilation
        if isinstance(exc, OSError) and exc.errno == errno.EFBIG:
            exit_now(exit_file_size)
        refusals = sys.modules.get("engine.parser_sandbox.refusals")
        refused = refusals is not None and isinstance(exc, refusals.ContentRefusal)
        record = {"content_refused": getattr(exc, "code", "")} if refused else {}
        emit({**record, "error": type(exc).__name__})
        exit_now(EXIT_CONTENT_REFUSED if refused else EXIT_ERROR)
    if type(result) is not bytes:
        exit_now(EXIT_BAD_RESULT)
    sys.stdout.buffer.write(result)
    sys.stdout.buffer.flush()
    emit({"done": token})
    exit_now(0)


if __name__ == "__main__":
    main(sys.argv)
