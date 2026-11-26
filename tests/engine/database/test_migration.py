"""The one migration lock key is a frozen identifier: its preimage bytes and value never change.

Every installer takes ``MIGRATION_LOCK_KEY`` so two migration steps never run at once; an old and
a new installer exclude each other only while the key stays the same, so a rename or move of the
database package must never change it (ADR-069 §6).
"""

from __future__ import annotations

import hashlib

import engine.database.core_contract.installer as core_contract_installer
import engine.database.isolation as isolation
import engine.database.row_security.installer as row_security_installer
import engine.database.storage.installer as storage_installer
from engine.database.migration import MIGRATION_LOCK_KEY

# Deliberate independent copies of the frozen identifier, pinned here once (ADR-069 §6).
PREIMAGE = b"enargeia:fund01.2:j1-integrated-installation"
VALUE = -3357862077551910764


def test_the_lock_key_is_the_pinned_value_of_the_pinned_preimage() -> None:
    """The key is the signed big-endian first eight bytes of SHA-256 of the frozen preimage, and
    equals the value recorded before the database package moved."""
    derived = int.from_bytes(hashlib.sha256(PREIMAGE).digest()[:8], "big", signed=True)
    assert derived == VALUE
    assert MIGRATION_LOCK_KEY == VALUE


def test_every_installer_takes_the_one_lock_key() -> None:
    """Each setup step that takes the migration lock uses the shared key, not a copy of its own."""
    for module in (core_contract_installer, storage_installer, isolation, row_security_installer):
        assert module.MIGRATION_LOCK_KEY == VALUE, module.__name__
