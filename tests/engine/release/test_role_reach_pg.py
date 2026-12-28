"""A role that can reach a superuser or BYPASSRLS role by membership or ``SET ROLE`` is a
mismatch in the compatibility matrix (ADR-222 §3; review MAJOR-3 companion, audit M5)."""

from __future__ import annotations

import secrets

import pytest

from engine.release import CompatibilityRefused, build_matrix, observe_roles, require_verified
from tests.support.postgres import PgCluster

pytestmark = pytest.mark.pg


def _matrix(conn, names):
    roles = observe_roles(conn, names)
    return build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                        roles=roles)  # fmt: skip


@pytest.mark.parametrize(
    ("target", "grant"),
    [
        ("SUPERUSER", "GRANT {boss} TO {member}"),
        ("SUPERUSER", "GRANT {boss} TO {member} WITH INHERIT FALSE, SET TRUE"),
        ("SUPERUSER", "GRANT {middle} TO {member}; GRANT {boss} TO {middle}"),
        ("BYPASSRLS", "GRANT {boss} TO {member} WITH INHERIT FALSE, SET FALSE"),
    ],
    ids=["member", "set-role-only", "indirect", "bypassrls-membership"],
)
def test_a_role_reaching_a_privileged_role_is_a_mismatch(
    pg_cluster: PgCluster, target: str, grant: str
) -> None:
    tag = secrets.token_hex(4)
    names = {k: f"reach_{k}_{tag}" for k in ("boss", "middle", "member", "plain")}
    pg_cluster.admin_execute(f"CREATE ROLE {names['boss']} NOLOGIN {target}")
    for key in ("middle", "member", "plain"):
        pg_cluster.admin_execute(f"CREATE ROLE {names[key]} NOLOGIN NOSUPERUSER NOBYPASSRLS")
    pg_cluster.adopt_roles(list(names.values()))
    for statement in grant.format(**names).split("; "):
        pg_cluster.admin_execute(statement)
    db = pg_cluster.database("role_reach")
    with pg_cluster.role_conn(db, None) as admin:
        m = _matrix(admin, [names["member"], names["plain"]])
    member = m.entry(f"role:{names['member']}")
    assert member is not None
    assert (member.state, member.reason) == ("mismatch", "role_reaches_privileged")
    with pytest.raises(CompatibilityRefused, match="component_mismatch"):
        require_verified(m, [f"role:{names['member']}"], evidence_class="fixture")
    require_verified(m, [f"role:{names['plain']}"], evidence_class="fixture")
