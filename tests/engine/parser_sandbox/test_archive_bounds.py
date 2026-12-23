"""Archive bounds: rejected without extraction while archives are disabled; under the test-only
enabled policy, ZIP members are bounded while streaming and never escape scratch (AC7,
G3-SEC-09)."""

from __future__ import annotations

import gzip
import io
import tarfile
import unicodedata
import zipfile
from pathlib import Path

import pytest

from engine.parser_sandbox import (
    ArchiveInspected,
    ArchivePolicy,
    ArchiveRefused,
    NotArchive,
    SandboxRefused,
    contained_path,
    inspect_archive,
)
from engine.security import LIMITS
from tests.engine.parser_sandbox.support import (
    CHAR_DEVICE,
    FIFO,
    REGULAR,
    SYMLINK,
    Member,
    build_zip,
    noise,
)

ENABLED = ArchivePolicy.fixture_enabled()


def tar_bytes() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        info = tarfile.TarInfo("data.json")
        info.size = 2
        archive.addfile(info, io.BytesIO(b"{}"))
    return buffer.getvalue()


@pytest.mark.threat("G3-SEC-09")
@pytest.mark.parametrize(
    "data",
    [
        pytest.param(build_zip(Member("data.json")), id="zip"),
        pytest.param(gzip.compress(b"{}"), id="gzip"),
        pytest.param(tar_bytes(), id="tar"),
    ],
)
def test_archives_are_rejected_without_extraction_while_disabled(
    data: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With archives disabled (the production default, ``LIMITS.archives_initial``), archive
    magic is refused and no archive reader is ever opened."""

    def never(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("an archive was opened while archives are disabled")

    monkeypatch.setattr(zipfile, "ZipFile", never)
    assert LIMITS.archives_initial is False and ArchivePolicy().enabled is False
    assert inspect_archive(data) == ArchiveRefused("archives_disabled")


@pytest.mark.threat("G3-SEC-09")
@pytest.mark.parametrize(
    ("members", "reason"),
    [
        pytest.param((Member("../evil.json"),), "path_traversal", id="parent-traversal"),
        pytest.param((Member("a/../../evil.json"),), "path_traversal", id="inner-traversal"),
        pytest.param((Member("./a.json"),), "path_traversal", id="dot-segment"),
        pytest.param((Member("a//b.json"),), "path_traversal", id="empty-segment"),
        pytest.param((Member("/etc/cron.d/x"),), "absolute_path", id="absolute"),
        pytest.param((Member("C:/x.json"),), "absolute_path", id="drive-letter"),
        pytest.param((Member("a\\..\\b.json"),), "backslash_path", id="backslash"),
        pytest.param((Member("link.json", b"/etc/passwd", mode=SYMLINK),), "symlink_member",
                     id="symlink"),
        pytest.param((Member("pipe", b"", mode=FIFO),), "special_member", id="fifo"),
        pytest.param((Member("dev", b"", mode=CHAR_DEVICE),), "special_member", id="device"),
        pytest.param((Member("a.json"), Member("A.json")), "duplicate_path",
                     id="duplicate-case"),
        pytest.param((Member(unicodedata.normalize("NFC", "caf\u00e9.json")),
                      Member(unicodedata.normalize("NFD", "caf\u00e9.json"))),
                     "duplicate_path", id="duplicate-normalization"),
        pytest.param((Member("secret.json", flag_bits=0x1),), "encrypted_member",
                     id="encrypted"),
        pytest.param((Member("word/vbaProject.bin"),), "executable_member", id="macro"),
        pytest.param((Member("report.docm"),), "executable_member", id="macro-document"),
        pytest.param((Member("run.exe"),), "executable_member", id="executable-name"),
        pytest.param((Member("data.json", b"MZ\x90\x00" + b"\x00" * 60),), "executable_member",
                     id="executable-content"),
        pytest.param((Member("inner.json", build_zip(Member("x.json"))),), "nested_archive",
                     id="nested-zip"),
        pytest.param((Member("inner.json", gzip.compress(noise(500))),), "nested_archive",
                     id="nested-gzip"),
        pytest.param((Member("data.json", compression=zipfile.ZIP_BZIP2),),
                     "unsupported_compression", id="bzip2-member"),
        pytest.param(tuple(Member(f"m{i}.json") for i in range(101)), "too_many_members",
                     id="101-members"),
        pytest.param((Member("bomb.json", b"\x00" * 200_000),), "expansion_ratio",
                     id="ratio-bomb"),
    ],
)  # fmt: skip
def test_unsafe_members_are_rejected_and_quarantined(
    members: tuple[Member, ...], reason: str
) -> None:
    """Traversal, absolute, backslash and drive paths, links and devices, duplicates after
    normalization, encrypted, macro, executable and nested members, unsupported compression,
    too many members and a ratio bomb are each refused under the enabled policy."""
    outcome = inspect_archive(build_zip(*members), ENABLED)
    assert isinstance(outcome, ArchiveRefused)
    assert (outcome.reason, outcome.quarantine) == (reason, True)


@pytest.mark.threat("G3-SEC-09")
@pytest.mark.parametrize(
    ("members", "policy", "reason"),
    [
        pytest.param((Member("big.json", noise(70_000), compression=zipfile.ZIP_STORED),),
                     ArchivePolicy(enabled=True, member_bytes=60_000), "member_too_large",
                     id="member-over-bound"),
        pytest.param(tuple(Member(f"p{i}.json", noise(40_000, str(i))) for i in range(3)),
                     ArchivePolicy(enabled=True, expanded_bytes=100_000), "expanded_too_large",
                     id="total-over-bound"),
        pytest.param((Member("bomb.json", b"\x00" * (9 * 1024 * 1024)),), ENABLED,
                     "member_too_large", id="nine-mib-bomb"),
    ],
)  # fmt: skip
def test_expansion_is_counted_while_streaming(
    members: tuple[Member, ...], policy: ArchivePolicy, reason: str
) -> None:
    """Member and total expansion are counted on the bytes actually decompressed."""
    outcome = inspect_archive(build_zip(*members), policy)
    assert isinstance(outcome, ArchiveRefused) and outcome.reason == reason


def test_declared_sizes_are_not_trusted() -> None:
    """A member whose headers understate its size cannot pass: the stream is bounded by what
    is actually decompressed and the CRC check catches the lie."""
    body = noise(50_000)
    data = bytearray(build_zip(Member("data.json", body, compression=zipfile.ZIP_STORED)))
    real = len(body).to_bytes(4, "little")
    lie = (10).to_bytes(4, "little")
    patched = bytes(data).replace(real + real, lie + lie)
    assert patched != bytes(data)
    outcome = inspect_archive(patched, ENABLED)
    assert isinstance(outcome, ArchiveRefused) and outcome.reason == "corrupt_archive"


def test_non_zip_archives_are_unsupported_even_when_enabled() -> None:
    """Only ZIP has a future inspection path; gzip and tar stay unsupported and quarantined."""
    assert inspect_archive(gzip.compress(b"{}"), ENABLED) == ArchiveRefused("unsupported_archive")
    assert inspect_archive(tar_bytes(), ENABLED) == ArchiveRefused("unsupported_archive")


@pytest.mark.threat("G3-SEC-09")
def test_ordinary_json_is_not_an_archive() -> None:
    """Positive control: ordinary JSON passes through to format admission."""
    assert inspect_archive(b'{"ward": "007"}') == NotArchive()
    assert inspect_archive(b'{"ward": "007"}', ENABLED) == NotArchive()


@pytest.mark.threat("G3-SEC-09")
def test_a_bounded_safe_archive_is_inspected_and_written_to_scratch_only(tmp_path: Path) -> None:
    """Under the enabled policy a safe ZIP is streamed into scratch only, member by member."""
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    data = build_zip(
        Member("rows/a.json", noise(3000, "a")),
        Member("rows/b.json", noise(2000, "b")),
        Member("meta.json", b'{"rows": 2}', mode=REGULAR),
    )
    outcome = inspect_archive(data, ENABLED, scratch=scratch)
    assert isinstance(outcome, ArchiveInspected)
    assert [m.path for m in outcome.members] == ["rows/a.json", "rows/b.json", "meta.json"]
    assert outcome.expanded_bytes == 3000 + 2000 + len(b'{"rows": 2}')
    assert all(scratch.resolve() in path.parents for path in outcome.written)
    assert (scratch / "rows" / "a.json").read_bytes() == noise(3000, "a")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["scratch"]


@pytest.mark.threat("G3-SEC-09")
def test_a_member_cannot_escape_scratch_through_a_symlink(tmp_path: Path) -> None:
    """The path-containment check resolves the target: a member under a directory that is a
    symlink out of scratch is refused and nothing is written outside."""
    scratch, outside = tmp_path / "scratch", tmp_path / "outside"
    scratch.mkdir()
    outside.mkdir()
    (scratch / "rows").symlink_to(outside, target_is_directory=True)
    outcome = inspect_archive(build_zip(Member("rows/a.json")), ENABLED, scratch=scratch)
    assert outcome == ArchiveRefused("path_escape", "rows/a.json")
    assert list(outside.iterdir()) == []


@pytest.mark.parametrize(
    ("member", "inside"),
    [
        pytest.param("a/b.json", True, id="nested-file"),
        pytest.param("../x.json", False, id="parent"),
        pytest.param("/etc/passwd", False, id="absolute"),
        pytest.param(".", False, id="scratch-itself"),
    ],
)
def test_contained_path_admits_only_targets_strictly_inside(
    tmp_path: Path, member: str, inside: bool
) -> None:
    """``contained_path`` returns a target only when it resolves strictly inside scratch."""
    target = contained_path(tmp_path, member)
    assert (target is not None) == inside
    if target is not None:
        assert tmp_path.resolve() in target.parents


def test_the_policy_cannot_exceed_the_g3_ceilings() -> None:
    """An archive policy above the G3 proposed ceilings is refused."""
    with pytest.raises(SandboxRefused):
        ArchivePolicy(enabled=True, members=101)
    with pytest.raises(SandboxRefused):
        ArchivePolicy(enabled=True, depth=2)
