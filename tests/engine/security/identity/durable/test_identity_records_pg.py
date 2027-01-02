"""The durable identity records (ADR-214 §4, ADR-215; DEFERRALS D-FUND03-2, D-ADMIN02-1): what a
restarted process reads back, a stored row another writer changed, a revocation seen on the next
check, a lost commit outcome, single-use recovery records and the writer matrix (grants only in
throwaway databases; the build ships none, D-ADMIN02-7)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
import pytest

from engine.database.identity_records import IdentityRecordStore
from engine.database.isolation import DATABASE_FUNCTIONS
from engine.security import (
    DigestKey,
    IdentityAuthority,
    IdentityChange,
    IdentityRecordsUnavailable,
    RecordChange,
    ReleaseRequest,
)
from engine.security.identity.store import snapshot
from tests.engine.security.identity.support import make_owner, refused
from tests.engine.security.support import ORIGIN, T0, AlwaysAvailable
from tests.support.identity_store import (
    POLICY_BINDING,
    RETENTION,
    IdentityStoreDb,
    mirror_problems,
    store_in,
)
from tests.support.postgres import Connection, PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

IDENTITY_TABLES = (
    "g2_contract.tenant",
    "j1_contract.principal",
    "j1_contract.membership",
    "j1_contract.credential",
    "j1_contract.document",
)
UNAVAILABLE = ("identity_store_unavailable", 503)


def authority_on(store: Any) -> IdentityAuthority:
    return IdentityAuthority(
        DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable(), store=store
    )


@pytest.fixture
def writer(pg_cluster: PgCluster, identity_store_db: IdentityStoreDb) -> Iterator[Connection]:
    """The validated writer on the shared identity database, rolled back at the end."""
    with pg_cluster.role_conn(identity_store_db.name, identity_store_db.writer) as conn:
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
        yield conn


def other_writer(conn: Connection, tenant_id: str | None, sql: str, *params: object) -> None:
    """Another process's write of one stored row, under that row's own tenant context."""
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id or "",))
    assert conn.execute(sql.encode(), params).rowcount == 1


def stored_documents(conn: Connection, prefix: str) -> int:
    conn.execute("SELECT set_config('app.tenant_id', '', true)")
    row = conn.execute(
        "SELECT count(*) FROM j1_contract.document WHERE document_id LIKE %s", (prefix + "%",)
    ).fetchone()
    assert row is not None
    return int(row[0])


def ok_for(tenant_id: str) -> ReleaseRequest:
    return ReleaseRequest(
        object_tenant_id=tenant_id, ordinary_entitlement=True, current_policy="allowed",
        lineage_complete=True, retention_allowed=True,
    )  # fmt: skip


# ----- restart ------------------------------------------------------------------------------


def test_the_stored_records_survive_a_restart(
    pg_cluster: PgCluster, committed_identity_db: IdentityStoreDb
) -> None:
    """A new connection and store (a restarted process) read exactly what each committed act
    stored; a fresh authority over them authenticates nobody, because the credential verifiers
    have no installed home (D-FUND03-2)."""
    db = committed_identity_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        first = authority_on(store_in(conn, nested=False))  # each act commits on its own
        owner = make_owner(first)
        ended = first.authenticate_session(owner.session, T0).credential_id
        kept = first.authenticate_session(owner.reauth_session, T0).credential_id
        first.logout(owner.session, T0)
    with pg_cluster.role_conn(db.name, db.writer) as again:
        restarted = store_in(again, nested=False)
        assert mirror_problems(first, restarted) == []
        for credential, state in ((ended, "revoked"), (kept, "active")):
            stored = restarted.current(
                owner.principal_id, owner.tenant_id,
                membership_id=owner.membership_id, credential_id=credential,
            )  # fmt: skip
            assert (stored.principal_state, stored.membership_state, stored.credential_state) == (
                "active",
                "active",
                state,
            )
        fresh = authority_on(restarted)
        assert refused(fresh.authenticate_session, owner.reauth_session, T0).status == 401
        assert fresh.membership_generation(owner.principal_id, owner.tenant_id) is None


# ----- stored compare-and-set ---------------------------------------------------------------


def test_a_row_another_writer_changed_refuses_the_act_and_restores_it(writer: Connection) -> None:
    """An act whose stored row changed since it was read is refused whole: nothing is
    overwritten, the authority's rows are restored and it keeps serving (not an unknown
    outcome)."""
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    credential = a.authenticate_session(owner.session, T0).credential_id
    other_writer(
        writer, owner.tenant_id,
        "UPDATE j1_contract.credential SET state = 'revoked' WHERE credential_id = %s", credential,
    )  # fmt: skip
    before = snapshot(a)
    failure = refused(a.logout, owner.session, T0)
    assert (failure.code, failure.status) == UNAVAILABLE
    assert snapshot(a) == before
    assert a._records_broken is False
    stored = store_in(writer).current(
        owner.principal_id, owner.tenant_id,
        membership_id=owner.membership_id, credential_id=credential,
    )  # fmt: skip
    assert stored.credential_state == "revoked"
    assert a.authenticate_session(owner.reauth_session, T0).principal_id == owner.principal_id


# ----- revocation on the next check ---------------------------------------------------------


@pytest.mark.parametrize("change", ["credential", "principal", "membership", "tenant"])
def test_a_stored_revocation_is_seen_on_the_next_check(writer: Connection, change: str) -> None:
    """A revocation, suspension or generation advance another writer stored ends the
    credential at its next authentication and current-authority read, and ends the membership
    generation the grant book re-reads (G1) when the principal or membership changed."""
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    context = a.authenticate_session(owner.session, T0)
    revision = a.membership_generation(owner.principal_id, owner.tenant_id)
    assert type(revision) is int
    assert a.authorize(context, "getUsage", ok_for(owner.tenant_id), T0).allowed
    sql, tenant, key = {
        "credential": (
            "UPDATE j1_contract.credential SET state = 'revoked' WHERE credential_id = %s",
            owner.tenant_id, context.credential_id,
        ),
        "principal": ("", None, owner.principal_id),  # stored with its evidence, below
        "membership": (
            "UPDATE j1_contract.membership SET state = 'revoked' WHERE membership_id = %s",
            owner.tenant_id, owner.membership_id,
        ),
        "tenant": (
            "UPDATE g2_contract.tenant SET auth_generation = auth_generation + 1"
            " WHERE tenant_id = %s",
            owner.tenant_id, owner.tenant_id,
        ),
    }[change]  # fmt: skip
    if change == "principal":  # J1 requires a G3.Principal document of the stored state
        row = a._records_rows()["principal"][owner.principal_id]
        suspended = RecordChange(
            "principal", row.key, row.after, {**row.after, "state": "suspended"}, None,
            row.evidence_id,
        )  # fmt: skip
        store_in(writer).persist(IdentityChange((suspended,)))
    else:
        other_writer(writer, tenant, sql, key)
    assert refused(a.authenticate_session, owner.session, T0).status == 401
    assert a.current_authority(context).credential_state is None
    assert not a.authorize(context, "getUsage", ok_for(owner.tenant_id), T0).allowed
    generation = a.membership_generation(owner.principal_id, owner.tenant_id)
    assert generation == (None if change in ("principal", "membership") else revision)


def test_a_tenant_another_writer_closed_answers_no_membership_generation(
    writer: Connection,
) -> None:
    """Re-review m4 (ADR-217 §3): the stored path of ``membership_generation``. Another writer
    closes the tenant; the in-process tenant is still active, yet the reader answers no
    generation, so every grant of the tenant's members ends (ADR-216 §R3)."""
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    revision = a.membership_generation(owner.principal_id, owner.tenant_id)
    assert type(revision) is int
    other_writer(
        writer, owner.tenant_id,
        "UPDATE g2_contract.tenant SET state = 'closed' WHERE tenant_id = %s", owner.tenant_id,
    )  # fmt: skip
    assert vars(a._tenants[owner.tenant_id])["state"] != "closed"  # only the stored row says so
    assert a.membership_generation(owner.principal_id, owner.tenant_id) is None


# ----- a lost commit outcome ----------------------------------------------------------------


class _CommitThenLose:
    """A connection whose transactions commit and then report a lost connection."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn
        self.info = conn.info

    def execute(self, *args: Any) -> Any:
        return self._conn.execute(*args)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._conn.transaction():
            yield
        raise psycopg.OperationalError("connection lost after COMMIT")


def test_a_lost_commit_outcome_fails_the_authority_closed(
    pg_cluster: PgCluster, committed_identity_db: IdentityStoreDb
) -> None:
    db = committed_identity_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        lossy = IdentityRecordStore(
            _CommitThenLose(conn),  # type: ignore[arg-type]
            policy_binding_id=POLICY_BINDING, retention_disposition_id=RETENTION,
        )  # fmt: skip
        a = authority_on(lossy)
        failure = refused(a.begin_signup, "mbx_lost", T0, "ip-lost")
        assert (failure.code, failure.status) == UNAVAILABLE
        # The act may be stored (here it is), so the authority no longer serves ...
        assert stored_documents(conn, "G3.RecoveryRequest/") == 1
        conn.rollback()
        assert a._records_broken is True
        second = refused(a.begin_signup, "mbx_other", T0, "ip-other")
        assert (second.code, second.status) == UNAVAILABLE
        # ... and the store refuses every later call.
        with pytest.raises(IdentityRecordsUnavailable, match="outcome is unknown") as lost:
            lossy.current("prn_any", "tnt_any")
        assert lost.value.unknown
        assert stored_documents(conn, "G3.RecoveryRequest/") == 1


# ----- single-use recovery records ----------------------------------------------------------


def test_a_recovery_request_is_consumed_once_across_writers(writer: Connection) -> None:
    """Another process that consumed a reset request first stored its consumed record: this
    authority's consumption of the same request is refused whole (the code stays unconsumed,
    the password unchanged) however often it is retried."""
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    delivery = a.request_password_reset(owner.mailbox, T0, "fixture")
    assert delivery is not None
    (request,) = (
        c
        for c in a._records_rows()["recovery_request"].values()
        if c.after["purpose"] == "reset_password" and c.after["state"] == "pending"
    )
    # Exactly the record this authority would store for its own consumption (same instant, same
    # proof): only the single-use document identity, not a body difference, can refuse it.
    consumed = {
        **request.after, "state": "consumed", "consumed_at": "2026-01-05T12:00:00Z",
        "proof_kind": "existing_mailbox", "proof_ref": request.key,
    }  # fmt: skip
    taken = RecordChange("recovery_request", request.key, request.after, consumed, None)
    store_in(writer).persist(IdentityChange((taken,)))
    prefix = f"G3.RecoveryRequest/{request.key}/consumed"
    before = snapshot(a)
    for _ in range(2):
        failure = refused(a.complete_password_reset, delivery.code, "a new password!", "rk", T0)
        assert (failure.code, failure.status) == UNAVAILABLE
        assert snapshot(a) == before
    assert stored_documents(writer, prefix) == 1
    assert a.login(owner.mailbox, owner.password, T0, client_key="ip-again").secret


def test_a_document_is_never_stored_again_with_another_body(writer: Connection) -> None:
    """Stored evidence is immutable: the same record again stores nothing new, and another body
    under the same document identity is refused before the commit."""
    a = authority_on(store_in(writer))
    make_owner(a)
    evidence = next(iter(a._records_rows()["mailbox_verification"].values()))
    store = store_in(writer)
    store.persist(IdentityChange((evidence,)))
    forged = RecordChange(
        "mailbox_verification", evidence.key, None, {**evidence.after, "method": "forged"}, None
    )
    with pytest.raises(IdentityRecordsUnavailable, match="another body") as refusal:
        store.persist(IdentityChange((forged,)))
    assert refusal.value.unknown is False
    assert stored_documents(writer, f"J1.MailboxVerification/{evidence.key}") == 1
    assert mirror_problems(a, store) == []


def test_a_consumed_request_is_stored_once(writer: Connection) -> None:
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    delivery = a.request_password_reset(owner.mailbox, T0, "fixture")
    assert delivery is not None
    a.complete_password_reset(delivery.code, "a new synthetic password", "rk", T0)
    refused(a.complete_password_reset, delivery.code, "another synthetic password", "rk2", T0)
    consumed = [
        key
        for key, c in a._records_rows()["recovery_request"].items()
        if c.after["purpose"] == "reset_password" and c.after["state"] == "consumed"
    ]
    assert len(consumed) == 1
    assert stored_documents(writer, f"G3.RecoveryRequest/{consumed[0]}/consumed") == 1
    assert mirror_problems(a, store_in(writer)) == []


# ----- the caller's tenant context and the full compare-and-set (ADR-216 §R6) ---------------


def test_a_nested_act_never_clears_the_callers_tenant_context(writer: Connection) -> None:
    """Audit L7: a nested act restores the caller's ``app.tenant_id`` (set locally in the
    caller's transaction) when it ends, after writing under its own contexts."""
    writer.execute("SELECT set_config('app.tenant_id', 'caller-tenant', true)")
    a = authority_on(store_in(writer))
    owner = make_owner(a)  # several acts, each a savepoint
    a.logout(owner.session, T0)
    row = writer.execute("SELECT current_setting('app.tenant_id', true)").fetchone()
    assert row is not None and row[0] == "caller-tenant"


@pytest.mark.parametrize("column", ["expires_at", "metadata_id", "role"])
def test_a_compare_and_set_compares_every_column_it_writes(writer: Connection, column: str) -> None:
    """Audit L8: another writer's change of a credential's expiry or metadata document, or of
    a membership's role, refuses the act that read the old row (nothing is overwritten).
    ``metadata_id``: re-review m4 (ADR-217 §3); the other writer points the credential at
    another credential's own ``G3.CredentialMetadata`` document."""
    a = authority_on(store_in(writer))
    owner = make_owner(a)
    if column == "metadata_id":
        credential = a.authenticate_session(owner.session, T0).credential_id
        other = a.authenticate_session(owner.reauth_session, T0).credential_id
        other_writer(
            writer, owner.tenant_id,
            "UPDATE j1_contract.credential SET metadata_id = (SELECT metadata_id FROM"
            " j1_contract.credential WHERE credential_id = %s) WHERE credential_id = %s",
            other, credential,
        )  # fmt: skip
        failure = refused(a.logout, owner.session, T0)
        assert (failure.code, failure.status) == UNAVAILABLE
        stored = store_in(writer).current(
            owner.principal_id, owner.tenant_id,
            membership_id=owner.membership_id, credential_id=credential,
        )  # fmt: skip
        assert stored.credential_state == "active"  # the logout overwrote nothing
        return
    if column == "expires_at":
        credential = a.authenticate_session(owner.session, T0).credential_id
        other_writer(
            writer, owner.tenant_id,
            "UPDATE j1_contract.credential SET expires_at = expires_at + interval '1 second'"
            " WHERE credential_id = %s", credential,
        )  # fmt: skip
        failure = refused(a.logout, owner.session, T0)
        assert (failure.code, failure.status) == UNAVAILABLE
        return
    # The act read a role the stored row no longer has (another writer's change, without a
    # role table to change it through): the update must not match.
    row = a._records_rows()["membership"][owner.membership_id]
    writer.execute("SELECT set_config('app.tenant_id', %s, true)", (owner.tenant_id,))
    stored_role = writer.execute(
        "SELECT role FROM j1_contract.membership WHERE membership_id = %s", (owner.membership_id,)
    ).fetchone()
    assert stored_role is not None and stored_role[0] == row.after["role"]
    stale = RecordChange(
        "membership", row.key, {**row.after, "role": "a-role-it-never-had"},
        {**row.after, "state": "revoked"}, owner.tenant_id,
    )  # fmt: skip
    with pytest.raises(IdentityRecordsUnavailable, match="changed since") as refusal:
        store_in(writer).persist(IdentityChange((stale,)))
    assert refusal.value.unknown is False


# ----- the writer matrix ----------------------------------------------------------------------


def test_the_installation_grants_no_runtime_role_the_identity_tables(
    pg_cluster: PgCluster, row_security_db: RowSecurityDb
) -> None:
    """No runtime grant ships (D-ADMIN02-7, F-018): on the installed database no runtime role
    may read or write any table the identity store writes."""
    db = row_security_db
    with pg_cluster.role_conn(db.name, None) as admin:
        granted = [
            (function, table, privilege)
            for function in sorted(DATABASE_FUNCTIONS)
            for table in IDENTITY_TABLES
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")
            if admin.execute(
                "SELECT has_table_privilege(%s, %s, %s)",
                (db.binding.role(function), table, privilege),
            ).fetchone()
            == (True,)
        ]
    assert granted == []


def test_without_the_test_grants_the_writer_stores_nothing(
    pg_cluster: PgCluster, row_security_db: RowSecurityDb
) -> None:
    db = row_security_db
    with pg_cluster.role_conn(db.name, db.binding.role("validated_writer")) as conn:
        conn.execute("SELECT 1")
        a = authority_on(store_in(conn))
        before = snapshot(a)
        failure = refused(a.begin_signup, "mbx_nogrant", T0, "ip-nogrant")
        assert (failure.code, failure.status) == UNAVAILABLE
        assert snapshot(a) == before and a._records_broken is False


@pytest.mark.parametrize("function", sorted(DATABASE_FUNCTIONS - {"validated_writer"}))
def test_only_the_validated_writer_holds_the_test_grants(
    pg_cluster: PgCluster, identity_store_db: IdentityStoreDb, function: str
) -> None:
    db = identity_store_db
    with pg_cluster.role_conn(db.name, db.db.binding.role(function)) as conn:
        conn.execute("SELECT 1")
        a = authority_on(store_in(conn))
        failure = refused(a.begin_signup, "mbx_other_role", T0, "ip-other-role")
        assert (failure.code, failure.status) == UNAVAILABLE


def test_the_writer_never_writes_another_tenants_rows(writer: Connection) -> None:
    """Under one tenant's context the writer cannot store a document of another tenant, nor
    change that tenant's membership row (row security, ADR-014)."""
    a = authority_on(store_in(writer))
    first, second = make_owner(a, tag="one"), make_owner(a, tag="two")
    writer.execute("SELECT set_config('app.tenant_id', %s, true)", (first.tenant_id,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), writer.transaction():
        writer.execute(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            " VALUES ('forged', 'G3.Membership', 'urn:x', '{}', repeat('0', 64), %s, %s, %s,"
            " now())",
            (second.tenant_id, POLICY_BINDING, RETENTION),
        )
    moved = writer.execute(
        "UPDATE j1_contract.membership SET state = 'revoked' WHERE membership_id = %s",
        (second.membership_id,),
    )
    assert moved.rowcount == 0
    assert a.membership_generation(second.principal_id, second.tenant_id) is not None
