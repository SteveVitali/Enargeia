"""Archive builders (in-memory ZIPs with chosen member shapes) and the sandbox test limits."""

from __future__ import annotations

import hashlib
import io
import stat
import zipfile
from dataclasses import dataclass


@dataclass(frozen=True)
class Member:
    """One member: name, body and the ZIP shape (unix mode, flag bits, compression)."""

    name: str
    body: bytes = b"{}"
    mode: int | None = None
    flag_bits: int = 0
    compression: int = zipfile.ZIP_DEFLATED


def build_zip(*members: Member) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for member in members:
            info = zipfile.ZipInfo(member.name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = member.compression
            if member.mode is not None:
                info.create_system = 3
                info.external_attr = member.mode << 16
            archive.writestr(info, member.body)
    data = bytearray(buffer.getvalue())
    # zipfile clears the general-purpose flags when writing; set them in both headers.
    if any(member.flag_bits for member in members):
        flags = members[0].flag_bits.to_bytes(2, "little")
        for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            at = data.find(signature)
            while at != -1:
                data[at + offset] |= flags[0]
                at = data.find(signature, at + 4)
    return bytes(data)


def noise(size: int, seed: str = "noise") -> bytes:
    """``size`` incompressible bytes (a SHA-256 stream), deterministic per ``seed``."""
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(f"{seed}:{counter}".encode()).digest()
        counter += 1
    return bytes(out[:size])


SYMLINK = stat.S_IFLNK | 0o777
FIFO = stat.S_IFIFO | 0o644
CHAR_DEVICE = stat.S_IFCHR | 0o644
REGULAR = stat.S_IFREG | 0o644

# The sandbox tests' default limits (each test changes what it probes).
SANDBOX_DEFAULTS = {
    "cpu_seconds": 10,
    "memory_bytes": 512 * 1024 * 1024,
    "wall_seconds": 20,
    "scratch_bytes": 1024 * 1024,
    "output_bytes": 1024 * 1024,
}
