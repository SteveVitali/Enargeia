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

Each document is parsed twice from the same bytes by the sole codec's pinned loader
(``load_pinned_views``): strictly by the canonical codec (exact numbers; the view
``verify_logical_artifact`` hashes) and by stdlib ``json`` (the view the declared fixture codec
hashes; ``verify_fixture_identity`` takes it). Every *selected* node must be the same JSON value in
both views (the codec's ``typed_problems``), so no selected body carries a number a plain consumer
would round. Pointers resolve through the codec's resolver; ``CorpusPointerError`` is the corpus
subclass of the codec's ``PointerError``, the class this package's callers catch. The files are read
from the repository checkout located by ``engine.checkout.repository_root()`` (a checkout-only
capability); a missing checkout is a ``source-path`` refusal, as an unreadable file is.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine import codec
from engine.checkout import repository_root
from engine.codec import CodecError, Json, PinnedSourceError, load_pinned_views


class CorpusSourceError(ValueError):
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
class LoadedSource:
    """Both views of one pinned document (never handed out; handles copy from them)."""

    document: FixtureDocument
    exact: Json
    plain: Any


def read_bytes(document: FixtureDocument, root: Path | None = None) -> bytes:
    """The committed bytes of ``document`` under ``root`` (default: the repository checkout); an
    unreadable file or a missing checkout is ``CorpusSourceError('source-path')``."""
    try:
        return ((repository_root() if root is None else root) / document.path).read_bytes()
    except OSError as exc:  # CheckoutNotFoundError is a FileNotFoundError
        raise CorpusSourceError("source-path", f"{document.path}: {exc}") from exc


def load(document: FixtureDocument, data: bytes) -> LoadedSource:
    """Hash (before any parse), then parse ``data`` strictly and with stdlib ``json`` (the
    codec's pinned loader).

    ``data`` must be exactly ``bytes`` (``CorpusSourceError('source-type')`` otherwise): a
    ``bytes`` subclass could hash as the pinned bytes and still hand stdlib ``json`` another text
    through its own ``decode``, and copying it with ``bytes(data)`` would call its ``__bytes__``
    (ADR-033)."""
    if type(data) is not bytes:
        raise CorpusSourceError(
            "source-type", f"{document.path}: {type(data).__name__} is not exactly bytes"
        )
    try:
        views = load_pinned_views(data, document.sha256, document.path)
    except PinnedSourceError as exc:
        raise CorpusSourceError("source-hash", str(exc)) from None
    except (CodecError, ValueError) as exc:
        raise CorpusSourceError("source-parse", f"{document.path}: {exc}") from exc
    return LoadedSource(document, views.exact, views.plain)


def committed_documents(root: Path | None = None) -> dict[str, LoadedSource]:
    """Every pinned ``SOURCE_DOCUMENTS`` entry, loaded from its committed bytes (by path; no
    caller input). The A3 preparation reads its wrapper, candidates and closure from these."""
    return {d.path: load(d, read_bytes(d, root)) for d in SOURCE_DOCUMENTS}


class CorpusPointerError(codec.PointerError):
    """An RFC 6901 pointer names no node in a corpus source document."""


def resolve_pointer(document: Any, pointer: str) -> Any:
    """The codec's exact RFC 6901 resolution, raising ``CorpusPointerError``."""
    return codec.resolve_pointer(document, pointer, error=CorpusPointerError)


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
