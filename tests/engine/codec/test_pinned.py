"""The one pinned-document loader (``engine.codec.pinned``): the SHA-256 of the exact bytes is
checked before any parse, a mismatch is a ``PinnedSourceError`` (a ``ValueError``) with the former
``conformance.load_source`` message, and a strict-parse failure stays the codec's ``CodecError``
(ADR-075 §2)."""

from __future__ import annotations

import hashlib
import json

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
    ],
)
def test_a_strict_parse_failure_stays_a_codec_error_and_no_plain_view_is_read(data: bytes) -> None:
    pin = hashlib.sha256(data).hexdigest()
    for load in (load_pinned_json, load_pinned_views):
        with pytest.raises(CodecError):
            load(data, pin, "crafted.json")


def test_the_pin_is_checked_before_any_parse() -> None:
    """Bytes that do not parse at all still fail on the pin first."""
    with pytest.raises(PinnedSourceError):
        load_pinned_views(b"not json", PIN, "doc.json")
