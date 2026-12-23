"""The sandboxed page reader of acquisition runs (``engine.acquisition.PageReader``; D-DISC03B-8).

``JsonPageReader`` interprets one received page only through ``parsing.parse_evidence_json``
(format admission, the sandboxed strict parse, the bounded read-back), then reads the declared
``PageShape``: the rows array, the cursor the page answers for, the next cursor and the more flag,
each at its RFC 6901 pointer. A page whose top-level members are not exactly within the shape's
declared projection is refused (D-SEC01-2 leg (c): unexpected fields outside the selected
projection), as is a content-coded body (only the identity coding is parsed), a non-array rows
member, a cursor that is not a string or ``null`` and a more flag that is not a boolean. Absent
and present members are read apart (ADR-159 §11): an absent more flag says nothing (``None``),
while a present one must be a boolean, so a JSON ``null`` more flag is refused, never read as
absent; a cursor is a string, or ``null`` or absent for none (``PageReading``'s ``None``). A
refusal raises, and the acquisition run quarantines the page; nothing is guessed or truncated.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from engine.acquisition import PageReading
from engine.codec import PointerError, resolve_pointer

from .parsing import parse_evidence_json
from .records import ExtractionRefusal

# A declared member the page does not hold (distinct from a present JSON ``null``).
_ABSENT: Final = object()


@dataclass(frozen=True, slots=True)
class PageShape:
    """Where a stream's JSON page keeps its rows, cursors and more flag, and the exact top-level
    members its selected projection admits."""

    rows: str
    members: frozenset[str]
    echoed_cursor: str | None = None
    next_cursor: str | None = None
    more: str | None = None


@dataclass(frozen=True, slots=True)
class JsonPageReader:
    """An acquisition ``PageReader`` over one declared page shape (module docstring)."""

    shape: PageShape

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading:
        if encoding not in (None, "identity"):
            raise ExtractionRefusal("invalid", "content_coding_not_parsed")
        page = parse_evidence_json(body, media_type)
        if not isinstance(page, dict):
            raise ExtractionRefusal("invalid", "page_not_object")
        unexpected = set(page) - self.shape.members
        if unexpected:
            raise ExtractionRefusal("invalid", "unexpected_member")
        try:
            rows = resolve_pointer(page, self.shape.rows)
        except PointerError:
            raise ExtractionRefusal("invalid", "rows_absent") from None
        if not isinstance(rows, list):
            raise ExtractionRefusal("invalid", "rows_not_array")
        echoed = self._text(page, self.shape.echoed_cursor)
        following = self._text(page, self.shape.next_cursor)
        more = None
        if self.shape.more is not None:
            flag = self._member(page, self.shape.more)
            if flag is not _ABSENT and type(flag) is not bool:
                raise ExtractionRefusal("invalid", "more_not_boolean")
            more = None if flag is _ABSENT else bool(flag)
        return PageReading(len(rows), echoed, following, more)

    @staticmethod
    def _member(page: object, pointer: str) -> object:
        try:
            return resolve_pointer(page, pointer)
        except PointerError:
            return _ABSENT

    def _text(self, page: object, pointer: str | None) -> str | None:
        if pointer is None:
            return None
        value = self._member(page, pointer)
        if value is _ABSENT or value is None:  # absent, or the source's explicit none
            return None
        if type(value) is not str:
            raise ExtractionRefusal("invalid", "cursor_not_string")
        return value
