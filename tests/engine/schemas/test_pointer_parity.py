"""The review journey's pointer binding is the codec's JSON pointer: it resolves and refuses
exactly as ``engine.codec.json_pointer`` does, and the unsorted value report holds the sorted
problems. The differential against the former copies is ``tests/engine/codec/test_json_pointer.py``.

See ADR-075 §6, ADR-076 §4 and E1-07-005.
"""

from __future__ import annotations

import json
from typing import Any

from engine.codec import canonical_json as cjson
from engine.codec import json_pointer as j0_pointer
from engine.synthetic.review_journey import source as journey_source

DOCUMENT_TEXT = (
    '{"a/b": {"m~n": [10, {"": null, "x": [true, false]}], "~1": "lit"}, "": 0,'
    ' "arr": [[1, 2], [], "s"], "deep": {"0": {"1": [0]}}}'
)


POINTERS = [
    "",
    "/a~1b",
    "/a~1b/m~0n",
    "/a~1b/m~0n/1/",
    "/a~1b/m~0n/1/x/1",
    "/a~1b/~01",
    "/a~1b/~1",
    "/",
    "/arr/0/1",
    "/arr/1",
    "/arr/2/0",
    "/arr/-",
    "/arr/01",
    "/arr/+1",
    "/arr/3",
    "/arr/1/0",
    "/deep/0/1/0",
    "/deep/00",
    "/missing",
    "/a~1b/m~0n/0/x",
    "a~1b",
    "/a~2b",
]


def _outcome(resolve: Any, error: type[Exception], document: Any, pointer: str) -> object:
    try:
        return ("value", json.dumps(resolve(document, pointer), default=repr))
    except error:
        return ("error",)


def test_the_review_journey_pointer_binding_resolves_as_the_codec_pointer() -> None:
    """The journey binding resolves every pointer (resolving and refused alike) as the codec
    pointer does, over plain and exact parses."""
    plain = json.loads(DOCUMENT_TEXT)
    exact = cjson.parse(DOCUMENT_TEXT.encode())
    for document in (plain, exact):
        for pointer in POINTERS:
            j0 = _outcome(j0_pointer.resolve_pointer, j0_pointer.PointerError, document, pointer)
            sem = _outcome(
                journey_source.resolve_pointer,
                journey_source.JourneyPointerError,
                document,
                pointer,
            )
            assert j0 == sem, pointer
    outcomes = {_outcome(j0_pointer.resolve_pointer, LookupError, plain, p)[0] for p in POINTERS}
    assert outcomes == {"value", "error"}  # the corpus has both resolving and refused pointers


VALUE_PAIRS = [
    ('{"a": 1, "b": [1, 2]}', '{"a": 1, "b": [1, 2]}'),
    ('{"a": 1, "b": 2}', '{"b": 2, "a": 1}'),
    ("[1, 2]", "[2, 1]"),
    ("[1, 2]", "[1, 2, 3]"),
    ("1", "1.0"),
    ("1", "true"),
    ("0", "false"),
    ("null", "false"),
    ('"1"', "1"),
    ('{"a~b/c": [null]}', '{"a~b/c": [0]}'),
    ('{"x": {"y": [1, {"z": "s"}]}}', '{"x": {"y": [1, {"z": "t"}]}}'),
    ("12e-1", "1"),
    ('{"k": []}', '{"k": {}}'),
]


def test_the_unsorted_value_report_holds_the_sorted_problems() -> None:
    differing = 0
    for exact_text, plain_text in VALUE_PAIRS:
        exact = cjson.parse(exact_text.encode())
        plain = json.loads(plain_text)
        j0 = j0_pointer.value_problems(exact, plain)
        sem = sorted(j0_pointer.value_problems(exact, plain, sort=False))
        assert j0 == sem, (exact_text, plain_text)
        differing += bool(j0)
    assert 0 < differing < len(VALUE_PAIRS)
    assert j0_pointer.escape("a~b/c") == "a~0b~1c"  # SEM00F's former escape is the codec's now
