"""Core-contract test support: the savepoint refusal check the ``refused_in_savepoint`` and
``base_refused_in_savepoint`` fixtures hand out (conventions rule 23: the conftest declares
fixtures only).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import pytest

from tests.support.postgres import Connection

RefusedInSavepoint = Callable[..., AbstractContextManager[None]]


def savepoint_refusal(conn: Connection) -> RefusedInSavepoint:
    """``with check(ErrorType, "message"):`` runs the block in a savepoint of ``conn`` that must
    fail with that error (the savepoint is rolled back, ``conn``'s transaction continues)."""

    @contextmanager
    def check(error: type[Exception], match: str | None = None) -> Iterator[None]:
        with pytest.raises(error, match=match), conn.transaction():
            yield

    return check
