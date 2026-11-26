"""Separate service credentials, capability envelopes, support grants and agent tools (AC4).

Declared configuration and credential separation on actual code; actual egress namespaces, OS
sandbox limits and deployed roles are OPS04/H101 evidence (D-FUND03-1). G3-SEC-11/13/31/33.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.security.permissions import ROLE_PERMISSIONS, SERVICE_ROLES
from engine.security.service_credentials import (
    CAPABILITIES,
    PRIVILEGED_FUNCTIONS,
    ServiceAuthError,
    ServiceRegistry,
    SupportGrant,
    agent_tool_allowed,
    support_read_allowed,
)
from engine.security.tokens import DigestKey

from .conftest import T0


def test_every_service_function_has_its_own_credential_and_exact_permissions() -> None:
    registry = ServiceRegistry(DigestKey.generate())
    issued = {role: registry.issue(role) for role in sorted(SERVICE_ROLES)}
    for role, (_, secret) in issued.items():
        principal = registry.authenticate(secret, role)
        assert principal.role == role and principal.permissions == ROLE_PERMISSIONS[role]
        for other in SERVICE_ROLES - {role}:
            with pytest.raises(ServiceAuthError):
                registry.authenticate(secret, other)  # no identity substitution
    gateway = registry.authenticate(issued["serving_gateway"][1], "serving_gateway")
    for permission in ("records.commit", "policy.manage", "release.deploy", "source.fetch",
                       "provider.reconcile", "backup.restore"):  # fmt: skip
        with pytest.raises(ServiceAuthError):
            gateway.require(permission)
    with pytest.raises(ServiceAuthError):
        registry.issue("tenant_owner")
    with pytest.raises(ServiceAuthError):
        registry.authenticate("not-a-secret", "parser")


@pytest.mark.threat("G3-SEC-33")
def test_rotation_revokes_the_old_backing_credential() -> None:
    """G3-SEC-33: the old compromised credential fails; the new consumer works."""
    registry = ServiceRegistry(DigestKey.generate())
    old_id, old = registry.issue("collector")
    _, new = registry.issue("collector")
    registry.revoke(old_id)
    with pytest.raises(ServiceAuthError):
        registry.authenticate(old, "collector")
    assert registry.authenticate(new, "collector").role == "collector"
    # Another registry (another environment's digest key) never accepts this secret.
    with pytest.raises(ServiceAuthError):
        ServiceRegistry(DigestKey.generate()).authenticate(new, "collector")


@pytest.mark.threat("G3-SEC-08")
def test_capability_envelopes_keep_functions_apart() -> None:
    assert set(CAPABILITIES) == SERVICE_ROLES
    for role in ("parser", "agent_sandbox"):
        cap = CAPABILITIES[role]
        assert (cap.egress, cap.database, cap.secrets, cap.sandboxed) == (
            "none", "none", frozenset(), True,
        )  # fmt: skip
    assert CAPABILITIES["collector"].database == "none"
    assert CAPABILITIES["collector"].egress == "admitted_source_only"
    assert all(CAPABILITIES[r].egress == "none" for r in SERVICE_ROLES - {"collector"})
    gateway = CAPABILITIES["serving_gateway"].secrets
    for role in SERVICE_ROLES - {"serving_gateway"}:
        assert not gateway & CAPABILITIES[role].secrets  # no writer/provider/deploy/source secret
    assert {"deployer", "database_owner"} == PRIVILEGED_FUNCTIONS


@pytest.mark.threat("G3-SEC-31")
def test_support_grant_is_exact_time_bounded_and_never_secret() -> None:
    """G3-SEC-31: grant expiry or another tenant denies; secrets are never diagnostics."""
    registry = ServiceRegistry(DigestKey.generate())
    _, secret = registry.issue("support_operator")
    support = registry.authenticate(secret, "support_operator")
    grant = SupportGrant("g1", "tenant-a", "diagnose failed export", frozenset({"request_id"}),
                         T0, T0 + timedelta(hours=1))  # fmt: skip
    assert support_read_allowed(support, grant, "tenant-a", "request_id", T0)
    assert not support_read_allowed(support, grant, "tenant-b", "request_id", T0)
    assert not support_read_allowed(support, grant, "tenant-a", "references", T0)
    assert not support_read_allowed(support, grant, "tenant-a", "request_id", grant.expires_at)
    assert not support_read_allowed(support, None, "tenant-a", "request_id", T0)
    leaky = SupportGrant("g2", "tenant-a", "x", frozenset({"password_hash", "code"}), T0,
                         T0 + timedelta(hours=1))  # fmt: skip
    assert not support_read_allowed(support, leaky, "tenant-a", "password_hash", T0)
    _, gw = registry.issue("serving_gateway")
    assert not support_read_allowed(registry.authenticate(gw, "serving_gateway"), grant,
                                    "tenant-a", "request_id", T0)  # fmt: skip


@pytest.mark.threat("G3-SEC-11")
def test_untrusted_content_cannot_grant_agent_tools() -> None:
    """G3-SEC-11: only task-bound tools fixed outside the model; forbidden tools never bind."""
    task = frozenset({"read_fixture", "propose_patch", "network", "deploy", "http_get", "psql"})
    assert agent_tool_allowed("propose_patch", task)
    for tool in ("network", "deploy", "http_get", "psql", "sql", "credentials", "merge"):
        assert not agent_tool_allowed(tool, task)  # even when the task names it
    assert not agent_tool_allowed("read_production_db", task)  # not task-bound
