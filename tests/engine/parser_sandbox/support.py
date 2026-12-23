"""Archive builders (in-memory ZIPs with chosen member shapes) and the sandbox test limits."""

from __future__ import annotations

import hashlib
import io
import stat
import struct
import zipfile
import zlib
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


# Raw ZIP records (stored members), for directory shapes ``zipfile`` cannot write.


def raw_local(name: bytes, body: bytes) -> bytes:
    """A stored member's local header and body."""
    crc = zlib.crc32(body)
    fields = (b"PK\x03\x04", 20, 0, 0, 0, 0, crc, len(body), len(body), len(name), 0)
    return struct.pack("<4sHHHHHIIIHH", *fields) + name + body


def raw_central(
    name: bytes, body: bytes, header_offset: int, *, comment: bytes = b"", mode: int = 0o100644
) -> bytes:
    """A stored member's central-directory entry (unix host)."""
    crc = zlib.crc32(body)
    fields = (b"PK\x01\x02", (3 << 8) | 20, 20, 0, 0, 0, 0, crc, len(body), len(body),
              len(name), 0, len(comment), 0, 0, mode << 16, header_offset)  # fmt: skip
    return struct.pack("<4sHHHHHHIIIHHHHHII", *fields) + name + comment


def raw_end(count: int, size: int, offset: int) -> bytes:
    """An end-of-central-directory record without a comment."""
    return struct.pack("<4sHHHHIIH", b"PK\x05\x06", 0, 0, count, count, size, offset, 0)


def raw_zip64_end(count: int, size: int, offset: int, *, extensible: int = 0) -> bytes:
    """A ZIP64 end-of-central-directory record declaring ``extensible`` bytes after it."""
    fields = (b"PK\x06\x06", 44 + extensible, 45, 45, 0, 0, count, count, size, offset)
    return struct.pack("<4sQHHIIQQQQ", *fields)


def raw_zip64_locator(record_offset: int) -> bytes:
    return struct.pack("<4sIQI", b"PK\x06\x07", 0, record_offset, 1)


def hidden_zip64_directory(names: list[bytes], *, mode: int = 0o120777) -> bytes:
    """Two central directories over one stored member ``a.json``: the end record (no ZIP64
    markers) points at directory A, whose last entry's comment ends with a ZIP64 locator that
    points (through a record whose extensible data spans A) at directory B, listing ``names``.
    ``zipfile`` reads B; an end-record-only reader reads A, whose entry has ``mode``."""
    body = b'{"ok": 1}'
    local = raw_local(b"a.json", body)
    directory_b = b"".join(raw_central(name, body, 0) for name in names)
    record_at = len(local) + len(directory_b)
    # ``zipfile`` takes the gap between the record and the locator (A's entry before its
    # comment) as the record's extensible data.
    gap = 46 + len(b"a.json")
    record = raw_zip64_end(len(names), len(directory_b), len(local), extensible=gap)
    directory_a = raw_central(b"a.json", body, 0, comment=raw_zip64_locator(record_at), mode=mode)
    a_at = record_at + len(record)
    return local + directory_b + record + directory_a + raw_end(1, len(directory_a), a_at)


def honest_zip64(names: list[bytes]) -> bytes:
    """Stored ``{}`` members with a ZIP64 record and locator right before an end record that
    carries the ZIP64 markers: what a ZIP64 writer emits."""
    body = b"{}"
    locals_, entries, offset = b"", b"", 0
    for name in names:
        entries += raw_central(name, body, offset)
        record = raw_local(name, body)
        locals_ += record
        offset += len(record)
    record_at = len(locals_) + len(entries)
    markers = (b"PK\x05\x06", 0, 0, 0xFFFF, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0)
    end = struct.pack("<4sHHHHIIH", *markers)
    zip64 = raw_zip64_end(len(names), len(entries), len(locals_)) + raw_zip64_locator(record_at)
    return locals_ + entries + zip64 + end


def zip64_directory_inside_a_comment() -> bytes:
    """One stored member ``a.json`` with two directories that never overlap ``zipfile``'s
    rules: the end record (no markers) names directory A, a symlink entry whose comment holds
    directory B (a regular entry), then a ZIP64 record and locator right before the end record
    naming B. ``zipfile`` reads B; an end-record-only reader reads A."""
    body = b'{"ok": 1}'
    local = raw_local(b"a.json", body)
    a_at = len(local)
    b_at = a_at + 46 + len(b"a.json")
    directory_b = raw_central(b"a.json", body, 0)
    record_at = b_at + len(directory_b)
    comment = directory_b + raw_zip64_end(1, len(directory_b), b_at) + raw_zip64_locator(record_at)
    directory_a = raw_central(b"a.json", body, 0, comment=comment, mode=SYMLINK)
    return local + directory_a + raw_end(1, len(directory_a), a_at)


def orphan_local_member() -> bytes:
    """A local member (``run.sh``) the central directory never lists, before the one it does:
    a reader streaming local headers sees a member ``zipfile`` never reports."""
    orphan = raw_local(b"run.sh", b"echo")
    listed = raw_local(b"a.json", b"{}")
    entry = raw_central(b"a.json", b"{}", len(orphan))
    return orphan + listed + entry + raw_end(1, len(entry), len(orphan) + len(listed))
