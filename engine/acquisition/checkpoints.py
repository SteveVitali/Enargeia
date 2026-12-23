"""Exact checkpoints and the checks a resume makes before and during its first read (C201 §7.2,
I05; AC1).

A checkpoint binds the run and partition, the immutable plan digest, the stream version and its
source epoch, the connector, parser and projection versions, the consistency class, the
representation's strong validator and variant (media type and content coding), the last fully
durable unit, the next opaque cursor (by digest only), the durable evidence, the counters, the
root budget, the cancellation generation and the lease fence. A resume continues only when every
binding still holds:

* **before any request** (``binding_problems``): the plan digest, the stream version, the source
  epoch (a changed epoch is ``rebaseline_required``: the cursor or snapshot is never silently
  reset), the connector, parser and projection, the budget root and the cancellation generation;
  the cursor the run kept must still hash to the checkpoint's reference (``cursor_mismatch``);
* **on the first response** (``response_problems``): the representation's variant
  (``encoding_changed``, ``media_type_changed``), its strong validator where the continuation
  re-reads the same representation (``validator_changed``: every byte-range window of one object;
  a paged partition's pages are distinct resources, each with its own validator, ADR-153 §6), the
  cursor the page says it answers (``cursor_mismatch``), and for a byte-range continuation the
  exact ``206`` and ``Content-Range`` of the requested window with a body of exactly that length
  (``range_not_honoured``: any other 2xx, so a ``200`` body is never concatenated to the retained
  prefix, EX3; ``content_range_mismatch``; a changed total is ``representation_changed``; a
  window in a content coding other than ``identity`` is ``range_encoded``, since the range counts
  encoded bytes).

A cursor is never kept in a checkpoint: ``cursor_reference`` names it by a keyed digest (HMAC
with the registry's own key), so a low-entropy cursor cannot be recovered from its reference.

The most specific binding is named first (a changed stream version alone is ``stream_changed``).
A problem stops the resume before anything is committed: the next page is committed only after
the bytes are durable, never because they arrived in memory.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from .documents import text_digest

_CONTENT_RANGE: Final = re.compile(r"bytes ([0-9]{1,15})-([0-9]{1,15})/([0-9]{1,15})")


@dataclass(frozen=True, slots=True)
class Representation:
    """What the run keeps of the representation a partition reads: its strong validator, media
    type and content coding (``None``: none was sent) and, for a byte-range read, its total."""

    validator: str | None
    media_type: str | None
    encoding: str | None
    total: int | None = None

    @property
    def variant(self) -> str:
        """The variant fingerprint: the digest of the media type and the content coding."""
        return text_digest(f"{self.media_type or ''}\n{self.encoding or 'identity'}")


def header(headers: tuple[tuple[str, str], ...], name: str) -> str | None:
    """The one value of ``name`` (``None``: absent; several values are no value)."""
    values = [v.strip() for k, v in headers if k.lower() == name]
    return values[0] if len(values) == 1 else None


def content_coding(headers: tuple[tuple[str, str], ...]) -> str | None:
    """Every ``Content-Encoding`` line as the one comma-separated list RFC 9110 makes of them
    (``None``: none sent); a repeated or listed coding is SEC01's to refuse, never identity."""
    values = [v.strip() for k, v in headers if k.lower() == "content-encoding"]
    return ", ".join(values).lower() if values else None


def strong_validator(headers: tuple[tuple[str, str], ...]) -> str | None:
    """The response's strong entity tag (a weak ``W/`` tag is no validator for a range)."""
    tag = header(headers, "etag")
    return tag if tag is not None and tag.startswith('"') and tag.endswith('"') else None


def representation_of(headers: tuple[tuple[str, str], ...], total: int | None) -> Representation:
    media = header(headers, "content-type")
    return Representation(
        strong_validator(headers),
        None if media is None else media.split(";", 1)[0].strip().lower(),
        content_coding(headers) or "identity",
        total,
    )


def binding_problems(
    checkpoint: Mapping[str, Any], current: Mapping[str, Any], cursor_key: bytes
) -> tuple[str, ...]:
    """The bindings of ``checkpoint`` that ``current`` no longer holds (module docstring).
    ``current`` carries the same members as the checkpoint for the bindings checked here, plus
    ``cursor`` (the cursor the run kept, or ``None``); ``cursor_key`` keys the cursor digest."""
    problems: list[str] = []
    if checkpoint["source_epoch"] != current["source_epoch"]:
        problems.append("rebaseline_required")
    for member, code in (
        ("plan_digest", "plan_changed"),
        ("connector_ref", "connector_changed"),
        ("parser_ref", "parser_changed"),
        ("projection_ref", "projection_changed"),
        ("budget_root_id", "budget_root_changed"),
        ("cancellation_generation", "cancellation_generation_changed"),
    ):
        if checkpoint[member] != current[member]:
            problems.append(code)
    reference = checkpoint["next_cursor_ref"]
    cursor = current.get("cursor")
    if (reference is None) != (cursor is None) or (
        reference is not None and reference["id"] != cursor_reference(str(cursor), cursor_key)
    ):
        problems.append("cursor_mismatch")
    # Any binding above changes the stream version too: the version alone is named last.
    if checkpoint["stream_ref"] != current["stream_ref"]:
        problems.append("stream_changed")
    return tuple(problems)


def cursor_reference(cursor: str, key: bytes) -> str:
    """The safe reference of an opaque source cursor: its HMAC-SHA-256 under ``key`` (the
    registry's own), never its value nor an unkeyed digest a guess could be checked against."""
    mac = hmac.new(key, cursor.encode("utf-8", "surrogatepass"), hashlib.sha256)
    return f"cursor:{mac.hexdigest()}"


def response_problems(
    kept: Representation | None,
    seen: Representation,
    *,
    requested_cursor: str | None,
    echoed_cursor: str | None,
    same_representation: bool = True,
) -> tuple[str, ...]:
    """The response's departures from the representation a resume continues (module
    docstring); ``kept`` is ``None`` on a partition's first page (nothing to continue).
    ``same_representation`` false (a paged partition's next page) compares the variant only."""
    problems: list[str] = []
    if kept is not None:
        if same_representation and kept.validator is not None and seen.validator != kept.validator:
            problems.append("validator_changed")
        if seen.encoding != kept.encoding:
            problems.append("encoding_changed")
        if seen.media_type != kept.media_type:
            problems.append("media_type_changed")
    if echoed_cursor is not None and echoed_cursor != requested_cursor:
        problems.append("cursor_mismatch")
    return tuple(problems)


def range_problems(
    status: int,
    headers: tuple[tuple[str, str], ...],
    start: int,
    end: int,
    total: int | None,
    size: int | None = None,
) -> tuple[str, ...]:
    """The departures of a byte-range response from the window ``start``-``end`` it was asked
    for (and the representation's ``total`` once known): any 2xx other than ``206`` is
    ``range_not_honoured``, whatever it carries (never concatenated); a ``206`` must carry
    exactly that window, in ``identity`` coding, with a body of ``size`` bytes equal to it."""
    if status != 206:
        return ("range_not_honoured",) if 200 <= status <= 299 else ("range_status",)
    found = _CONTENT_RANGE.fullmatch(header(headers, "content-range") or "")
    if found is None:
        return ("content_range_mismatch",)
    first, last, whole = (int(g) for g in found.groups())
    problems: list[str] = []
    if total is not None and whole != total:
        problems.append("representation_changed")
    if (
        first != start
        or last != min(end, whole - 1)
        or last < first
        or (size is not None and size != last - first + 1)
    ):
        problems.append("content_range_mismatch")
    if (content_coding(headers) or "identity") != "identity":
        problems.append("range_encoded")
    return tuple(problems)


def content_total(headers: tuple[tuple[str, str], ...]) -> int | None:
    found = _CONTENT_RANGE.fullmatch(header(headers, "content-range") or "")
    return None if found is None else int(found.group(3))
