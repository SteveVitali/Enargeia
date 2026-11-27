"""The pinned adopted C202 source: exact bytes, strict dual-view parse, selections, realm guard.

The adopted populated fixture is the C202 contract document (``engine.schemas.C202``: its path,
SHA-256 and ``$id`` are pinned there once). It is read from the repository checkout through
``engine.checkout``, never copied, edited or normalized. Two views of the same bytes are kept:

* the exact codec view (the canonical codec through its pinned loader: strict, rejects
  duplicate keys, lone surrogates, BOM and non-JSON numbers; numbers are exact ``JsonNumber``);
* the stdlib-``json`` view, the one the declared C202 fixture codec
  (``engine.codec.FIXTURE_PYTHON_JSON_ASCII``, fixture-only) hashes.

The codec's ``value_problems`` proves the two views carry the same values, types, key order,
nulls and booleans, so no fixture hash is computed over a lossy number. Only the realm
``engine.synthetic.REALM`` may load; nothing here is runtime eligibility, source use, human
truth or production activation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from engine import codec
from engine.checkout import repository_root
from engine.codec import (
    CodecError,
    Json,
    PinnedSourceError,
    load_pinned_views,
    require_pinned_bytes,
    value_problems,
)
from engine.schemas import C202
from engine.synthetic import REALM

EVIDENCE_CLASS: Final = (
    "synthetic fixture: static integrity only; no runtime eligibility, source use, human truth "
    "or production activation"
)


@dataclass(frozen=True, slots=True)
class FixtureSource:
    """One pinned adopted design file and the exact RFC 6901 selections read from it."""

    path: str
    sha256: str
    schema_id: str
    selectors: tuple[str, ...]


# The C202 selections of the review-journey packet (docs/build/planning/v09/packets/SEM00F). The
# journey and the recipe are interpreted here; the others are conserved bodies for their owners.
JOURNEY_SELECTOR: Final = "/x_review_journey"
RECIPE_SELECTOR: Final = "/x_journey_consistency_recipe"
C202_SOURCE: Final = FixtureSource(
    path=C202.path,
    sha256=C202.sha256,
    schema_id=C202.uri,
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


def read_source(source: FixtureSource, root: Path | None = None) -> bytes:
    """The exact committed bytes of ``source`` under ``root`` (default: the repository checkout);
    a wrong path or hash is refused, and so is a missing checkout (``source-path``)."""
    try:
        data = ((repository_root() if root is None else root) / source.path).read_bytes()
    except OSError as exc:
        raise FixtureSourceError("source-path", f"{source.path}: {exc}") from exc
    return check_bytes(source, data)


def check_bytes(source: FixtureSource, data: bytes) -> bytes:
    try:
        return require_pinned_bytes(data, source.sha256, source.path)
    except PinnedSourceError as exc:
        raise FixtureSourceError("source-hash", str(exc)) from None


@dataclass(frozen=True, slots=True)
class ParsedSource:
    """Both views of one pinned source. ``fixture_view`` is what the fixture codec hashes."""

    source: FixtureSource
    exact: Json
    fixture_view: Any


def parse_source(source: FixtureSource, data: bytes) -> ParsedSource:
    """Strict codec parse plus the stdlib view; the two must agree value-for-value."""
    try:
        views = load_pinned_views(data, source.sha256, source.path)
    except PinnedSourceError as exc:
        raise FixtureSourceError("source-hash", str(exc)) from None
    except CodecError as exc:
        raise FixtureSourceError("source-parse", f"{source.path}: {exc}") from exc
    exact, fixture_view = views.exact, views.plain
    problems = value_problems(exact, fixture_view, sort=False)
    if problems:
        raise FixtureSourceError("typed-value", "; ".join(problems[:5]))
    if not isinstance(exact, dict) or exact.get("$id") != source.schema_id:
        raise FixtureSourceError("source-schema-id", f"{source.path} $id is not {source.schema_id}")
    return ParsedSource(source, exact, fixture_view)


class JourneyPointerError(codec.PointerError):
    """An RFC 6901 pointer names no node of the fixture (a missing fixture node)."""


def resolve_pointer(document: object, pointer: str) -> Any:
    """The codec's exact RFC 6901 resolution, raising ``JourneyPointerError``."""
    return codec.resolve_pointer(document, pointer, error=JourneyPointerError)


def select(parsed: ParsedSource, selector: str) -> Any:
    """One declared selection of the stdlib view; an undeclared or missing node is refused."""
    if selector not in parsed.source.selectors:
        raise FixtureSourceError("selector", f"{selector!r} is not a declared selection")
    try:
        return resolve_pointer(parsed.fixture_view, selector)
    except JourneyPointerError as exc:
        raise FixtureSourceError("missing-node", str(exc)) from exc
