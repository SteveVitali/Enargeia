"""Hostile and probe entry points the sandbox tests run in the sandbox child.

Each is ``function(data: bytes) -> bytes`` and is imported by the child only (by name, through
``run_sandboxed``). This module imports the standard library modules the child admits and
nothing else at module level; every forbidden import happens inside the function that tests it.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time

ENTRYPOINTS = __name__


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
