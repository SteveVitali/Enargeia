"""Text normalization under pinned Unicode tables (C202 ``TransformRule`` text configuration).

The order is fixed: the declared normalization form, then full Unicode case folding, then the
whitespace policy, all under the tables of the transform's exact Unicode version. ``preserve`` is
the identity, ``trim`` removes White_Space code points only at both ends and ``collapse`` maps
each maximal White_Space run to one U+0020, at the ends too, without trimming (the packet's literal
text, 09 §4.5 step 7; the packet names no trimming collapse, so none is offered, ADR-196). A
transform pinned to a Unicode version whose tables are not the bound ones is refused (the host
locale never stands in), and so is a declared locale: v1 implements no locale-specific folding,
transliteration, accent removal or abbreviation expansion, which need a new registered ABI. Text
that is not valid Unicode (a lone surrogate) is an invalid input, never repaired with a replacement
character. The result is a derived candidate value: it never rewrites the native text, which stays
retained under its own lineage.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .records import PinnedInputs, RuntimeRefusal, UnicodeTables


def bind_text(config: Mapping[str, Any], pinned: PinnedInputs, pointer: str) -> UnicodeTables:
    """The pinned tables a text transform runs under, else a bind refusal."""
    if config["locale"] is not None:
        raise RuntimeRefusal("invalid", "unsupported_parameter", f"{pointer}/locale")
    tables = pinned.unicode
    if tables is None or tables.version != config["unicode_version"]:
        raise RuntimeRefusal("unavailable", "unicode_version_unavailable", pointer)
    return tables


def valid_unicode(text: str) -> bool:
    return not any(0xD800 <= ord(c) <= 0xDFFF for c in text)


def normalize_text(text: str, config: Mapping[str, Any], tables: UnicodeTables) -> str:
    """``text`` normalized, case folded and whitespace-treated in that order (module docstring);
    the caller has checked it is valid Unicode."""
    form = config["normalization_form"]
    if form != "none":
        text = tables.normalize(form, text)
    if config["case_mode"] == "unicode_casefold":
        text = tables.casefold(text)
    policy = config["whitespace"]
    if policy == "preserve":
        return text
    space = tables.white_space
    if policy == "trim":
        start, end = 0, len(text)
        while start < end and ord(text[start]) in space:
            start += 1
        while end > start and ord(text[end - 1]) in space:
            end -= 1
        return text[start:end]
    out: list[str] = []
    in_run = False
    for character in text:
        if ord(character) in space:
            if not in_run:
                out.append(" ")
            in_run = True
        else:
            out.append(character)
            in_run = False
    return "".join(out)
