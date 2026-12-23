"""Archive bounds: archives are disabled; the future ZIP path is inspected while streaming.

``inspect_archive`` refuses any archive or compressed magic without opening it while archives
are disabled, which is the only policy production has (``LIMITS.archives_initial`` is false and
``ArchivePolicy()`` follows it). Content that carries a ZIP signature anywhere other than at its
start (a ZIP behind a prefix, which ``zipfile`` would still open) is refused as
``embedded_archive`` whatever the policy. Other non-archive content passes through untouched
(``NotArchive``).

``ArchivePolicy.fixture_enabled()`` is the only way to enable the future path (G3 section 6
"Archive extension"; the tests preserve it while the capability is off): an enabled policy
needs the module's fixture activation, which no production module uses
(``tests/engine/egress/test_library_boundary.py``). Under it only ZIP is inspected (every other
archive format is unsupported):

* before ``zipfile`` reads anything, the end-of-central-directory record is found as
  ``zipfile`` finds it, and a ZIP64 locator right before it is followed whatever the record's
  markers (as ``zipfile`` does), with its ZIP64 record required immediately before the locator
  (no extensible data, one disk) and the end record's count, size and offset either equal to its
  values or the ZIP64 markers; the central directory is then walked entry by entry, so more
  than ``members`` entries are refused after at most ``members + 1`` entries, and data before
  the first entry or after the record (a prefix or a concatenation) is refused too;
* after ``zipfile`` has parsed it, its directory must be the one walked: the same entry count,
  the same directory offset (``start_dir``) and each entry's local-header offset;
* the central directory is then refused when it lists any member that is an absolute,
  drive-letter, backslash, colon, parent-traversal or empty-segment path, a raw name holding a
  NUL byte, a name longer than ``MAX_NAME_BYTES`` (or a segment longer than
  ``MAX_SEGMENT_BYTES``), a symlink or any non-regular, non-directory mode (for every host
  system), a duplicate after normalization (NFC, case-folded), a file that is also the
  directory of another member, an encrypted member, a compression other than stored/deflated,
  or a macro or executable name (case-insensitive, trailing dots and spaces ignored);
* each member's own bytes are then located from its local header (its name must equal the
  central directory's) and decompressed here in bounded steps. It is refused when its actual
  decompressed bytes exceed ``member_bytes``, the running total exceeds ``expanded_bytes``,
  the decompressed bytes exceed ``expansion_ratio`` times the compressed bytes actually
  consumed so far (never a declared size), its compressed or decompressed size or CRC differs
  from the declared one, or its bytes announce a nested archive or executable (a ZIP signature
  anywhere in it, or archive magic at its start).

A refusal quarantines the archive; nothing is silently skipped.

When a scratch directory is given, nothing is written until every member has passed; each
member is then written there only, behind a path-containment check (the resolved target must
stay inside the resolved scratch, created exclusively, never through a symlink). If a write
fails, every member and directory already written is removed again and listed in the
refusal's ``removed``.
"""

from __future__ import annotations

import io
import os
import stat
import unicodedata
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from engine.security import LIMITS

from .formats import ACTIVE_KINDS, ARCHIVE_KINDS, sniff
from .refusals import SandboxRefused

READ_STEP: Final = 65536
MAX_NAME_BYTES: Final = 1024
MAX_SEGMENT_BYTES: Final = 255
EXECUTABLE_SUFFIXES: Final = frozenset(
    {
        ".exe", ".dll", ".so", ".dylib", ".bat", ".cmd", ".com", ".scr", ".msi", ".msp", ".ps1",
        ".psm1", ".sh", ".vbs", ".vbe", ".vba", ".js", ".jse", ".wsf", ".wsh", ".hta", ".lnk",
        ".pif", ".cpl", ".msc", ".reg", ".scf", ".jar", ".apk", ".app", ".bin", ".py", ".pyc",
        ".docm", ".dotm", ".xlsm", ".xltm", ".xlam", ".pptm", ".potm", ".ppam", ".sldm",
    }
)  # fmt: skip
MACRO_NAMES: Final = frozenset({"vbaproject.bin", "vbadata.xml"})
SUPPORTED_COMPRESSION: Final = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
_LOCAL: Final = b"PK\x03\x04"
_CENTRAL: Final = b"PK\x01\x02"
_END: Final = b"PK\x05\x06"
_ZIP64_END: Final = b"PK\x06\x06"
_ZIP64_LOCATOR: Final = b"PK\x06\x07"
_SIGNATURES: Final = (_LOCAL, _CENTRAL, _END)


class _FixtureActivation:
    """The explicit test-only activation of the future archive path (module docstring)."""

    __slots__ = ()


_ACTIVATION: Final = _FixtureActivation()


@dataclass(frozen=True, slots=True)
class ArchivePolicy:
    """Archive bounds. ``enabled`` is false in production (``LIMITS.archives_initial``); only
    ``fixture_enabled`` makes an enabled policy."""

    enabled: bool = LIMITS.archives_initial
    depth: int = LIMITS.archive_future_depth
    members: int = LIMITS.archive_future_members
    expanded_bytes: int = LIMITS.archive_future_expanded_bytes
    member_bytes: int = LIMITS.archive_future_member_bytes
    expansion_ratio: int = LIMITS.expansion_ratio
    activation: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.check()

    def check(self) -> None:
        """Refuse (``SandboxRefused``) an enabled policy without the fixture activation and
        any bound outside ``1..`` its G3 ceiling."""
        if type(self.enabled) is not bool:
            raise SandboxRefused("invalid_policy", "enabled is a bool")
        if self.enabled and not LIMITS.archives_initial and self.activation is not _ACTIVATION:
            raise SandboxRefused(
                "archives_not_active", "archives are disabled (LIMITS.archives_initial)"
            )
        ceilings = {
            "depth": LIMITS.archive_future_depth,
            "members": LIMITS.archive_future_members,
            "expanded_bytes": LIMITS.archive_future_expanded_bytes,
            "member_bytes": LIMITS.archive_future_member_bytes,
            "expansion_ratio": LIMITS.expansion_ratio,
        }
        for name, ceiling in ceilings.items():
            value = getattr(self, name)
            if type(value) is not int or not 0 < value <= ceiling:
                raise SandboxRefused("invalid_policy", f"{name} is in 1..{ceiling} (G3 ceiling)")

    @classmethod
    def fixture_enabled(cls, **bounds: int) -> ArchivePolicy:
        """The test-only activation of the future ZIP path, at the G3 proposed ceilings or the
        tighter ``bounds`` given. No production module calls it."""
        return cls(enabled=True, activation=_ACTIVATION, **bounds)


@dataclass(frozen=True, slots=True)
class NotArchive:
    """The content is not an archive; it goes to format admission unchanged."""


@dataclass(frozen=True, slots=True)
class ArchiveRefused:
    """The archive is quarantined: ``reason`` names the rule, ``member`` the entry (if any) and
    ``removed`` the files and directories written to scratch and removed again (if any)."""

    reason: str
    member: str | None = None
    quarantine: bool = True
    removed: tuple[Path, ...] = ()


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    """One inspected member: its normalized path and actual decompressed size."""

    path: str
    decompressed_bytes: int


@dataclass(frozen=True, slots=True)
class ArchiveInspected:
    """Every member passed; ``written`` lists the files placed in scratch (if one was given)."""

    members: tuple[ArchiveMember, ...]
    expanded_bytes: int
    written: tuple[Path, ...]


type ArchiveOutcome = NotArchive | ArchiveRefused | ArchiveInspected


class _Refusal(Exception):
    def __init__(self, reason: str, member: str | None = None) -> None:
        self.reason, self.member = reason, member


def inspect_archive(
    data: bytes, policy: ArchivePolicy | None = None, *, scratch: Path | None = None
) -> ArchiveOutcome:
    """Inspect ``data`` under ``policy`` (default: disabled; module docstring)."""
    policy = ArchivePolicy() if policy is None else policy
    if type(data) is not bytes:
        return ArchiveRefused("not_bytes")
    if not isinstance(policy, ArchivePolicy):
        return ArchiveRefused("invalid_policy")
    try:
        policy.check()
    except SandboxRefused as refused:
        return ArchiveRefused(refused.code)
    kind = sniff(data[:512])
    if kind not in ARCHIVE_KINDS:
        if any(signature in data for signature in _SIGNATURES):
            return ArchiveRefused("embedded_archive")
        return NotArchive()
    if not policy.enabled:
        return ArchiveRefused("archives_disabled")
    if kind != "zip":
        return ArchiveRefused("unsupported_archive")
    try:
        return _inspect_zip(data, policy, scratch)
    except _Refusal as refusal:
        return ArchiveRefused(refusal.reason, refusal.member)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, ValueError, NotImplementedError):
        return ArchiveRefused("corrupt_archive")
    except zlib.error:
        return ArchiveRefused("corrupt_archive")


def _u16(data: bytes, at: int) -> int:
    if at < 0 or at + 2 > len(data):
        raise _Refusal("corrupt_archive")
    return int.from_bytes(data[at : at + 2], "little")


def _u32(data: bytes, at: int) -> int:
    if at < 0 or at + 4 > len(data):
        raise _Refusal("corrupt_archive")
    return int.from_bytes(data[at : at + 4], "little")


def _u64(data: bytes, at: int) -> int:
    if at < 0 or at + 8 > len(data):
        raise _Refusal("corrupt_archive")
    return int.from_bytes(data[at : at + 8], "little")


@dataclass(frozen=True, slots=True)
class _Directory:
    """The central directory as walked here: its offset, each entry's raw name and local-header
    offset (``None`` when the entry defers it to a ZIP64 extra field)."""

    offset: int
    names: tuple[bytes, ...]
    local_offsets: tuple[int | None, ...]


def _central_directory(data: bytes, members: int) -> _Directory:
    """The central directory, read before ``zipfile`` parses it (module docstring): the end
    record is the one ``zipfile`` finds, a ZIP64 locator before it is followed whatever the
    markers, the entry count is bounded, the walk stops after ``members + 1`` entries, and the
    directory must sit exactly before the end record with no prefix or concatenation."""
    end = data.rfind(_END, max(0, len(data) - 22 - 65535))
    if end < 0:
        raise _Refusal("corrupt_archive")
    if _u16(data, end + 4) or _u16(data, end + 6):
        raise _Refusal("unsupported_archive")
    count, size, offset = _u16(data, end + 10), _u32(data, end + 12), _u32(data, end + 16)
    if end + 22 + _u16(data, end + 20) != len(data):
        raise _Refusal("corrupt_archive")
    directory_end = end
    locator = end - 20
    if locator >= 0 and data[locator : locator + 4] == _ZIP64_LOCATOR:
        # ``zipfile`` follows a locator here whatever the end record's markers say.
        if _u32(data, locator + 4) != 0 or _u32(data, locator + 16) > 1:
            raise _Refusal("unsupported_archive")
        record = _u64(data, locator + 8)
        if record != locator - 56 or data[record : record + 4] != _ZIP64_END:
            raise _Refusal("corrupt_archive")  # extensible data or a misplaced record
        if _u64(data, record + 4) != 44:
            raise _Refusal("corrupt_archive")
        if _u32(data, record + 16) or _u32(data, record + 20):
            raise _Refusal("unsupported_archive")
        count64, total = _u64(data, record + 24), _u64(data, record + 32)
        size64, offset64 = _u64(data, record + 40), _u64(data, record + 48)
        if count64 != total:
            raise _Refusal("corrupt_archive")
        # The end record names the same directory or defers to the ZIP64 record: never a
        # second directory that a reader of the end record alone would see instead.
        for small, large, marker in (
            (count, count64, 0xFFFF),
            (_u16(data, end + 8), count64, 0xFFFF),
            (size, size64, 0xFFFFFFFF),
            (offset, offset64, 0xFFFFFFFF),
        ):
            if small not in (marker, large):
                raise _Refusal("directory_mismatch")
        count, size, offset = count64, size64, offset64
        directory_end = record
    elif 0xFFFF in (count, _u16(data, end + 8)) or 0xFFFFFFFF in (size, offset):
        raise _Refusal("corrupt_archive")  # ZIP64 markers with no locator
    if count > members:
        raise _Refusal("too_many_members")
    if offset + size != directory_end:
        raise _Refusal("archive_prefix")
    names: list[bytes] = []
    local_offsets: list[int | None] = []
    at = offset
    while at < directory_end:
        if len(names) >= members:
            raise _Refusal("too_many_members")
        if data[at : at + 4] != _CENTRAL:
            raise _Refusal("corrupt_archive")
        name_length = _u16(data, at + 28)
        names.append(data[at + 46 : at + 46 + name_length])
        local = _u32(data, at + 42)
        local_offsets.append(None if local == 0xFFFFFFFF else local)
        at += 46 + name_length + _u16(data, at + 30) + _u16(data, at + 32)
    if at != directory_end or len(names) != count:
        raise _Refusal("corrupt_archive")
    return _Directory(offset, tuple(names), tuple(local_offsets))


def _inspect_zip(data: bytes, policy: ArchivePolicy, scratch: Path | None) -> ArchiveOutcome:
    directory = _central_directory(data, policy.members)
    raw_names = directory.names
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        start = archive.start_dir
    if len(infos) != len(raw_names) or len(infos) > policy.members:
        raise _Refusal("corrupt_archive")
    # ``zipfile`` must have read the directory walked here, not another one.
    if start != directory.offset or any(
        walked is not None and walked != info.header_offset
        for walked, info in zip(directory.local_offsets, infos, strict=True)
    ):
        raise _Refusal("directory_mismatch")
    if infos and infos[0].header_offset != 0:
        raise _Refusal("archive_prefix")
    seen: set[str] = set()
    files: set[str] = set()
    directories: set[str] = set()
    for info, raw in zip(infos, raw_names, strict=True):
        name = _check_entry(info, raw, seen, policy.member_bytes)
        seen.add(name)
        segments = name.split("/")
        directories.update("/".join(segments[:i]) for i in range(1, len(segments)))
        if not info.is_dir():
            files.add(name)
    conflict = sorted(files & directories)
    if conflict:
        raise _Refusal("path_conflict", conflict[0])
    members: list[ArchiveMember] = []
    pending: list[tuple[Path, bytes]] = []
    total = 0
    for info, raw in zip(infos, raw_names, strict=True):
        if info.is_dir():
            continue
        target = None
        if scratch is not None:
            target = contained_path(scratch, info.filename)
            if target is None:
                raise _Refusal("path_escape", info.filename)
        body, size, total = _member_bytes(data, info, raw, policy, total, keep=target is not None)
        if target is not None:
            pending.append((target, body))
        members.append(ArchiveMember(_normalized(info.filename), size))
    if scratch is None:
        return ArchiveInspected(tuple(members), total, ())
    return _write_all(Path(os.path.realpath(scratch)), pending, members, total)


def _member_bytes(
    data: bytes,
    info: zipfile.ZipInfo,
    raw_name: bytes,
    policy: ArchivePolicy,
    total: int,
    *,
    keep: bool,
) -> tuple[bytes, int, int]:
    """Decompress one member from its own bytes within every bound; its body (when kept), its
    actual decompressed size and the new running total. The ratio counts the compressed bytes
    actually consumed."""
    header = info.header_offset
    if data[header : header + 4] != _LOCAL:
        raise _Refusal("corrupt_archive", info.filename)
    name_length, extra_length = _u16(data, header + 26), _u16(data, header + 28)
    if data[header + 30 : header + 30 + name_length] != raw_name:
        raise _Refusal("header_mismatch", info.filename)
    start = header + 30 + name_length + extra_length
    compressed = memoryview(data)[start : start + info.compress_size]
    if len(compressed) != info.compress_size:
        raise _Refusal("corrupt_archive", info.filename)
    decoder = zlib.decompressobj(-zlib.MAX_WBITS) if info.compress_type else None
    size = consumed = fed = 0
    crc = 0
    parts: list[bytes] = []
    tail = b""

    def take(out: bytes) -> None:
        nonlocal size, total, crc, tail
        if not out:
            return
        if size == 0:
            head = sniff(out[:512])
            if head in ARCHIVE_KINDS:
                raise _Refusal("nested_archive", info.filename)
            if head in ACTIVE_KINDS:
                raise _Refusal("executable_member", info.filename)
        window = tail + out
        if any(signature in window for signature in _SIGNATURES):
            raise _Refusal("nested_archive", info.filename)
        tail = window[-3:]
        size += len(out)
        total += len(out)
        if size > policy.member_bytes:
            raise _Refusal("member_too_large", info.filename)
        if total > policy.expanded_bytes:
            raise _Refusal("expanded_too_large", info.filename)
        if size > policy.expansion_ratio * max(consumed, 1):
            raise _Refusal("expansion_ratio", info.filename)
        if total > policy.expansion_ratio * len(data):
            raise _Refusal("expansion_ratio", info.filename)
        crc = zlib.crc32(out, crc)
        if keep:
            parts.append(out)

    while fed < len(compressed):
        chunk = bytes(compressed[fed : fed + READ_STEP])
        fed += len(chunk)
        if decoder is None:
            consumed = fed
            take(chunk)
            continue
        while chunk:
            if decoder.eof:
                raise _Refusal("size_mismatch", info.filename)
            out = decoder.decompress(chunk, READ_STEP)
            chunk = decoder.unconsumed_tail
            consumed = fed - len(chunk) - len(decoder.unused_data)
            take(out)
    if decoder is not None:
        while not decoder.eof:
            out = decoder.decompress(b"", READ_STEP)
            if not out:
                raise _Refusal("corrupt_archive", info.filename)
            take(out)
        if decoder.unused_data or consumed != info.compress_size:
            raise _Refusal("size_mismatch", info.filename)
    if size != info.file_size or crc != info.CRC:
        raise _Refusal("corrupt_archive", info.filename)
    return b"".join(parts), size, total


def _check_entry(info: zipfile.ZipInfo, raw: bytes, seen: set[str], member_bytes: int) -> str:
    name = info.filename
    if not name or b"\x00" in raw or "\x00" in info.orig_filename:
        raise _Refusal("invalid_path", name)
    encoded = name.encode("utf-8", "surrogateescape")
    if len(raw) > MAX_NAME_BYTES or len(encoded) > MAX_NAME_BYTES:
        raise _Refusal("name_too_long", name[:64])
    if "\\" in name:
        raise _Refusal("backslash_path", name)
    if name.startswith("/") or (len(name) >= 2 and name[1] == ":"):
        raise _Refusal("absolute_path", name)
    if ":" in name:
        raise _Refusal("invalid_path", name)
    segments = name.rstrip("/").split("/") if info.is_dir() else name.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        raise _Refusal("path_traversal", name)
    if any(
        len(segment.encode("utf-8", "surrogateescape")) > MAX_SEGMENT_BYTES for segment in segments
    ):
        raise _Refusal("name_too_long", name[:64])
    mode = info.external_attr >> 16
    if mode:  # whatever host system wrote it: extractors honour these bits for several
        kind = stat.S_IFMT(mode)
        if stat.S_ISLNK(mode):
            raise _Refusal("symlink_member", name)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise _Refusal("special_member", name)
    if info.flag_bits & 0x1:
        raise _Refusal("encrypted_member", name)
    if not info.is_dir() and info.compress_type not in SUPPORTED_COMPRESSION:
        raise _Refusal("unsupported_compression", name)
    final = segments[-1].lower().rstrip(". ")
    if final in MACRO_NAMES or os.path.splitext(final)[1] in EXECUTABLE_SUFFIXES:
        raise _Refusal("executable_member", name)
    if not info.is_dir() and info.file_size > member_bytes:
        raise _Refusal("member_too_large", name)
    normalized = _normalized(name)
    if normalized in seen:
        raise _Refusal("duplicate_path", name)
    return normalized


def _normalized(name: str) -> str:
    return unicodedata.normalize("NFC", name.rstrip("/")).casefold()


def contained_path(scratch: Path, member: str) -> Path | None:
    """Where ``member`` may be written inside ``scratch``, or ``None`` when the resolved target
    (following any symlink already in scratch) is not strictly inside the resolved scratch."""
    root = Path(os.path.realpath(scratch))
    target = Path(os.path.realpath(root / member))
    if target == root or root not in target.parents:
        return None
    return target


def _write_all(
    root: Path,
    pending: list[tuple[Path, bytes]],
    members: list[ArchiveMember],
    total: int,
) -> ArchiveOutcome:
    """Write every passed member; on any failure remove what was written and refuse."""
    written: list[Path] = []
    created: list[Path] = []
    try:
        for target, body in pending:
            _make_parents(root, target, created)
            written.append(_write_exclusive(target, body))
    except (_Refusal, OSError) as failure:
        removed: list[Path] = []
        for path in reversed(written):
            try:
                os.unlink(path)
            except OSError:
                continue
            removed.append(path)
        for directory in reversed(created):
            try:
                os.rmdir(directory)
            except OSError:
                continue
            removed.append(directory)
        reason = failure.reason if isinstance(failure, _Refusal) else "write_failed"
        member = failure.member if isinstance(failure, _Refusal) else None
        return ArchiveRefused(reason, member, removed=tuple(removed))
    return ArchiveInspected(tuple(members), total, tuple(written))


def _make_parents(root: Path, target: Path, created: list[Path]) -> None:
    missing: list[Path] = []
    parent = target.parent
    while parent != root and not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        os.mkdir(directory, 0o700)
        created.append(directory)


def _write_exclusive(target: Path, data: bytes) -> Path:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(target, flags, 0o600)
    except FileExistsError as exc:
        raise _Refusal("duplicate_path", str(target.name)) from exc
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return target


__all__ = [
    "EXECUTABLE_SUFFIXES",
    "MACRO_NAMES",
    "ArchiveInspected",
    "ArchiveMember",
    "ArchiveOutcome",
    "ArchivePolicy",
    "ArchiveRefused",
    "NotArchive",
    "contained_path",
    "inspect_archive",
]
