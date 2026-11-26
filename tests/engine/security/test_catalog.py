"""The closed catalog equals the pinned security packet exactly (G3, J1 extension, E201)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import pytest

from engine.security import permissions
from engine.security.limits import LIMITS
from engine.security.permissions import (
    OPERATIONS,
    ROLE_PERMISSIONS,
    Purpose,
    TransitionRefusedError,
    require_transition,
)


def test_permission_catalog_is_exact_and_closed(packet_root: Callable[[str], Any]) -> None:
    assert list(permissions.G3_PERMISSIONS) == packet_root("/permission_catalog")
    ext = packet_root("/permission_extension")
    assert list(permissions.J1_CUSTOMER_PERMISSIONS) == ext["customer"]
    j1 = packet_root("/effective_security_schema")["$defs"]
    assert (
        frozenset(j1["SecurityContext"]["properties"]["scopes"]["items"]["enum"])
        == permissions.PERMISSIONS
    )
    api = j1["CredentialMetadata"]["allOf"][1]["then"]["properties"]["scopes"]["items"]["enum"]
    assert frozenset(api) == permissions.API_KEY_SCOPES
    assert ext["api_key_additions"] == [] and ext["tenant_reader_additions"] == []


def test_role_allowlists_are_g3_plus_the_j1_owner_additions_only(
    packet_root: Callable[[str], Any],
) -> None:
    g3 = packet_root("/role_permissions")
    assert {k: list(v) for k, v in permissions.G3_ROLE_PERMISSIONS.items()} == g3
    additions = packet_root("/permission_extension")["role_additions"]
    for role, perms in g3.items():
        extra = set(additions.get(role, [])) if role == "tenant_owner" else set()
        assert ROLE_PERMISSIONS[role] == frozenset(perms) | extra
    # Publication roles are a separate operator registry, never customer roles.
    for role in ("publication_owner", "rights_reviewer", "security_reviewer"):
        assert role not in ROLE_PERMISSIONS
        assert permissions.OPERATOR_PUBLICATION_PERMISSIONS[role] == frozenset(additions[role])
    assert packet_root("/role_qualifiers")["tenant_reader"].startswith("disabled")
    assert {"tenant_reader"} == permissions.DISABLED_ROLES


def test_operations_match_g3_endpoints_and_the_j1_operation_map(
    packet_root: Callable[[str], Any],
) -> None:
    for row in packet_root("/endpoint_permissions"):
        op = OPERATIONS[row["operation_id"]]
        assert (op.method, op.path, op.permission) == (
            row["method"],
            row["path"],
            row["permission"],
        )
        assert op.purpose.value == row["allowed_purpose"]
        assert op.corrective_lane == ("corrective_lane" in row)
        assert op.recent_auth == op.api_delegation == ("step_up" in row)
    for op_id, (perm, purpose, kind, *rest) in packet_root("/permission_extension")[
        "operation_map"
    ].items():
        op = OPERATIONS[op_id]
        assert (op.permission, op.purpose.value) == (perm, purpose)
        assert op.credential_kinds == {kind}
        assert op.recent_auth == ("recent_auth300s" in rest)
    release = packet_root("/effective_security_schema")["$defs"]["ReleaseCheck"]["properties"]
    assert set(OPERATIONS) == set(release["operation_id"]["enum"])
    corrective = {
        r["operation_id"] for r in packet_root("/endpoint_permissions") if "corrective_lane" in r
    }
    assert corrective == permissions.CORRECTIVE_OPERATIONS


def test_every_operation_permission_matches_its_closed_purpose(
    packet_root: Callable[[str], Any],
) -> None:
    allof = packet_root("/effective_security_schema")["$defs"]["ReleaseCheck"]["allOf"]
    for clause in allof:
        purpose = Purpose(clause["if"]["properties"]["purpose"]["const"])
        action = clause["then"]["properties"]["action"]
        allowed = set(action.get("enum", [action.get("const")]))
        assert permissions.PURPOSE_ACTIONS[purpose] == allowed
    for op in OPERATIONS.values():
        assert op.permission in permissions.PURPOSE_ACTIONS[op.purpose]
        if "api_key" in op.credential_kinds:
            assert op.permission in permissions.API_KEY_SCOPES


def test_lifecycles_and_limits_are_exact(packet_root: Callable[[str], Any]) -> None:
    assert {
        k: {s: list(t) for s, t in g.items()} for k, g in permissions.LIFECYCLES.items()
    } == packet_root("/lifecycle")
    limits = dict(packet_root("/proposed_limits"))
    for key in ("status", "adoption"):
        limits.pop(key)
    assert asdict(LIMITS) == limits


def test_e201_authoring_kind_permissions_are_exact_and_closed(
    packet_root: Callable[[str], Any],
) -> None:
    expected = packet_root("/x-authoring-kind-permissions")
    assert {k: dict(v) for k, v in permissions.AUTHORING_KIND_PERMISSIONS.items()} == expected
    assert (
        permissions.authoring_permission("KnowledgeDefinition", "author") == "engine.meaning.author"
    )
    assert (
        permissions.authoring_permission("RepairProposalDraft", "author")
        == permissions.OWNING_COMMAND
    )
    with pytest.raises(KeyError):
        permissions.authoring_permission("ArbitraryUri", "author")
    with pytest.raises(KeyError):
        permissions.authoring_permission("KnowledgeDefinition", "admin")


@pytest.mark.parametrize(
    ("lifecycle", "current", "new"),
    [
        ("principal", "erased", "active"),
        ("principal", "pending_verification", "suspended"),
        ("recovery", "consumed", "pending"),
        ("recovery", "pending", "consumed"),
        ("privacy", "requested", "completed"),
        ("privacy", "completed", "processing"),
    ],
)
def test_lifecycle_refuses_every_unlisted_transition(
    lifecycle: str, current: str, new: str
) -> None:
    with pytest.raises(TransitionRefusedError):
        require_transition(lifecycle, current, new)


def test_lifecycle_allows_listed_transitions() -> None:
    for name, graph in permissions.LIFECYCLES.items():
        for state, nexts in graph.items():
            for new in nexts:
                require_transition(name, state, new)
