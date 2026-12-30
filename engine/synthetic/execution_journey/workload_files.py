"""The committed files a journey body's C201 ``WorkloadBinding`` names, by the SHA-256 of their
bytes: read only as the binding allows (a bounded regular file inside the checkout)."""

from __future__ import annotations

import hashlib
import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

from engine.checkout import repository_root

from .problems import UNEVALUABLE, Checker, JourneyProblem

# The largest workload-binding file read (the committed ones are far smaller).
MAX_WORKLOAD_BYTES: Final = 16 * 2**20
Reader = Callable[[str], bytes]


def read_checkout_file(root: Path, path: object) -> bytes:
    """The committed file at ``path`` of the checkout ``root``, read only as the C201
    ``WorkloadBinding`` allows a committed design file: ``path`` is exactly a ``str``, relative,
    ``/``-separated, without an empty, ``.`` or ``..`` step (so never absolute), NUL or backslash,
    and stays inside
    ``root``; the file is regular (never a FIFO, device or directory), opened without blocking and
    at most ``MAX_WORKLOAD_BYTES``. Anything else is an ``OSError``."""
    if (
        type(path) is not str
        or not path
        or "\\" in path
        or "\x00" in path
        or any(step in ("", ".", "..") for step in path.split("/"))
    ):
        raise OSError(f"{path!r} is not a checkout-relative file path")
    base = root.resolve()
    full = (base / path).resolve()
    if not full.is_relative_to(base):
        raise OSError(f"{path!r} leaves the checkout")
    descriptor = os.open(full, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise OSError(f"{path!r} is not a regular file")
        chunks: list[bytes] = []
        size = 0
        while chunk := os.read(descriptor, 1 << 20):
            size += len(chunk)
            if size > MAX_WORKLOAD_BYTES:
                raise OSError(f"{path!r} is larger than {MAX_WORKLOAD_BYTES} bytes")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def checkout_reader(root: Path | None = None) -> Reader:
    """Reads committed files of ``root`` (default: the repository checkout)."""
    return lambda path: read_checkout_file(repository_root() if root is None else root, path)


def workload_file_problems(owner: Any, pointer: str, read: Reader) -> list[JourneyProblem]:
    """The ``workload_binding`` of the body at ``pointer`` names committed files by their
    SHA-256: each must hash so."""
    at = f"{pointer}/workload_binding"
    checker = Checker("file:workload_binding")
    try:
        binding = owner["workload_binding"]
        for kind in ("charter", "manifest"):
            path, pinned = binding[f"{kind}_path"], binding[f"{kind}_sha256"]
            try:
                data = read(path)
            except OSError as exc:
                checker.require(False, f"{at}/{kind}_path", str(exc))
                continue
            checker.require(
                hashlib.sha256(data).hexdigest() == pinned,
                f"{at}/{kind}_sha256",
                f"not the SHA-256 of {path}",
            )
    except UNEVALUABLE as exc:
        checker.require(False, at, f"unevaluable: {exc}")
    return checker.problems
