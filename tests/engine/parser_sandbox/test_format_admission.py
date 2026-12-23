"""Format admission: strict JSON only, and the declared media type, the magic bytes and the plan
formats must agree (AC6/AC7, G3-SEC-08/09)."""

from __future__ import annotations

import gzip
import io
import zipfile

import pytest

from engine.parser_sandbox import FormatRefused, admit_format, sniff


def zip_bytes(name: str = "data.json", body: bytes = b"{}") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, body)
    return buffer.getvalue()


@pytest.mark.threat("G3-SEC-09")
@pytest.mark.parametrize(
    ("head", "code"),
    [
        pytest.param(zip_bytes(), "archive_content", id="zip-labelled-json"),
        pytest.param(zip_bytes("word/document.xml"), "archive_content", id="ooxml-labelled-json"),
        pytest.param(gzip.compress(b"{}"), "archive_content", id="gzip-inside-identity"),
        pytest.param(b"BZh91AY&SY", "archive_content", id="bzip2"),
        pytest.param(b"\xfd7zXZ\x00\x00", "archive_content", id="xz"),
        pytest.param(b"Rar!\x1a\x07\x01\x00", "archive_content", id="rar"),
        pytest.param(b"\0" * 257 + b"ustar\x0000", "archive_content", id="tar"),
    ],
)
def test_archive_magic_labelled_json_is_rejected_without_extraction(head: bytes, code: str) -> None:
    """ZIP (and OOXML), gzip inside identity and every other archive magic declared as JSON is
    refused from its first bytes: nothing is opened or decompressed."""
    with pytest.raises(FormatRefused) as refused:
        admit_format({"json"}, "application/json", head)
    assert refused.value.code == code


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("head", "code"),
    [
        pytest.param(b"%PDF-1.7\n", "active_content", id="pdf"),
        pytest.param(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "active_content", id="ole-macro-office"),
        pytest.param(b"{\\rtf1\\ansi", "active_content", id="rtf"),
        pytest.param(b"  <!DOCTYPE html><html>", "active_content", id="html-labelled-json"),
        pytest.param(b"<script>alert(1)</script>", "active_content", id="script"),
        pytest.param(b'<?xml version="1.0"?><a/>', "active_content", id="xml"),
        pytest.param(b"MZ\x90\x00", "active_content", id="executable"),
        pytest.param(b"\x7fELF\x02", "active_content", id="elf"),
        pytest.param(b"#!/bin/sh\n", "active_content", id="script-shebang"),
        pytest.param(b'\xef\xbb\xbf{"a": 1}', "magic_mismatch", id="utf8-bom"),
        pytest.param(b'\xff\xfe{\x00"\x00', "magic_mismatch", id="utf16-bom"),
        pytest.param(b'{"a": "\x00"}', "magic_mismatch", id="binary-nul"),
        pytest.param(b"hello world", "magic_mismatch", id="not-a-json-start"),
        pytest.param(b"", "magic_mismatch", id="empty"),
    ],
)  # fmt: skip
def test_active_markup_or_mismatched_content_is_unsupported(head: bytes, code: str) -> None:
    """PDF, Office (OLE), RTF, HTML, XML, executables, BOMs and binary bodies labelled JSON
    are refused; nothing is re-labelled."""
    with pytest.raises(FormatRefused) as refused:
        admit_format({"json"}, "application/json", head)
    assert refused.value.code == code


@pytest.mark.parametrize(
    "media_type",
    ["text/html", "application/xml", "application/json5", "application/ld+json",
     "application/json; charset=latin-1", "application/json; boundary=x", ""],
)  # fmt: skip
def test_only_application_json_in_utf8_is_admitted(media_type: str) -> None:
    """The declared media type is exactly application/json (charset utf-8 at most)."""
    with pytest.raises(FormatRefused) as refused:
        admit_format({"json"}, media_type, b"{}")
    assert refused.value.code == "media_type_mismatch"


@pytest.mark.parametrize(
    "plan_formats",
    [set(), {"xml"}, {"json", "xml"}, {"csv"}, {"zip"}, {"pdf"}, {"html"}],
)
def test_no_plan_format_beyond_strict_json_is_admitted(plan_formats: set[str]) -> None:
    """Strict JSON is the only admitted format; XML, CSV input, archives, PDF and HTML are
    unsupported (so the hardened XML parser is unreachable from a plan)."""
    with pytest.raises(FormatRefused) as refused:
        admit_format(plan_formats, "application/json", b"{}")
    assert refused.value.code == "format_not_supported"


@pytest.mark.threat("G3-SEC-08", "G3-SEC-09")
@pytest.mark.parametrize(
    ("media_type", "head"),
    [
        ("application/json", b'{"id": "007"}'),
        ("application/json; charset=utf-8", b"  [1, 2]"),
        ("Application/JSON", b"null"),
    ],
)
def test_ordinary_json_is_admitted(media_type: str, head: bytes) -> None:
    """Positive control: ordinary JSON declared as application/json is admitted."""
    admitted = admit_format({"json"}, media_type, head)
    assert (admitted.format, admitted.media_type) == ("json", "application/json")


def test_sniff_recognizes_nothing_in_plain_json() -> None:
    """Sniffing plain JSON finds no archive, active or markup kind."""
    assert sniff(b'{"a": [1, 2, {"b": null}]}') is None
