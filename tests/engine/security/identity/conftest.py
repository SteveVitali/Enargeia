"""Identity test fixtures: every identity test runs on both identity store backends.

``identity_backend`` (``tests/engine/security/conftest.py``) runs each test in process and with
the durable ``IdentityRecordStore`` over PostgreSQL (ADR-215). Fixtures only.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _both_identity_backends(identity_backend: str) -> str:
    return identity_backend
