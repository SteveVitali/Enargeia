"""The archive guard reads the central directory ``zipfile`` reads, before ``zipfile`` does, and
refuses an archive whose directories, local headers or offsets disagree (AC7, G3-SEC-09;
ADR-149). Archives stay disabled in production; these run under the test-only enabled policy.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from engine.parser_sandbox import ArchiveInspected, ArchivePolicy, ArchiveRefused, inspect_archive
from engine.parser_sandbox import archives as archive_module
from tests.engine.parser_sandbox.support import (
    Member,
    build_zip,
    hidden_zip64_directory,
    honest_zip64,
    orphan_local_member,
    zip64_directory_inside_a_comment,
)

ENABLED = ArchivePolicy.fixture_enabled()


@pytest.mark.threat("G3-SEC-09")
def test_a_zip64_locator_hidden_in_a_comment_is_followed_as_zipfile_follows_it() -> None:
    """The end record (no ZIP64 markers) names directory A, a symlink; a locator hidden at the
    end of A's comment names directory B, which ``zipfile`` reads. The guard follows the locator
    whatever the markers and refuses a ZIP64 record with extensible data, so the archive is
    refused instead of being inspected through B while A is never checked."""
    data = hidden_zip64_directory([b"a.json"])
    assert [i.filename for i in zipfile.ZipFile(io.BytesIO(data)).infolist()] == ["a.json"]
    assert inspect_archive(data, ENABLED) == ArchiveRefused("corrupt_archive")


@pytest.mark.threat("G3-SEC-09")
def test_a_directory_flood_behind_a_hidden_locator_never_reaches_zipfile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Directory B listing 150 members behind a hidden locator is refused before ``zipfile``
    parses any of it (the round-1 flood refused only after ``zipfile`` had read it all)."""

    def never(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("zipfile parsed a directory the guard did not walk")

    data = hidden_zip64_directory([b"f%03d.json" % i for i in range(150)])
    monkeypatch.setattr(zipfile, "ZipFile", never)
    outcome = inspect_archive(data, ENABLED)
    assert isinstance(outcome, ArchiveRefused) and outcome.reason == "corrupt_archive"


@pytest.mark.threat("G3-SEC-09")
def test_an_end_record_naming_another_directory_than_its_zip64_record_is_refused() -> None:
    """A ZIP64 record placed exactly where ``zipfile`` expects it names directory B, nested in
    the comment of the end record's directory A (a symlink): an end-record-only reader sees A,
    ``zipfile`` sees B. The end record must equal the ZIP64 record or carry the markers."""
    assert inspect_archive(zip64_directory_inside_a_comment(), ENABLED) == ArchiveRefused(
        "directory_mismatch"
    )


def test_an_honest_zip64_archive_is_inspected() -> None:
    """Positive control: a ZIP64 end record with the markers, its record right before the
    locator, is read as ``zipfile`` reads it."""
    outcome = inspect_archive(honest_zip64([b"a.json", b"b.json"]), ENABLED)
    assert isinstance(outcome, ArchiveInspected)
    assert [m.path for m in outcome.members] == ["a.json", "b.json"]


class _ShiftedStart(zipfile.ZipFile):
    """A ``zipfile`` that reports another directory offset than the one it was given."""

    def _RealGetContents(self) -> None:
        super()._RealGetContents()  # type: ignore[misc]
        self.start_dir += 1


class _ShiftedSecondHeader(zipfile.ZipFile):
    """A ``zipfile`` that reports another local-header offset for its second entry."""

    def _RealGetContents(self) -> None:
        super()._RealGetContents()  # type: ignore[misc]
        self.filelist[1].header_offset += 1


@pytest.mark.threat("G3-SEC-09")
@pytest.mark.parametrize("parser", [_ShiftedStart, _ShiftedSecondHeader])
def test_zipfile_must_have_parsed_the_directory_the_guard_walked(
    monkeypatch: pytest.MonkeyPatch, parser: type[zipfile.ZipFile]
) -> None:
    """Defence in depth: whatever ``zipfile`` reads must be the walked directory, at the walked
    offset and with each entry's walked local-header offset, or the archive is refused."""
    data = build_zip(Member("a.json"), Member("b.json"))
    assert isinstance(inspect_archive(data, ENABLED), ArchiveInspected)
    monkeypatch.setattr(archive_module.zipfile, "ZipFile", parser)
    assert inspect_archive(data, ENABLED) == ArchiveRefused("directory_mismatch")


@pytest.mark.threat("G3-SEC-09")
def test_a_member_the_directory_never_lists_is_never_passed_on() -> None:
    """A local member before the first listed one (``run.sh``, invisible to ``zipfile``, seen by
    a streaming extractor) makes the first listed member's header offset non-zero: refused."""
    assert inspect_archive(orphan_local_member(), ENABLED) == ArchiveRefused("archive_prefix")


@pytest.mark.threat("G3-SEC-09")
def test_a_local_header_name_must_equal_the_central_name() -> None:
    """The central directory says ``a.json``; the local header (what a streaming extractor
    writes) says ``b.json``: refused, never inspected under the central name."""
    data = build_zip(Member("a.json"))
    assert data.count(b"a.json") == 2
    forged = data.replace(b"a.json", b"b.json", 1)  # the local header comes first
    assert inspect_archive(forged, ENABLED) == ArchiveRefused("header_mismatch", "a.json")
