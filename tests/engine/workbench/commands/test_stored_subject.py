"""An owner's stored-subject declaration stays on every registry built from it (ADR-255)."""

from __future__ import annotations

from typing import Any

from engine.workbench import catalog
from engine.workbench.commands import CommandRegistry, KindOwner

OPERATION = "e201_filters_create"


def _handler(invocation: Any) -> Any:
    raise AssertionError("not dispatched here")


def test_a_later_kind_or_handler_keeps_an_earlier_stored_subject() -> None:
    registry = CommandRegistry(catalog()).with_handler(
        OPERATION, _handler, stored_subject=lambda realm, tenant, path: f"{realm}/{tenant}"
    )
    kind = next(iter(catalog().kind_permissions()))
    later = registry.with_kind(kind, KindOwner(_handler, lambda *a: None), lambda *a: None)
    later = later.with_handler("arch_c02_6", _handler)
    for found in (registry, later):
        assert found.stored_actor(OPERATION, "synthetic", "tenant-1", ()) == "synthetic/tenant-1"
        assert found.stored_actor("arch_c02_6", "synthetic", "tenant-1", ()) is None
