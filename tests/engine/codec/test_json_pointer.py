"""The one RFC 6901 pointer and typed comparison (``engine.codec.json_pointer``) and its copies.

Four copies existed before the codec owned them: ``data00j0/pointer.py`` (also used by data00f0),
``data00f1/sources.py``, ``sem00f/source.py`` and the inline token unescapes of the workbench
catalog, the SEM00F journey, the schema registry and the validator. The frozen block below is a
deliberate independent oracle: each former implementation verbatim at ``de745922`` (only renamed
so the three can live side by side). The differential tests drive every consumer's current path
and its former copy over the union of the former copies' test cases and require equal results,
equal exception type and equal message (ADR-075). The behaviour tests pin each behaviour of the
former copies directly: escapes, leading zeros, float refusal, ``key_order``, ``unordered`` and
the report order. One result changes on purpose (ADR-109): an array index outside RFC 6901's
ASCII grammar, which every former copy accepted (a non-ASCII decimal digit) or let escape as a
bare ``ValueError`` (a digit ``int()`` refuses), is now a ``PointerError`` in the consumer's class
(``MALFORMED_INDEX_POINTERS``).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import Any

import pytest

from engine import codec
from engine.codec import (
    Json,
    JsonNumber,
    PointerError,
    escape,
    parse,
    resolve_pointer,
    typed_problems,
    unescape,
    value_problems,
)
from engine.synthetic.corpus import sources as corpus_sources
from engine.synthetic.review_journey import source as journey_source

# --- frozen oracle: the former copies, verbatim at de745922 (renamed only) -------------------

# --- data00j0/pointer.py (also data00f0's) ---


class _J0PointerError(LookupError):
    """An RFC 6901 pointer names no node."""


def _j0_escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _j0_resolve_pointer(document: Any, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped; array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise _J0PointerError(f"{pointer!r} is not a JSON pointer")
    node: Any = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise _J0PointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise _J0PointerError(f"{pointer!r}: {token!r} is not an array index")
            if int(token) >= len(node):
                raise _J0PointerError(f"{pointer!r}: index {token} out of range")
            node = node[int(token)]
        else:
            raise _J0PointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


def _j0_value_problems(
    exact: Json, plain: object, at: str = "", *, key_order: bool = True
) -> list[str]:
    """Every difference between ``exact`` and ``plain``: value, JSON type, object key order,
    array order and length, null. A plain number must be an exact ``int`` (never a float or a
    bool); an empty list means the two are the same JSON value written the same way. With
    ``key_order=False`` object members are compared as a set (JSON object equality); array
    order, types, numbers and nulls stay exact."""
    problems: list[str] = []
    stack: list[tuple[Json, object, str]] = [(exact, plain, at)]
    while stack:
        a, b, here = stack.pop()
        where = here or "/"
        if isinstance(a, JsonNumber):
            if type(b) is not int or a.as_decimal() != b:
                problems.append(f"{where}: number {a.canonical()} is not exact int {b!r}")
        elif a is None or isinstance(a, bool | str):
            if type(a) is not type(b) or a != b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif isinstance(a, list):
            if not isinstance(b, list) or len(a) != len(b):
                problems.append(f"{where}: array shape differs")
                continue
            stack.extend((x, y, f"{here}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        else:
            if not isinstance(b, dict) or (list(a) != list(b) if key_order else set(a) != set(b)):
                problems.append(f"{where}: object keys or key order differ")
                continue
            stack.extend((a[k], b[k], f"{here}/{_j0_escape(k)}") for k in a)
    return sorted(problems)


# --- data00f1/sources.py ---


class _F1PointerError(LookupError):
    """An RFC 6901 pointer names no node."""


def _f1_escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _f1_resolve_pointer(document: Any, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped; array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise _F1PointerError(f"{pointer!r} is not a JSON pointer")
    node: Any = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise _F1PointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise _F1PointerError(f"{pointer!r}: {token!r} is not an array index")
            if int(token) >= len(node):
                raise _F1PointerError(f"{pointer!r}: index {token} out of range")
            node = node[int(token)]
        else:
            raise _F1PointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


def _f1_typed_problems(
    expected: Any, actual: object, *, unordered: frozenset[str] = frozenset()
) -> list[str]:
    """Every difference between two JSON values: value, exact JSON type (``True`` is not ``1``,
    a number is an exact ``int`` or ``JsonNumber`` of equal value, never a float or bool), object
    member order (except for the objects at exactly the ``unordered`` pointers, whose member sets
    only are compared; their descendants stay strict), array order and length, null. Either side
    may be an exact FUND02 value or a plain ``json`` value. Empty: the same value.

    A plain ``float`` is refused on purpose, even an exactly representable one such as ``0.5``
    (ADR-032): the stdlib view is the subject the declared fixture codec hashes, and a float there
    is a binary approximation whose text the codec re-renders, so no selected or compared body may
    carry one. Exact non-integers stay comparable as FUND02 ``JsonNumber`` values."""
    problems: list[str] = []
    stack: list[tuple[object, object, str]] = [(expected, actual, "")]
    while stack:
        a, b, at = stack.pop()
        where = at or "/"
        number_a, number_b = _f1_number(a), _f1_number(b)
        if number_a is not None or number_b is not None:
            if number_a is None or number_b is None or number_a != number_b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif a is None or type(a) in (bool, str):
            if type(a) is not type(b) or a != b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif type(a) is list:
            if type(b) is not list or len(a) != len(b):
                problems.append(f"{where}: array shape differs")
                continue
            stack.extend((x, y, f"{at}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        elif type(a) is dict:
            ordered = at not in unordered
            if type(b) is not dict or (list(a) != list(b) if ordered else set(a) != set(b)):
                problems.append(f"{where}: object members or member order differ")
                continue
            stack.extend((a[k], b[k], f"{at}/{_f1_escape(k)}") for k in a)
        else:
            problems.append(f"{where}: {type(a).__name__} is not a JSON value")
    return sorted(problems)


def _f1_number(value: object) -> int | Decimal | None:
    """The exact value of an ``int`` or a ``JsonNumber`` (``None`` for anything else, so a
    ``bool`` or a ``float`` is never a number here)."""
    if type(value) is int:
        return value
    if type(value) is JsonNumber:
        return value.as_decimal()
    return None


# --- sem00f/source.py ---


def _sem_typed_value_problems(exact: Json, view: object, path: str = "") -> list[str]:
    """Differences between the exact view and the stdlib view (value, type, order, null).

    A number must be an exact ``int`` in the stdlib view: a ``float`` would make the declared
    fixture codec hash a rounded value, so it is refused rather than trusted.
    """
    problems: list[str] = []
    stack: list[tuple[Json, object, str]] = [(exact, view, path)]
    while stack:
        a, b, at = stack.pop()
        if isinstance(a, JsonNumber):
            if type(b) is not int or a.as_decimal() != b:
                problems.append(f"{at or '/'}: number {a.canonical()} is not exact int {b!r}")
        elif isinstance(a, bool) or a is None or isinstance(a, str):
            if type(a) is not type(b) or a != b:
                problems.append(f"{at or '/'}: {a!r} != {b!r}")
        elif isinstance(a, list):
            if not isinstance(b, list) or len(a) != len(b):
                problems.append(f"{at or '/'}: array shape differs")
                continue
            stack.extend((x, y, f"{at}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        else:
            if not isinstance(b, dict) or list(a) != list(b):
                problems.append(f"{at or '/'}: object keys or key order differ")
                continue
            stack.extend((a[k], b[k], f"{at}/{_sem_escape(k)}") for k in a)
    return problems


def _sem_escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


class _SemPointerError(LookupError):
    """An RFC 6901 pointer names no node (a missing fixture node)."""


def _sem_resolve_pointer(document: object, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped, array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise _SemPointerError(f"{pointer!r} is not a JSON pointer")
    node: object = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise _SemPointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise _SemPointerError(f"{pointer!r}: {token!r} is not an array index")
            index = int(token)
            if index >= len(node):
                raise _SemPointerError(f"{pointer!r}: index {index} out of range")
            node = node[index]
        else:
            raise _SemPointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


SUPERSCRIPT_TWO = chr(0xB2)  # str.isdigit() is true, int() refuses it
ARABIC_ZERO = chr(0x660)  # ARABIC-INDIC DIGIT ZERO: isdigit() and int() accept it
ARABIC_THREE = chr(0x663)

# --- the union of the former copies' test cases --------------------------------------------

DOCUMENT_TEXT = (
    '{"a/b": {"m~n": [10, {"": null, "x": [true, false]}], "~1": "lit"}, "": 0,'
    ' "arr": [[1, 2], [], "s"], "deep": {"0": {"1": [0]}}, "~1": "tilde-one", "/": "slash",'
    ' "a": [10, 11]}'
)
POINTERS = [
    # data00j0 test_e1_repairs (the SEM00F differential) and test_strictness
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
    "/~01",
    "/~1",
    "/a/1",
    "/a/01",
    "/a/-1",
    "/a/2",
    "a",
    "/a/1/x",
    # data00f1 test_second_audit (leading zeros and signs)
    "/arr/0/00",
    "/arr/0/-1",
    "/arr/0/1.0",
    # sem00f test_source
    "/a~1b/m~0n/01",
    "/a~1b/m~0n/2",
    "/zz",
    # a digit the index parser itself refuses (int() raised in every former copy)
    "/arr/" + SUPERSCRIPT_TWO,
    # a non-ASCII decimal digit every former copy accepted as an index
    "/arr/" + ARABIC_ZERO,
]
# The intended change of ADR-109 (finding F-042): these pointers are refused as not an array
# index, in the class each consumer's callers catch; every other pointer is unchanged.
MALFORMED_INDEX_POINTERS = frozenset({"/arr/" + SUPERSCRIPT_TWO, "/arr/" + ARABIC_ZERO})
LEADING_ZERO_TOKENS = ("01", "00", "-1", "+1", "1.0")
VALUE_PAIRS = [
    # data00j0 test_e1_repairs, test_strictness; sem00f test_source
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
    ("true", "1"),
    ('{"a": 1}', '{"a": 1.0}'),
    ('{"a": true}', '{"a": 1}'),
    ('{"a": null}', '{"a": "null"}'),
    ('{"a": [1, 2]}', '{"a": [1]}'),
    ('{"a": "x"}', '{"a": ["x"]}'),
    ('{"a": 1, "b": [1, 2]}', '{"b": [1, 2], "a": 1}'),
    ('{"a": 1, "b": [1, 2]}', '{"a": 1, "b": [1, 2], "c": 3}'),
    ('{"a": 1, "b": [1, 2]}', '{"a": 1}'),
    ('{"a": 1, "b": [1, 2]}', '{"a": 1, "b": [2, 1]}'),
    ('{"a": 1, "b": [1, 2]}', '{"a": 2, "b": [1, 2]}'),
    ('{"z": [1, {"y": 2, "x": 3}], "w": "v"}', '{"w": "u", "z": [1, {"x": 3, "y": 2}]}'),
]
HALF = parse(b"0.5")
TYPED_PAIRS: list[tuple[Any, Any]] = [
    # data00f1 test_adverse, test_review (strict both ways, float refusal)
    (True, 1),
    (1, True),
    (None, "null"),
    ("1", 1),
    (0, False),
    (1, 1.0),
    (True, 1.0),
    ({"a": [1, None, True]}, {"a": [1, None, True]}),
    (HALF, HALF),
    (HALF, 0.5),
    (0.5, HALF),
    (0.5, 0.5),
    (parse(b"12e-1"), parse(b"1.2")),
    (parse(b"100"), 100),
    ({"b": 1, "a": {"d": 1, "c": 2}}, {"a": {"c": 2, "d": 1}, "b": 1}),
    ({"a~b/c": [1, (2,)]}, {"a~b/c": [1, (2,)]}),
    ([1, 2], (1, 2)),
    ({"k": []}, {"k": {}}),
]
UNORDERED = (frozenset(), frozenset({""}), frozenset({"/a"}), frozenset({"", "/a"}))
TOKENS = ("", "a", "~", "/", "~0", "~1", "~01", "~10", "~2", "a~1b~0c", "~~11//", "~0~1~")


def _documents() -> list[Any]:
    return [json.loads(DOCUMENT_TEXT), parse(DOCUMENT_TEXT.encode())]


def _outcome(
    resolve: Callable[[Any, str], Any], document: Any, pointer: str
) -> tuple[str, object, str]:
    """``("value", node identity, "")`` or ``("raise", exception class, message)``."""
    try:
        return ("value", id(resolve(document, pointer)), "")
    except Exception as exc:
        return ("raise", type(exc), str(exc))


# Each consumer's current resolution path, the exception class its callers catch, and the former
# copy it replaced (with that copy's own class).
RESOLVERS = [
    pytest.param(
        resolve_pointer, PointerError, _j0_resolve_pointer, _J0PointerError, id="data00j0"
    ),
    pytest.param(
        corpus_sources.resolve_pointer,
        corpus_sources.CorpusPointerError,
        _f1_resolve_pointer,
        _F1PointerError,
        id="data00f1",
    ),
    pytest.param(
        journey_source.resolve_pointer,
        journey_source.JourneyPointerError,
        _sem_resolve_pointer,
        _SemPointerError,
        id="sem00f",
    ),
]


@pytest.mark.parametrize(("current", "caught", "former", "former_error"), RESOLVERS)
def test_each_consumer_resolves_every_pointer_as_its_former_copy(
    current: Callable[[Any, str], Any],
    caught: type[Exception],
    former: Callable[[Any, str], Any],
    former_error: type[Exception],
) -> None:
    """Differential: the same node (by identity), or the same exception kind and message, where
    a former ``PointerError`` becomes the class the consumer's callers catch; a malformed index
    (``MALFORMED_INDEX_POINTERS``) is now refused in that class (ADR-109)."""
    refused = changed = 0
    for document in _documents():
        for pointer in POINTERS:
            now, before = _outcome(current, document, pointer), _outcome(former, document, pointer)
            if pointer in MALFORMED_INDEX_POINTERS:
                changed += 1
                assert before[1] is not former_error, pointer  # accepted, or a bare ValueError
                assert now[:2] == ("raise", caught) and "is not an array index" in now[2], pointer
            elif before[0] == "raise" and before[1] is former_error:
                refused += 1
                assert now == ("raise", caught, before[2]), pointer
            else:
                assert now == before, pointer
    assert refused  # the corpus has refused pointers as well as resolving ones
    assert changed == 2 * len(MALFORMED_INDEX_POINTERS)


@pytest.mark.parametrize(("current", "caught", "former", "former_error"), RESOLVERS)
def test_each_consumer_keeps_its_pointer_error_class(
    current: Callable[[Any, str], Any],
    caught: type[Exception],
    former: Callable[[Any, str], Any],
    former_error: type[Exception],
) -> None:
    """The class a consumer's ``except`` clauses name is what it raises; each is the codec's
    ``PointerError`` or a subclass, and still a ``LookupError`` as every former class was."""
    assert issubclass(caught, PointerError) and issubclass(caught, LookupError)
    assert issubclass(former_error, LookupError)
    with pytest.raises(caught) as raised:
        current({"a": 1}, "/b")
    assert type(raised.value) is caught


def test_the_former_data00j0_class_is_the_codec_class() -> None:
    """data00j0's pointer module moved into the codec, so its class is the codec's own (one
    object), and the contract cases' callers catch exactly it."""
    from engine.schemas import documents as sources
    from engine.schemas import registry
    from engine.synthetic.contract_cases import conformance

    assert registry.PointerError is sources.PointerError is conformance.PointerError is PointerError
    assert codec.PointerError is PointerError


@pytest.mark.parametrize("key_order", [True, False])
def test_data00j0_value_comparison_equals_its_former_copy(key_order: bool) -> None:
    for exact_text, plain_text in VALUE_PAIRS:
        exact, plain = parse(exact_text.encode()), json.loads(plain_text)
        assert value_problems(exact, plain, key_order=key_order) == _j0_value_problems(
            exact, plain, key_order=key_order
        ), (exact_text, plain_text)


def test_sem00f_value_comparison_equals_its_former_copy_in_order() -> None:
    """SEM00F reports the first five problems in walk order, so the order is compared too."""
    differing = 0
    for exact_text, plain_text in VALUE_PAIRS:
        exact, plain = parse(exact_text.encode()), json.loads(plain_text)
        now = value_problems(exact, plain, sort=False)
        assert now == _sem_typed_value_problems(exact, plain), (exact_text, plain_text)
        differing += bool(now)
    assert 0 < differing < len(VALUE_PAIRS)


def _result(call: Callable[[], object]) -> tuple[str, object, str]:
    try:
        return ("value", call(), "")
    except Exception as exc:
        return ("raise", type(exc), str(exc))


def test_value_comparison_fails_as_its_former_copies_on_a_non_json_value() -> None:
    """Outside its contract (an exact side that is not a JSON value) the comparison fails the
    same way as before: same exception type and message."""
    for exact, plain in (((1,), [1]), (1, 1), (1.5, 1.5)):
        assert _result(lambda e=exact, p=plain: value_problems(e, p)) == _result(
            lambda e=exact, p=plain: _j0_value_problems(e, p)
        )
        assert _result(lambda e=exact, p=plain: value_problems(e, p, sort=False)) == _result(
            lambda e=exact, p=plain: _sem_typed_value_problems(e, p)
        )


def test_data00f1_typed_comparison_equals_its_former_copy() -> None:
    plain_pairs = [(json.loads(a), json.loads(b)) for a, b in VALUE_PAIRS]
    exact_pairs = [(parse(a.encode()), json.loads(b)) for a, b in VALUE_PAIRS]
    differing = 0
    for expected, actual in [*TYPED_PAIRS, *plain_pairs, *exact_pairs]:
        for unordered in UNORDERED:
            now = typed_problems(expected, actual, unordered=unordered)
            assert now == _f1_typed_problems(expected, actual, unordered=unordered), (
                expected,
                actual,
                unordered,
            )
            differing += bool(now)
    assert differing


def test_the_token_grammar_equals_every_former_copy() -> None:
    """``escape``/``unescape`` equal the three former ``escape`` functions and the inline
    ``.replace("~1", "/").replace("~0", "~")`` of the catalog, journey, registry and validator."""
    for token in TOKENS:
        assert escape(token) == _j0_escape(token) == _f1_escape(token) == _sem_escape(token)
        assert unescape(token) == token.replace("~1", "/").replace("~0", "~")
        assert unescape(escape(token)) == token


# --- behaviours of the former copies, pinned on the owner ----------------------------------


def test_escapes_unescape_tilde_one_before_tilde_zero() -> None:
    document = {"~1": "tilde-one", "/": "slash", "a/b": {"m~n": 7}}
    assert resolve_pointer(document, "/~01") == "tilde-one"  # ~0 then 1, never ~1 -> "/"
    assert resolve_pointer(document, "/~1") == "slash"
    assert resolve_pointer(document, "/a~1b/m~0n") == 7
    assert escape("a~b/c") == "a~0b~1c"
    with pytest.raises(PointerError):
        resolve_pointer(document, "/~2")  # not an escape: a literal member name, absent here


@pytest.mark.parametrize("token", LEADING_ZERO_TOKENS)
def test_an_array_index_has_no_sign_dot_or_leading_zero(token: str) -> None:
    assert resolve_pointer([1, 2], "/0") == 1 and resolve_pointer([1, 2], "/1") == 2
    with pytest.raises(PointerError, match="is not an array index"):
        resolve_pointer([1, 2], f"/{token}")


def test_pointer_shapes_and_the_raised_class() -> None:
    document = {"": 1, "a": [10, {"x": "s"}]}
    assert resolve_pointer(document, "") is document
    assert resolve_pointer(document, "/") == 1
    for pointer, message in (
        ("a", "is not a JSON pointer"),
        ("/zz", "no member"),
        ("/a/2", "index 2 out of range"),
        ("/a/1/x/y", "under a scalar"),
    ):
        with pytest.raises(PointerError, match=message):
            resolve_pointer(document, pointer)

    class OwnError(PointerError):
        pass

    with pytest.raises(OwnError):
        resolve_pointer(document, "/zz", error=OwnError)


def test_a_non_ascii_digit_index_is_refused_unlike_the_former_copies() -> None:
    """Every former copy accepted a Unicode decimal digit as an index (``str.isdigit``), and the
    former SEM00F copy printed an out-of-range one as its integer value. The codec refuses both as
    not an array index (RFC 6901 allows ASCII digits only; ADR-109, which supersedes the accepted
    reading of ADR-075 here)."""
    for digit in (ARABIC_ZERO, ARABIC_THREE):
        with pytest.raises(PointerError, match="is not an array index"):
            resolve_pointer([7], "/" + digit)
    assert _sem_resolve_pointer([7], "/" + ARABIC_ZERO) == 7  # the former oracle, unchanged
    with pytest.raises(_SemPointerError, match="index 3 out of range"):
        _sem_resolve_pointer([7], "/" + ARABIC_THREE)


def test_value_problems_refuses_floats_and_bools_as_numbers() -> None:
    assert value_problems(parse(b"1"), 1.0) and value_problems(parse(b"1"), True)
    assert value_problems(parse(b"true"), 1) and value_problems(parse(b"null"), False)
    assert value_problems(parse(b'"1"'), 1)
    assert value_problems(parse(b"12e-1"), 1)
    assert value_problems(parse(b"1.0"), 1) == []  # an exact int of equal value


def test_value_problems_key_order_and_sort() -> None:
    exact = parse(b'{"a": 1, "b": [1, 2]}')
    assert value_problems(exact, {"b": [1, 2], "a": 1}, key_order=False) == []
    assert value_problems(exact, {"b": [1, 2], "a": 1}) == ["/: object keys or key order differ"]
    assert value_problems(exact, {"a": 1, "b": [2, 1]}, key_order=False)  # arrays stay ordered
    walked = value_problems(parse(b'{"a": 1, "z": 2}'), {"a": 0, "z": 0}, sort=False)
    assert walked == sorted(walked, reverse=True) != sorted(walked)


def test_typed_problems_refuses_floats_and_relaxes_only_unordered_pointers() -> None:
    assert typed_problems(HALF, HALF) == []
    for expected, actual in ((HALF, 0.5), (0.5, HALF), (0.5, 0.5), (1, 1.0), (True, 1)):
        assert typed_problems(expected, actual), (expected, actual)
    nested = {"a": {"x": 1, "y": {"q": 1, "p": 2}}}
    swapped = {"a": {"y": {"p": 2, "q": 1}, "x": 1}}
    assert typed_problems(nested, swapped, unordered=frozenset({"/a"})) == [
        "/a/y: object members or member order differ"
    ]
    assert typed_problems(nested, swapped, unordered=frozenset({"/a", "/a/y"})) == []
    assert typed_problems({"t": (1,)}, {"t": (1,)}) == ["/t: tuple is not a JSON value"]


def test_the_comparisons_take_exact_values_from_the_codec() -> None:
    """Exact numbers compare by value, never through a float."""
    big = parse(b"123456789012345678901234567890")
    assert value_problems(big, 123456789012345678901234567890) == []
    assert typed_problems(big, 123456789012345678901234567890) == []
    assert typed_problems(parse(b"1e400"), parse(b"10e399")) == []


def test_sem00f_quotes_its_first_problems_in_walk_order() -> None:
    """SEM00F's ``typed-value`` refusal quotes the problems in the former copy's walk order
    (``sort=False``), not sorted."""
    data = b'{"$id": "urn:x", "a": 0.1000000000000000055511151231257827, "b": 1.5}'
    pinned = journey_source.FixtureSource(
        "crafted.json", hashlib.sha256(data).hexdigest(), "urn:x", ()
    )
    with pytest.raises(journey_source.FixtureSourceError) as refused:
        journey_source.parse_source(pinned, data)
    former = _sem_typed_value_problems(parse(data), json.loads(data))
    assert former != sorted(former)  # the walk order is not the sorted order here
    assert refused.value.code == "typed-value"
    assert refused.value.detail == "; ".join(former[:5])
