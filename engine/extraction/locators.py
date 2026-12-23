"""Source locator resolution against exact retained evidence (C201 §8, I13, I14, I30; AC2).

``resolve`` answers what a C201 ``SourceLocator`` names now: ``exact``, ``ambiguous``,
``unavailable`` or ``restricted``, with the reasons. It never upgrades a locator beyond what its
producer declared (the weaker of the two answers is kept) and never resolves against anything but
the exact representation the locator's hash subject names:

* an evidence object that is absent, no longer retained, no longer the same bytes or erased,
  withdrawn or superseded under F6 is ``unavailable`` whatever the selector (missing old
  evidence never resolves against a later capture or the latest page, and a text range never
  outlives its evidence: ADR-159 §1), and one whose access is not available is ``restricted``;
* a hash subject must equal the retained representation's actual SHA-256 (``original_bytes``:
  the evidence bytes; ``extraction``: the run's text representation); none is at most
  ``ambiguous``;
* a ``byte_range`` is half-open over the exact bytes, ``0 <= start <= end <= len(bytes)``;
* a ``text_range`` is half-open over Unicode code points of the run's representation after its
  named normalization (``unicode-none``, ``unicode-nfc``, ``unicode-nfd``; never a
  compatibility mapping, so ``001O`` is never ``0010``), never UTF-16 units or bytes;
* a ``json_pointer`` resolves in the evidence parsed only through the sandbox;
* a ``document_region`` needs the page's known geometry: the same unit, origin and original
  size, an ordered box mapping inside the original page, and a transform exactly equal to the
  page's own after the inverse of the run's preprocessing chain;
* a ``document_page_unlocated`` locator has no box and is never ``exact``;
* row, XML, CSV and HTML selectors have no admitted parser here and are ``unavailable``.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal, cast

from engine.codec import JsonValue, PointerError, encode, resolve_pointer

from .geometry import Affine, GeometryError, chain_to_original, region_problems
from .records import ExtractionRefusal
from .vocabulary import NORMALIZATIONS

RANK: Final = {"exact": 3, "ambiguous": 2, "restricted": 1, "unavailable": 0}
UNADMITTED_SELECTORS: Final = frozenset({"native_row", "xml_path", "csv_cell", "html_dom"})


@dataclass(frozen=True, slots=True)
class LocatorSources:
    """What a locator is resolved against, as the registry holds it now: the evidence object's
    recorded hash (``None``: absent), its retained bytes (``None``: not retained), whether its
    access is available, its media type; the run's text representation and its hash; the
    selector's page state and ``GeometryObservation`` in that run; the page's preprocessing
    chain; and the sandboxed JSON parse."""

    evidence_sha256: str | None
    retained: bytes | None = field(repr=False)
    evidence_available: bool
    media_type: str | None
    representation: str | None = field(repr=False)
    representation_sha256: str | None
    page_state: str | None
    page_geometry: Mapping[str, Any] | None = field(repr=False)
    chain: Sequence[Sequence[Any]] = ()
    parse_json: Callable[[bytes, str | None], JsonValue] | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class Resolution:
    status: str
    reasons: tuple[str, ...]


def weakest(first: str, second: str) -> str:
    return first if RANK[first] <= RANK[second] else second


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash_problems(locator: Mapping[str, Any], sources: LocatorSources) -> tuple[str, str] | None:
    subject = locator.get("hash_subject")
    if subject is None:
        return ("ambiguous", "hash_subject_absent")
    kind, hex_ = subject.get("subject"), subject.get("hex")
    if kind == "original_bytes":
        if sources.retained is None:
            return ("unavailable", "evidence_not_retained")
        if hex_ != sources.evidence_sha256 or hex_ != _sha(sources.retained):
            return ("unavailable", "hash_subject_differs")
        return None
    if kind == "extraction":
        if sources.representation is None or sources.representation_sha256 is None:
            return ("unavailable", "representation_unavailable")
        actual = _sha(sources.representation.encode("utf-8", "surrogatepass"))
        if hex_ != sources.representation_sha256 or hex_ != actual:
            return ("unavailable", "hash_subject_differs")
        return None
    return ("ambiguous", "hash_subject_unverifiable")


def _range(selector: Mapping[str, Any], bound: int) -> tuple[str, str] | None:
    start, end = selector["start_inclusive"], selector["end_exclusive"]
    if not 0 <= start <= end <= bound:
        return ("unavailable", "range_out_of_bounds")
    return None


def _text_range(selector: Mapping[str, Any], sources: LocatorSources) -> tuple[str, str] | None:
    representation = sources.representation
    if representation is None:
        return ("unavailable", "representation_unavailable")
    normalization = selector["normalization_ref"].get("id")
    if normalization not in NORMALIZATIONS:
        return ("ambiguous", "normalization_unknown")
    form = NORMALIZATIONS[normalization]
    text = (
        representation
        if form is None
        else unicodedata.normalize(cast(Literal["NFC", "NFD"], form), representation)
    )
    return _range(selector, len(text))  # code points, never UTF-16 units or bytes


def _json(selector: Mapping[str, Any], sources: LocatorSources) -> tuple[str, str] | None:
    if sources.retained is None:
        return ("unavailable", "evidence_not_retained")
    if sources.parse_json is None:
        return ("unavailable", "parser_unavailable")
    try:
        parsed = sources.parse_json(sources.retained, sources.media_type)
    except ExtractionRefusal as refusal:
        return ("unavailable", refusal.code.split(":", 1)[0])
    try:
        resolve_pointer(parsed, selector["pointer"])
    except PointerError:
        return ("unavailable", "pointer_absent")
    return None


def _region(selector: Mapping[str, Any], sources: LocatorSources) -> tuple[str, str] | None:
    if sources.page_state is None:
        return ("unavailable", "page_not_observed")
    if sources.page_state != "present":
        return ("unavailable", f"page_{sources.page_state}")
    observed = sources.page_geometry
    if observed is None or observed.get("state") != "known":
        return ("unavailable", "page_geometry_unknown")
    page = observed["value"]
    region = selector["geometry"]
    try:
        problems = region_problems(region, page)
        if problems:
            return ("ambiguous", problems[0])
        steps = [Affine.of(step) for step in sources.chain]
        expected = chain_to_original(Affine.of(page["transform_to_original"]), steps)
    except GeometryError:
        return ("ambiguous", "geometry_unreadable")
    if expected is None:
        return ("ambiguous", "preprocessing_singular")
    if Affine.of(region["transform_to_original"]) != expected:
        return ("ambiguous", "transform_chain_mismatch")
    return None


def _located(
    kind: str, selector: Mapping[str, Any], sources: LocatorSources
) -> tuple[str, str] | None:
    if kind == "byte_range":
        if sources.retained is None:
            return ("unavailable", "evidence_not_retained")
        return _range(selector, len(sources.retained))  # bytes of the exact retained object
    if kind == "text_range":
        return _text_range(selector, sources)
    if kind == "json_pointer":
        return _json(selector, sources)
    return _region(selector, sources)


def _normalized(text: str, normalization: object) -> str | None:
    if normalization not in NORMALIZATIONS:
        return None
    form = NORMALIZATIONS[str(normalization)]
    if form is None:
        return text
    return unicodedata.normalize(cast(Literal["NFC", "NFD"], form), text)


def located_span(selector: Mapping[str, Any], sources: LocatorSources) -> tuple[str, Any] | None:
    """What a ``text_range``, ``byte_range`` or ``json_pointer`` selector names in the exact
    representation it is bound to: ``("text", str)`` (code points after the normalization),
    ``("bytes", bytes)`` or ``("json", value)``; ``None`` when it names nothing locatable (an
    unknown normalization, a range out of bounds, an absent pointer, no representation)."""
    kind = selector.get("kind")
    if kind == "byte_range":
        if sources.retained is None or _range(selector, len(sources.retained)):
            return None
        return ("bytes", sources.retained[selector["start_inclusive"] : selector["end_exclusive"]])
    if kind == "text_range":
        if sources.representation is None:
            return None
        text = _normalized(sources.representation, selector["normalization_ref"].get("id"))
        if text is None or _range(selector, len(text)):
            return None
        return ("text", text[selector["start_inclusive"] : selector["end_exclusive"]])
    if kind == "json_pointer":
        if sources.retained is None or sources.parse_json is None:
            return None
        try:
            parsed = sources.parse_json(sources.retained, sources.media_type)
            return ("json", resolve_pointer(parsed, selector["pointer"]))
        except (ExtractionRefusal, PointerError):
            return None
    return None


def literal_matches(
    selector: Mapping[str, Any], literal: str, sources: LocatorSources
) -> bool | None:
    """Whether ``literal`` is exactly what ``selector`` locates (ADR-159 §4): a text range's
    span after its normalization equals the literal after the same normalization (never a
    compatibility mapping: ``001O`` is never ``0010``), a byte range's bytes are the literal's
    UTF-8 bytes, a JSON pointer's string is the literal (another value: its canonical
    encoding). ``None`` when the selector locates no comparable span (a region: an image)."""
    span = located_span(selector, sources)
    if span is None:
        return None
    kind, value = span
    if kind == "bytes":
        return bool(literal.encode("utf-8") == value)
    if kind == "text":
        return bool(_normalized(literal, selector["normalization_ref"].get("id")) == value)
    expected = value if type(value) is str else encode(value).decode("utf-8")
    return bool(literal == expected)


def resolve(locator: Mapping[str, Any], sources: LocatorSources) -> Resolution:
    """The current resolution of ``locator`` (module docstring)."""
    declared = str(locator.get("resolution", "unavailable"))
    if declared not in RANK:
        declared = "unavailable"
    if sources.evidence_sha256 is None:
        return Resolution("unavailable", ("evidence_absent",))
    if sources.retained is None:
        return Resolution("unavailable", ("evidence_not_retained",))
    if not sources.evidence_available:
        return Resolution(weakest(declared, "restricted"), ("evidence_restricted",))
    selector = locator["selector"]
    kind = selector["kind"]
    found: tuple[str, str] | None
    if kind == "document_page_unlocated":
        found = ("unavailable", "page_unlocated")
    elif kind in UNADMITTED_SELECTORS:
        found = ("unavailable", "selector_format_not_admitted")
    else:
        found = _hash_problems(locator, sources)
        if found is None or found[0] == "ambiguous":
            located = _located(kind, selector, sources)
            found = located or found
    if found is None:
        return Resolution(declared, () if declared == "exact" else (f"declared_{declared}",))
    return Resolution(weakest(declared, found[0]), (found[1],))
