"""G5 evidence is tenantless: a tenant's look-alike document never counts (ADR-120 §5).

The controller records every G5 document (fences, retirements, readmission heads, control
mutations) with ``tenant_id`` NULL. The operational controller role sees every tenant's rows
(BYPASSRLS, ADR-119 §7), so the readers that find G5 evidence by type, prefix and body
(``retired_sql``, ``fenced_sql``, ``lost_context_fence``, ``readmission_record``) pin
``tenant_id IS NULL`` instead of relying on row security to hide a tenant's document that
imitates one. Each case inserts a tenant-carrying look-alike as the superuser and shows the
reader ignores it; the readmission case also shows a tenantless pair is read, so the pin is what
excludes the look-alike.

Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    lost_context_fence,
    readmission_record,
    recovery_fenced,
    scope_retired,
)
from engine.current_control.readmission import ADMITTED_KIND, READMISSION_KIND, RETIRED_KIND
from tests.support.current_control import INCARNATION, ControlWorld, row
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]


@pytest.fixture
def admin(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Callable[[], Any]:
    """``with admin() as conn``: a superuser connection to the module's database."""

    @contextmanager
    def connect() -> Iterator[Connection]:
        with pg_cluster.role_conn(control_db.name, None) as conn:
            yield conn

    return connect


def _document(
    admin: Connection, document_id: str, record_type: str, body: dict[str, object],
    tenant: str | None,
) -> None:  # fmt: skip
    admin.execute(
        b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        b" SELECT %s, record_type, schema_uri, %s::jsonb, repeat('a', 64), %s, 'vr-policy',"
        b" 'vr-retention', now() FROM j1_contract.schema_catalog WHERE record_type = %s",
        (document_id, json.dumps(body), tenant, record_type),
    )


def test_a_tenant_retirement_look_alike_does_not_retire_a_scope(
    admin: Callable[[], Any], control_world: ControlWorld, other_conn: Connection
) -> None:
    w = control_world
    scope = w.scopes[0]
    with admin() as a:
        _document(a, f"{RETIRED_KIND}:look-alike-{w.uid}", "G5.WitnessEnvelope",
                  {"phase": "blocked", "scope_id": scope, "deployment_id": w.deployment},
                  "t1")  # fmt: skip
        a.commit()
    assert scope_retired(other_conn, scope) is False
    other_conn.rollback()
    assert scope in w.inventory()  # still this deployment's inventory


def test_a_tenant_fence_look_alike_fences_nothing(
    admin: Callable[[], Any], control_world: ControlWorld, other_conn: Connection
) -> None:
    w = control_world
    etag = row(other_conn, "SELECT witness_etag FROM j1_contract.recovery_incarnation"
               " WHERE deployment_id=%s", w.deployment)  # fmt: skip
    with admin() as a:
        _document(a, f"recovery-fence:look-alike-{w.uid}", "G5.WitnessEnvelope",
                  {"scope_id": "@deployment", "phase": "blocked", "deployment_id": w.deployment,
                   "incarnation": INCARNATION, "revision": 1, "mutation_nonce": "look-alike"},
                  "t1")  # fmt: skip
        a.commit()
    assert recovery_fenced(other_conn, w.deployment, INCARNATION) is False
    assert lost_context_fence(other_conn, w.deployment, etag) is None
    other_conn.rollback()


@pytest.mark.parametrize("look_alike", ["head", "mutation", "retired", "admitted"])
def test_a_tenant_readmission_look_alike_is_not_read(
    admin: Callable[[], Any], control_world: ControlWorld, other_conn: Connection,
    look_alike: str,
) -> None:  # fmt: skip
    """A readmission record is a ready deployment head on the active incarnation plus the
    ``recover_incarnation`` control mutation it names; its retired and admitted lists are
    retirement and readmitted-scope documents carrying its fingerprint and digest. With every
    part tenantless the record is read; when the head or the mutation is a tenant's look-alike
    there is no record, and a tenant's retirement or admitted-scope look-alike is not listed."""
    w = control_world
    u = w.uid
    tenant = {part: ("t1" if part == look_alike else None)
              for part in ("head", "mutation", "retired", "admitted")}  # fmt: skip
    fingerprint, digest = f"fp-{u}", f"digest-{u}"
    with admin() as a:
        _document(a, f"{READMISSION_KIND}:look-alike-{u}", "G5.WitnessEnvelope",
                  {"scope_id": "@deployment", "phase": "ready", "deployment_id": w.deployment,
                   "incarnation": INCARNATION, "snapshot_digest": digest,
                   "request_fingerprint": fingerprint}, tenant["head"])  # fmt: skip
        _document(a, f"mutation-look-alike-{u}", "G5.ControlMutation",
                  {"scope_id": "@deployment", "operation": "recover_incarnation",
                   "fingerprint": fingerprint, "old_incarnation": "inc-0"},
                  tenant["mutation"])  # fmt: skip
        _document(a, f"{RETIRED_KIND}:look-alike-{u}", "G5.WitnessEnvelope",
                  {"scope_id": f"gone-{u}", "phase": "blocked", "deployment_id": w.deployment,
                   "request_fingerprint": fingerprint}, tenant["retired"])  # fmt: skip
        _document(a, f"{ADMITTED_KIND}:look-alike-{u}", "G5.WitnessEnvelope",
                  {"scope_id": f"new-{u}", "phase": "ready", "deployment_id": w.deployment,
                   "incarnation": INCARNATION, "coverage_manifest_digest": digest},
                  tenant["admitted"])  # fmt: skip
        a.commit()
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    if look_alike in ("head", "mutation"):
        assert record is None
        return
    assert record is not None
    assert (record.old_incarnation, record.new_incarnation) == ("inc-0", INCARNATION)
    found = {"retired": record.retired, "admitted": record.admitted}
    expected = {"retired": (f"gone-{u}",), "admitted": (f"new-{u}",)}
    expected[look_alike] = ()
    assert found == expected
