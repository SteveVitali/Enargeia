"""The read owner refuses an identifier outside the OpenAPI path parameter (empty, more than 256
characters, a NUL) as 400 before any database read, so no database error answers it."""

from __future__ import annotations

from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.native_handles.owner import NativeHandlesOwner, NativeHandleStore
from tests.engine.workbench.support import T0
from tests.support.native_handle_routes import native_handle_grant
from tests.support.release_holds import NO_HOLDS


class NeverRead(NativeHandleStore):
    def __init__(self) -> None:
        self.reads = 0

    def read(self, tenant_id: str, view: Any) -> Any:
        self.reads += 1
        return None


@pytest.mark.parametrize("identifier", ["", "x" * 257, "permit\x00", "\x00"])
def test_an_identifier_outside_the_path_parameter_is_refused_before_any_read(
    identifier: str,
) -> None:
    store = NeverRead()
    owner = NativeHandlesOwner(store, NO_HOLDS)
    with pytest.raises(CommandRefusal) as refused:
        owner.read(native_handle_grant("principal", "t1", "scope", T0), identifier, T0)
    assert (refused.value.status, refused.value.guard) == (400, "identifier")
    assert store.reads == 0


def test_the_longest_identifier_is_read() -> None:
    store = NeverRead()
    owner = NativeHandlesOwner(store, NO_HOLDS)
    with pytest.raises(CommandRefusal) as absent:
        owner.read(native_handle_grant("principal", "t1", "scope", T0), "x" * 256, T0)
    assert (absent.value.status, store.reads) == (404, 1)
