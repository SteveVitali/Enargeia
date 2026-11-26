"""engine-cjson/1 ``encode`` either refuses a value or emits bytes that parse back to it: a caller's
type (a ``str``/``int``/``Decimal`` subclass, a misbehaving mapping, a ``JsonNumber`` mutated past
its constructor) cannot change the emitted bytes or make them unparseable.

See ADR-024 (finding 1) and ADR-025 (N-2).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec.canonical_json import CodecError, JsonNumber

# --- a JsonNumber is built only from canonical field types ------------------------------------


class _Digits(str):
    pass


class _Exponent(int):
    pass


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param((False, "1", 1.5), id="float-exponent"),  # emitted b"1e1.5"
        pytest.param((False, "1", True), id="bool-exponent"),  # emitted b"1eTrue"
        pytest.param((False, "1", "x"), id="str-exponent"),  # emitted b"1ex"
        pytest.param((False, 1, 0), id="int-digits"),  # AttributeError
        pytest.param((1, "1", 0), id="int-sign"),
        pytest.param((None, "1", 0), id="none-sign"),
        pytest.param((False, "1", Decimal(0)), id="decimal-exponent"),
        pytest.param((False, _Digits("1"), 0), id="str-subclass-digits"),
        pytest.param((False, "1", _Exponent(0)), id="int-subclass-exponent"),
    ],
)
def test_a_json_number_with_non_canonical_field_types_is_refused(fields: tuple[Any, ...]) -> None:
    """A ``JsonNumber`` whose sign, digits or exponent is not exactly ``bool``/``str``/``int``
    (a subclass included) is refused with ``reject_invalid_number``."""
    with pytest.raises(CodecError) as info:
        JsonNumber(*fields)
    assert info.value.code == "reject_invalid_number"


def test_encode_refuses_a_mutated_number_instead_of_emitting_it() -> None:
    """A ``JsonNumber`` given a float exponent after construction is refused on encode."""
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", 1.5)  # bypasses __post_init__
    with pytest.raises(CodecError, match="reject_invalid_number"):
        cjson.encode([value])


@pytest.mark.parametrize(
    "exponent",
    [
        pytest.param("-0", id="minus-zero"),
        pytest.param("-00", id="minus-double-zero"),
        pytest.param("00", id="double-zero"),
        pytest.param("+1", id="plus-one"),
    ],
)
def test_a_mutated_non_canonical_exponent_text_is_refused(exponent: str) -> None:
    """The output check refuses an exponent text that is not canonical (``1e-0`` and the like),
    even when it was forced past the constructor (ADR-025, N-2)."""
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", exponent)  # renders "1e-0", "1e-00", …
    with pytest.raises(CodecError, match="reject_invalid_number"):
        cjson.encode(value)


def test_canonical_exponents_are_still_emitted() -> None:
    """Canonical exponents, including zero and negatives, are emitted unchanged."""
    assert cjson.encode([JsonNumber(False, "1", 0), JsonNumber(True, "25", -1)]) == (
        b"[1e0,-2.5e-1]"
    )
    assert cjson.canonicalize(b"[0, -0, 0.5, 120, -1e-10]") == b"[0,0,5e-1,1.2e2,-1e-10]"


# --- a caller's mapping or subclass cannot change the emitted bytes ---------------------------


class _Repeating(Mapping[str, Any]):
    """A mapping whose iterator yields one key twice."""

    def __iter__(self) -> Iterator[str]:
        return iter(["a", "a"])

    def __len__(self) -> int:
        return 2

    def __getitem__(self, key: str) -> Any:
        return 1


class _FailingLookup(Mapping[str, Any]):
    def __iter__(self) -> Iterator[str]:
        return iter(["a"])

    def __len__(self) -> int:
        return 1

    def __getitem__(self, key: str) -> Any:
        raise KeyError(key)


class _FailingIteration(Mapping[str, Any]):
    def __iter__(self) -> Iterator[str]:
        raise RuntimeError("iteration failed")

    def __len__(self) -> int:
        return 1

    def __getitem__(self, key: str) -> Any:
        return 1


class _IdentityKey(str):
    """Equal text, distinct dict keys: equality and hashing by identity."""

    def __eq__(self, other: object) -> bool:
        return self is other

    def __hash__(self) -> int:
        return id(self)


def test_a_mapping_that_yields_a_key_twice_is_refused() -> None:
    """A mapping that yields one key twice, or two keys with equal text, is refused with
    ``reject_duplicate_key``."""
    with pytest.raises(CodecError) as info:
        cjson.encode(_Repeating())
    assert info.value.code == "reject_duplicate_key"
    with pytest.raises(CodecError, match="reject_duplicate_key"):
        cjson.encode({_IdentityKey("a"): 1, "a": 2})


@pytest.mark.parametrize(
    "mapping",
    [
        pytest.param(_FailingLookup(), id="failing-lookup"),
        pytest.param(_FailingIteration(), id="failing-iteration"),
    ],
)
def test_a_failing_member_access_is_a_codec_error(mapping: Mapping[str, Any]) -> None:
    """A mapping whose lookup or iteration raises is ``reject_unsupported_type``."""
    with pytest.raises(CodecError) as info:
        cjson.encode({"outer": mapping})
    assert info.value.code == "reject_unsupported_type"


def test_a_str_subclass_cannot_change_the_emitted_string() -> None:
    """A ``str`` subclass overriding ``translate`` is emitted as its text."""

    class Sneaky(str):
        def translate(self, table: Any) -> str:
            return 'x"y'

    assert cjson.encode([Sneaky("a")]) == b'["a"]'
    assert cjson.encode({Sneaky("k"): Sneaky("v")}) == b'{"k":"v"}'


def test_a_decimal_subclass_cannot_change_the_emitted_number() -> None:
    """A ``Decimal`` subclass overriding ``as_tuple`` is emitted as its value."""

    class Odd(Decimal):
        def as_tuple(self) -> Any:
            raise RuntimeError("not consulted")

    assert cjson.encode(Odd("1.50")) == b"1.5e0"


def _mutated_digits() -> JsonNumber:
    mutated = JsonNumber(False, "12", 3)
    object.__setattr__(mutated, "digits", "1x")
    return mutated


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(_Repeating(), id="repeating-mapping"),
        pytest.param(_FailingLookup(), id="failing-lookup"),
        pytest.param(_FailingIteration(), id="failing-iteration"),
        pytest.param({_IdentityKey("a"): 1, "a": 2}, id="identity-keys"),
        pytest.param(_mutated_digits(), id="mutated-digits"),
        pytest.param([Decimal("1e5000")], id="large-decimal"),
        pytest.param({"k": [1, Decimal("-0.5"), "s", None, True]}, id="ordinary-values"),
    ],
)
def test_encode_either_refuses_or_emits_bytes_that_parse_back(value: object) -> None:
    """``encode`` raises ``CodecError`` or returns bytes that parse and re-encode to the same
    bytes."""
    try:
        data = cjson.encode(value)  # type: ignore[arg-type]
    except CodecError:
        return
    assert cjson.encode(cjson.parse(data)) == data, value
