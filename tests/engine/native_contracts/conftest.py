"""Native-contract library fixtures. Fixtures only; the builders are
``tests/support/native_contracts.py``."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from tests.support.native_contracts import ContractWorld, contract_world


@pytest.fixture
def contracts_world() -> ContractWorld:
    """One synthetic admission world with a native-contract registry over its desk."""
    return contract_world(datetime(2030, 1, 1, 12, tzinfo=UTC))
