"""Split PostgreSQL script text into top-level statements without changing any byte.

The lexer understands exactly what can hide a ``;`` from the top level: single-quoted
strings (``''`` escapes), double-quoted identifiers, ``--`` line comments, nested
``/* */`` block comments and dollar-quoted bodies (``$$`` / ``$tag$``). It does not
support backslash-escape ``E'...'`` strings or ``psql`` meta-commands; the J1 base uses
neither, and the PostgreSQL tests execute every split statement on its own, so a wrong
boundary fails loudly instead of passing silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .migration import MigrationError

_DOLLAR_TAG = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$")
_SPECIAL = re.compile(r"['\";$/-]")


class SqlSplitError(MigrationError, ValueError):
    """The text is not a sequence of complete top-level statements."""


@dataclass(frozen=True, slots=True)
class Statement:
    """One top-level statement: ``text`` runs from its first non-blank byte through ``;``."""

    ordinal: int  # 1-based position in the script
    start_line: int  # 1-based line of the first byte of ``text``
    end_line: int  # 1-based line of the terminating ``;``
    start_offset: int  # character offset of ``text`` in the script
    end_offset: int  # character offset one past the terminating ``;``
    text: str


def split_statements(script: str, *, first_line: int = 1) -> tuple[Statement, ...]:
    """Return the script's statements in order.

    Raises ``SqlSplitError`` if a quote, comment or dollar body is unterminated, or if
    anything other than whitespace and comments follows the last ``;``.
    ``first_line`` numbers lines for a fragment taken from a larger file.
    """
    statements: list[Statement] = []
    i = 0
    n = len(script)
    seg_start = 0
    lines = _LineCounter(script, first_line)
    while i < n:
        special = _SPECIAL.search(script, i)  # jump over ordinary text
        if special is None:
            break
        i = special.start()
        ch = script[i]
        if ch == "'":
            i = _skip_quoted(script, i, "'")
        elif ch == '"':
            i = _skip_quoted(script, i, '"')
        elif script.startswith("--", i):
            newline = script.find("\n", i)
            i = n if newline < 0 else newline + 1
        elif script.startswith("/*", i):
            i = _skip_block_comment(script, i)
        elif ch == "$" and (m := _DOLLAR_TAG.match(script, i)) and not _in_identifier(script, i):
            close = script.find(m.group(0), m.end())
            if close < 0:
                raise SqlSplitError(f"unterminated dollar quote {m.group(0)} at offset {i}")
            i = close + len(m.group(0))
        elif ch == ";":
            body_start = _first_non_blank(script, seg_start, i)
            if body_start == i:
                raise SqlSplitError(f"empty statement at offset {i}")
            statements.append(
                Statement(
                    ordinal=len(statements) + 1,
                    start_line=lines.at(body_start),
                    end_line=lines.at(i),
                    start_offset=body_start,
                    end_offset=i + 1,
                    text=script[body_start : i + 1],
                )
            )
            i += 1
            seg_start = i
        else:
            i += 1
    if not _only_blank_or_comments(script[seg_start:]):
        raise SqlSplitError(f"unterminated statement after offset {seg_start}")
    return tuple(statements)


class _LineCounter:
    """1-based line numbers for increasing offsets, counting each byte once."""

    def __init__(self, script: str, first_line: int) -> None:
        self._script = script
        self._offset = 0
        self._line = first_line

    def at(self, offset: int) -> int:
        self._line += self._script.count("\n", self._offset, offset)
        self._offset = offset
        return self._line


def _skip_quoted(script: str, i: int, quote: str) -> int:
    j = i + 1
    while True:
        close = script.find(quote, j)
        if close < 0:
            raise SqlSplitError(f"unterminated {quote} quote at offset {i}")
        if script.startswith(quote * 2, close):
            j = close + 2  # doubled quote is an escaped quote
            continue
        return close + 1


def _skip_block_comment(script: str, i: int) -> int:
    depth = 0
    j = i
    while j < len(script):
        if script.startswith("/*", j):
            depth += 1
            j += 2
        elif script.startswith("*/", j):
            depth -= 1
            j += 2
            if depth == 0:
                return j
        else:
            j += 1
    raise SqlSplitError(f"unterminated block comment at offset {i}")


def _in_identifier(script: str, i: int) -> bool:
    """``$`` continues an identifier (``a$1``) rather than opening a dollar quote."""
    return i > 0 and (script[i - 1].isalnum() or script[i - 1] == "_")


def _first_non_blank(script: str, start: int, stop: int) -> int:
    j = start
    while j < stop and script[j].isspace():
        j += 1
    return j


def _only_blank_or_comments(rest: str) -> bool:
    try:
        return _strip_comments(rest).strip() == ""
    except SqlSplitError:  # an unterminated block comment is not blank
        return False


def strip_leading_comments(text: str) -> str:
    """``text`` without its leading whitespace and ``--`` / nested ``/* */`` comments.

    Used on statement heads. An unterminated block comment swallows the rest (empty head).
    """
    i = 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if text.startswith("--", i):
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline + 1
        elif text.startswith("/*", i):
            try:
                i = _skip_block_comment(text, i)
            except SqlSplitError:
                return ""
        else:
            return text[i:]


def _strip_comments(text: str) -> str:
    """Remove ``--`` and ``/* */`` comments (not quote-aware; use on statement heads)."""
    out: list[str] = []
    i = 0
    while i < len(text):
        if text.startswith("--", i):
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline + 1
        elif text.startswith("/*", i):
            i = _skip_block_comment(text, i)
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


__all__ = ["SqlSplitError", "Statement", "split_statements", "strip_leading_comments"]
