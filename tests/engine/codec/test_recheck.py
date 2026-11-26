"""REPAIR01B recheck corrections for FUND02 (ADR-025).

N-1 (a huge ``JsonNumber`` exponent is a ``CodecError``, never the interpreter's integer-to-text
``ValueError``), N-2 (the output check refuses ``e-0``) and N-4 (the hashing allowlist entries are
selected by the guard's AST reading). The refusal tests fail on the tree at ``cba7c3f1``; the
preservation tests pass there by design. The run ledger records the run. Imports are limited to
names that exist at ``cba7c3f1`` so the fail-before run reaches the assertions.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from engine.codec import canonical_json as cjson
from engine.codec.canonical_json import MAX_NUMERIC_TOKEN, CodecError, JsonNumber
from tests.support.codec_guard import DUMPS_DIGEST_ALLOWLIST
from tests.support.paths import REPO_ROOT

from . import test_review_corrections as review

# --- N-1: an exponent too large for any token is refused at construction ---------------------

_HUGE = [10**5000, -(10**5000)]


@pytest.mark.parametrize("exponent", _HUGE, ids=["plus", "minus"])
def test_a_huge_exponent_is_a_codec_error_through_every_token_path(exponent: int) -> None:
    for path in (
        lambda: cjson.encode(JsonNumber(False, "1", exponent)),
        lambda: cjson.encode([JsonNumber(True, "25", exponent)]),
        lambda: JsonNumber(False, "1", exponent).canonical(),
        lambda: JsonNumber(False, "1", exponent).as_decimal(),
    ):
        with pytest.raises(CodecError) as info:
            path()
        assert info.value.code == "reject_numeric_token_limit"


@pytest.mark.parametrize("exponent", _HUGE, ids=["plus", "minus"])
def test_a_huge_exponent_set_after_construction_is_a_codec_error(exponent: int) -> None:
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", exponent)  # bypasses __post_init__
    for path in (lambda: cjson.encode(value), value.canonical, value.as_decimal):
        with pytest.raises(CodecError) as info:
            path()
        assert info.value.code == "reject_numeric_token_limit"


def test_the_exponent_bound_is_where_the_shortest_token_stops_fitting() -> None:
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
        "1e" + "9" * (MAX_NUMERIC_TOKEN - 2),
        "-1e-" + "9" * (MAX_NUMERIC_TOKEN - 4),
        "0." + "0" * 2000 + "1e-" + "9" * (MAX_NUMERIC_TOKEN - 2006),
    ],
    ids=["largest", "most-negative", "fraction-shifted"],
)
def test_parsed_extreme_exponents_are_unaffected(token: str) -> None:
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
    token = "12e" + "9" * (MAX_NUMERIC_TOKEN - 3)  # canonical "1.2e1000…0" is 4098 characters
    value = cjson.parse(token.encode())
    assert isinstance(value, JsonNumber)
    assert value.exponent == 10 ** (MAX_NUMERIC_TOKEN - 3)
    with pytest.raises(CodecError, match="reject_numeric_token_limit"):
        cjson.encode(value)


def test_from_int_and_from_decimal_exponents_are_unaffected() -> None:
    assert cjson.JsonNumber.from_int(10**5000) == JsonNumber(False, "1", 5000)
    assert cjson.encode(10**5000) == b"1e5000"
    edge = Decimal("1.5e999999999999999999")
    assert cjson.JsonNumber.from_decimal(edge) == JsonNumber(False, "15", 999999999999999999)
    assert cjson.encode(edge) == b"1.5e999999999999999999"


# --- N-2: the output check refuses ``e-0`` --------------------------------------------------


@pytest.mark.parametrize("exponent", ["-0", "-00", "00", "+1"])
def test_a_mutated_non_canonical_exponent_text_is_refused(exponent: str) -> None:
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", exponent)  # renders "1e-0", "1e-00", …
    with pytest.raises(CodecError, match="reject_invalid_number"):
        cjson.encode(value)


def test_canonical_exponents_are_still_emitted() -> None:
    assert cjson.encode([JsonNumber(False, "1", 0), JsonNumber(True, "25", -1)]) == (
        b"[1e0,-2.5e-1]"
    )
    assert cjson.canonicalize(b"[0, -0, 0.5, 120, -1e-10]") == b"[0,0,5e-1,1.2e2,-1e-10]"


# --- N-4: hashing allowlist entries are selected by the guard's AST reading -----------------


def test_hashing_entries_are_selected_by_the_guards_ast_reading() -> None:
    select = getattr(review, "_imports_a_hash_module", None)
    assert select is not None, "the hashing entries are still selected by text"
    for source in (
        "from hashlib import sha256\n",
        "import hashlib as h\n",
        "import hmac\n",
        "from _hashlib import openssl_sha256\n",
    ):
        assert select(source), source
    for source in ("import json\n", "# import hashlib\n", 'TEXT = "import hashlib"\n'):
        assert not select(source), source
    expected = sorted(
        relative
        for relative in DUMPS_DIGEST_ALLOWLIST
        if select((REPO_ROOT / relative).read_text(encoding="utf-8"))
    )
    assert expected == review._HASHING_ENTRIES
