"""engine-cjson/1 parse and encode rules (D201 section 4.2), beyond the source vectors."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec.canonical_json import CodecError, JsonNumber


def canon(text: str) -> str:
    return cjson.canonicalize(text.encode("utf-8")).decode("utf-8")


def rejection(data: bytes) -> str:
    with pytest.raises(CodecError) as info:
        cjson.parse(data)
    return info.value.code


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("0", "0"),
        ("-0", "0"),
        ("0.000", "0"),
        ("-0.0e7", "0"),
        ("1", "1e0"),
        ("-1", "-1e0"),
        ("10", "1e1"),
        ("1200", "1.2e3"),
        ("1.20e3", "1.2e3"),
        ("1200.0", "1.2e3"),
        ("0.00120", "1.2e-3"),
        ("1E+3", "1e3"),
        ("1e-0", "1e0"),
        ("123.456e-7", "1.23456e-5"),
        ("-98765432109876543210.5", "-9.87654321098765432105e19"),
        ("1e99999999999999999999", "1e99999999999999999999"),
        ("12e-99999999999999999999", "1.2e-99999999999999999998"),
    ],
)
def test_numbers_have_one_exact_canonical_form(token: str, expected: str) -> None:
    assert canon(token) == expected
    assert canon(f"[{token}]") == f"[{expected}]"


def test_equal_values_are_one_number_and_no_float_is_involved() -> None:
    a, b, c = cjson.parse(b"[1200,1.20e3,1200.0]")  # type: ignore[misc]
    assert a == b == c == JsonNumber(False, "12", 3)
    # A value binary floating point cannot hold survives exactly.
    exact = "0.1000000000000000000000000000000000000001"
    assert canon(exact) == "1.000000000000000000000000000000000000001e-1"
    assert cjson.parse(exact.encode()) == JsonNumber.from_decimal(Decimal(exact))


def test_numeric_token_bound_counts_the_whole_token() -> None:
    # A 4096-character token parses; its 4102-character canonical form is refused on encode, so
    # canonicalize stays closed (REPAIR01B, ADR-022; the parse bound is D201 section 4.2's).
    assert cjson.parse(("[" + "9" * 4096 + "]").encode()) == [JsonNumber(False, "9" * 4096, 4095)]
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        canon("[" + "9" * 4096 + "]")
    assert rejection(("[" + "9" * 4097 + "]").encode()) == "reject_numeric_token_limit"
    assert rejection(("[-" + "9" * 4096 + "]").encode()) == "reject_numeric_token_limit"
    assert rejection(("[1." + "0" * 4095 + "]").encode()) == "reject_numeric_token_limit"


@pytest.mark.parametrize(
    "text",
    ["01", "1.", ".5", "+1", "1e", "-", "0x10", "1_000", chr(0x0661), chr(0xFF11), "Infinity1"],
)
def test_invalid_number_tokens_reject(text: str) -> None:
    assert rejection(f"[{text}]".encode()) in {"reject_invalid_json", "reject_non_json_number"}


@pytest.mark.parametrize("text", ["NaN", "Infinity", "-Infinity", "[1,NaN]"])
def test_non_json_numbers_reject(text: str) -> None:
    assert rejection(text.encode()) == "reject_non_json_number"


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(1.5, id="float"),
        pytest.param([0.0], id="float-in-array"),
        pytest.param({"a": 1e300}, id="float-in-object"),
    ],
)
def test_encode_refuses_a_binary_float(value: object) -> None:
    """A binary float anywhere in the value is refused, never rendered."""
    with pytest.raises(CodecError) as info:
        cjson.encode(value)  # type: ignore[arg-type]
    assert info.value.code == "reject_binary_float"


@pytest.mark.parametrize("text", ["NaN", "Infinity", "-Infinity", "sNaN"])
def test_encode_refuses_a_nonfinite_decimal(text: str) -> None:
    """A NaN or infinite ``Decimal`` is not a JSON number."""
    with pytest.raises(CodecError) as info:
        cjson.encode(Decimal(text))
    assert info.value.code == "reject_non_json_number"


def test_encode_exact_python_numbers_and_booleans() -> None:
    assert cjson.encode([True, False, None, 0, -0, 1200, Decimal("1.20"), Decimal("-0.00")]) == (
        b"[true,false,null,0,0,1.2e3,1.2e0,0]"
    )
    assert cjson.encode(10**5000) == b"1e5000"
    assert cjson.encode(-(10**4000) - 7) == b"-1." + b"0" * 3999 + b"7e4000"
    # A canonical token longer than MAX_NUMERIC_TOKEN would not parse again (REPAIR01B, ADR-022).
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        cjson.encode(-(10**5000) - 7)


@pytest.mark.parametrize(
    "args",
    [
        pytest.param((False, "10", 1), id="trailing-zero-digits"),
        pytest.param((False, "01", 1), id="leading-zero-digits"),
        pytest.param((True, "", 0), id="negative-zero"),
        pytest.param((False, "", 2), id="zero-with-exponent"),
        pytest.param((False, "x", 0), id="non-digit"),
    ],
)
def test_jsonnumber_rejects_non_canonical_construction(args: tuple[Any, ...]) -> None:
    """A ``JsonNumber`` is built only in canonical form."""
    with pytest.raises(CodecError):
        JsonNumber(*args)


def test_strings_escape_only_quote_backslash_and_c0_controls() -> None:
    line_separator = chr(0x2028)
    value = '"\\/\x00\x1f\x7f' + line_separator + "é😀"
    expected = '"\\"\\\\/\\u0000\\u001f\x7f' + line_separator + 'é😀"'
    assert cjson.encode(value) == expected.encode()
    assert canon('"\\u00e9\\/\\b"') == '"é/\\u0008"'


def test_unicode_is_never_normalized_and_keys_sort_by_scalar_value() -> None:
    composed, decomposed = "é", "é"
    out = cjson.encode({composed: 1, decomposed: 2, "z": 3})
    assert out == '{"é":2e0,"z":3e0,"é":1e0}'.encode()
    # UTF-16 code-unit order would put the astral key first; scalar order does not.
    assert cjson.encode({"\U0001f600": 1, "": 2}) == '{"":2e0,"\U0001f600":1e0}'.encode()


def test_whitespace_and_key_order_are_insignificant_array_order_is_kept() -> None:
    pretty = '{\n  "b" : [3, 2, 1],\r\n\t"a" : {"y": null, "x": true}\n}'
    assert canon(pretty) == '{"a":{"x":true,"y":null},"b":[3e0,2e0,1e0]}'


def test_canonicalize_is_idempotent() -> None:
    text = '{"k":[1.50,-0,"1.50",{"\\u0061":"\\ud83d\\ude00"}]}'
    once = cjson.canonicalize(text.encode())
    assert cjson.canonicalize(once) == once
    assert once == '{"k":[1.5e0,0,"1.50",{"a":"😀"}]}'.encode()


@pytest.mark.parametrize(
    "text",
    [
        '{"a":1,"a":2}',
        '{"a":1,"\\u0061":2}',
        '{"x":{"b":1,"b":1}}',
        '[{"k":0},{"k":0,"k":0}]',
    ],
)
def test_duplicate_decoded_keys_reject(text: str) -> None:
    assert rejection(text.encode()) == "reject_duplicate_decoded_key"


@pytest.mark.parametrize(
    "text",
    ['"\\ud800"', '"\\udfff"', '"\\udc00\\ud800"', '{"\\ud83d":1}', '["ok","a\\ud83dz"]'],
)
def test_lone_surrogates_reject_in_values_and_keys(text: str) -> None:
    assert rejection(text.encode()) == "reject_lone_surrogate"


def test_a_valid_escaped_surrogate_pair_is_one_scalar() -> None:
    assert cjson.parse(b'"\\ud83d\\ude00"') == "\U0001f600"


@pytest.mark.parametrize(
    ("value", "code"),
    [
        pytest.param("\ud800", "reject_lone_surrogate", id="lone-surrogate"),
        pytest.param({"\udfff": 1}, "reject_lone_surrogate", id="lone-surrogate-key"),
        pytest.param({1: "x"}, "reject_non_string_key", id="int-key"),
        pytest.param({b"k": 1}, "reject_non_string_key", id="bytes-key"),
        pytest.param({1, 2}, "reject_unsupported_type", id="set"),
        pytest.param(b"bytes", "reject_unsupported_type", id="bytes"),
    ],
)
def test_encode_refuses_lone_surrogates_non_string_keys_and_foreign_types(
    value: object, code: str
) -> None:
    """A lone surrogate, a non-string key or a foreign type is refused with its code."""
    with pytest.raises(CodecError) as info:
        cjson.encode(value)  # type: ignore[arg-type]
    assert info.value.code == code


@pytest.mark.parametrize(
    "data",
    [b'"\xff"', b'"\xc0\xaf"', b'"\xed\xa0\x80"', b'"\xe2\x82"', b'{"a":"\xf8\x88\x80\x80\x80"}'],
)
def test_invalid_utf8_rejects(data: bytes) -> None:
    assert rejection(data) == "reject_invalid_utf8"


def test_bom_rejects_only_as_a_leading_byte_order_mark() -> None:
    assert rejection(b"\xef\xbb\xbf{}") == "reject_utf8_bom"
    assert cjson.parse('"﻿"'.encode()) == "﻿"
    assert rejection(b" \xef\xbb\xbf{}") == "reject_invalid_json"


def test_parse_takes_original_bytes_not_decoded_text() -> None:
    with pytest.raises(CodecError) as info:
        cjson.parse("{}")  # type: ignore[arg-type]
    assert info.value.code == "reject_not_bytes"


@pytest.mark.parametrize("text", ['{"a":1,}', "[1 2]", '"tab\there"', "{'a':1}", "", "1 2"])
def test_non_json_text_rejects(text: str) -> None:
    assert rejection(text.encode()) == "reject_invalid_json"


def test_excessive_nesting_rejects_cleanly() -> None:
    deep = b"[" * 200_000 + b"]" * 200_000
    assert rejection(deep) in {"reject_nesting_depth", "reject_invalid_json"}
    nested: list[object] = []
    for _ in range(200_000):
        nested = [nested]
    with pytest.raises(CodecError) as info:
        cjson.encode(nested)  # type: ignore[arg-type]
    assert info.value.code == "reject_nesting_depth"


def test_decimal_strings_are_retained_exactly() -> None:
    assert canon('{"quantity":"1.20","n":1.20}') == '{"n":1.2e0,"quantity":"1.20"}'
    assert canon('["000.10","-0","1e3"]') == '["000.10","-0","1e3"]'


def test_canonical_bytes_differ_from_the_stdlib_rendering() -> None:
    value = {"b": 1, "a": "é"}
    assert cjson.encode(value) != json.dumps(value, sort_keys=True).encode()
