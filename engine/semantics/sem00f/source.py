"""The pinned adopted C202 source: exact bytes, strict dual-view parse, selections, realm guard.

The adopted populated fixture is ``docs/design/engine-phase2/C202-contracts.json`` (committed
bytes, SHA-256 pinned here). It is read, never copied, edited or normalized. Two views of the
same bytes are kept:

* the exact FUND02 codec view (``fund02.cjson.parse``: strict, rejects duplicate keys, lone
  surrogates, BOM and non-JSON numbers; numbers are exact ``JsonNumber``);
* the stdlib-``json`` view, the one the declared C202 fixture codec
  (``fund02.FIXTURE_PYTHON_JSON_ASCII``, fixture-only) hashes.

``typed_value_problems`` proves the two views carry the same values, types, key order, nulls
and booleans, so no fixture hash is computed over a lossy number. Only the realm
``synthetic-fixture`` may load; nothing here is runtime eligibility, source use, human truth or
production activation.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import CodecError, Json, JsonNumber
from engine.foundation.fund02.refs import C202_SCHEMA_ID

REALM: Final = "synthetic-fixture"
EVIDENCE_CLASS: Final = (
    "synthetic fixture: static integrity only; no runtime eligibility, source use, human truth "
    "or production activation"
)
REPO_ROOT: Final = Path(__file__).resolve().parents[3]


@dataclass(frozen=True, slots=True)
class FixtureSource:
    """One pinned adopted design file and the exact RFC 6901 selections read from it."""

    path: str
    sha256: str
    schema_id: str
    selectors: tuple[str, ...]


# C202 selections carried by the SEM00F packet (docs/build/planning/v09/packets/SEM00F). The
# journey and the recipe are interpreted here; the others are conserved bodies for their owners.
JOURNEY_SELECTOR: Final = "/x_review_journey"
RECIPE_SELECTOR: Final = "/x_journey_consistency_recipe"
C202_SOURCE: Final = FixtureSource(
    path="docs/design/engine-phase2/C202-contracts.json",
    sha256="b6b6855f8fa77ab0a749b6a83e480680a294fe337c96be763352dbbc6aa89786",
    schema_id=C202_SCHEMA_ID,
    selectors=(
        JOURNEY_SELECTOR,
        "/x_review_mutation_guards",
        RECIPE_SELECTOR,
        "/x_review_correction_instances",
        "/schema_instance_checks",
        "/semantic_test_pairs",
        "/semantic_constraints_not_proved_by_json_schema",
        "/x_abi_ownership",
        "/x_digest_contract",
    ),
)


class FixtureSourceError(ValueError):
    """The source bytes, path, parse, selection or realm is not the pinned adopted fixture."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class FixtureRealmError(FixtureSourceError):
    """A realm other than ``synthetic-fixture`` asked for the fixture (e.g. production)."""


def require_realm(realm: str) -> None:
    """Refuse every realm except the synthetic test realm (production, staging, unset...)."""
    if realm != REALM:
        raise FixtureRealmError(
            "realm", f"the C202 populated fixture loads only in realm {REALM!r}, not {realm!r}"
        )


def read_source(source: FixtureSource, root: Path = REPO_ROOT) -> bytes:
    """The exact committed bytes of ``source``; a wrong path or hash is refused."""
    path = root / source.path
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise FixtureSourceError("source-path", f"{source.path}: {exc}") from exc
    return check_bytes(source, data)


def check_bytes(source: FixtureSource, data: bytes) -> bytes:
    actual = hashlib.sha256(data).hexdigest()
    if actual != source.sha256:
        raise FixtureSourceError(
            "source-hash", f"{source.path}: sha256 {actual} != pinned {source.sha256}"
        )
    return data


@dataclass(frozen=True, slots=True)
class ParsedSource:
    """Both views of one pinned source. ``fixture_view`` is what the fixture codec hashes."""

    source: FixtureSource
    exact: Json
    fixture_view: Any


def parse_source(source: FixtureSource, data: bytes) -> ParsedSource:
    """Strict FUND02 codec parse plus the stdlib view; the two must agree value-for-value."""
    check_bytes(source, data)
    try:
        exact = cjson.parse(data)
    except CodecError as exc:
        raise FixtureSourceError("source-parse", f"{source.path}: {exc}") from exc
    fixture_view = json.loads(data)
    problems = typed_value_problems(exact, fixture_view)
    if problems:
        raise FixtureSourceError("typed-value", "; ".join(problems[:5]))
    if not isinstance(exact, dict) or exact.get("$id") != source.schema_id:
        raise FixtureSourceError("source-schema-id", f"{source.path} $id is not {source.schema_id}")
    return ParsedSource(source, exact, fixture_view)


def typed_value_problems(exact: Json, view: object, path: str = "") -> list[str]:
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
            stack.extend((a[k], b[k], f"{at}/{escape(k)}") for k in a)
    return problems


def escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


class PointerError(LookupError):
    """An RFC 6901 pointer names no node (a missing fixture node)."""


def resolve_pointer(document: object, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped, array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise PointerError(f"{pointer!r} is not a JSON pointer")
    node: object = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise PointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise PointerError(f"{pointer!r}: {token!r} is not an array index")
            index = int(token)
            if index >= len(node):
                raise PointerError(f"{pointer!r}: index {index} out of range")
            node = node[index]
        else:
            raise PointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


def select(parsed: ParsedSource, selector: str) -> Any:
    """One declared selection of the stdlib view; an undeclared or missing node is refused."""
    if selector not in parsed.source.selectors:
        raise FixtureSourceError("selector", f"{selector!r} is not a declared selection")
    try:
        return resolve_pointer(parsed.fixture_view, selector)
    except PointerError as exc:
        raise FixtureSourceError("missing-node", str(exc)) from exc
