"""The pinned bytes of the D203 execution journey and their two parsed views.

The document is read from the repository checkout (``engine.checkout``), hashed before any parse
and parsed twice from the one pinned snapshot by the codec's pinned loader: strictly (exact
numbers) and by stdlib ``json`` (the view the declared fixture codec hashes and the one validator
takes).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import CodecError, Json, PinnedSourceError, load_pinned_views


class JourneySourceError(ValueError):
    """The journey file, its hash or its parse is not the pinned original."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


D203_JOURNEY_PATH: Final = "docs/design/engine-phase2/D203-execution-journey.json"
D203_JOURNEY_SHA256: Final = "87369479849f0785183b1ea5919afb1963c09ab97e13304a33ff7eefc5d35eeb"
# The two members every producer holds, each equal to the others' (the packets' assembly rule).
SHARED_SELECTORS: Final = ("/evidence_class", "/codec")


@dataclass(frozen=True, slots=True)
class JourneyViews:
    """Both parsed views of the pinned journey (never handed out)."""

    exact: Json
    plain: Any


def read_journey_bytes(root: Path | None = None) -> bytes:
    """The committed journey bytes (``JourneySourceError('source-path')`` when the file or the
    checkout is missing)."""
    try:
        return ((repository_root() if root is None else root) / D203_JOURNEY_PATH).read_bytes()
    except OSError as exc:  # CheckoutNotFoundError is a FileNotFoundError
        raise JourneySourceError("source-path", f"{D203_JOURNEY_PATH}: {exc}") from exc


def load_journey_views(data: bytes) -> JourneyViews:
    """Hash before any parse, then both views (the codec's pinned loader). ``data`` must be
    exactly ``bytes``: a subclass could hash as the pinned bytes and decode as another text."""
    if type(data) is not bytes:
        raise JourneySourceError(
            "source-type", f"{D203_JOURNEY_PATH}: {type(data).__name__} is not exactly bytes"
        )
    try:
        views = load_pinned_views(data, D203_JOURNEY_SHA256, D203_JOURNEY_PATH)
    except PinnedSourceError as exc:
        raise JourneySourceError("source-hash", str(exc)) from None
    except (CodecError, ValueError) as exc:
        raise JourneySourceError("source-parse", f"{D203_JOURNEY_PATH}: {exc}") from exc
    return JourneyViews(views.exact, views.plain)
