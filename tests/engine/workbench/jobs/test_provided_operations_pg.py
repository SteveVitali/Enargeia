"""The runtime and the capability read report an operation available only when it can be served.

An installed handler or a mounted read without its producer, or one that is always refused, is not
``available`` and keeps its capability from reading ``supported``.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench.commands import Ref
from engine.workbench.jobs import OWNED
from tests.support.jobs import (
    FixtureEvidence,
    FixtureOrigins,
    FixtureReferences,
    install,
)

pytestmark = pytest.mark.pg
ALWAYS_REFUSED = {"arch_c11_4", "arch_c11_5", "c201_ui10_4"}
UNPRODUCED = {"c201_ui10_1", "c201_ui10_2", "c201_ui10_3", "c201_ui16_4", "arch_c12_5",
              "c201_ui16_6"}  # fmt: skip


def _installed(http) -> set[str]:
    return {op for op in OWNED if http.mount.installed(op)}


def test_operations_without_a_producer_are_not_installed(jobs_http):
    """The fixture mount has a worker, reconcilers and budget owners but no other owner's seam."""
    assert set(OWNED) - _installed(jobs_http) == ALWAYS_REFUSED | UNPRODUCED


def test_each_connected_producer_installs_its_operations(jobs_http):
    """With every seam connected only the operations no contract can serve stay out."""
    owner = jobs_http.world.owner
    owner.origin_source, owner.rate_references = FixtureOrigins(), FixtureReferences()
    owner.decision_evidence = FixtureEvidence()
    owner.allocation_policy = Ref("urn:test", "AllocationPolicy", "a", "1", "f" * 64)
    jobs_http.mount.command_registry = install(owner)
    assert set(OWNED) - _installed(jobs_http) == ALWAYS_REFUSED
    owner.budget_owners = frozenset()
    owner.reconcilers, owner.wake = {}, None
    assert set(OWNED) - _installed(jobs_http) == ALWAYS_REFUSED | {
        "arch_c12_5",
        "c201_ui16_6",
        "arch_c11_7",
        "arch_c11_8",
    }


def test_the_capability_read_shows_them_unsupported(jobs_http):
    """``GET /v1/engine/capabilities`` lists each owned operation as this mount serves it, and a
    capability with an unserved operation is not ``supported``."""
    provider = jobs_http.provider
    grant = provider.grant
    provider.current = lambda context, realm, purpose, now: replace(
        grant, purpose=purpose, operations=grant.operations | {"arch_c01_4"}
    )
    page = json.loads(jobs_http.session.get("/v1/engine/capabilities").content)
    rows = {row["capability_id"]: row for row in page["items"]}
    shown = {o["operation_id"]: o["state"] for row in rows.values() for o in row["operations"]}
    unsupported = {op for op in OWNED if shown[op] == "unsupported"}
    assert unsupported == ALWAYS_REFUSED | UNPRODUCED
    for capability in ("ARCH-C11", "ARCH-C12", "C201-UI16"):
        assert rows[capability]["feature_state"] == "disabled"
    assert rows["C201-UI10"]["feature_state"] == "future_unimplemented"
