"""Which of the two stores has the accepted bodies of a generation (ADR-338).

A generation states one storage mode when it is recorded, and it has the bodies of every scope in
its vector. ``relational_rows`` is the only one that anything builds. Nothing changes the mode of a
scope here: that is a migration with a comparison and a cutover of its own, and until it has landed
a generation in the other mode is refused, whoever recorded it. There is no answer that is made of
both stores, and none that falls back from one to the other.
"""

from __future__ import annotations

from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal

ROWS: Final = "relational_rows"
SEGMENTS: Final = "canonical_segments"


class Recorded(Protocol):
    """A recorded generation (``engine.canonical_projections.Generation``)."""

    def body(self) -> dict[str, Any]: ...


def body_authority(generation: Recorded) -> str:
    """The one store whose bodies count for the generation."""
    mode = generation.body().get("storage_mode")
    if mode != ROWS:
        known = mode == SEGMENTS
        raise CommitRefusal(
            "storage_mode_unsupported" if known else "storage_mode_unknown", "unavailable",
            str(mode),
        )  # fmt: skip
    return ROWS


__all__ = ["ROWS", "SEGMENTS", "Recorded", "body_authority"]
