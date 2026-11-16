"""The closed catalog equals the pinned FUND03 packet exactly (G3, J1 extension, E201)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import pytest

from engine.foundation.fund03 import catalog
from engine.foundation.fund03.catalog import (
    OPERATIONS,
    ROLE_PERMISSIONS,
    Purpose,
    TransitionRefusedError,
    require_transition,
)

from .conftest import packet_contracts

ROOTS = packet_contracts()


def root(selector: str) -> Any:
    (value,) = [r["value"] for r in ROOTS if r["source"]["selector"] == selector]
    return value


def test_permission_catalog_is_exact_and_closed() -> None:
    assert list(catalog.G3_PERMISSIONS) == root("/permission_catalog")
    ext = root("/permission_extension")
    assert list(catalog.J1_CUSTOMER_PERMISSIONS) == ext["customer"]
    j1 = root("/effective_security_schema")["$defs"]
    assert (
        frozenset(j1["SecurityContext"]["properties"]["scopes"]["items"]["enum"])
        == catalog.PERMISSIONS
    )
    api = j1["CredentialMetadata"]["allOf"][1]["then"]["properties"]["scopes"]["items"]["enum"]
    assert frozenset(api) == catalog.API_KEY_SCOPES
    assert ext["api_key_additions"] == [] and ext["tenant_reader_additions"] == []


def test_role_allowlists_are_g3_plus_the_j1_owner_additions_only() -> None:
    g3 = root("/role_permissions")
    assert {k: list(v) for k, v in catalog.G3_ROLE_PERMISSIONS.items()} == g3
    additions = root("/permission_extension")["role_additions"]
    for role, perms in g3.items():
        extra = set(additions.get(role, [])) if role == "tenant_owner" else set()
        assert ROLE_PERMISSIONS[role] == frozenset(perms) | extra
    # Publication roles are a separate operator registry, never customer roles.
    for role in ("publication_owner", "rights_reviewer", "security_reviewer"):
        assert role not in ROLE_PERMISSIONS
        assert catalog.OPERATOR_PUBLICATION_PERMISSIONS[role] == frozenset(additions[role])
    assert root("/role_qualifiers")["tenant_reader"].startswith("disabled")
    assert {"tenant_reader"} == catalog.DISABLED_ROLES


def test_operations_match_g3_endpoints_and_the_j1_operation_map() -> None:
    for row in root("/endpoint_permissions"):
        op = OPERATIONS[row["operation_id"]]
        assert (op.method, op.path, op.permission) == (
            row["method"],
            row["path"],
            row["permission"],
        )
        assert op.purpose.value == row["allowed_purpose"]
        assert op.corrective_lane == ("corrective_lane" in row)
        assert op.recent_auth == op.api_delegation == ("step_up" in row)
    for op_id, (perm, purpose, kind, *rest) in root("/permission_extension")[
        "operation_map"
    ].items():
        op = OPERATIONS[op_id]
        assert (op.permission, op.purpose.value) == (perm, purpose)
        assert op.credential_kinds == {kind}
        assert op.recent_auth == ("recent_auth300s" in rest)
    release = root("/effective_security_schema")["$defs"]["ReleaseCheck"]["properties"]
    assert set(OPERATIONS) == set(release["operation_id"]["enum"])
    corrective = {
        r["operation_id"] for r in root("/endpoint_permissions") if "corrective_lane" in r
    }
    assert corrective == catalog.CORRECTIVE_OPERATIONS


def test_every_operation_permission_matches_its_closed_purpose() -> None:
    allof = root("/effective_security_schema")["$defs"]["ReleaseCheck"]["allOf"]
    for clause in allof:
        purpose = Purpose(clause["if"]["properties"]["purpose"]["const"])
        action = clause["then"]["properties"]["action"]
        allowed = set(action.get("enum", [action.get("const")]))
        assert catalog.PURPOSE_ACTIONS[purpose] == allowed
    for op in OPERATIONS.values():
        assert op.permission in catalog.PURPOSE_ACTIONS[op.purpose]
        if "api_key" in op.credential_kinds:
            assert op.permission in catalog.API_KEY_SCOPES


def test_lifecycles_and_limits_are_exact() -> None:
    assert {k: {s: list(t) for s, t in g.items()} for k, g in catalog.LIFECYCLES.items()} == root(
        "/lifecycle"
    )
    limits = dict(root("/proposed_limits"))
    for key in ("status", "adoption"):
        limits.pop(key)
    assert asdict(catalog.LIMITS) == limits


def test_e201_authoring_kind_permissions_are_exact_and_closed() -> None:
    expected = root("/x-authoring-kind-permissions")
    assert {k: dict(v) for k, v in catalog.AUTHORING_KIND_PERMISSIONS.items()} == expected
    assert catalog.authoring_permission("KnowledgeDefinition", "author") == "engine.meaning.author"
    assert catalog.authoring_permission("RepairProposalDraft", "author") == catalog.OWNING_COMMAND
    with pytest.raises(KeyError):
        catalog.authoring_permission("ArbitraryUri", "author")
    with pytest.raises(KeyError):
        catalog.authoring_permission("KnowledgeDefinition", "admin")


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
    for name, graph in catalog.LIFECYCLES.items():
        for state, nexts in graph.items():
            for new in nexts:
                require_transition(name, state, new)
