"""A registered member kind's resolver is never called under the catalog's lock.

A stream resolver (DISC03A's, later) may read the catalog back, for example the distribution its
stream reads; creating, re-freezing and resolving a group over such a member completes. Because the
resolver runs outside the lock, a member resolution checks the group's head again afterwards: a
change in the meantime is refused ``target_not_head`` and nothing is appended. ADR-139 §4.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.source_catalog import CatalogRef, CatalogRefusal, MemberState, SourceCatalog
from tests.support.source_catalog import c201_ref, catalog_object, source_group

T0 = datetime(2030, 1, 1, tzinfo=UTC)
REALM = "synthetic"
TENANT = "tenant-a"
STREAM = "acquisition_stream"


def _finishes(act: Callable[[], Any], seconds: float = 5.0) -> Any:
    """``act()``'s result; fails (never hangs) when it does not return in time (a deadlock)."""
    out: dict[str, Any] = {}

    def run() -> None:
        try:
            out["value"] = act()
        except BaseException as error:
            out["error"] = error

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    assert not worker.is_alive(), "the catalog deadlocked calling a member resolver"
    if "error" in out:
        raise out["error"]
    return out.get("value")


def _world() -> tuple[SourceCatalog, Any, list[str]]:
    catalog = SourceCatalog()
    distribution = catalog.create_object(
        REALM, catalog_object("distribution"), "a", "c", T0, tenant_id=TENANT
    )
    seen: list[str] = []

    def resolver(realm: str, tenant_id: str | None, ref: CatalogRef) -> str:
        # The stream's owner reads the catalog back: the distribution its stream reads.
        state = catalog.record(realm, distribution.ref.id)
        eligibility = catalog.member_state(realm, distribution.ref, tenant_id=tenant_id)
        seen.append(f"{state is not None}:{eligibility}")
        return "current"

    catalog.register_member_kind(STREAM, resolver)
    return catalog, distribution, seen


def test_a_resolver_that_reads_the_catalog_back_never_deadlocks() -> None:
    catalog, _, seen = _world()
    stream = c201_ref(STREAM, "s-1", "1")
    group = _finishes(
        lambda: catalog.create_group(REALM, source_group([stream]), "a", "g", T0, tenant_id=TENANT)
    )
    revised = _finishes(
        lambda: catalog.revise_group(
            REALM, group.ref.id, group.body(), "a", "r", T0, tenant_id=TENANT
        )
    )
    resolved = _finishes(
        lambda: catalog.resolve_group(
            REALM, group.ref.id, revised.ref, (), "a", "x", T0, tenant_id=TENANT
        )
    )
    assert (
        _finishes(lambda: catalog.member_state(REALM, CatalogRef.of(stream), tenant_id=TENANT))
        == "current"
    )
    assert resolved.members == (MemberState(CatalogRef.of(stream), "current"),)
    assert seen == ["True:current"] * 4


def test_a_head_changed_while_the_resolver_ran_is_refused() -> None:
    catalog = SourceCatalog()
    racing: dict[str, Any] = {}

    def changing(realm: str, tenant_id: str | None, ref: CatalogRef) -> str:
        group = racing.pop("group", None)
        if group is not None:  # another command re-freezes the group meanwhile
            catalog.revise_group(REALM, group.ref.id, group.body(), "b", "r", T0, tenant_id=TENANT)
        return "current"

    catalog.register_member_kind(STREAM, changing)
    stream = c201_ref(STREAM, "s-1", "1")
    group = catalog.create_group(REALM, source_group([stream]), "a", "g", T0, tenant_id=TENANT)
    racing["group"] = group
    with pytest.raises(CatalogRefusal, match="target_not_head"):
        _finishes(
            lambda: catalog.resolve_group(
                REALM, group.ref.id, group.ref, (), "a", "x", T0, tenant_id=TENANT
            )
        )
    state = catalog.record(REALM, group.ref.id)
    assert state is not None and [e.action for e in state.events] == ["create", "revise"]
