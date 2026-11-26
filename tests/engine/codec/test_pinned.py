"""The one pinned-document loader (``engine.codec.pinned``): the SHA-256 of the exact bytes is
checked before any parse, a mismatch is a ``PinnedSourceError`` (a ``ValueError``) with the former
``conformance.load_source`` message, and a strict-parse failure stays the codec's ``CodecError``
(ADR-075 §2)."""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace
from typing import Any

import pytest

from engine.codec import (
    CodecError,
    JsonNumber,
    PinnedJson,
    PinnedSourceError,
    load_pinned_json,
    load_pinned_views,
    require_pinned_bytes,
    sha256_problems,
)
from engine.codec import pinned as pinned_module

DATA = b'{"a": [1, 2.5, "x"], "b": null}'
PIN = hashlib.sha256(DATA).hexdigest()
OTHER = hashlib.sha256(b"other").hexdigest()


def test_a_matching_pin_loads_the_exact_and_the_plain_view() -> None:
    exact = load_pinned_json(DATA, PIN, "doc.json")
    assert type(exact) is dict and type(exact["a"][1]) is JsonNumber
    views = load_pinned_views(DATA, PIN, "doc.json")
    assert type(views) is PinnedJson
    assert views.exact == exact and views.plain == json.loads(DATA)
    assert require_pinned_bytes(DATA, PIN, "doc.json") is DATA
    assert sha256_problems(DATA, PIN, "doc.json") == []


def test_a_mismatch_keeps_the_former_message_and_is_a_value_error() -> None:
    expected = f"doc.json: sha256 {PIN} != pinned {OTHER}"
    for load in (load_pinned_json, load_pinned_views, require_pinned_bytes):
        with pytest.raises(PinnedSourceError) as refused:
            load(DATA, OTHER, "doc.json")
        assert isinstance(refused.value, ValueError) and str(refused.value) == expected
        assert (refused.value.name, refused.value.actual, refused.value.expected) == (
            "doc.json",
            PIN,
            OTHER,
        )
    assert sha256_problems(DATA, OTHER, "doc.json") == [expected]


@pytest.mark.parametrize(
    "data",
    [
        b'{"a": 1, "a": 2}',  # duplicate key: stdlib json would keep the last silently
        b'\xef\xbb\xbf{"a": 1}',  # BOM
        b'{"a": NaN}',  # non-JSON number
        b'{"a": "\\ud800"}',  # lone surrogate
        b"not json",  # stdlib json would raise its own JSONDecodeError first
    ],
)
def test_a_strict_parse_failure_stays_a_codec_error_and_no_plain_view_is_read(
    data: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Decisive for the order (ADR-076 §1): the stdlib parser of ``pinned`` is a spy, so reading
    the plain view before (or without) the strict parse fails here even where stdlib ``json``
    would accept the bytes (the duplicate key) or raise a ``ValueError`` of its own."""
    plain_reads: list[object] = []

    def spy(document: object, *args: Any, **kwargs: Any) -> Any:
        plain_reads.append(document)
        return json.loads(document, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(pinned_module, "json", SimpleNamespace(loads=spy))
    pin = hashlib.sha256(data).hexdigest()
    for load in (load_pinned_json, load_pinned_views):
        with pytest.raises(CodecError):
            load(data, pin, "crafted.json")
    assert plain_reads == []
    load_pinned_views(DATA, PIN, "doc.json")  # the spy does see the plain read of good bytes
    assert plain_reads == [DATA]


def test_the_pin_is_checked_before_any_parse() -> None:
    """Bytes that do not parse at all still fail on the pin first."""
    with pytest.raises(PinnedSourceError):
        load_pinned_views(b"not json", PIN, "doc.json")


class _Decoding(bytes):
    """Hashes as the pinned bytes (its buffer is ``DATA``) but decodes to another document."""

    def decode(self, *args: Any, **kwargs: Any) -> str:
        return '{"forged": true}'


class _CopyingArray(bytearray):
    """A ``bytearray`` subclass whose copy (``bytes(...)``) is another document."""

    def __bytes__(self) -> bytes:
        return b'{"forged": true}'


NOT_EXACT_BYTES = {
    "bytes subclass with its own decode": lambda: _Decoding(DATA),
    "bytearray subclass with its own copy": lambda: _CopyingArray(DATA),
    "memoryview": lambda: memoryview(DATA),
    "str": lambda: DATA.decode(),
}


@pytest.mark.parametrize("kind", sorted(NOT_EXACT_BYTES))
def test_only_exact_bytes_are_hashed_or_parsed(kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-076 §2: a subclass of ``bytes`` or ``bytearray``, a view or text is refused before
    any hash, so the hash, the strict parse and the stdlib view always read one immutable
    object."""
    data = NOT_EXACT_BYTES[kind]()
    if kind != "str":
        assert hashlib.sha256(data).hexdigest() == PIN  # it would pass the pin check
    hashed: list[object] = []

    def spy(value: object) -> Any:
        hashed.append(value)
        return hashlib.sha256(value)  # type: ignore[arg-type]

    monkeypatch.setattr(pinned_module, "hashlib", SimpleNamespace(sha256=spy))
    for load in (load_pinned_json, load_pinned_views, require_pinned_bytes):
        with pytest.raises(TypeError, match="exactly bytes or bytearray"):
            load(data, PIN, "doc.json")
    assert hashed == []


def test_both_views_come_from_the_one_accepted_bytes_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[object] = []
    real_parse = pinned_module.canonical_json.parse

    def strict(document: bytes) -> Any:
        seen.append(document)
        return real_parse(document)

    def plain(document: object) -> Any:
        seen.append(document)
        return json.loads(document)  # type: ignore[arg-type]

    monkeypatch.setattr(pinned_module.canonical_json, "parse", strict)
    monkeypatch.setattr(pinned_module, "json", SimpleNamespace(loads=plain))
    views = load_pinned_views(DATA, PIN, "doc.json")
    assert len(seen) == 2 and all(item is DATA for item in seen)
    assert views.plain == json.loads(DATA)


def test_a_bytearray_loads_as_its_bytes_through_one_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-076 §2: an exact ``bytearray`` gives the result of the equal ``bytes``, read from one
    immutable copy taken before the hash; changing the array afterwards changes nothing."""
    array = bytearray(DATA)
    assert load_pinned_json(array, PIN, "doc.json") == load_pinned_json(DATA, PIN, "doc.json")
    snapshot = require_pinned_bytes(array, PIN, "doc.json")
    assert type(snapshot) is bytes and snapshot == DATA
    with pytest.raises(PinnedSourceError):
        load_pinned_views(bytearray(b"[1]"), PIN, "doc.json")

    seen: list[object] = []
    real_parse = pinned_module.canonical_json.parse
    real_hash = hashlib.sha256

    def hashed(value: Any) -> Any:
        seen.append(value)
        return real_hash(value)

    def strict(document: bytes) -> Any:
        seen.append(document)
        return real_parse(document)

    def plain(document: object) -> Any:
        seen.append(document)
        return json.loads(document)  # type: ignore[arg-type]

    monkeypatch.setattr(pinned_module, "hashlib", SimpleNamespace(sha256=hashed))
    monkeypatch.setattr(pinned_module.canonical_json, "parse", strict)
    monkeypatch.setattr(pinned_module, "json", SimpleNamespace(loads=plain))
    views = load_pinned_views(array, PIN, "doc.json")
    assert len(seen) == 3 and type(seen[0]) is bytes and all(item is seen[0] for item in seen)
    expected = load_pinned_views(DATA, PIN, "doc.json")
    array[:] = b'{"b": 2}'  # mutated after the call
    assert views == expected and views.plain == json.loads(DATA)
