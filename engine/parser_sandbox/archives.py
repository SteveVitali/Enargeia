"""Archive bounds: archives are disabled; the future ZIP path is inspected while streaming.

``inspect_archive`` refuses any archive or compressed magic without opening it while archives
are disabled, which is the only policy production has (``LIMITS.archives_initial`` is false and
``ArchivePolicy()`` follows it). Non-archive content passes through untouched (``NotArchive``).

``ArchivePolicy.fixture_enabled()`` is the explicit, test-only activation of the future path
(G3 section 6 "Archive extension"; the tests preserve it while the capability is off). Under it
only ZIP is inspected (every other archive format is unsupported) and, before anything is read,
the central directory is refused when it lists more than ``members`` entries or any member that
is an absolute, drive-letter, backslash, parent-traversal or empty-segment path, a symlink, a
hard link or a device, a duplicate after normalization (NFC, case-folded), an encrypted member,
a compression other than stored/deflated, or a macro or executable name. Each member is then
decompressed in bounded steps and refused when its actual decompressed bytes exceed
``member_bytes``, the running total exceeds ``expanded_bytes``, the actual ratio exceeds
``expansion_ratio`` or its first bytes announce a nested archive or executable: counted while
streaming, never from declared sizes. A refusal quarantines the archive; nothing is silently
skipped.

When a scratch directory is given, each member stream is written there only, behind a
path-containment check (the resolved target must stay inside the resolved scratch, created
exclusively, never through a symlink).
"""

from __future__ import annotations

import io
import os
import stat
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from engine.security import LIMITS

from .formats import ACTIVE_KINDS, ARCHIVE_KINDS, sniff
from .refusals import SandboxRefused

READ_STEP: Final = 65536
EXECUTABLE_SUFFIXES: Final = frozenset(
    {
        ".exe", ".dll", ".so", ".dylib", ".bat", ".cmd", ".com", ".scr", ".msi", ".ps1", ".sh",
        ".vbs", ".vba", ".js", ".jse", ".wsf", ".jar", ".apk", ".app", ".bin", ".py", ".pyc",
        ".docm", ".dotm", ".xlsm", ".xltm", ".xlam", ".pptm", ".potm", ".ppam", ".sldm",
    }
)  # fmt: skip
MACRO_NAMES: Final = frozenset({"vbaproject.bin", "vbadata.xml"})
SUPPORTED_COMPRESSION: Final = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})


@dataclass(frozen=True, slots=True)
class ArchivePolicy:
    """Archive bounds. ``enabled`` is false in production (``LIMITS.archives_initial``)."""

    enabled: bool = LIMITS.archives_initial
    depth: int = LIMITS.archive_future_depth
    members: int = LIMITS.archive_future_members
    expanded_bytes: int = LIMITS.archive_future_expanded_bytes
    member_bytes: int = LIMITS.archive_future_member_bytes
    expansion_ratio: int = LIMITS.expansion_ratio

    def __post_init__(self) -> None:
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
    def fixture_enabled(cls) -> ArchivePolicy:
        """The test-only activation of the future ZIP path at the G3 proposed ceilings."""
        return cls(enabled=True)


@dataclass(frozen=True, slots=True)
class NotArchive:
    """The content is not an archive; it goes to format admission unchanged."""


@dataclass(frozen=True, slots=True)
class ArchiveRefused:
    """The archive is quarantined: ``reason`` names the rule, ``member`` the entry (if any)."""

    reason: str
    member: str | None = None
    quarantine: bool = True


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
    kind = sniff(data[:512])
    if kind not in ARCHIVE_KINDS:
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


def _inspect_zip(data: bytes, policy: ArchivePolicy, scratch: Path | None) -> ArchiveInspected:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        if len(infos) > policy.members:
            raise _Refusal("too_many_members")
        seen: set[str] = set()
        for info in infos:
            name = _check_entry(info, seen, policy.member_bytes)
            seen.add(name)
        members: list[ArchiveMember] = []
        written: list[Path] = []
        total = 0
        for info in infos:
            if info.is_dir():
                continue
            name = _normalized(info.filename)
            target = None
            if scratch is not None:
                target = contained_path(scratch, info.filename)
                if target is None:
                    raise _Refusal("path_escape", info.filename)
            size, chunks = 0, []
            with archive.open(info) as stream:
                while True:
                    chunk = stream.read(READ_STEP)
                    if not chunk:
                        break
                    if size == 0:
                        head = sniff(chunk[:512])
                        if head in ARCHIVE_KINDS:
                            raise _Refusal("nested_archive", info.filename)
                        if head in ACTIVE_KINDS:
                            raise _Refusal("executable_member", info.filename)
                    size += len(chunk)
                    total += len(chunk)
                    if size > policy.member_bytes:
                        raise _Refusal("member_too_large", info.filename)
                    if total > policy.expanded_bytes:
                        raise _Refusal("expanded_too_large", info.filename)
                    if size > policy.expansion_ratio * max(info.compress_size, 1):
                        raise _Refusal("expansion_ratio", info.filename)
                    if total > policy.expansion_ratio * len(data):
                        raise _Refusal("expansion_ratio", info.filename)
                    if target is not None:
                        chunks.append(chunk)
            if target is not None:
                written.append(_write_exclusive(target, b"".join(chunks)))
            members.append(ArchiveMember(name, size))
    return ArchiveInspected(tuple(members), total, tuple(written))


def _check_entry(info: zipfile.ZipInfo, seen: set[str], member_bytes: int) -> str:
    name = info.filename
    if not name or "\x00" in name:
        raise _Refusal("invalid_path", name)
    if "\\" in name:
        raise _Refusal("backslash_path", name)
    if name.startswith("/") or (len(name) >= 2 and name[1] == ":"):
        raise _Refusal("absolute_path", name)
    segments = name.rstrip("/").split("/") if info.is_dir() else name.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        raise _Refusal("path_traversal", name)
    mode = info.external_attr >> 16
    if info.create_system == 3 and mode:
        kind = stat.S_IFMT(mode)
        if stat.S_ISLNK(mode):
            raise _Refusal("symlink_member", name)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise _Refusal("special_member", name)
    if info.flag_bits & 0x1:
        raise _Refusal("encrypted_member", name)
    if not info.is_dir() and info.compress_type not in SUPPORTED_COMPRESSION:
        raise _Refusal("unsupported_compression", name)
    lowered = segments[-1].lower()
    if lowered in MACRO_NAMES or os.path.splitext(lowered)[1] in EXECUTABLE_SUFFIXES:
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


def _write_exclusive(target: Path, data: bytes) -> Path:
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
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
