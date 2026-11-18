"""Pinned fixture source documents: exact committed bytes, two parsed views and exact selection.

The factory reads four committed design files, each pinned by the SHA-256 of its committed bytes
(the ``original_sha256`` of ``docs/build/planning/v09/effective-index.json``; nothing is
re-serialized before hashing):

* ``E201_STATE``: ``E201-backend-fixture-state.json`` (the E201 ``/records`` wrappers). The A3
  binding names this file by its O203 *effective* hash ``1fed11a3…``, the committed bytes with
  seven documentary import-path substitutions (``/imports/*/file``, ``/owner_fixture_imports``);
  no ``/records`` node differs (ADR-031 §2; a test reproduces that hash);
* ``D201_FIXTURES``: ``D201-fixtures.json`` (``/registry_additions``, ``/correction_registry``,
  ``/schema_examples``);
* ``D202_FIXTURES``: ``D202-fixtures.json`` (``/schema_examples``);
* ``E201_JOURNEYS``: ``E201-journeys.json`` (one A3 candidate equality only).

Each document is parsed twice from the same bytes: by the sole FUND02 codec (``cjson.parse``,
exact numbers; the view ``verify_logical_artifact`` hashes) and by stdlib ``json`` (the view the
declared fixture codec hashes; ``verify_fixture_identity`` takes it). Every *selected* node must
be the same JSON value in both views (``typed_problems``), so no selected body carries a number a
plain consumer would round. The pointer resolver and typed comparison are local because DATA00F1
consumes ``engine.data.data00f0`` and never ``engine.data.data00j0`` directly (AGENTS.md); neither
is a codec.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import CodecError, Json, JsonNumber

REPO_ROOT: Final = Path(__file__).resolve().parents[3]


class FixtureSourceError(ValueError):
    """A source file, hash, parse or selected node is not the pinned original."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class FixtureDocument:
    """One committed fixture file, pinned by the SHA-256 of its committed bytes."""

    path: str  # repository-relative
    sha256: str


E201_STATE: Final = FixtureDocument(
    "docs/design/engine-phase2/E201-backend-fixture-state.json",
    "863bd74c083ee425ef24abfbf9760d95eb54773a0e19d110e724a247e30739fe",
)
D201_FIXTURES: Final = FixtureDocument(
    "docs/design/engine-phase2/D201-fixtures.json",
    "9b7791cd6f1c7b0578692509e2c7238af73389bf275950419ae63c1772f57523",
)
D202_FIXTURES: Final = FixtureDocument(
    "docs/design/engine-phase2/D202-fixtures.json",
    "203b05c6928054f90b6d7e7e65bd1c247de151dada400f58125dfbde131668bf",
)
E201_JOURNEYS: Final = FixtureDocument(
    "docs/design/engine-phase2/E201-journeys.json",
    "e17fa9eb33f8879fd72d03058d1444c23f74f98b3de81cbc93d5d5ec00dc9942",
)
SOURCE_DOCUMENTS: Final = (E201_STATE, D201_FIXTURES, D202_FIXTURES, E201_JOURNEYS)


@dataclass(frozen=True, slots=True)
class LoadedDocument:
    """Both views of one pinned document (never handed out; handles copy from them)."""

    document: FixtureDocument
    exact: Json
    plain: Any


def read_bytes(document: FixtureDocument, root: Path = REPO_ROOT) -> bytes:
    try:
        return (root / document.path).read_bytes()
    except OSError as exc:
        raise FixtureSourceError("source-path", f"{document.path}: {exc}") from exc


def load(document: FixtureDocument, data: bytes) -> LoadedDocument:
    """Hash (before any parse), then parse ``data`` with FUND02 and stdlib ``json``.

    ``data`` must be exactly ``bytes`` (``FixtureSourceError('source-type')`` otherwise): a
    ``bytes`` subclass could hash as the pinned bytes and still hand stdlib ``json`` another text
    through its own ``decode``, and copying it with ``bytes(data)`` would call its ``__bytes__``
    (ADR-033)."""
    if type(data) is not bytes:
        raise FixtureSourceError(
            "source-type", f"{document.path}: {type(data).__name__} is not exactly bytes"
        )
    actual = hashlib.sha256(data).hexdigest()
    if actual != document.sha256:
        raise FixtureSourceError(
            "source-hash", f"{document.path}: sha256 {actual} != pinned {document.sha256}"
        )
    try:
        exact = cjson.parse(data)
        plain = json.loads(data)
    except (CodecError, ValueError) as exc:
        raise FixtureSourceError("source-parse", f"{document.path}: {exc}") from exc
    return LoadedDocument(document, exact, plain)


def committed_documents(root: Path = REPO_ROOT) -> dict[str, LoadedDocument]:
    """Every pinned ``SOURCE_DOCUMENTS`` entry, loaded from its committed bytes (by path; no
    caller input). The A3 preparation reads its wrapper, candidates and closure from these."""
    return {d.path: load(d, read_bytes(d, root)) for d in SOURCE_DOCUMENTS}


class PointerError(LookupError):
    """An RFC 6901 pointer names no node."""


def escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def resolve_pointer(document: Any, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped; array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise PointerError(f"{pointer!r} is not a JSON pointer")
    node: Any = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise PointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise PointerError(f"{pointer!r}: {token!r} is not an array index")
            if int(token) >= len(node):
                raise PointerError(f"{pointer!r}: index {token} out of range")
            node = node[int(token)]
        else:
            raise PointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


def typed_problems(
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
        number_a, number_b = _number(a), _number(b)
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
            stack.extend((a[k], b[k], f"{at}/{escape(k)}") for k in a)
        else:
            problems.append(f"{where}: {type(a).__name__} is not a JSON value")
    return sorted(problems)


def _number(value: object) -> int | Decimal | None:
    """The exact value of an ``int`` or a ``JsonNumber`` (``None`` for anything else, so a
    ``bool`` or a ``float`` is never a number here)."""
    if type(value) is int:
        return value
    if type(value) is JsonNumber:
        return value.as_decimal()
    return None


def freeze(value: Any) -> Any:
    """A read-only copy of a plain JSON value: objects become ``MappingProxyType`` over a fresh
    dict, arrays tuples (idempotent). Handles keep only frozen values, so no mutable state is
    reachable from them (ADR-032); ``thaw`` returns the plain value."""
    if type(value) in (dict, MappingProxyType):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if type(value) in (list, tuple):
        return tuple(freeze(v) for v in value)
    return value


def thaw(value: Any) -> Any:
    """A fresh plain JSON value (``dict``/``list``) of a ``freeze`` result, member order kept."""
    if type(value) is MappingProxyType:
        return {k: thaw(v) for k, v in value.items()}
    if type(value) is tuple:
        return [thaw(v) for v in value]
    return value
