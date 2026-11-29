"""Every operation acts only for its context's scope and tenant, and derived identifiers never
collide (ADR-107). One connection, rolled back.

A second scope ``s2`` of tenant ``t1`` is answered from ``s1`` exactly as a missing one is.

A second tenant ``t2`` is added in the same scope ``s1`` with its own F1 use evaluation and F6
retention disposition (row security hides ``t1``'s, so a ``t2`` document cannot cite them); acting
as ``t2`` sets the transaction's tenant context (document row security admits only that tenant's
documents) and uses a context naming ``t2``. Another tenant's jobs, cancellation scopes and roots
are answered exactly as missing ones are.
"""

from __future__ import annotations

import psycopg
import pytest

from engine import execution as ex
from engine.execution import AttemptOutcome, ExecutionRefusal, RecordAuthority
from tests.engine.execution.support import job_rows, ledger_columns, make_control_available, value
from tests.support.database.contract_rows import CoreContractRows
from tests.support.execution import AUTHORITY, attempt, context, plan
from tests.support.postgres import Connection

pytestmark = pytest.mark.pg


def refused(code: str):  # type: ignore[no-untyped-def]
    return pytest.raises(ExecutionRefusal, match=f"^{code}")


def add_tenant(conn: Connection, tenant_id: str) -> RecordAuthority:
    """Tenant ``tenant_id`` with its own F1 and F6 records in scope ``s1``; the tenant context is
    restored to ``t1``."""
    rows = CoreContractRows(conn, integrated=True, seed=False)
    rows.tenant(tenant_id)
    rows.tenant_context(tenant_id)
    authority = RecordAuthority(
        rows.validated_record(
            f"vr-policy-{tenant_id}", "F1.UseEvaluation", body={"id": f"vr-policy-{tenant_id}"},
            tenant_id=tenant_id,
        ),
        rows.validated_record(
            f"vr-retention-{tenant_id}", "F6.RetentionDisposition", body={"id": tenant_id},
            tenant_id=tenant_id,
        ),
    )  # fmt: skip
    rows.tenant_context("t1")
    return authority


def act_as(conn: Connection, tenant_id: str) -> ex.CurrentContext:
    conn.execute(b"SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
    return context(tenant_id=tenant_id)


def test_another_tenant_cannot_act_on_or_probe_a_tenants_jobs(execution_conn: Connection) -> None:
    """``t2`` gets ``job_missing`` / ``cancellation_missing`` / ``absent`` for ``t1``'s job,
    cancellation scope and root, as for identifiers that do not exist, and changes nothing."""
    conn = execution_conn
    ex.register_job(conn, plan(), AUTHORITY, context())
    got = ex.claim(conn, "job-a", "a1", attempt(), context())
    add_tenant(conn, "t2")
    t2 = act_as(conn, "t2")
    stopped = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt())
    for job_id in ("job-a", "job-none"):
        with refused("job_missing"):
            ex.renew(conn, job_id, got.fence, t2)
        with refused("job_missing"):
            ex.reclaim(conn, job_id, t2)
        with refused("job_missing"):
            ex.complete_cancellation(conn, job_id, got.fence, stopped, t2)
        with refused("job_missing"):
            ex.finish(conn, job_id, got.fence, stopped, t2)
    for scope in ("cancel-job-a", "cancel-none"):
        with refused("cancellation_missing"):
            ex.cancel(conn, scope, "authority:t2", t2)
    assert ex.root_budget_state(conn, "ledger-job-a", t2) == "absent"
    assert ex.root_budget_state(conn, "ledger-none", t2) == "absent"
    act_as(conn, "t1")
    rows = job_rows(conn, "job-a")
    assert (rows.state, rows.lease_fence, rows.claim_state) == ("running", got.fence, "active")
    generation = value(
        conn,
        "SELECT generation FROM j1_contract.cancellation_scope"
        " WHERE cancellation_scope_id='cancel-job-a'",
    )
    assert generation == 0


def test_admission_never_consults_or_joins_another_tenants_rows(
    execution_conn: Connection,
) -> None:
    """A ``t2`` root cannot join ``t1``'s cancellation scope; a dependency on ``t1``'s job is
    refused as an unknown job; the same effect key is ``t2``'s own job, never a conflict with
    or a return of ``t1``'s."""
    conn = execution_conn
    ex.register_job(conn, plan(), AUTHORITY, context())
    t2_authority = add_tenant(conn, "t2")
    t2 = act_as(conn, "t2")
    joining = plan("job-t2", tenant_id="t2", cancellation="cancel-job-a", lease_key="lease-t2")
    with refused("cancellation_exists"):
        ex.register_job(conn, joining, t2_authority, t2)
    for target in ("job-a", "job-none"):
        dependent = plan(
            "job-t2", tenant_id="t2", lease_key="lease-t2",
            dependencies=(ex.Dependency(target, True, "captured"),),
        )  # fmt: skip
        with refused("plan_rejected"):
            ex.register_job(conn, dependent, t2_authority, t2)
    for parent in ("job-a", "job-none"):
        child = plan("job-t2c", parent=parent, tenant_id="t2", lease_key="lease-t2c")
        with refused("child_mismatch"):
            ex.register_job(conn, child, t2_authority, t2)
    same_key = plan(
        "job-t2", tenant_id="t2", effect_key="effect-job-a", payload_digest="b" * 64,
        lease_key="lease-t2",
    )  # fmt: skip
    assert ex.register_job(conn, same_key, t2_authority, t2) == ex.Registration(
        "job-t2", "ready", True
    )
    act_as(conn, "t1")
    assert value(conn, "SELECT count(*) FROM j1_contract.job WHERE tenant_id='t1'") == 1
    assert ex.register_job(conn, plan(), AUTHORITY, context()).job_id == "job-a"


def test_identifiers_joined_by_separators_never_collide(execution_conn: Connection) -> None:
    """Root ``x`` attempt ``b/c`` and its child ``x/b`` attempt ``c`` share one root ledger but
    not a reservation; roots ``p`` attempt ``q:r`` and ``p:q`` attempt ``r`` never share an
    attempt document (the separator-joined forms collided)."""
    conn = execution_conn
    for job in (
        plan("x", lease_key="lx"),
        plan("x/b", parent="x", lease_key="lxb"),
        plan("p", lease_key="lp"),
        plan("p:q", lease_key="lpq"),
    ):
        ex.register_job(conn, job, AUTHORITY, context())
    ex.claim(conn, "x", "b/c", attempt(), context())
    ex.claim(conn, "x/b", "c", attempt(), context())
    reserved = ledger_columns(conn, "ledger-x")[1]
    assert set(reserved) == {
        ex.scoped_ref("attempt", "x", "b/c"),
        ex.scoped_ref("attempt", "x/b", "c"),
    }
    ex.claim(conn, "p", "q:r", attempt(), context())
    ex.claim(conn, "p:q", "r", attempt(), context())
    claims = value(
        conn,
        "SELECT count(*) FROM j1_contract.document WHERE record_type='G4.Attempt'"
        " AND document_id LIKE '%%#claim'",
    )
    assert claims == 4


def test_another_scopes_jobs_are_answered_as_missing(execution_conn: Connection) -> None:
    """Tenant ``t1`` in scope ``s1`` gets ``job_missing`` / ``cancellation_missing`` / ``absent``
    for its own jobs in scope ``s2``; an ``s1`` dependency on an ``s2`` job is unknown and the
    same effect key in ``s1`` is a new job, never the ``s2`` one."""
    conn = execution_conn
    CoreContractRows(conn, integrated=True, seed=False).scope("s2")
    make_control_available(conn, "s2")
    s2 = context("s2")
    ex.register_job(conn, plan("job-s2", scope_id="s2", lease_key="lease-s2"), AUTHORITY, s2)
    got = ex.claim(conn, "job-s2", "a1", attempt(), s2)
    s1 = context()
    stopped = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt())
    with refused("job_missing"):
        ex.renew(conn, "job-s2", got.fence, s1)
    with refused("job_missing"):
        ex.reclaim(conn, "job-s2", s1)
    with refused("job_missing"):
        ex.finish(conn, "job-s2", got.fence, stopped, s1)
    with refused("cancellation_missing"):
        ex.cancel(conn, "cancel-job-s2", "authority:s1", s1)
    assert ex.root_budget_state(conn, "ledger-job-s2", s1) == "absent"
    dependent = plan("job-s1", dependencies=(ex.Dependency("job-s2", True, "captured"),))
    with refused("plan_rejected"):
        ex.register_job(conn, dependent, AUTHORITY, s1)
    same_key = plan("job-s1", effect_key="effect-job-s2", payload_digest="b" * 64)
    assert ex.register_job(conn, same_key, AUTHORITY, s1) == ex.Registration(
        "job-s1", "ready", True
    )
    rows = job_rows(conn, "job-s2")
    assert (rows.state, rows.lease_fence, rows.claim_state) == ("running", got.fence, "active")
    generation = value(
        conn,
        "SELECT generation FROM j1_contract.cancellation_scope"
        " WHERE cancellation_scope_id='cancel-job-s2'",
    )
    assert generation == 0


def test_tenant_scoping_does_not_rely_on_the_transactions_tenant_context(
    execution_conn: Connection,
) -> None:
    """The job table has no row security (F-018): even when the transaction's tenant context
    still names ``t1``, a ``t2`` context gets ``t1``'s job as missing and never receives it as
    an existing same-key job."""
    conn = execution_conn
    ex.register_job(conn, plan(), AUTHORITY, context())
    got = ex.claim(conn, "job-a", "a1", attempt(), context())
    t2_authority = add_tenant(conn, "t2")  # the tenant context stays t1
    t2 = context(tenant_id="t2")
    stopped = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt())
    with refused("job_missing"):
        ex.renew(conn, "job-a", got.fence, t2)
    with refused("job_missing"):
        ex.reclaim(conn, "job-a", t2)
    with refused("job_missing"):
        ex.complete_cancellation(conn, "job-a", got.fence, stopped, t2)
    with refused("job_missing"):
        ex.finish(conn, "job-a", got.fence, stopped, t2)
    with refused("cancellation_missing"):
        ex.cancel(conn, "cancel-job-a", "authority:t2", t2)
    same_key = plan("job-t2", tenant_id="t2", effect_key="effect-job-a", lease_key="lease-t2")
    try:
        answer: object = ex.register_job(conn, same_key, t2_authority, t2)
    except psycopg.Error:  # a t2 document under a t1 context is refused by row security
        answer = None
    # Never t1's job and never an ``effect_conflict`` (which would disclose t1's key).
    assert answer in (None, ex.Registration("job-t2", "ready", True))
    rows = job_rows(conn, "job-a")
    assert (rows.state, rows.lease_fence, rows.claim_state) == ("running", got.fence, "active")


def test_a_child_of_another_tenants_or_scopes_cancelled_root_is_only_a_mismatch(
    execution_conn: Connection,
) -> None:
    """A child naming another tenant's (or another scope's) cancelled root, with that root's
    ledger and cancellation scope, is refused as ``child_mismatch`` before the cancellation
    scope is consulted: never ``cancelled``, which would disclose that scope's state."""
    conn = execution_conn
    ex.register_job(conn, plan(), AUTHORITY, context())
    ex.cancel(conn, "cancel-job-a", "authority:cancel", context())
    t2_authority = add_tenant(conn, "t2")
    t2 = act_as(conn, "t2")
    with refused("child_mismatch"):
        ex.register_job(
            conn, plan("job-t2c", parent="job-a", tenant_id="t2", lease_key="lease-t2c"),
            t2_authority, t2,
        )  # fmt: skip
    act_as(conn, "t1")
    CoreContractRows(conn, integrated=True, seed=False).scope("s2")
    make_control_available(conn, "s2")
    s2 = context("s2")
    ex.register_job(conn, plan("job-s2", scope_id="s2", lease_key="lease-s2"), AUTHORITY, s2)
    ex.cancel(conn, "cancel-job-s2", "authority:cancel", s2)
    with refused("child_mismatch"):
        ex.register_job(
            conn, plan("job-s1c", parent="job-s2", lease_key="lease-s1c"), AUTHORITY, context()
        )
