"""The three fixture documents DATA00F1 reads, pinned by their committed bytes.

The companion (``docs/build/planning/v09/packets/DATA00F1/companion.json``,
``closure.json`` and ``roots.selections``) names exactly three source files. Each is
identified here by its repository path and the SHA-256 of its committed bytes — the same
``artifact_sha256`` convention DATA00J0/DATA00F0 use for schema documents, and the same
hashes the packet records. The factory refuses any byte change; nothing is copied.

These are *fixture* documents, not schema documents, so they carry no schema URI or
version: only ``path`` and ``sha256``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

REPO_ROOT: Final = Path(__file__).resolve().parents[3]


@dataclass(frozen=True, slots=True)
class FixtureDocument:
    """One pinned fixture source: its path and the SHA-256 of its committed bytes."""

    path: str
    sha256: str

    def bytes(self, root: Path = REPO_ROOT) -> bytes:
        return (root / self.path).read_bytes()


# NOTE (recorded deviation, ADR-022): the packet's ``closure.json`` pins
# ``1fed11a3…`` for this file and ``97f273ef…`` for D202-fixtures.json, but the
# committed bytes hash to the values below — while all 30 embedded companion
# bodies match the committed entries exactly. The factory pins the committed
# bytes (the fixture contract); the stale provenance hashes are a recorded
# packet defect, never silently rewritten.
E201: Final = FixtureDocument(
    path="docs/design/engine-phase2/E201-backend-fixture-state.json",
    sha256="863bd74c083ee425ef24abfbf9760d95eb54773a0e19d110e724a247e30739fe",
)
D201F: Final = FixtureDocument(
    path="docs/design/engine-phase2/D201-fixtures.json",
    sha256="9b7791cd6f1c7b0578692509e2c7238af73389bf275950419ae63c1772f57523",
)
D202F: Final = FixtureDocument(
    path="docs/design/engine-phase2/D202-fixtures.json",
    sha256="203b05c6928054f90b6d7e7e65bd1c247de151dada400f58125dfbde131668bf",
)

# Every fixture document the corpus is drawn from, in packet source order.
F1_DOCUMENTS: Final = (E201, D201F, D202F)
