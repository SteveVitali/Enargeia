"""The pinned D203 execution journey and the native starting-state selections taken from it.

``D203_JOURNEY`` is ``docs/design/engine-phase2/D203-execution-journey.json``, pinned by the
SHA-256 of its committed bytes (the ``source_sha256`` of the starting-state packet's
``closure.json``). ``OWNED_SELECTORS`` are the twelve top-level members this factory owns, in the
journey's own member order: the shared ``/evidence_class`` and ``/codec`` and the ten native
starting-state members (source document and registry, native observations, the accepted batch,
native handles and subject bindings, the parent packet, the consumer receipt, the policy
authority and the locators). The semantic fixture factory owns ``/artifacts`` and ``/imports``
and the execution oracle adapter owns the other eight members (``OTHER_PRODUCER_SELECTORS``);
nothing here selects, copies or replaces them.

The document is read from the repository checkout (``engine.checkout``) and parsed twice from the
one pinned snapshot by the codec's pinned loader: strictly (exact numbers) and by stdlib ``json``
(the view the declared fixture codec hashes and the one validator takes).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import CodecError, Json, PinnedSourceError, load_pinned_views


class StartingStateSourceError(ValueError):
    """The journey file, its hash or its parse is not the pinned original."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


D203_JOURNEY_PATH: Final = "docs/design/engine-phase2/D203-execution-journey.json"
D203_JOURNEY_SHA256: Final = "87369479849f0785183b1ea5919afb1963c09ab97e13304a33ff7eefc5d35eeb"

# The members this factory owns, in the journey's member order (packet companion selections).
OWNED_SELECTORS: Final = (
    "/evidence_class",
    "/codec",
    "/source_document",
    "/source_registry",
    "/native_observations",
    "/accepted_batch",
    "/native_handles",
    "/bindings",
    "/parent_packet",
    "/consumer_receipt_boundary",
    "/policy_authority",
    "/locators",
)
# The members the other two journey producers own (never read here).
OTHER_PRODUCER_SELECTORS: Final = {
    "semantic fixture factory": ("/artifacts", "/imports"),
    "execution oracle adapter": (
        "/execution_request",
        "/independent_expected_reference_labels",
        "/emission_batch",
        "/accepted_assertions",
        "/source_link_index_rows",
        "/source_subject_rows",
        "/correction",
        "/forbidden_effects",
    ),
}
SHARED_SELECTORS: Final = ("/evidence_class", "/codec")


@dataclass(frozen=True, slots=True)
class JourneyViews:
    """Both parsed views of the pinned journey (never handed out)."""

    exact: Json
    plain: Any


def read_journey_bytes(root: Path | None = None) -> bytes:
    """The committed journey bytes (``StartingStateSourceError('source-path')`` when the file or
    the checkout is missing)."""
    try:
        return ((repository_root() if root is None else root) / D203_JOURNEY_PATH).read_bytes()
    except OSError as exc:  # CheckoutNotFoundError is a FileNotFoundError
        raise StartingStateSourceError("source-path", f"{D203_JOURNEY_PATH}: {exc}") from exc


def load_journey_views(data: bytes) -> JourneyViews:
    """Hash before any parse, then both views (the codec's pinned loader). ``data`` must be
    exactly ``bytes``: a subclass could hash as the pinned bytes and decode as another text."""
    if type(data) is not bytes:
        raise StartingStateSourceError(
            "source-type", f"{D203_JOURNEY_PATH}: {type(data).__name__} is not exactly bytes"
        )
    try:
        views = load_pinned_views(data, D203_JOURNEY_SHA256, D203_JOURNEY_PATH)
    except PinnedSourceError as exc:
        raise StartingStateSourceError("source-hash", str(exc)) from None
    except (CodecError, ValueError) as exc:
        raise StartingStateSourceError("source-parse", f"{D203_JOURNEY_PATH}: {exc}") from exc
    return JourneyViews(views.exact, views.plain)
