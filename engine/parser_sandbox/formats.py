"""Format admission: the declared media type, the magic bytes and the plan's formats must agree.

The selected runtime admits strict JSON only (G3 section 6). ``admit_format`` refuses any plan
format other than ``json`` (XML, CSV input, archives, PDF, Office and HTML are unsupported until
separately admitted with actual parser proof), any media type other than ``application/json``
(``charset=utf-8`` is the only parameter), and any body whose first bytes are not JSON: archive
or compressed magic (ZIP, which includes OOXML, gzip, bzip2, xz, 7z, RAR, zstd, tar), active or
macro-bearing documents (PDF, OLE, RTF, executables), HTML or XML markup, byte-order marks and
binary (NUL) content. A mismatch between the declared type and the magic is a refusal, never a
re-labelling.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from .refusals import FormatRefused

SUPPORTED_FORMATS: Final = frozenset({"json"})
JSON_MEDIA_TYPE: Final = "application/json"

# (kind, magic at offset 0). Archive and compressed kinds first, then active document kinds.
MAGIC: Final[tuple[tuple[str, bytes], ...]] = (
    ("zip", b"PK\x03\x04"),
    ("zip", b"PK\x05\x06"),
    ("zip", b"PK\x07\x08"),
    ("gzip", b"\x1f\x8b"),
    ("bzip2", b"BZh"),
    ("xz", b"\xfd7zXZ\x00"),
    ("7z", b"7z\xbc\xaf\x27\x1c"),
    ("rar", b"Rar!\x1a\x07"),
    ("zstd", b"\x28\xb5\x2f\xfd"),
    ("pdf", b"%PDF-"),
    ("ole", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
    ("rtf", b"{\\rtf"),
    ("elf", b"\x7fELF"),
    ("pe", b"MZ"),
    ("macho", b"\xcf\xfa\xed\xfe"),
    ("macho", b"\xfe\xed\xfa\xcf"),
    ("macho", b"\xca\xfe\xba\xbe"),
    ("script", b"#!"),
)
ARCHIVE_KINDS: Final = frozenset({"zip", "gzip", "bzip2", "xz", "7z", "rar", "zstd", "tar"})
ACTIVE_KINDS: Final = frozenset({"pdf", "ole", "rtf", "elf", "pe", "macho", "script"})
BOMS: Final = (b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")
_JSON_FIRST: Final = frozenset(b'{["-0123456789tfn')
_WHITESPACE: Final = b" \t\r\n"


def sniff(head: bytes) -> str | None:
    """The kind the first bytes announce (archive, active, markup, BOM or binary), else
    ``None``. ``tar`` is recognized by its ``ustar`` magic at offset 257."""
    for kind, magic in MAGIC:
        if head.startswith(magic):
            return kind
    if head[257:262] == b"ustar":
        return "tar"
    if head.startswith(BOMS):
        return "bom"
    stripped = head.lstrip(_WHITESPACE)
    if stripped.startswith(b"<"):
        lowered = stripped[:64].lower()
        markup = (b"<!doctype html", b"<html", b"<head", b"<body", b"<script")
        return "html" if lowered.startswith(markup) else "xml"
    if b"\x00" in head:
        return "binary"
    return None


@dataclass(frozen=True, slots=True)
class AdmittedFormat:
    """Content admitted for the named format's parser."""

    format: str
    media_type: str


def admit_format(plan_formats: Iterable[str], media_type: str, head_bytes: bytes) -> AdmittedFormat:
    """Admit ``head_bytes`` declared as ``media_type`` under the plan formats (module docstring)."""
    formats = frozenset(plan_formats)
    if not formats or not formats <= SUPPORTED_FORMATS:
        raise FormatRefused(
            "format_not_supported", f"{sorted(formats)}; only {sorted(SUPPORTED_FORMATS)}"
        )
    if type(head_bytes) is not bytes:
        raise FormatRefused("not_bytes", "content is bytes")
    kind = sniff(head_bytes)
    if kind in ARCHIVE_KINDS:
        raise FormatRefused("archive_content", f"{kind} magic; archives are disabled")
    if kind in ACTIVE_KINDS or kind in ("html", "xml"):
        raise FormatRefused("active_content", f"{kind} content is unsupported")
    if kind is not None:
        raise FormatRefused("magic_mismatch", f"{kind} content")
    base, *params = [part.strip() for part in str(media_type).lower().split(";")]
    if base != JSON_MEDIA_TYPE:
        raise FormatRefused("media_type_mismatch", f"declared {media_type!r}")
    if any(param != "charset=utf-8" for param in params):
        raise FormatRefused("media_type_mismatch", f"parameters of {media_type!r}")
    stripped = head_bytes.lstrip(_WHITESPACE)
    if not stripped or stripped[0] not in _JSON_FIRST:
        raise FormatRefused("magic_mismatch", "the body does not start a JSON value")
    return AdmittedFormat("json", JSON_MEDIA_TYPE)


__all__ = [
    "ACTIVE_KINDS",
    "ARCHIVE_KINDS",
    "BOMS",
    "JSON_MEDIA_TYPE",
    "MAGIC",
    "SUPPORTED_FORMATS",
    "AdmittedFormat",
    "admit_format",
    "sniff",
]
