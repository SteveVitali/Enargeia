"""Pinned JSON documents: check the exact bytes against their SHA-256 pin, then parse them.

A pinned document is a committed design or contract file whose bytes are fixed by a SHA-256 pin.
The bytes are hashed before anything parses them, and nothing is re-serialized first. Then the
document is parsed strictly by engine-cjson/1 (``canonical_json.parse``: exact numbers, duplicate
keys, BOM, lone surrogates and non-JSON numbers refused). ``load_pinned_views`` also keeps the
stdlib ``json`` view of the same bytes, the view a plain consumer (and the declared fixture codec)
reads.

The caller reads the bytes; this module opens no file. The input must be exactly ``bytes``
(``TypeError`` otherwise, before anything hashes it): an immutable object whose own ``decode``
and buffer cannot differ, so the hash, the strict parse and the stdlib view all read the same
bytes. A ``bytes`` subclass could hash as the pinned bytes and hand stdlib ``json`` another text
through its ``decode``; a ``bytearray`` could change between the reads; stdlib ``json`` refuses a
``memoryview``. A wrong digest raises ``PinnedSourceError``; a strict-parse failure raises the
codec's own ``CodecError`` unchanged.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from . import canonical_json
from .canonical_json import Json


class PinnedSourceError(ValueError):
    """The bytes of a pinned document do not hash to its pinned SHA-256.

    The message is ``"<name>: sha256 <actual> != pinned <expected>"``.
    """

    def __init__(self, name: str, actual: str, expected: str) -> None:
        super().__init__(f"{name}: sha256 {actual} != pinned {expected}")
        self.name = name
        self.actual = actual
        self.expected = expected


@dataclass(frozen=True, slots=True)
class PinnedJson:
    """Both views of one pinned document: ``exact`` (engine-cjson/1, numbers are exact
    ``JsonNumber`` values) and ``plain`` (stdlib ``json`` of the same bytes)."""

    exact: Json
    plain: Any


def sha256_problems(data: bytes, sha256: str, name: str) -> list[str]:
    """The pin check: empty when ``data`` hashes to ``sha256``, else the one mismatch message."""
    actual = hashlib.sha256(data).hexdigest()
    if actual != sha256:
        return [str(PinnedSourceError(name, actual, sha256))]
    return []


def require_pinned_bytes(data: bytes, sha256: str, name: str) -> bytes:
    """``data`` itself, after the type check (exactly ``bytes``, ``TypeError`` otherwise) and the
    pin check (``PinnedSourceError`` on a mismatch)."""
    if type(data) is not bytes:
        raise TypeError(f"{name}: a pinned document is exactly bytes, not {type(data).__name__}")
    if sha256_problems(data, sha256, name):
        raise PinnedSourceError(name, hashlib.sha256(data).hexdigest(), sha256)
    return data


def load_pinned_json(data: bytes, sha256: str, name: str) -> Json:
    """The engine-cjson/1 value of a pinned document, after the pin check."""
    return canonical_json.parse(require_pinned_bytes(data, sha256, name))


def load_pinned_views(data: bytes, sha256: str, name: str) -> PinnedJson:
    """Both views of a pinned document: the pin check, the strict parse, then stdlib ``json``.

    The stdlib view is read only after the strict parse succeeds, so it never sees a duplicate
    key, a BOM, a lone surrogate or a non-JSON number. Both views read the one exact ``bytes``
    object the pin check accepted."""
    exact = load_pinned_json(data, sha256, name)
    return PinnedJson(exact, json.loads(data))
