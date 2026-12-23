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
    create_system: int = 3


def build_zip(*members: Member) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for member in members:
            info = zipfile.ZipInfo(member.name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = member.compression
            if member.mode is not None:
                info.create_system = member.create_system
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


def with_raw_name(data: bytes, written: str, raw: bytes) -> bytes:
    """``data`` with member name ``written`` replaced by the same-length ``raw`` bytes in both
    the local and the central header (``zipfile`` cannot write a NUL in a name)."""
    encoded = written.encode()
    assert len(encoded) == len(raw) and data.count(encoded) == 2
    return data.replace(encoded, raw)


def overstate_compressed_size(data: bytes, extra: int) -> bytes:
    """``data`` (one deflated member) with ``extra`` zero bytes of padding inserted before the
    central directory and the central directory's compressed size grown by ``extra``: the
    declared size lies, the archive still opens with ``zipfile``."""
    central = data.rfind(b"PK\x01\x02")
    end = data.rfind(b"PK\x05\x06")
    record = bytearray(data[central:end])
    size = int.from_bytes(record[20:24], "little") + extra
    record[20:24] = size.to_bytes(4, "little")
    trailer = bytearray(data[end:])
    offset = int.from_bytes(trailer[16:20], "little") + extra
    trailer[16:20] = offset.to_bytes(4, "little")
    return data[:central] + b"\x00" * extra + bytes(record) + bytes(trailer)


def lie_about_member_count(data: bytes, count: int) -> bytes:
    """``data`` with its end-of-central-directory entry counts set to ``count``."""
    end = data.rfind(b"PK\x05\x06")
    trailer = bytearray(data[end:])
    trailer[8:10] = count.to_bytes(2, "little")
    trailer[10:12] = count.to_bytes(2, "little")
    return data[:end] + bytes(trailer)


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
