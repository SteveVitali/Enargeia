"""AC2 offline: ``apply_base_fragment`` refuses unsafe connections before sending any SQL."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from psycopg.pq import TransactionStatus

from tests.support.database.base_fragment import (
    BaseApplicationError,
    IncompatibleServerError,
    apply_base_fragment,
)


@dataclass
class Info:
    server_version: int = 180006
    transaction_status: TransactionStatus = TransactionStatus.IDLE


@dataclass
class StubConnection:
    """Records cursor use; any SQL sent through it fails the test."""

    autocommit: bool = False
    info: Info = field(default_factory=Info)

    def cursor(self) -> Any:
        raise AssertionError("no SQL may be sent")


@pytest.mark.parametrize("version", [170009, 190000, 90624])
def test_other_postgresql_majors_are_refused(version: int) -> None:
    with pytest.raises(IncompatibleServerError, match="designed major 18"):
        apply_base_fragment(StubConnection(info=Info(server_version=version)))  # type: ignore[arg-type]


@pytest.mark.parametrize("status", [TransactionStatus.INERROR, TransactionStatus.UNKNOWN])
def test_unusable_transactions_are_refused(status: TransactionStatus) -> None:
    with pytest.raises(BaseApplicationError, match="not usable"):
        apply_base_fragment(StubConnection(info=Info(transaction_status=status)))  # type: ignore[arg-type]


def test_autocommit_is_refused() -> None:
    with pytest.raises(BaseApplicationError, match="autocommit"):
        apply_base_fragment(StubConnection(autocommit=True))  # type: ignore[arg-type]
