"""REPAIR01B second-audit corrections for FUND02 (ADR-024).

Findings 1 (encode output always parses), 2 (``as_decimal`` range), 4 (the ownership guard's
newly caught shapes), 6 (a missing envelope member) and 7 (fixture-codec key and depth bounds).
Every test below fails on the tree at ``c7d52700``, except the finding-6 test, which kills the
P6 mutant instead; the run ledger records both runs. Imports are limited to names that exist at
``c7d52700`` so the fail-before run reaches the assertions.
"""

from __future__ import annotations

import contextlib
import copy
import decimal
from collections.abc import Callable, Iterator, Mapping
from decimal import Decimal
from typing import Any

import pytest

from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import MAX_NESTING_DEPTH, CodecError, JsonNumber
from engine.foundation.fund02.producers import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
)
from engine.foundation.fund02.refs import C202ArtifactRef
from tests.support.codec_guard import codec_violations
from tests.support.paths import REPO_ROOT

# --- finding 1: every encode output parses again --------------------------------------------


@pytest.mark.parametrize(
    "fields",
    [
        (False, "1", 1.5),  # emitted b"1e1.5"
        (False, "1", True),  # emitted b"1eTrue"
        (False, "1", "x"),  # emitted b"1ex"
        (False, 1, 0),  # AttributeError
        (1, "1", 0),  # an int sign
        (None, "1", 0),
        (False, "1", Decimal(0)),
    ],
)
def test_a_json_number_with_non_canonical_field_types_is_refused(fields: tuple[Any, ...]) -> None:
    with pytest.raises(CodecError) as info:
        JsonNumber(*fields)
    assert info.value.code == "reject_invalid_number"


def test_a_str_subclass_or_int_subclass_field_is_refused() -> None:
    class Digits(str):
        pass

    class Exponent(int):
        pass

    for fields in ((False, Digits("1"), 0), (False, "1", Exponent(0))):
        with pytest.raises(CodecError, match="reject_invalid_number"):
            JsonNumber(*fields)


def test_encode_refuses_a_mutated_number_instead_of_emitting_it() -> None:
    value = JsonNumber(False, "1", 0)
    object.__setattr__(value, "exponent", 1.5)  # bypasses __post_init__
    with pytest.raises(CodecError, match="reject_invalid_number"):
        cjson.encode([value])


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
    with pytest.raises(CodecError) as info:
        cjson.encode(_Repeating())
    assert info.value.code == "reject_duplicate_key"
    with pytest.raises(CodecError, match="reject_duplicate_key"):
        cjson.encode({_IdentityKey("a"): 1, "a": 2})


@pytest.mark.parametrize("mapping", [_FailingLookup(), _FailingIteration()])
def test_a_failing_member_access_is_a_codec_error(mapping: Mapping[str, Any]) -> None:
    with pytest.raises(CodecError) as info:
        cjson.encode({"outer": mapping})
    assert info.value.code == "reject_unsupported_type"


def test_a_str_subclass_cannot_change_the_emitted_string() -> None:
    class Sneaky(str):
        def translate(self, table: Any) -> str:
            return 'x"y'

    assert cjson.encode([Sneaky("a")]) == b'["a"]'
    assert cjson.encode({Sneaky("k"): Sneaky("v")}) == b'{"k":"v"}'


def test_a_decimal_subclass_cannot_change_the_emitted_number() -> None:
    class Odd(Decimal):
        def as_tuple(self) -> Any:
            raise RuntimeError("not consulted")

    assert cjson.encode(Odd("1.50")) == b"1.5e0"


def _adversarial() -> list[object]:
    mutated = JsonNumber(False, "12", 3)
    object.__setattr__(mutated, "digits", "1x")
    return [
        _Repeating(),
        _FailingLookup(),
        _FailingIteration(),
        {_IdentityKey("a"): 1, "a": 2},
        mutated,
        [Decimal("1e5000")],
        {"k": [1, Decimal("-0.5"), "s", None, True]},
    ]


def test_encode_either_refuses_or_emits_bytes_that_parse_back() -> None:
    for value in _adversarial():
        try:
            data = cjson.encode(value)  # type: ignore[arg-type]
        except CodecError:
            continue
        assert cjson.encode(cjson.parse(data)) == data, value


# --- finding 2: as_decimal refuses an exponent Decimal cannot hold ---------------------------


@pytest.mark.parametrize("token", [b"1e1000000000000000000", b"12345e999999999999999998"])
def test_as_decimal_outside_the_decimal_range_is_a_codec_error(token: bytes) -> None:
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
    number = cjson.parse(b"1.5e999999999999999999")
    assert isinstance(number, JsonNumber)
    assert number.as_decimal() == Decimal("1.5e999999999999999999")


# --- finding 4: guard shapes the c7d52700 guard missed ---------------------------------------

SECOND_AUDIT_SHAPES = {
    # any sorted dumps: it can be hashed in another module
    "sorted dumps hashed in another module": (
        "import json\n"
        "def canonical(x):\n"
        '    return json.dumps(x, sort_keys=True, separators=(",", ":"))'
    ),
    "getattr(json, 'dumps') bound to a name": (
        'import hashlib, json\nd = getattr(json, "dumps")\n'
        "def h(x):\n    return hashlib.sha256(d(x, sort_keys=True).encode()).hexdigest()"
    ),
    "getattr(json, 'dumps') called directly": (
        "import hashlib, json\n"
        "def h(x):\n"
        '    return hashlib.sha256(getattr(json, "du" + "mps")(x, sort_keys=True).encode())'
    ),
    "json.encoder.JSONEncoder(sort_keys=True)": (
        "import hashlib, json\n"
        "def h(x):\n"
        "    text = json.encoder.JSONEncoder(sort_keys=True).encode(x)\n"
        "    return hashlib.sha256(text.encode()).hexdigest()"
    ),
    "JSONEncoder from json.encoder": (
        "import hashlib\nfrom json.encoder import JSONEncoder as E\n"
        "def h(x):\n    return hashlib.sha256(E(sort_keys=True).encode(x).encode())"
    ),
    "hand-sorted dumps plus hashlib": (
        "import hashlib, json\n"
        "def h(x):\n"
        "    return hashlib.sha256(json.dumps(dict(sorted(x.items()))).encode()).hexdigest()"
    ),
    "hand-sorted items plus hashlib, no dumps": (
        "import hashlib\n"
        "def h(x):\n"
        "    items = sorted(x.items())\n"
        "    return hashlib.sha256(repr(items).encode()).hexdigest()"
    ),
    "sys.modules['hashlib'] with plain dumps": (
        'import json, sys\nh = sys.modules["hashlib"]\n'
        "def f(x):\n    return h.sha256(json.dumps(x).encode()).hexdigest()"
    ),
    "sys.modules.get('hashlib') used inline": (
        "import json, sys\n"
        "def f(x):\n"
        '    return sys.modules.get("hashlib").sha256(json.dumps(x).encode()).hexdigest()'
    ),
    "from sys import modules": (
        'import json\nfrom sys import modules\nh = modules["hash" + "lib"]\n'
        "def f(x):\n    return h.sha256(json.dumps(x).encode()).hexdigest()"
    ),
    "_hashlib with plain dumps": (
        "import _hashlib, json\n"
        "def f(x):\n    return _hashlib.openssl_sha256(json.dumps(x).encode()).hexdigest()"
    ),
    "hmac.digest with plain dumps": (
        "import hmac, json\n"
        'def f(key, x):\n    return hmac.digest(key, json.dumps(x).encode(), "sha256")'
    ),
    "from hmac import digest": (
        "import json\nfrom hmac import digest\n"
        'def f(key, x):\n    return digest(key, json.dumps(x).encode(), "sha256")'
    ),
    "json through sys.modules": (
        'import hashlib, sys\nj = sys.modules["json"]\n'
        "def f(x):\n    return hashlib.sha256(j.dumps(x).encode()).hexdigest()"
    ),
}


@pytest.mark.parametrize("shape", sorted(SECOND_AUDIT_SHAPES))
def test_the_guard_flags_the_shapes_the_second_audit_found(shape: str) -> None:
    assert codec_violations(SECOND_AUDIT_SHAPES[shape], "engine/x/second_codec.py"), shape


def test_unsorted_rendering_and_plain_hashing_stay_allowed() -> None:
    consumers = [
        "import json\ndef render(x):\n    return json.dumps(x, indent=2)",
        "import hashlib\ndef h(data):\n    return hashlib.sha256(data).hexdigest()",
        "import hashlib\ndef h(x):\n    return [hashlib.sha256(v).hexdigest() for k, v in "
        "sorted(x.items())]",  # sorted items as a loop iterator, not a serialization
        "import sys\nv = sys.modules['os']",
    ]
    for source in consumers:
        assert codec_violations(source, "engine/x/consumer.py") == [], source


# The installer JSON digests (and one unhashed sorted rendering) the c7d52700 census missed;
# each is now flagged without its reviewed entry.
NEW_ENTRIES = (
    "engine/foundation/fund01_2/definition.py",
    "engine/foundation/fund01_2/manifest.py",
    "engine/foundation/fund02_1/artifacts.py",
    "engine/foundation/fund02_1/installer.py",
)


@pytest.mark.parametrize("relative", NEW_ENTRIES)
def test_the_newly_caught_installer_sites_need_their_reviewed_entry(relative: str) -> None:
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    assert codec_violations(text, relative) == []  # the current tree passes
    assert codec_violations(text, "engine/x/copy.py"), relative  # only by its entry


def test_a_new_sorted_dumps_site_in_the_non_hashing_entry_fails_the_guard() -> None:
    relative = "engine/foundation/fund02_1/installer.py"
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    added = "\n\ndef added(value: object) -> str:\n    return json.dumps(value, sort_keys=True)\n"
    assert codec_violations(text, relative) == []
    assert codec_violations(text + added, relative)
    hashing = "\n\nimport hashlib\n\nX = hashlib.sha256(json.dumps([]).encode())\n"
    assert codec_violations(text + hashing, relative)  # hashing now pins every site


# --- finding 6: a missing envelope member is refused even when the subject re-hashes ---------


@pytest.mark.parametrize("name", ["id", "version", "kind", "schema_version"])
def test_a_body_missing_an_envelope_member_is_refused(c202_contracts: Any, name: str) -> None:
    record = copy.deepcopy(c202_contracts["x_review_journey"]["artifacts"][0]["instance"])
    envelope = {key: record["artifact"][key] for key in ("id", "version", "kind", "schema_version")}
    del record["artifact"][name]
    del record["artifact"]["digest"]
    # Re-hash the C202 subject (the body minus /artifact/digest) so only the member check stands.
    rehashed = fixture_python_json_ascii_sha256(record)
    record["artifact"]["digest"] = rehashed
    ref = C202ArtifactRef(**envelope, digest=rehashed)
    with pytest.raises(BindingError, match=f"/artifact/{name}"):
        verify_fixture_identity(ref, record)


# --- finding 7: fixture-codec non-string keys and depth ---------------------------------------


@pytest.mark.parametrize(
    ("coerced", "text_keyed"),
    [({1: "a"}, {"1": "a"}), ({True: 1}, {"true": 1}), ({None: 1}, {"null": 1})],
)
def test_a_non_string_key_is_refused_not_coerced(
    coerced: dict[Any, Any], text_keyed: dict[str, Any]
) -> None:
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
    value = _deep_list(MAX_NESTING_DEPTH)
    with contextlib.suppress(BindingError):  # refused near the limit: never a RecursionError
        assert _call_at_depth(frames, lambda: fixture_python_json_ascii_sha256(value))
