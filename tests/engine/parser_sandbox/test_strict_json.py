"""Strict bounded JSON: the structural pre-scan, then the codec's strict parse; nothing is
coerced (AC6, G3-SEC-08)."""

from __future__ import annotations

import pytest

from engine.codec import JsonNumber
from engine.parser_sandbox import JsonRefused, ParseLimits, bounded_json

LIMITS = ParseLimits.effective(body_bytes=1024 * 1024)


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("body", "code"),
    [
        pytest.param(b'{"id": 1, "id": 2}', "reject_duplicate_decoded_key", id="duplicate-key"),
        pytest.param(b'{"\\u0069d": 1, "id": 2}', "reject_duplicate_decoded_key",
                     id="escaped-duplicate-key"),
        pytest.param(b"[" * 33 + b"]" * 33, "depth_exceeded", id="depth-33"),
        pytest.param(b'{"a":' * 33 + b"1" + b"}" * 33, "depth_exceeded", id="object-depth-33"),
        pytest.param(b'"' + b"x" * 65537 + b'"', "string_too_long", id="string-over-64kib"),
        pytest.param(b'{"' + b"k" * 65537 + b'": 1}', "string_too_long", id="long-member-name"),
        pytest.param(b'{"a": "\xc3\x28"}', "reject_invalid_utf8", id="invalid-utf8"),
        pytest.param(b'\xef\xbb\xbf{}', "reject_utf8_bom", id="bom"),
        pytest.param(b"NaN", "reject_non_json_number", id="nan"),
        pytest.param(b'{"a": 01}', "reject_invalid_json", id="leading-zero-number"),
        pytest.param(b'{"a": "\\ud800"}', "reject_lone_surrogate", id="lone-surrogate"),
        pytest.param(b"{'a': 1}", "reject_invalid_json", id="single-quotes"),
    ],
)  # fmt: skip
def test_malformed_or_unbounded_json_is_rejected(body: bytes, code: str) -> None:
    """Duplicate keys (also after escape decoding), nesting past 32, strings past 64 KiB,
    invalid UTF-8, a BOM, NaN, leading-zero numbers and lone surrogates are refused."""
    with pytest.raises(JsonRefused) as refused:
        bounded_json(body, LIMITS)
    assert refused.value.code == code


def test_the_body_bound_is_the_plans() -> None:
    """A body over the plan's bound is refused before any scan; a zero bound disables parsing."""
    with pytest.raises(JsonRefused) as refused:
        bounded_json(b"[1, 2, 3]", ParseLimits.effective(body_bytes=4))
    assert refused.value.code == "body_too_large"
    with pytest.raises(JsonRefused) as disabled:
        bounded_json(b"[]", ParseLimits.effective(body_bytes=0))
    assert disabled.value.code == "operation_disabled"


@pytest.mark.threat("G3-SEC-08")
def test_strict_json_preserves_leading_zeros_null_and_exact_numbers() -> None:
    """Positive control: depth 32 and a 64 KiB string are accepted; leading-zero strings stay
    strings, null stays null and numbers stay exact."""
    nested = b"[" * 32 + b"]" * 32
    assert bounded_json(nested, LIMITS) is not None
    body = b'{"ward": "007", "closed": null, "area": 12.50, "note": "' + b"n" * 65536 + b'"}'
    value = bounded_json(body, LIMITS)
    assert isinstance(value, dict)
    assert (value["ward"], value["closed"]) == ("007", None)
    assert isinstance(value["area"], JsonNumber) and str(value["area"]) != "12.5000001"
    assert len(str(value["note"])) == 65536


def test_brackets_inside_strings_do_not_count_as_depth() -> None:
    """The pre-scan skips string contents, escaped quotes included."""
    body = b'{"a": "' + b"[[[[" * 20 + b'\\"' + b"{{{{" * 20 + b'"}'
    assert bounded_json(body, LIMITS) == {"a": "[[[[" * 20 + '"' + "{{{{" * 20}


def test_the_limits_never_exceed_the_g3_ceilings() -> None:
    """Requested depth or string bounds above the G3 values are cut to 32 and 64 KiB."""
    limits = ParseLimits.effective(body_bytes=2**40, depth=99, string_bytes=2**30)
    assert (limits.depth, limits.string_bytes, limits.body_bytes) == (32, 65536, 32 * 2**20)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"body_bytes": 10**12}, id="body"),
        pytest.param({"depth": 10_000}, id="depth"),
        pytest.param({"string_bytes": 2**30}, id="string"),
    ],
)
def test_parse_limits_above_the_g3_ceilings_cannot_be_built_or_used(
    changes: dict[str, int],
) -> None:
    """``ParseLimits`` refuses a value above its G3 ceiling at construction, and
    ``bounded_json`` re-checks one rewritten afterwards."""
    values = {"body_bytes": 1024, "depth": 32, "string_bytes": 65536}
    with pytest.raises(JsonRefused):
        ParseLimits(**{**values, **changes})
    limits = ParseLimits(**values)
    ((name, value),) = changes.items()
    object.__setattr__(limits, name, value)
    with pytest.raises(JsonRefused) as refused:
        bounded_json(b"[]", limits)
    assert refused.value.code == "invalid_limits"
