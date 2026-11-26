"""What every schema migration step shares: the one migration lock and the verification report.

Every installer (core contract, storage, isolation, row security) takes ``MIGRATION_LOCK_KEY``
with ``pg_advisory_xact_lock`` at the start of its transaction (G5 section 4 "Expand"), so two
migration steps never run at the same time: a concurrent installer waits, then finds the database
already changed and is refused.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

# The preimage is a frozen identifier, not a name: these exact bytes were chosen when the lock was
# introduced and must never change with a rename or move, so an old and a new installer always
# exclude each other (ADR-069 §6). ``tests/engine/database/test_migration.py`` pins the bytes and
# the derived value.
MIGRATION_LOCK_KEY = int.from_bytes(
    hashlib.sha256(b"enargeia:fund01.2:j1-integrated-installation").digest()[:8],
    "big",
    signed=True,
)


@dataclass(frozen=True, slots=True)
class InstallationReport:
    """Result of a read-only verification: no problems means every check passed."""

    definition_sha256: str
    problems: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not self.problems


__all__ = ["MIGRATION_LOCK_KEY", "InstallationReport"]
