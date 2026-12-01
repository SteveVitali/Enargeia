"""G5 evidence read by its exact document ID is tenantless too (ADR-121 §4).

ADR-120 §5 pinned ``tenant_id IS NULL`` in the G5 readers that find evidence by type, prefix and
body. The readers that look a document up by its exact ID (the fence evidence, the deployment
mutation's evidence and the retirement evidence after a lost commit acknowledgement) relied on the
ID alone. A document ID is a global primary key, so a tenant-carrying document holding the ID
first (a squat) is the only look-alike there can be; each case below plants one as the superuser
and shows the reader ignores it, and each control plants the same document tenantless and shows
it is read, so the pin is what excludes the look-alike.

One database per test: the retirement case runs an RB7, whose kept controller scope must be
control-only (one deployment per database). Isolated fixture layer over local PostgreSQL and the
in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    DeploymentMutation,
    HeadKey,
    fence_document_id,
    fence_evidence,
    fence_recorded,
    fence_recorded_at,
    global_deny,
    scope_retired,
)
from engine.current_control.readmission import retirement_document_id
from tests.support.current_control import (
    INCARNATION,
    ControlWorld,
    mirror_controller_scope,
    refusal_code,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"
TENANTS = [None, "t1"]


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test (the RB7 case keeps a control-only controller scope)."""
    return control_db_factory()


@pytest.fixture
def admin(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Callable[[], Any]:
    """``with admin() as conn``: a superuser connection to this test's database."""

    @contextmanager
    def connect() -> Iterator[Connection]:
        with pg_cluster.role_conn(control_db.name, None) as conn:
            yield conn

    return connect


def _document(
    admin: Connection, document_id: str, record_type: str, body: dict[str, Any],
    tenant: str | None,
) -> None:  # fmt: skip
    admin.execute(
        b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        b" SELECT %s, record_type, schema_uri, %s::jsonb, repeat('a', 64), %s, 'vr-policy',"
        b" 'vr-retention', now() FROM j1_contract.schema_catalog WHERE record_type = %s",
        (document_id, json.dumps(body), tenant, record_type),
    )


def _rb7_mutation(
    w: ControlWorld, conn: Connection, **controller: Any
) -> tuple[DeploymentMutation, Any]:
    """Fence the deployment and build (not run) one RB7 deployment mutation on ``conn``."""
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(**controller), request, w.claim,
                            recovery_fence=fence)  # fmt: skip
    return dm, session


@pytest.mark.parametrize("tenant", TENANTS)
def test_the_fence_readers_ignore_a_tenant_document_at_the_fence_id(
    admin: Callable[[], Any], control_world: ControlWorld, other_conn: Connection,
    tenant: str | None,
) -> None:  # fmt: skip
    """``fence_recorded``, ``fence_evidence`` and ``fence_recorded_at`` read the fence's
    evidence by its exact ID: a tenant's document there (with the exact blocked deployment head
    as its body) is no fence; the same document tenantless is."""
    w = control_world
    until = w.clock() + timedelta(days=1)
    head = w._envelope(HeadKey.deployment(w.deployment), 1, "blocked", until)
    nonce = head.mutation_nonce
    with admin() as a:
        _document(a, fence_document_id(w.deployment, INCARNATION, nonce), "G5.WitnessEnvelope",
                  head.to_json(), tenant)  # fmt: skip
        a.commit()
    found = (
        fence_recorded(other_conn, w.deployment, INCARNATION, nonce),
        fence_evidence(other_conn, w.deployment, INCARNATION, nonce),
        fence_recorded_at(other_conn, w.deployment, INCARNATION, nonce),
    )
    other_conn.rollback()
    if tenant is None:
        assert found[0] is True
        assert found[1] == head
        assert found[2] is not None
    else:
        assert found == (False, None, None)


@pytest.mark.parametrize("tenant", TENANTS)
def test_a_document_squatting_the_deployment_evidence_id_is_never_this_mutations(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], tenant: str | None,
) -> None:  # fmt: skip
    """A document already at the deployment mutation's evidence ID with its exact fingerprint:
    tenantless it is this mutation's own earlier prepare (``already_prepared``), and it counts as
    the global deny being held by this mutation; a tenant's look-alike is neither (the deny is
    ``fingerprint_conflict`` and ``require_held`` refuses ``deployment_not_held``)."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    dm, session = _rb7_mutation(w, connect_writer())
    m = dm.request.deployment.mutation
    with admin() as a:
        _document(a, dm.evidence_id, "G5.ControlMutation", m.to_json(), tenant)
        a.commit()
    with session.transaction() as conn:
        held = refusal_code(lambda: dm.require_held(conn))
    denied = refusal_code(dm.deny)
    session.close()
    if tenant is None:
        assert (held, denied) == ("ok:None", "already_prepared")
    else:
        assert (held, denied) == ("deployment_not_held", "fingerprint_conflict")


def test_a_tenant_document_squatting_a_retirement_id_is_no_retirement(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """When committing a retirement fails, the controller reads whether the retirement evidence
    exists (a lost commit acknowledgement). Here every retirement ID the controller could pick
    is already held by a tenant's document, so every retirement insert fails: the tenant's
    document is not this controller's retirement, the scope is never recorded as retired and is
    still not retired."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    scope = w.scopes[0]
    with admin() as a:

        def squatting_nonce() -> str:
            nonce = secrets.token_hex(16)
            _document(a, retirement_document_id(w.deployment, scope, nonce),
                      "G5.WitnessEnvelope", {"phase": "blocked", "scope_id": scope,
                                             "deployment_id": w.deployment}, "t1")  # fmt: skip
            a.commit()
            return nonce

        dm, session = _rb7_mutation(w, connect_writer(), nonce=squatting_nonce)
        refusal_code(dm.run)
        session.close()
    assert scope not in dm.retirement_recorded
    assert scope_retired(other_conn, scope) is False
    other_conn.rollback()
