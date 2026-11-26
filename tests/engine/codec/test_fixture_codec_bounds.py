"""The declared fixture codec (fixture-python-json-ascii) hashes only plain JSON: a non-string key
is refused, not coerced to text, and a body nested past ``MAX_NESTING_DEPTH`` is a
``BindingError``, never a ``RecursionError``, however deep the caller's stack is.

See ADR-024 (finding 7).
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

import pytest

from engine.codec.canonical_json import MAX_NESTING_DEPTH
from engine.codec.producer_codecs import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
)
from engine.codec.refs import C202ArtifactRef


@pytest.mark.parametrize(
    ("coerced", "text_keyed"),
    [
        pytest.param({1: "a"}, {"1": "a"}, id="int-key"),
        pytest.param({True: 1}, {"true": 1}, id="bool-key"),
        pytest.param({None: 1}, {"null": 1}, id="null-key"),
    ],
)
def test_a_non_string_key_is_refused_not_coerced(
    coerced: dict[Any, Any], text_keyed: dict[str, Any]
) -> None:
    """The text-keyed object hashes; the same object with a non-string key is refused at any
    position, where stdlib ``json`` would coerce the key to the text form."""
    fixture_python_json_ascii_sha256(text_keyed)
    for value in (coerced, [coerced], {"outer": coerced}):
        with pytest.raises(BindingError, match="is not a string"):
            fixture_python_json_ascii_sha256(value)


def _deep_list(depth: int) -> Any:
    value: Any = []
    for _ in range(depth - 1):
        value = [value]
    return value


def _call_at_depth(frames: int, function: Callable[[], Any]) -> Any:
    if frames <= 0:
        return function()
    return _call_at_depth(frames - 1, function)


def test_an_over_deep_body_is_a_binding_error_not_recursion_error() -> None:
    """A body nested past the bound is refused as "nested deeper" in the codec and through
    ``verify_fixture_identity`` under both subjects; a body at the bound hashes."""
    deep = _deep_list(100_000)
    with pytest.raises(BindingError, match="nested deeper"):
        fixture_python_json_ascii_sha256(deep)
    ref = C202ArtifactRef("a", "1", "K", "1.0.0", "0" * 64)
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, {"artifact": {"id": "a"}, "v": deep})
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, {"entries": deep})  # the whole-body subject
    with pytest.raises(BindingError, match="nested deeper"):
        fixture_python_json_ascii_sha256(_deep_list(MAX_NESTING_DEPTH + 1))
    assert fixture_python_json_ascii_sha256(_deep_list(MAX_NESTING_DEPTH))


@pytest.mark.parametrize("frames", [0, 450, 850, 960])
def test_no_recursion_error_escapes_the_fixture_codec_from_deep_callers(frames: int) -> None:
    """At the bound, from deep callers, the fixture codec hashes or refuses with a
    ``BindingError``; a ``RecursionError`` fails the test."""
    value = _deep_list(MAX_NESTING_DEPTH)
    with contextlib.suppress(BindingError):  # refused near the limit: never a RecursionError
        assert _call_at_depth(frames, lambda: fixture_python_json_ascii_sha256(value))
