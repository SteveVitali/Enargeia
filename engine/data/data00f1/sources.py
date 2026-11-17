"""The pinned original fixture documents the factory reads, by their committed bytes.

Four designed fixture files hold the 30 selected records and the A3 candidate equalities:

* ``E201-backend-fixture-state.json``: the E201 fixture records (``/records/N`` wrappers with
  ``body`` and ``body_sha256`` under ``digest_rule: whole_body``);
* ``D201-fixtures.json``: ``/registry_additions`` (``ref``/``body``) and ``/correction_registry``
  (``artifact`` owner records), plus ``/schema_examples/13`` (an A3 candidate equality);
* ``D202-fixtures.json``: ``/schema_examples/25/instance``;
* ``E201-journeys.json``: ``/stateful_slices/0/steps/5/.../release_manifest`` (an A3 equality).

Each is pinned by the SHA-256 of its committed bytes (the ``artifact_sha256`` convention), checked
before anything is parsed. For E201 fixture state that is the planning ``effective-index.json``
``original_sha256``: the "effective" hash there is a documentary re-serialization after path
rewrites outside ``/records`` (``/imports``, ``/owner_fixture_imports``), never these bytes; a test
proves no selected record lies under a rewritten selector. Parsing uses the sole FUND02 codec
(``cjson.parse``: strict, exact numbers) and the stdlib view of the same bytes, which fixture
identities were hashed from; every selected node must agree in both views, value for value.

Nothing is copied or re-serialized here: bodies stay the original parse.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from engine.data.data00j0.pointer import PointerError, resolve_pointer, value_problems
from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import CodecError, Json

REPO_ROOT: Final = Path(__file__).resolve().parents[3]


class FixtureSourceError(ValueError):
    """A fixture file, hash, parse or selection is not the pinned original."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class FixtureDocument:
    """One pinned original fixture file."""

    path: str  # repository-relative path of the committed file
    sha256: str  # SHA-256 of the committed bytes

    def __post_init__(self) -> None:
        if not self.path or self.path.startswith("/") or ".." in self.path.split("/"):
            raise FixtureSourceError("document-path", f"{self.path!r} is not repository-relative")
        if len(self.sha256) != 64 or self.sha256.strip("0123456789abcdef"):
            raise FixtureSourceError("document-digest", f"{self.sha256!r} is not a SHA-256 hex")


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
FIXTURE_DOCUMENTS: Final = (E201_STATE, D201_FIXTURES, D202_FIXTURES, E201_JOURNEYS)


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    """Both views of one pinned document (never handed out; records copy from them)."""

    document: FixtureDocument
    exact: Json
    plain: Any  # the stdlib ``json`` view of the same bytes

    def select(self, selector: str) -> tuple[Json, Any]:
        """The node at ``selector`` in both views; they must agree value for value."""
        try:
            exact = resolve_pointer(self.exact, selector)
            plain = resolve_pointer(self.plain, selector)
        except PointerError as exc:
            raise FixtureSourceError(
                "missing-node", f"{self.document.path}{selector}: {exc}"
            ) from exc
        problems = value_problems(exact, plain, selector)
        if problems:
            raise FixtureSourceError(
                "view-disagreement", f"{self.document.path}: {'; '.join(problems[:4])}"
            )
        return exact, plain


def read_document(document: FixtureDocument, root: Path = REPO_ROOT) -> bytes:
    try:
        return (root / document.path).read_bytes()
    except OSError as exc:
        raise FixtureSourceError("source-path", f"{document.path}: {exc}") from exc


def parse_document(document: FixtureDocument, data: bytes) -> ParsedDocument:
    """Hash (original bytes, no re-serialization), then strictly parse ``data``."""
    actual = hashlib.sha256(data).hexdigest()
    if actual != document.sha256:
        raise FixtureSourceError(
            "source-hash", f"{document.path}: sha256 {actual} != pinned {document.sha256}"
        )
    try:
        exact = cjson.parse(data)
    except CodecError as exc:
        raise FixtureSourceError("source-parse", f"{document.path}: {exc}") from exc
    return ParsedDocument(document, exact, json.loads(data))
