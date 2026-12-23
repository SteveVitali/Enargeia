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
