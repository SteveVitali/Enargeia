"""engine-cjson/1's two implementation bounds and the number ranges inside them.

* A canonical numeric token is at most ``MAX_NUMERIC_TOKEN`` (4096) characters: ``encode``
  refuses a longer one, so every encode output parses again and ``canonicalize`` is idempotent;
  a ``JsonNumber`` exponent too large for any token is refused where it is built or rendered.
* A value nests at most ``MAX_NESTING_DEPTH`` (128) containers, in parse and in encode, however
  deep the caller's own stack is; no ``RecursionError`` escapes.
* ``as_decimal`` refuses an exponent ``Decimal`` cannot hold.

Both bounds are implementation limits D201 §4.2 does not state (D-REPAIR01B-3). See ADR-022,
ADR-024 (findings 2), ADR-025 (N-1).
"""

from __future__ import annotations

import ast
import decimal
import json
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import conformance
from engine.codec.canonical_json import (
    MAX_NESTING_DEPTH,
    MAX_NUMERIC_TOKEN,
    CodecError,
    JsonNumber,
)
from engine.codec.digests import digest

# --- the numeric token bound is closed under canonicalization -------------------------------


def _sweep_tokens() -> Iterator[str]:
    for length in (4094, 4095, 4096):
        for sign in ("", "-"):
            room = length - len(sign)
            yield sign + "1" + "0" * (room - 2) + "1"  # canonical form is longer
            yield sign + "9" * room
            yield sign + "1" + "0" * (room - 1)  # trailing zeros
            yield sign + "0." + "0" * (room - 3) + "1"  # leading zeros
            yield sign + "0." + "1" * (room - 2)
            yield sign + "1." + "2" * (room - 3) + "3"
            yield sign + "1" * (room - 5) + "e+123"
            yield sign + "1" * (room - 6) + "E-4096"
            yield sign + "1." + "0" * (room - 6) + "1e99"
            yield sign + "0" * 1 + "." + "0" * (room - 4) + "e5"


def test_a_bound_token_whose_canonical_form_is_longer_is_refused_on_encode() -> None:
    """A 4096-character input token whose canonical form is longer parses, and is refused on
    encode and canonicalize rather than emitted as a token parse would refuse."""
    token = "1" + "0" * 4094 + "1"
    assert len(token) == MAX_NUMERIC_TOKEN
    parsed = cjson.parse(f"[{token}]".encode())
    assert parsed == [JsonNumber(False, "1" + "0" * 4094 + "1", 4095)]
    with pytest.raises(CodecError) as info:
        cjson.encode(parsed)
    assert info.value.code == "reject_numeric_token_limit"
    with pytest.raises(CodecError) as info:
        cjson.canonicalize(f"[{token}]".encode())
    assert info.value.code == "reject_numeric_token_limit"


def test_canonicalize_is_idempotent_wherever_it_succeeds_at_the_token_bound() -> None:
    """Over a sweep of token shapes at 4094-4096 characters, canonicalize either refuses with
    the token limit or emits a token within the bound that canonicalizes to itself; the sweep
    crosses the bound in both directions."""
    refused = accepted = 0
    for token in _sweep_tokens():
        assert len(token) in (4094, 4095, 4096), token[:12]
        data = f"[{token}]".encode()
        try:
            once = cjson.canonicalize(data)
        except CodecError as exc:
            assert exc.code == "reject_numeric_token_limit"
            refused += 1
            continue
        accepted += 1
        assert cjson.canonicalize(once) == once
        assert len(once) - 2 <= MAX_NUMERIC_TOKEN
    assert refused and accepted  # the sweep crosses the bound in both directions


def _number_with_canonical_length(length: int) -> JsonNumber:
    digits = "1" * (length - 3)  # "1.<digits-1>e0" has len(digits) + 3 characters
    number = JsonNumber(False, digits, 0)
    assert len(number.canonical()) == length
    return number


def test_a_canonical_token_at_the_bound_round_trips() -> None:
    """A number whose canonical token has exactly ``MAX_NUMERIC_TOKEN`` characters encodes and
    parses back to itself."""
    number = _number_with_canonical_length(MAX_NUMERIC_TOKEN)
    assert cjson.parse(cjson.encode([number])) == [number]


@pytest.mark.parametrize(
    "form",
    [
        pytest.param(lambda number: number, id="json-number"),
        pytest.param(lambda number: number.as_decimal(), id="decimal"),
        pytest.param(lambda number: int("1" * (MAX_NUMERIC_TOKEN - 1)), id="int"),
    ],
)
def test_encode_refuses_a_canonical_token_one_over_the_bound(
    form: Callable[[JsonNumber], Any],
) -> None:
    """A value whose canonical token has ``MAX_NUMERIC_TOKEN + 1`` characters is refused with
    ``reject_numeric_token_limit``, whether given as a ``JsonNumber``, a ``Decimal`` or an
    ``int``."""
    number = _number_with_canonical_length(MAX_NUMERIC_TOKEN + 1)
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        cjson.encode([form(number)])


def test_the_bounds_keep_every_codec_vector_passing(d201_contracts: Any) -> None:
    """The D201 codec vectors still pass with both bounds in place."""
    assert isinstance(d201_contracts, dict)
    assert conformance.codec_vector_problems(d201_contracts["x-codec-vectors"]) == []


# --- an exponent too large for any token is refused (ADR-025, N-1) ---------------------------

_HUGE = [pytest.param(10**5000, id="plus"), pytest.param(-(10**5000), id="minus")]


@pytest.mark.parametrize("exponent", _HUGE)
@pytest.mark.parametrize(
    "path",
    [
        pytest.param(lambda e: cjson.encode(JsonNumber(False, "1", e)), id="encode"),
        pytest.param(lambda e: cjson.encode([JsonNumber(True, "25", e)]), id="encode-in-array"),
        pytest.param(lambda e: JsonNumber(False, "1", e).canonical(), id="canonical"),
        pytest.param(lambda e: JsonNumber(False, "1", e).as_decimal(), id="as-decimal"),
    ],
)
def test_a_huge_exponent_is_a_codec_error_through_every_token_path(
    path: Callable[[int], Any], exponent: int
) -> None:
    """A huge ``JsonNumber`` exponent is a ``CodecError`` (``reject_numeric_token_limit``),
    never the interpreter's integer-to-text ``ValueError``."""
    with pytest.raises(CodecError) as info:
        path(exponent)
    assert info.value.code == "reject_numeric_token_limit"


@pytest.mark.parametrize("exponent", _HUGE)
@pytest.mark.parametrize(
    "path",
    [
        pytest.param(lambda value: cjson.encode(value), id="encode"),
        pytest.param(lambda value: value.canonical(), id="canonical"),
        pytest.param(lambda value: value.as_decimal(), id="as-decimal"),
    ],
)
def test_a_huge_exponent_set_after_construction_is_a_codec_error(
    path: Callable[[JsonNumber], Any], exponent: int
) -> None:
    """An exponent forced past ``__post_init__`` is still refused when the number is rendered."""
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", exponent)  # bypasses __post_init__
    with pytest.raises(CodecError) as info:
        path(value)
    assert info.value.code == "reject_numeric_token_limit"


def test_the_exponent_bound_is_where_the_shortest_token_stops_fitting() -> None:
    """The largest accepted exponent is the one whose shortest token ("1e" + digits) has exactly
    ``MAX_NUMERIC_TOKEN`` characters; one more is refused at construction either way, and a
    signed token too long to fit is refused on encode."""
    largest = 10 ** (MAX_NUMERIC_TOKEN - 2) - 1  # "1e" + 4094 nines: exactly the token limit
    data = cjson.encode(JsonNumber(False, "1", largest))
    assert len(data) == MAX_NUMERIC_TOKEN
    assert cjson.parse(data) == JsonNumber(False, "1", largest)
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        JsonNumber(False, "1", largest + 1)
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        JsonNumber(False, "1", -(largest + 1))
    # Inside the bound but too long once signed: the encode-side check still refuses it.
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        cjson.encode(JsonNumber(True, "1", -largest))


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("1e" + "9" * (MAX_NUMERIC_TOKEN - 2), id="largest"),
        pytest.param("-1e-" + "9" * (MAX_NUMERIC_TOKEN - 4), id="most-negative"),
        pytest.param(
            "0." + "0" * 2000 + "1e-" + "9" * (MAX_NUMERIC_TOKEN - 2006), id="fraction-shifted"
        ),
    ],
)
def test_parsed_extreme_exponents_are_unaffected(token: str) -> None:
    """A parsed token with an extreme exponent encodes to its canonical form when that fits the
    bound, and is refused by the encode-side length check otherwise."""
    assert len(token) <= MAX_NUMERIC_TOKEN
    value = cjson.parse(token.encode())
    assert isinstance(value, JsonNumber)
    canonical = cjson.JsonNumber.from_token(token).canonical()
    if len(canonical) <= MAX_NUMERIC_TOKEN:
        assert cjson.encode(value).decode() == canonical
        assert cjson.canonicalize(cjson.encode(value)) == cjson.encode(value)
    else:  # refused by the encode-side length check, exactly as before ADR-025
        with pytest.raises(CodecError, match="reject_numeric_token_limit"):
            cjson.encode(value)


def test_parse_still_refuses_only_at_encode_for_a_long_canonical_token() -> None:
    """A token that parses but whose canonical form exceeds the bound is refused on encode."""
    token = "12e" + "9" * (MAX_NUMERIC_TOKEN - 3)  # canonical "1.2e1000…0" is 4098 characters
    value = cjson.parse(token.encode())
    assert isinstance(value, JsonNumber)
    assert value.exponent == 10 ** (MAX_NUMERIC_TOKEN - 3)
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        cjson.encode(value)


def test_from_int_and_from_decimal_exponents_are_unaffected() -> None:
    """``from_int`` and ``from_decimal`` keep large exponents that fit the token bound."""
    assert cjson.JsonNumber.from_int(10**5000) == JsonNumber(False, "1", 5000)
    assert cjson.encode(10**5000) == b"1e5000"
    edge = Decimal("1.5e999999999999999999")
    assert cjson.JsonNumber.from_decimal(edge) == JsonNumber(False, "15", 999999999999999999)
    assert cjson.encode(edge) == b"1.5e999999999999999999"


# --- as_decimal refuses an exponent Decimal cannot hold (ADR-024, finding 2) -----------------


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(b"1e1000000000000000000", id="exponent-1e18"),
        pytest.param(b"12345e999999999999999998", id="adjusted-exponent-over-range"),
    ],
)
def test_as_decimal_outside_the_decimal_range_is_a_codec_error(token: bytes) -> None:
    """``as_decimal`` raises ``reject_decimal_range`` outside the ``Decimal`` range, also when
    the caller's context does not trap ``InvalidOperation`` (no NaN slips through)."""
    number = cjson.parse(token)
    assert isinstance(number, JsonNumber)
    with pytest.raises(CodecError) as info:
        number.as_decimal()
    assert info.value.code == "reject_decimal_range"
    with decimal.localcontext() as context:
        context.traps[decimal.InvalidOperation] = False  # a NaN must not slip through either
        with pytest.raises(CodecError, match="reject_decimal_range"):
            number.as_decimal()


def test_as_decimal_at_the_edge_of_the_range_is_exact() -> None:
    """At the edge of the ``Decimal`` range the value is exact."""
    number = cjson.parse(b"1.5e999999999999999999")
    assert isinstance(number, JsonNumber)
    assert number.as_decimal() == Decimal("1.5e999999999999999999")


# --- one declared, stack-independent nesting bound -------------------------------------------


def _nested(depth: int, leaf: Any = None) -> Any:
    value: Any = leaf
    for level in range(depth):
        value = [value] if level % 2 else {"k": value}
    return value


def _call_at_depth(frames: int, function: Callable[[], Any]) -> Any:
    if frames <= 0:
        return function()
    return _call_at_depth(frames - 1, function)


_FRAMES = [0, 450, 600]


@pytest.mark.parametrize("frames", _FRAMES)
def test_a_value_at_the_bound_parses_encodes_and_digests_from_deep_callers(frames: int) -> None:
    """A value nested exactly ``MAX_NESTING_DEPTH`` deep parses, encodes and digests, however
    many frames the caller already uses."""
    value = _nested(MAX_NESTING_DEPTH, JsonNumber(False, "1", 0))
    data = json.dumps(_nested(MAX_NESTING_DEPTH, 1), separators=(",", ":")).encode()
    assert _call_at_depth(frames, lambda: cjson.parse(data)) == value
    encoded = _call_at_depth(frames, lambda: cjson.encode(value))
    assert encoded == cjson.canonicalize(data)
    subject = {"artifact": {}, "v": _nested(MAX_NESTING_DEPTH - 1, 1)}  # itself at the bound
    assert _call_at_depth(frames, lambda: digest("logical-artifact/1", subject)).hex


@pytest.mark.parametrize("frames", _FRAMES)
@pytest.mark.parametrize(
    "too_deep",
    [
        pytest.param(_nested(MAX_NESTING_DEPTH + 1), id="one-container-more"),
        pytest.param(_nested(MAX_NESTING_DEPTH, []), id="empty-array-leaf"),
        pytest.param(_nested(MAX_NESTING_DEPTH, {}), id="empty-object-leaf"),
    ],
)
def test_one_level_more_is_refused_by_both_with_reject_nesting_depth(
    too_deep: Any, frames: int
) -> None:
    """One container past the bound is refused by parse and by encode with
    ``reject_nesting_depth``, from any caller depth."""
    data = json.dumps(too_deep).encode()
    with pytest.raises(CodecError) as info:
        _call_at_depth(frames, lambda: cjson.parse(data))
    assert info.value.code == "reject_nesting_depth"
    with pytest.raises(CodecError) as info:
        _call_at_depth(frames, lambda: cjson.encode(too_deep))
    assert info.value.code == "reject_nesting_depth"


def test_brackets_at_the_bound_or_inside_strings_parse() -> None:
    """Exactly ``MAX_NESTING_DEPTH`` empty arrays parse, and brackets inside a string are not
    containers."""
    assert cjson.parse(b"[" * MAX_NESTING_DEPTH + b"]" * MAX_NESTING_DEPTH)
    assert cjson.parse(b'["' + b"[" * 500 + b'"]') == ["[" * 500]  # brackets in strings


def test_no_recursion_error_escapes_parse_or_encode() -> None:
    """Far over-deep input and a cyclic value are ``reject_nesting_depth``, never a
    ``RecursionError``."""
    deep = 20_000
    with pytest.raises(CodecError, match="reject_nesting_depth"):
        cjson.parse(b"[" * deep + b"]" * deep)
    cyclic: list[Any] = []
    cyclic.append(cyclic)
    with pytest.raises(CodecError, match="reject_nesting_depth"):
        cjson.encode(cyclic)


def test_the_codec_maps_no_recursion_error() -> None:
    """The bound is declared, not a caught ``RecursionError``: the codec module never names
    ``RecursionError`` in code (an AST check, so a comment or docstring does not count)."""
    tree = ast.parse(Path(cjson.__file__).read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    named = [
        node.lineno
        for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and node.id == "RecursionError")
        or (isinstance(node, ast.Attribute) and node.attr == "RecursionError")
        or (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and "RecursionError" in node.value
            and id(node) not in docstrings
        )
    ]
    assert named == []
    assert any(isinstance(node, ast.ExceptHandler) for node in ast.walk(tree))  # the walk sees code
