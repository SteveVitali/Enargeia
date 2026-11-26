"""engine-cjson/1: the exact canonical JSON byte codec (D201 section 4.2).

Parsing (``parse``) takes the original UTF-8 bytes. It rejects a BOM, invalid UTF-8, duplicate
decoded object keys, lone surrogates, non-JSON numbers (NaN/Infinity) and numeric tokens longer
than 4096 characters. Numbers become exact ``JsonNumber`` values: no binary floating point is
ever involved.

Encoding (``encode``) emits the canonical bytes: object keys sorted by Unicode scalar value,
array order kept, no whitespace, strings escaping only quote, backslash and U+0000..U+001F (as
lowercase ``\\u00xx``) with every other character kept as UTF-8, and numbers in the canonical
base-ten form: zero (including negative zero) is ``0``; otherwise an optional minus, the first
significant digit, an optional dot plus the remaining significant digits, then ``e`` and the
base-ten exponent of the first digit (``1200`` -> ``1.2e3``, ``1`` -> ``1e0``). Unicode is never
normalized. Decimal quantities carried as JSON strings stay exactly as written.

Hash verification runs over these bytes before any JSONB storage: a JSONB rendering is not the
preimage (PostgreSQL silently keeps the last duplicate key and reorders keys).

Two bounds keep the codec closed and independent of the caller's stack (ADR-022):

* ``encode`` refuses a number whose canonical token would be longer than ``MAX_NUMERIC_TOKEN``,
  so every output ``encode`` produces parses again and ``canonicalize`` is idempotent wherever it
  succeeds. (A 4096-character input token can canonicalize to up to 4102 characters; D201 section
  4.2 fixes the parse bound at 4096, so the refusal is on the encode side.)
* ``parse`` and ``encode`` both refuse nesting deeper than ``MAX_NESTING_DEPTH`` containers with
  ``reject_nesting_depth``, by an explicit count (``parse`` scans the text before decoding;
  ``encode`` is iterative), never from interpreter recursion.

Both are **implementation limits, not D201 rules** (ADR-023 section 6; DEFERRALS D-REPAIR01B-3):
D201 section 4.2 bounds only the *parse* token length and states no nesting bound, so the
encode-side token refusal and the 128-container bound are this implementation's.

``encode`` refuses, with ``CodecError``, anything it cannot render as parseable canonical bytes:
a ``JsonNumber`` whose fields are not the canonical form (``reject_invalid_number``, ADR-024), an
object whose keys repeat (``reject_duplicate_key``), and a container whose iteration or member
lookup fails (``reject_unsupported_type``). No other exception escapes it for a value built from
the documented ``JsonValue`` types. ``JsonNumber.as_decimal`` refuses an exponent outside what
``Decimal`` can hold with ``reject_decimal_range`` (ADR-024).

A ``JsonNumber`` refuses at construction, with ``reject_numeric_token_limit``, an exponent so large
in magnitude that even its shortest canonical token (``1e`` plus the exponent's digits) would
exceed ``MAX_NUMERIC_TOKEN``. The check compares integers and never converts the exponent to text,
so no token is ever built from it (ADR-025). Every exponent ``parse``, ``from_int`` and
``from_decimal`` produce is far inside that bound.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final, NoReturn

CODEC_ID: Final = "engine-cjson/1"
MAX_NUMERIC_TOKEN: Final = 4096
# Containers (arrays and objects) enclosing the deepest value: ``[]`` is 1, ``[[]]`` is 2. Not a
# D201 rule: an implementation limit, far above the deepest committed design document (19 levels
# at REPAIR01B) and equal to serde_json's default recursion limit (ADR-022, ADR-023; D-FUND02-2
# corpus).
MAX_NESTING_DEPTH: Final = 128
_BOM: Final = b"\xef\xbb\xbf"
_NUMBER_TOKEN: Final = re.compile(r"(-)?(0|[1-9][0-9]*)(?:\.([0-9]+))?(?:[eE]([+-]?[0-9]+))?")
# The only number tokens ``encode`` emits (checked on output, so a mutated value cannot slip by).
_CANONICAL_NUMBER: Final = re.compile(r"0|-?[1-9](?:\.[0-9]*[1-9])?e(?:0|-?[1-9][0-9]*)")
# Exponents at or beyond this magnitude have at least MAX_NUMERIC_TOKEN - 1 decimal digits, so even
# the shortest token ``1e<exponent>`` would exceed MAX_NUMERIC_TOKEN (ADR-025). A parsed token of
# at most MAX_NUMERIC_TOKEN characters always yields a smaller exponent; Decimal's exponents are
# smaller still. Integer comparison only: the exponent is never converted to text to check it.
_EXPONENT_BOUND: Final = 10 ** (MAX_NUMERIC_TOKEN - 2)


class CodecError(ValueError):
    """A value or byte string is outside engine-cjson/1. ``code`` names the rejection."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _reject(code: str, detail: str) -> NoReturn:
    raise CodecError(code, detail)


def _check_exponent(exponent: int) -> None:
    if not -_EXPONENT_BOUND < exponent < _EXPONENT_BOUND:
        _reject(
            "reject_numeric_token_limit",
            f"exponent of about {exponent.bit_length()} bits: its canonical token exceeds "
            f"{MAX_NUMERIC_TOKEN} characters",
        )


@dataclass(frozen=True, slots=True)
class JsonNumber:
    """An exact JSON number in canonical form.

    ``digits`` holds the significant digits with no leading or trailing zero ('' for zero) and
    ``exponent`` the base-ten exponent of the first digit, so equal values are equal objects
    (``1200``, ``1.20e3`` and ``1200.0`` are one value).
    """

    negative: bool
    digits: str
    exponent: int

    def __post_init__(self) -> None:
        # Exact types (ADR-024): a str subclass, a bool exponent or a float would render a token
        # that does not parse (``1e1.5``, ``1eTrue``).
        if type(self.negative) is not bool:
            _reject("reject_invalid_number", f"negative {self.negative!r} is not a bool")
        if type(self.digits) is not str:
            _reject("reject_invalid_number", f"digits {self.digits!r} is not a str")
        if type(self.exponent) is not int:
            _reject("reject_invalid_number", f"exponent {self.exponent!r} is not an int")
        _check_exponent(self.exponent)  # before any repr or token could convert it (ADR-025)
        if self.digits == "":
            if self.negative or self.exponent != 0:
                _reject("reject_invalid_number", "zero is unsigned with exponent 0")
        elif not (
            self.digits.isascii()
            and self.digits.isdigit()
            and self.digits[0] != "0"
            and self.digits[-1] != "0"
        ):
            _reject("reject_invalid_number", f"non-canonical significant digits {self.digits!r}")

    @classmethod
    def from_token(cls, token: str) -> JsonNumber:
        """Parse one exact JSON number token (RFC 8259 grammar, ASCII digits only)."""
        if len(token) > MAX_NUMERIC_TOKEN:
            _reject("reject_numeric_token_limit", f"numeric token of {len(token)} characters")
        match = _NUMBER_TOKEN.fullmatch(token)
        if match is None:
            _reject("reject_invalid_json", f"not a JSON number token: {token[:40]!r}")
        sign, integer, fraction, exponent = match.groups()
        fraction = fraction or ""
        coefficient = (integer + fraction).lstrip("0")
        if not coefficient:
            return ZERO
        stripped = coefficient.rstrip("0")
        exp10 = int(exponent or "0") - len(fraction) + (len(coefficient) - len(stripped))
        return cls(sign == "-", stripped, exp10 + len(stripped) - 1)

    @classmethod
    def from_int(cls, value: int) -> JsonNumber:
        """Exact for any int (Decimal conversion has no decimal-string digit limit)."""
        return cls.from_decimal(Decimal(value))

    @classmethod
    def from_decimal(cls, value: Decimal) -> JsonNumber:
        if not value.is_finite():
            _reject("reject_non_json_number", f"{value} is not a JSON number")
        sign, digit_tuple, exponent = value.as_tuple()
        assert isinstance(exponent, int)
        coefficient = "".join(map(str, digit_tuple)).lstrip("0")
        if not coefficient:
            return ZERO
        stripped = coefficient.rstrip("0")
        exp10 = exponent + (len(coefficient) - len(stripped))
        return cls(bool(sign), stripped, exp10 + len(stripped) - 1)

    def canonical(self) -> str:
        if type(self.exponent) is int:  # again here: a value mutated after construction
            _check_exponent(self.exponent)
        if not self.digits:
            return "0"
        head, rest = self.digits[0], self.digits[1:]
        return f"{'-' if self.negative else ''}{head}{'.' + rest if rest else ''}e{self.exponent}"

    def as_decimal(self) -> Decimal:
        """The exact value as a ``Decimal``. A value whose exponent is outside what ``Decimal``
        can represent (``1e1000000000000000000``) is refused with ``CodecError``
        (``reject_decimal_range``), never ``decimal.InvalidOperation`` (ADR-024)."""
        try:
            value = Decimal(self.canonical())
        except InvalidOperation:
            _reject("reject_decimal_range", f"{self.canonical()[:40]} is outside the Decimal range")
        if not value.is_finite():  # the caller's context does not trap InvalidOperation
            _reject("reject_decimal_range", f"{self.canonical()[:40]} is outside the Decimal range")
        return value


ZERO: Final = JsonNumber(False, "", 0)


# A value ``encode`` accepts. ``parse`` returns the subset with JsonNumber numbers, dict objects
# and list arrays.
type JsonValue = (
    bool
    | int
    | Decimal
    | JsonNumber
    | str
    | Sequence[JsonValue]  # typed covariantly; at run time only list and tuple are arrays
    | Mapping[str, JsonValue]
    | None
)
type Json = bool | JsonNumber | str | list[Json] | dict[str, Json] | None


_SURROGATE: Final = re.compile("[\ud800-\udfff]")


def _check_scalar_text(text: str) -> None:
    found = _SURROGATE.search(text)
    if found is not None:
        _reject("reject_lone_surrogate", f"lone surrogate U+{ord(found.group()):04X}")


def _pairs(pairs: list[tuple[str, Json]]) -> dict[str, Json]:
    obj: dict[str, Json] = {}
    for key, value in pairs:
        if key in obj:
            _reject("reject_duplicate_decoded_key", f"duplicate decoded key {key!r}")
        obj[key] = value
    return obj


def _constant(name: str) -> NoReturn:
    _reject("reject_non_json_number", f"{name} is not a JSON number")


def _walk_strings(value: Json) -> None:
    stack: list[Json] = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            _check_scalar_text(item)
        elif isinstance(item, dict):
            for key, child in item.items():
                _check_scalar_text(key)
                stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)


def parse(data: bytes) -> Json:
    """Strictly parse original UTF-8 JSON bytes into exact values (see the module docstring)."""
    if not isinstance(data, bytes | bytearray | memoryview):
        _reject("reject_not_bytes", "engine-cjson/1 parses original bytes, not decoded text")
    raw = bytes(data)
    if raw.startswith(_BOM):
        _reject("reject_utf8_bom", "input starts with a UTF-8 byte order mark")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        _reject("reject_invalid_utf8", str(exc))
    _check_nesting(text)
    try:
        value: Json = json.loads(
            text,
            object_pairs_hook=_pairs,
            parse_int=JsonNumber.from_token,
            parse_float=JsonNumber.from_token,
            parse_constant=_constant,
        )
    except json.JSONDecodeError as exc:
        _reject("reject_invalid_json", str(exc))
    _walk_strings(value)
    return value


# A JSON string (an unterminated one runs to the end of the text) or one structural bracket.
_STRING_OR_BRACKET: Final = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"?|[\[\]{}]', re.DOTALL)


def _check_nesting(text: str) -> None:
    """Refuse text that opens more than ``MAX_NESTING_DEPTH`` containers at once, before any
    recursive decoding runs (brackets inside strings are not structure)."""
    depth = 0
    for match in _STRING_OR_BRACKET.finditer(text):
        token = match.group()
        if token in "[{":
            depth += 1
            if depth > MAX_NESTING_DEPTH:
                _reject("reject_nesting_depth", f"nesting deeper than {MAX_NESTING_DEPTH}")
        elif token in "]}":
            depth -= 1


_ESCAPES: Final = str.maketrans(
    {'"': '\\"', "\\": "\\\\"} | {chr(c): f"\\u{c:04x}" for c in range(0x20)}
)


def _encode_string(text: str, out: list[str]) -> None:
    text = str.__str__(text)  # an exact str: a subclass cannot override translate
    _check_scalar_text(text)
    out.append('"')
    out.append(text.translate(_ESCAPES))
    out.append('"')


def _number_token(value: JsonNumber) -> str:
    token = JsonNumber.canonical(value)
    if type(token) is not str or _CANONICAL_NUMBER.fullmatch(token) is None:
        _reject("reject_invalid_number", f"{value!r} has no canonical number token")
    if len(token) > MAX_NUMERIC_TOKEN:
        _reject(
            "reject_numeric_token_limit",
            f"canonical numeric token of {len(token)} characters exceeds {MAX_NUMERIC_TOKEN}",
        )
    return token


@dataclass(frozen=True, slots=True)
class _Emit:
    """Literal output queued on the encoder's work stack (keeps it apart from string values)."""

    text: str


def _encode(root: JsonValue, out: list[str]) -> None:
    """Depth-first canonical encoding with an explicit work stack (no recursion), so the result
    and every refusal are the same whatever the caller's stack depth."""
    stack: list[tuple[JsonValue, int] | _Emit] = [(root, 0)]
    while stack:
        item = stack.pop()
        if isinstance(item, _Emit):
            out.append(item.text)
            continue
        value, depth = item
        if value is None:
            out.append("null")
        elif value is True:
            out.append("true")
        elif value is False:
            out.append("false")
        elif isinstance(value, str):
            _encode_string(value, out)
        elif isinstance(value, JsonNumber):
            out.append(_number_token(value))
        elif isinstance(value, int):
            out.append(_number_token(JsonNumber.from_int(value)))
        elif isinstance(value, Decimal):
            out.append(_number_token(JsonNumber.from_decimal(Decimal(value))))
        elif isinstance(value, float):
            _reject("reject_binary_float", "binary floating point is never encoded; use JsonNumber")
        elif isinstance(value, dict | Mapping | list | tuple):
            if depth >= MAX_NESTING_DEPTH:
                _reject("reject_nesting_depth", f"nesting deeper than {MAX_NESTING_DEPTH}")
            try:
                work = _container_work(value, depth + 1)
            except CodecError:
                raise
            except Exception as exc:  # a failing __iter__/__getitem__ (ADR-024)
                _reject(
                    "reject_unsupported_type",
                    f"{type(value).__name__} member access failed: {type(exc).__name__}: {exc}",
                )
            stack.extend(reversed(work))
        else:
            _reject("reject_unsupported_type", f"{type(value).__name__} is not a JSON value")


def _container_work(
    value: Mapping[str, JsonValue] | Sequence[JsonValue], depth: int
) -> list[tuple[JsonValue, int] | _Emit]:
    """The output of one container in order: punctuation as ``_Emit``, members as work items."""
    work: list[tuple[JsonValue, int] | _Emit] = []
    if isinstance(value, dict | Mapping):  # dict first: the ABC check is slow
        members: dict[str, object] = {}  # exact key text -> the key object the mapping yielded
        for key in list(value):
            if not isinstance(key, str):
                _reject("reject_non_string_key", f"object key {key!r} is not a string")
            text_key = str.__str__(key)
            if text_key in members:  # parse would refuse the output (ADR-024)
                _reject("reject_duplicate_key", f"object key {text_key!r} occurs twice")
            _check_scalar_text(text_key)
            members[text_key] = key
        work.append(_Emit("{"))
        for index, text_key in enumerate(sorted(members)):
            text: list[str] = [","] if index else []
            _encode_string(text_key, text)
            text.append(":")
            work.append(_Emit("".join(text)))
            work.append((value[members[text_key]], depth))  # type: ignore[index]
        work.append(_Emit("}"))
    else:
        work.append(_Emit("["))
        for index, member in enumerate(value):
            if index:
                work.append(_Emit(","))
            work.append((member, depth))
        work.append(_Emit("]"))
    return work


def encode(value: JsonValue) -> bytes:
    """The engine-cjson/1 canonical bytes of ``value``."""
    out: list[str] = []
    _encode(value, out)
    return "".join(out).encode("utf-8")


def canonicalize(data: bytes) -> bytes:
    """``encode(parse(data))``: the canonical bytes of original JSON bytes."""
    return encode(parse(data))
