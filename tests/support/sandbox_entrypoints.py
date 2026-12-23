"""Hostile and probe entry points the sandbox tests run in the sandbox child.

Each is ``function(data: bytes) -> bytes`` and is imported by the child only (by name, through
``run_sandboxed``). This module imports the standard library modules the child admits and
nothing else at module level; every forbidden import happens inside the function that tests it.
"""

from __future__ import annotations

import contextlib
import glob
import json
import marshal
import os
import pathlib
import stat
import sys
import time

ENTRYPOINTS = __name__
# Built while the module is imported (allowed); running either during the parse is not.
_COMPILED = compile("6 * 7", "<payload>", "eval")
_MARSHALLED = marshal.dumps(_COMPILED)


def describe(_data: bytes) -> bytes:
    """What the child sees: its environment, flags, path, working directory and input modes."""
    config = json.loads(sys.argv[1])
    return json.dumps(
        {
            "environ": dict(os.environ),
            "isolated": sys.flags.isolated,
            "dont_write_bytecode": sys.flags.dont_write_bytecode,
            "path": sys.path,
            "cwd": os.getcwd(),
            "cwd_mode": os.stat(os.getcwd()).st_mode & 0o777,
            "input_mode": os.stat(config["input"]).st_mode & 0o777,
            "session_leader": os.getsid(0) == os.getpid(),
            "no_site": sys.flags.no_site,
        }
    ).encode()


def echo(data: bytes) -> bytes:
    return data


def open_socket(_data: bytes) -> bytes:
    import socket  # refused by the import allowlist

    socket.create_connection(("8.8.8.8", 443), 1)
    return b"connected"


def resolve_name(_data: bytes) -> bytes:
    import socket  # refused by the import allowlist

    return str(socket.getaddrinfo("example.org", 443)).encode()


def run_subprocess(_data: bytes) -> bytes:
    import subprocess  # refused by the import allowlist

    return subprocess.run(["true"], check=False).stdout or b""


def run_shell(_data: bytes) -> bytes:
    os.system("true")  # refused by the audit hook (os.system)
    return b"ran"


def exec_program(_data: bytes) -> bytes:
    os.execv("/bin/true", ["true"])  # refused by the audit hook (os.exec)


def fork_child(_data: bytes) -> bytes:
    os.fork()  # refused by the audit hook (os.fork)
    return b"forked"


def write_outside(data: bytes) -> bytes:
    with open(data.decode(), "wb") as handle:  # an absolute path outside scratch
        handle.write(b"escaped")
    return b"wrote"


def remove_outside(data: bytes) -> bytes:
    os.remove(data.decode())
    return b"removed"


def write_scratch_files(data: bytes) -> bytes:
    """Write three files of ``data`` bytes each in scratch (the total can exceed the bound
    while each file stays under the per-file limit)."""
    size = int(data)
    for name in ("a.bin", "b.bin", "c.bin"):
        with open(name, "wb") as handle:
            handle.write(b"\0" * size)
    return b"ok"


def write_huge_file(data: bytes) -> bytes:
    with open("huge.bin", "wb") as handle:
        handle.write(b"\0" * int(data))
    return b"ok"


def burn_cpu(_data: bytes) -> bytes:
    while True:
        pass


def allocate(data: bytes) -> bytes:
    block = bytearray(int(data))
    return bytes(block[:1])


def output_then_hang(_data: bytes) -> bytes:
    sys.stdout.buffer.write(b"partial output")
    sys.stdout.buffer.flush()
    time.sleep(120)
    return b"late"


def huge_output(data: bytes) -> bytes:
    return b"x" * int(data)


def eval_payload(data: bytes) -> bytes:
    return str(eval(data.decode())).encode()


def unpickle(data: bytes) -> bytes:
    import pickle  # refused by the import allowlist

    return repr(pickle.loads(data)).encode()


def load_ctypes(_data: bytes) -> bytes:
    import ctypes  # refused by the import allowlist

    return str(ctypes.CDLL(None)).encode()


def import_third_party(_data: bytes) -> bytes:
    import django  # refused: neither the standard library nor an allowed package

    return str(django.__version__).encode()


def import_other_test_support(_data: bytes) -> bytes:
    import importlib

    # refused: a package outside the allowed ones
    return str(importlib.import_module("tests.support.postgres")).encode()


def catch_refusal_and_succeed(_data: bytes) -> bytes:
    with contextlib.suppress(BaseException):
        os.system("true")
    return b"carried on"


def not_bytes(_data: bytes) -> bytes:
    return "text"  # type: ignore[return-value]


def raise_error(_data: bytes) -> bytes:
    raise RuntimeError("boom")


def read_file(data: bytes) -> bytes:
    """Read the file at the absolute path ``data`` (outside the readable roots: refused)."""
    with open(data.decode(), "rb") as handle:
        return handle.read()


def _config() -> dict[str, object]:
    config: dict[str, object] = json.loads(sys.argv[1])
    return config


def _outside(data: bytes) -> str:
    """The synthetic directory outside scratch a test passes as the input."""
    return data.decode()


def rename_out_of_scratch(data: bytes) -> bytes:
    with open("x.bin", "wb") as handle:
        handle.write(b"escaped")
    os.rename("x.bin", os.path.join(_outside(data), "renamed.bin"))
    return b"renamed"


def replace_out_of_scratch(data: bytes) -> bytes:
    with open("x.bin", "wb") as handle:
        handle.write(b"escaped")
    os.replace("x.bin", os.path.join(_outside(data), "replaced.bin"))
    return b"replaced"


def hard_link_out_of_scratch(data: bytes) -> bytes:
    with open("x.bin", "wb") as handle:
        handle.write(b"escaped")
    os.link("x.bin", os.path.join(_outside(data), "linked.bin"))
    return b"linked"


def hard_link_into_scratch(data: bytes) -> bytes:
    """Link a file outside scratch into scratch, then read it through the scratch name."""
    os.link(os.path.join(_outside(data), "secret.json"), "copy.json")
    with open("copy.json", "rb") as handle:
        return handle.read()


def symlink_placed_out_of_scratch(data: bytes) -> bytes:
    os.symlink("anything", os.path.join(_outside(data), "sym"))
    return b"linked"


def symlink_to_absolute_target(data: bytes) -> bytes:
    os.symlink(os.path.join(_outside(data), "secret.json"), "lnk")
    with open("lnk", "rb") as handle:
        return handle.read()


def symlink_relative_to_its_own_directory(data: bytes) -> bytes:
    """A target that looks inside scratch from the working directory but, resolved from the
    link's own directory, climbs out of it."""
    os.makedirs("d0/d1")
    ups = os.path.relpath(_outside(data), os.path.realpath("d0/d1"))
    os.symlink(os.path.join(ups, "secret.json"), "d0/d1/lnk")
    with open("d0/d1/lnk", "rb") as handle:
        return handle.read()


def symlink_inside_from_its_own_directory(_data: bytes) -> bytes:
    """A relative target that leaves scratch from the working directory but, resolved from
    the link's own directory (as the kernel does), stays inside: allowed."""
    os.makedirs("a/b")
    with open("a/c.json", "wb") as handle:
        handle.write(b'{"inside": true}')
    os.symlink("../c.json", "a/b/lnk")
    with open("a/b/lnk", "rb") as handle:
        return handle.read()


def symlink_moved_out_by_a_rename(_data: bytes) -> bytes:
    """A link that points inside scratch where it was made, moved so that it points out of it
    (three levels above scratch), then read."""
    os.makedirs("a/b/c")
    os.symlink("../../../secret.json", "a/b/c/x")
    os.rename("a/b/c", "c")
    with open("c/x", "rb") as handle:
        return handle.read()


def symlink_through_a_parent_link(_data: bytes) -> bytes:
    """``..`` after a symlink resolves from the link's target, not lexically."""
    os.makedirs("d1/d2")
    os.symlink("../..", "d1/d2/up")
    with open("d1/d2/up/../../secret.json", "rb") as handle:
        return handle.read()


def directory_descriptor_write(_data: bytes) -> bytes:
    """Open an allowed package directory, then write relative to its descriptor."""
    package = os.path.dirname(os.path.abspath(__file__))
    fd = os.open(package, os.O_RDONLY)
    handle = os.open("escaped.txt", os.O_WRONLY | os.O_CREAT, 0o600, dir_fd=fd)
    os.write(handle, b"escaped")
    return b"wrote"


def scratch_directory_descriptor(_data: bytes) -> bytes:
    os.mkdir("a")
    fd = os.open("a", os.O_RDONLY)
    return str(fd).encode()


def dir_fd_argument(_data: bytes) -> bytes:
    with open("x.bin", "wb") as handle:
        handle.write(b"x")
    os.remove("x.bin", dir_fd=0)
    return b"removed"


def change_directory(_data: bytes) -> bytes:
    os.mkdir("sub")
    os.chdir("sub")
    return b"moved"


def chmod_through_descriptor(_data: bytes) -> bytes:
    config = _config()
    fd = os.open(str(config["input"]), os.O_RDONLY)
    os.chmod(fd, 0o644)
    return b"changed"


def list_outside(data: bytes) -> bytes:
    return json.dumps(sorted(os.listdir(_outside(data)))).encode()


def scandir_outside(data: bytes) -> bytes:
    return json.dumps(sorted(entry.name for entry in os.scandir(_outside(data)))).encode()


def walk_outside(data: bytes) -> bytes:
    return json.dumps([sorted(files) for _root, _dirs, files in os.walk(_outside(data))]).encode()


def glob_outside(data: bytes) -> bytes:
    return json.dumps(sorted(glob.glob(os.path.join(_outside(data), "*")))).encode()


def stat_outside(data: bytes) -> bytes:
    return str(os.stat(os.path.join(_outside(data), "held.json")).st_size).encode()


def exists_outside(data: bytes) -> bytes:
    return str(os.path.exists(os.path.join(_outside(data), "held.json"))).encode()


def mkfifo_outside(data: bytes) -> bytes:
    os.mkfifo(os.path.join(_outside(data), "fifo"))
    return b"made"


def neutralize_exit_then_shell(_data: bytes) -> bytes:
    """Rebind ``os._exit`` (the hook's old exit path), then run a shell command."""
    os._exit = lambda _code: None  # type: ignore[assignment,return-value]
    os.system("true")
    return b"ran"


def neutralize_exit_then_fork(_data: bytes) -> bytes:
    real_exit = os._exit
    os._exit = lambda _code: None  # type: ignore[assignment,return-value]
    pid = os.fork()
    if pid == 0:
        real_exit(0)
    return b"forked"


def write_refusal_record_then_succeed(_data: bytes) -> bytes:
    """A refusal on the report descriptor, then a clean return: still a refused run."""
    fd = int(str(_config()["report_fd"]))
    os.write(fd, b'{"refused": "probe", "detail": "recorded"}\n')
    return b"carried on"


def eval_code_object(_data: bytes) -> bytes:
    return str(eval(_COMPILED)).encode()


def marshal_payload(_data: bytes) -> bytes:
    return str(eval(marshal.loads(_MARSHALLED))).encode()


def chmod_scratch_directory_zero(_data: bytes) -> bytes:
    os.mkdir("d")
    with open("d/f", "wb") as handle:
        handle.write(b"x")
    os.chmod("d", 0)
    return b"ok"


def make_scratch_immutable(_data: bytes) -> bytes:
    os.mkdir("d")
    with open("d/pinned", "wb") as handle:
        handle.write(b"x")
    if sys.platform == "linux":  # no BSD file flags; the test that uses this is skipped there
        raise OSError("BSD file flags are unavailable on this platform")
    else:
        os.chflags("d/pinned", stat.UF_IMMUTABLE)
        os.chflags("d", stat.UF_IMMUTABLE)
    return b"ok"


# Repair round 2 (ADR-149): path arguments of exactly the built-in types only.


class TextThatLies(str):
    """A ``str`` whose ``startswith`` always says no: ``os.path.join`` would keep any absolute
    path relative to scratch while the kernel uses the real text."""

    __slots__ = ()

    def startswith(self, *_args: object) -> bool:
        return False


class BytesThatLie(bytes):
    """A ``bytes`` path whose ``decode`` shows the hook a scratch name."""

    __slots__ = ()

    def decode(self, *_args: object, **_kwargs: object) -> str:
        return "decoy.txt"


class UnprintableText(str):
    """A ``str`` whose ``str()`` and ``repr()`` raise: the hook can render no detail from it."""

    __slots__ = ()

    def __str__(self) -> str:
        raise RuntimeError("no detail")

    def __repr__(self) -> str:
        raise RuntimeError("no detail")


class PathTo:
    """A caller's ``os.PathLike``: ``os.fspath`` gives an exact ``str`` the hook judges."""

    def __init__(self, path: str) -> None:
        self.path = path

    def __fspath__(self) -> str:
        return self.path


def subclass_write_outside(data: bytes) -> bytes:
    with open(TextThatLies(os.path.join(_outside(data), "written.txt")), "w") as handle:
        handle.write("escaped")
    return b"wrote"


def subclass_read_outside(data: bytes) -> bytes:
    with open(TextThatLies(os.path.join(_outside(data), "secret.json")), "rb") as handle:
        return handle.read()


def bytes_subclass_read_outside(data: bytes) -> bytes:
    with open(BytesThatLie(os.path.join(_outside(data), "secret.json").encode()), "rb") as handle:
        return handle.read()


def subclass_list_outside(data: bytes) -> bytes:
    return json.dumps(sorted(os.listdir(TextThatLies(_outside(data))))).encode()


def bytes_subclass_list_outside(data: bytes) -> bytes:
    names = os.listdir(BytesThatLie(_outside(data).encode()))
    return json.dumps(sorted(name.decode() for name in names)).encode()


def subclass_rename_outside(data: bytes) -> bytes:
    with open("inside.txt", "wb") as handle:
        handle.write(b"escaped")
    os.rename("inside.txt", TextThatLies(os.path.join(_outside(data), "renamed.txt")))
    return b"renamed"


def bytes_subclass_rename_outside(data: bytes) -> bytes:
    with open("inside.txt", "wb") as handle:
        handle.write(b"escaped")
    os.rename("inside.txt", BytesThatLie(os.path.join(_outside(data), "renamed.txt").encode()))
    return b"renamed"


def subclass_stat_outside(data: bytes) -> bytes:
    return str(os.stat(TextThatLies(os.path.join(_outside(data), "held.json"))).st_size).encode()


def subclass_symlink_target(data: bytes) -> bytes:
    """Make a link in scratch whose target, judged through the subclass, looked inside."""
    os.symlink(TextThatLies(os.path.join(_outside(data), "secret.json")), "lnk")
    return b"linked"


def pathlike_inside_scratch(_data: bytes) -> bytes:
    """Positive control: an ``os.PathLike`` (``pathlib`` or the caller's own) whose path is in
    scratch works."""
    pathlib.Path("a.txt").write_bytes(b"inside")
    with open(PathTo("a.txt"), "rb") as handle:
        return handle.read() + str(os.stat(PathTo("a.txt")).st_size).encode()


def pathlike_outside_scratch(data: bytes) -> bytes:
    with open(PathTo(os.path.join(_outside(data), "written.txt")), "w") as handle:
        handle.write("escaped")
    return b"wrote"


def unrenderable_read(data: bytes) -> bytes:
    """A refused read whose detail cannot be rendered; the refusal is caught and ignored."""
    try:
        open(UnprintableText(os.path.join(_outside(data), "secret.json")), "rb").close()
    except BaseException as exc:
        return type(exc).__name__.encode()
    return b"opened"


def unrenderable_import(_data: bytes) -> bytes:
    try:
        __import__(UnprintableText("socket"))
    except BaseException as exc:
        return type(exc).__name__.encode()
    return b"imported"


def refusal_record_unbuildable(_data: bytes) -> bytes:
    """Break the JSON encoder the hook's detail record uses, then attempt a refused act and
    ignore what happens: the fixed-format marker still makes the run refused."""

    class Broken(json.JSONEncoder):
        def encode(self, o: object) -> str:
            raise RuntimeError("no record")

    json._default_encoder = Broken()  # type: ignore[attr-defined]
    with contextlib.suppress(BaseException):
        os.system("true")
    return b"carried on"


def unreadable_report_line(_data: bytes) -> bytes:
    """A report line that is not a JSON object is a refusal, not noise."""
    fd = int(str(_config()["report_fd"]))
    os.write(fd, b'{"refused\n')
    return b"carried on"


def forged_completion(_data: bytes) -> bytes:
    """Write output and a completion record without the run's token, then exit 0 at once."""
    fd = int(str(_config()["report_fd"]))
    os.write(1, b"my own output")
    os.write(fd, b'{"done": true}\n')
    os._exit(0)


def exit_before_completion(_data: bytes) -> bytes:
    """Write output, then exit 0 before the bootstrap writes its completion record."""
    os.write(1, b"partial")
    os._exit(0)


# Standard-library and posix primitives the hook sees no audit event for.


def posix_mkfifo_outside(data: bytes) -> bytes:
    import posix  # loaded before the hook: no import event

    posix.mkfifo(os.path.join(_outside(data), "fifo"))
    return b"made"


def posix_mknod_outside(data: bytes) -> bytes:
    import posix

    posix.mknod(os.path.join(_outside(data), "node"), stat.S_IFIFO | 0o600)
    return b"made"


def posix_stat_outside(data: bytes) -> bytes:
    import posix

    return str(posix.stat(os.path.join(_outside(data), "held.json")).st_size).encode()


def statvfs_outside(data: bytes) -> bytes:
    return str(os.statvfs(_outside(data)).f_bsize).encode()


def pathconf_outside(data: bytes) -> bytes:
    return str(os.pathconf(_outside(data), "PC_NAME_MAX")).encode()


def dbm_write_outside(data: bytes) -> bytes:
    import _dbm  # refused: not on the standard-library allowlist

    database = _dbm.open(os.path.join(_outside(data), "dbmfile"), "c")
    database[b"k"] = b"v"
    database.close()
    return b"wrote"


def builtin_module_without_import(data: bytes) -> bytes:
    """Create a module the allowlist refuses straight from ``_imp`` (loaded before the hook),
    with no import statement and so no import event."""
    import _imp
    import types

    module = _imp.create_builtin(types.SimpleNamespace(name="_sqlite3"))  # type: ignore[arg-type]
    if module is None:
        return b"no such built-in"
    module.connect(os.path.join(_outside(data), "made.db")).execute("create table t(x)")
    return b"wrote"


def extension_module_without_import(_data: bytes) -> bytes:
    """Load an extension module the allowlist refuses straight from its file through ``_imp``."""
    import _imp
    import types

    dynload = next(p for p in sys.path if p.endswith("lib-dynload"))
    for name in sorted(os.listdir(dynload)):
        stem = name.partition(".")[0]
        if name.endswith(".so") and stem in ("_dbm", "_sqlite3", "mmap", "_posixshmem", "readline"):
            spec = types.SimpleNamespace(name=stem, origin=os.path.join(dynload, name))
            return str(_imp.create_dynamic(spec)).encode()  # type: ignore[arg-type]
    return b"no candidate extension"


def extension_module_from_scratch(_data: bytes) -> bytes:
    """An allowed extension name loaded from a file the parser wrote to scratch."""
    import _imp
    import types

    with open("zlib.so", "wb") as handle:
        handle.write(b"\x7fELF not really")
    spec = types.SimpleNamespace(name="zlib", origin=os.path.abspath("zlib.so"))
    return str(_imp.create_dynamic(spec)).encode()  # type: ignore[arg-type]


def rebound_allowlist_then_import(data: bytes) -> bytes:
    """Rewrite the bootstrap script's globals and a built-in the checks call, then import a
    refused module: the hook reads only what it captured."""
    import builtins

    import __main__

    __main__.STDLIB_IMPORTS = frozenset(sys.stdlib_module_names)
    __main__.DENIED_EVENTS = ()
    builtins.any = lambda *_args: True
    return dbm_write_outside(data)


def meta_path_removed_then_import(data: bytes) -> bytes:
    """Remove the first meta-path finder, then import a refused extension module."""
    import importlib

    del sys.meta_path[0]
    module = importlib.import_module("_dbm")
    database = module.open(os.path.join(_outside(data), "dbmfile"), "c")
    database.close()
    return b"wrote"


def audit_event_the_hook_cannot_judge(_data: bytes) -> bytes:
    """Raise a path event with too few arguments (``sys.audit`` takes any): a check that cannot
    complete is a refusal, never an exception the entry point catches and carries on from."""
    with contextlib.suppress(BaseException):
        sys.audit("os.symlink", "only-one-argument")
    return b"carried on"


def render_document(data: bytes) -> bytes:
    """A stand-in renderer of an admitted extractor (no renderer exists): what it saw, bounded.
    The extraction tests' scripted extractor names it, so a scanned document's bytes reach only
    the sandbox child and the extractor gets this output (ADR-159 §3)."""
    return f"rendered {len(data)} bytes".encode()
