"""AC1/AC2 behaviour of the installed storage schema: privilege, RLS/tenant, type, FK, trigger
and inherited-J1 negatives. Every test rolls back; nothing grants or activates anything.

Owner connections are the NOSUPERUSER NOBYPASSRLS migration role (FORCE RLS binds it).
``admin_conn`` (superuser) only seeds rows that RLS would hide, then drops to the owner role with
``SET LOCAL ROLE`` where RLS is the subject.
"""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from psycopg import errors, sql

from engine.database.storage import NEW_SCHEMAS

pytestmark = pytest.mark.pg

Conn = psycopg.Connection[Any]
D64 = "a" * 64
PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")


def tables(conn: Conn) -> list[str]:
    rows = conn.execute(
        "SELECT c.oid::regclass::text FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
        " WHERE n.nspname = ANY(%s) AND c.relkind IN ('r','p') ORDER BY 1",
        (list(NEW_SCHEMAS),),
    ).fetchall()
    return [r[0] for r in rows]


def rejects(conn: Conn, statement: str, error: type[Exception], *params: object) -> None:
    with pytest.raises(error), conn.transaction():
        conn.execute(statement.encode(), params or None)


# --- AC2: no runtime role can reach the new tables ---------------------------------------


def test_no_role_but_the_owner_holds_any_table_function_or_schema_privilege(
    owner_conn: Conn, storage_db: Any
) -> None:
    names = tables(owner_conn)
    assert len(names) > 80  # both schemas (not a pin of a living count; a sanity floor)
    for grantee in (storage_db.probe, "public"):
        for name in names:
            for privilege in PRIVILEGES:
                row = owner_conn.execute(
                    "SELECT has_table_privilege(%s, %s, %s)", (grantee, name, privilege)
                ).fetchone()
                assert row == (False,), (grantee, name, privilege)
        for schema in NEW_SCHEMAS:
            row = owner_conn.execute(
                "SELECT has_schema_privilege(%s, %s, 'USAGE'),"
                " has_schema_privilege(%s, %s, 'CREATE')",
                (grantee, schema, grantee, schema),
            ).fetchone()
            assert row == (False, False), (grantee, schema)
        functions = owner_conn.execute(
            "SELECT p.oid::regprocedure::text FROM pg_proc p"
            " JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%s)",
            (list(NEW_SCHEMAS),),
        ).fetchall()
        assert functions
        for (function,) in functions:
            row = owner_conn.execute(
                "SELECT has_function_privilege(%s, %s, 'EXECUTE')", (grantee, function)
            ).fetchone()
            assert row == (False,), (grantee, function)


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM platform_contract.publication",
        "SELECT * FROM engine_p2.assertion_version",
        "INSERT INTO engine_p2.unit_definition VALUES ('u', 'd', '" + D64 + "')",
        "DELETE FROM engine_p2.engine_release",
        "SELECT engine_p2.check_release_scope()",
    ],
)
def test_an_unprivileged_runtime_role_is_refused(
    pg_cluster: Any, storage_db: Any, statement: str
) -> None:
    with (
        pg_cluster.connect(storage_db.name, role=storage_db.probe) as conn,
        pytest.raises(errors.InsufficientPrivilege),
    ):
        conn.execute(statement.encode())


def test_shared_platform_records_are_closed_even_to_the_owner(admin_conn: Conn) -> None:
    """FORCE RLS without a policy: no gateway or writer path exists until a reviewed policy."""
    admin_conn.execute(
        "INSERT INTO platform_contract.schema_revision VALUES ('s', '1', %s, %s, 'root', '', %s)",
        (D64, D64, D64),
    )
    owner = admin_conn.execute(
        "SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname='platform_contract'"
    ).fetchone()
    assert owner is not None
    admin_conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(owner[0])))
    assert admin_conn.execute("SELECT current_setting('is_superuser')").fetchone() == ("off",)
    count = admin_conn.execute("SELECT count(*) FROM platform_contract.schema_revision")
    assert count.fetchone() == (0,)
    rejects(
        admin_conn,
        "INSERT INTO platform_contract.schema_revision VALUES ('t','1',%s,%s,'root','',%s)",
        errors.InsufficientPrivilege,
        D64,
        D64,
        D64,
    )


def test_private_platform_records_are_tenant_isolated(admin_conn: Conn) -> None:
    for tenant in ("t1", "t2"):
        admin_conn.execute("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (tenant,))
    admin_conn.execute(
        "INSERT INTO platform_contract.schema_revision VALUES ('s','1',%s,%s,'root','',%s)",
        (D64, D64, D64),
    )
    owner = admin_conn.execute(
        "SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname='platform_contract'"
    ).fetchone()
    assert owner is not None
    admin_conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(owner[0])))
    insert = (
        "INSERT INTO platform_contract.query_version VALUES"
        " (%s, %s, 'q1', 's', '1', '{}'::jsonb, 'ret')"
    )
    admin_conn.execute("SELECT set_config('app.tenant_id', 't1', true)")
    # The FK to the retention record is checked at insert (no such record): FK, not RLS.
    rejects(admin_conn, insert, errors.ForeignKeyViolation, "t1", D64)
    rejects(admin_conn, insert, errors.InsufficientPrivilege, "t2", D64)  # other tenant
    admin_conn.execute("SELECT set_config('app.tenant_id', '', true)")
    rejects(admin_conn, insert, errors.InsufficientPrivilege, "t1", D64)  # no tenant context


def test_private_platform_rows_are_invisible_to_another_tenant(admin_conn: Conn) -> None:
    for tenant in ("t1", "t2"):
        admin_conn.execute("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (tenant,))
    admin_conn.execute(
        "INSERT INTO platform_contract.schema_revision VALUES ('s','1',%s,%s,'root','',%s)",
        (D64, D64, D64),
    )
    admin_conn.execute("SET LOCAL session_replication_role = replica")  # seed past the FK only
    admin_conn.execute(
        "INSERT INTO platform_contract.query_version VALUES"
        " ('t1', %s, 'q1', 's', '1', '{}'::jsonb, 'ret')",
        (D64,),
    )
    admin_conn.execute("SET LOCAL session_replication_role = origin")
    owner = admin_conn.execute(
        "SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname='platform_contract'"
    ).fetchone()
    assert owner is not None
    admin_conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(owner[0])))
    count = "SELECT count(*) FROM platform_contract.query_version"
    admin_conn.execute("SELECT set_config('app.tenant_id', 't1', true)")
    assert admin_conn.execute(count).fetchone() == (1,)
    admin_conn.execute("SELECT set_config('app.tenant_id', 't2', true)")
    assert admin_conn.execute(count).fetchone() == (0,)
    admin_conn.execute("SELECT set_config('app.tenant_id', '', true)")
    assert admin_conn.execute(count).fetchone() == (0,)


# --- AC1: typed constraints, domains and FKs (engine_p2 has no RLS; owner writes directly) --


SCHEMA_REVISION = "INSERT INTO engine_p2.schema_revision VALUES (%s, %s, %s, %s, %s)"


def test_engine_domains_and_checks_reject_malformed_values(owner_conn: Conn) -> None:
    owner_conn.execute(SCHEMA_REVISION.encode(), ("urn:x", "1", D64, D64, "id"))
    for params in [
        ("", "2", D64, D64, "id"),  # empty id
        ("u" * 513, "2", D64, D64, "id"),  # > 512 bytes
        ("urn:x", "3", "A" * 64, D64, "id"),  # digest must be lowercase hex
        ("urn:x", "4", D64[:63], D64, "id"),  # digest length
        ("urn:x", "5", D64, D64, "id+version"),  # identity_shape enum
    ]:
        rejects(owner_conn, SCHEMA_REVISION, errors.CheckViolation, *params)
    owner_conn.execute(SCHEMA_REVISION.encode(), ("u" * 512, "1", D64, D64, "public_id_version"))


def test_temporal_extent_shape_invariants(owner_conn: Conn) -> None:
    insert = (
        "INSERT INTO engine_p2.temporal_extent (extent_id, shape, domain, precision,"
        " timezone_basis, lower_state, upper_state, lower_date, upper_date, lower_instant,"
        " upper_instant, bounds, uncertainty_reason) VALUES"
        " (%s, %s, %s, 'day', %s, %s, %s, %s, %s, %s, %s, %s, %s)"
    )
    point = ("p", "point", "date", None, "known", "known", "2026-01-01", "2026-01-01", None, None)
    owner_conn.execute(insert.encode(), (*point, "closed_point", None))
    bad = [
        ("p2", "point", "date", None, "known", "known", "2026-01-01", "2026-01-02", None, None,
         "closed_point", None),  # a point with two different bounds
        ("p3", "unknown", "unknown", None, "unknown", "unknown", None, None, None, None,
         "unknown", None),  # unknown shape without a reason
        ("p4", "state_interval", "instant", None, "known", "known", None, None,
         "2026-01-01T00:00Z", "2026-01-02T00:00Z", "[)", None),  # instant without timezone
        ("p5", "state_interval", "date", None, "known", "known", "2026-01-02", "2026-01-01",
         None, None, "[)", None),  # inverted interval
        ("p6", "state_interval", "date", None, "known", "unknown", "2026-01-01", "2026-01-02",
         None, None, "[)", None),  # unknown upper bound with a value
    ]  # fmt: skip
    for params in bad:
        rejects(owner_conn, insert, errors.CheckViolation, *params)


def test_geometry_is_postgis_srid_4326_with_an_explicit_transform(owner_conn: Conn) -> None:
    insert = (
        "INSERT INTO engine_p2.geometry_value (geometry_id, original_crs, original_wkb,"
        " normalized_geom, transform_ref, geometry_role, precision_kind) VALUES"
        " (%s, 'EPSG:2263', '\\x00'::bytea, public.ST_GeomFromText(%s, %s), %s, 'site', 'parcel')"
    )
    owner_conn.execute(insert.encode(), ("g1", "POINT(-73.9 40.7)", 4326, "tx"))
    rejects(owner_conn, insert, errors.InvalidParameterValue, "g2", "POINT(1 1)", 3857, "tx")
    rejects(owner_conn, insert, errors.CheckViolation, "g3", "POINT(1 1)", 4326, None)
    column = owner_conn.execute(
        "SELECT format_type(atttypid, atttypmod) FROM pg_attribute"
        " WHERE attrelid='engine_p2.geometry_value'::regclass AND attname='normalized_geom'"
    ).fetchone()
    assert column == ("geometry(Geometry,4326)",)


def test_engine_foreign_keys_reject_dangling_references(owner_conn: Conn) -> None:
    rejects(
        owner_conn,
        "INSERT INTO engine_p2.module_revision VALUES ('m', '1', 'kernel', 'urn:none', '1', %s)",
        errors.ForeignKeyViolation,
        D64,
    )
    rejects(
        owner_conn,
        "INSERT INTO engine_p2.object_representation VALUES"
        " ('o', 'no-scope', %s, 'original_bytes', 0, 'text/plain', 'ret', now(), 'verified')",
        errors.ForeignKeyViolation,
        D64,
    )
    rejects(
        owner_conn,
        "INSERT INTO engine_p2.source_subject VALUES ('no-record', 't', '1', 'scope')",
        errors.ForeignKeyViolation,
    )


def test_engine_triggers_guard_cross_table_semantics(owner_conn: Conn) -> None:
    """D201's own triggers fire before any FK check (BEFORE row triggers)."""
    rejects(
        owner_conn,
        "INSERT INTO engine_p2.release_scope VALUES ('r', 'no-scope', 7, 0, %s, %s, %s, %s, 'c')",
        errors.RaiseException,
        D64,
        D64,
        D64,
        D64,
    )
    owner_conn.execute(SCHEMA_REVISION.encode(), ("urn:m", "1", D64, D64, "id"))
    owner_conn.execute(
        "INSERT INTO engine_p2.module_revision VALUES ('m', '1', 'kernel', 'urn:m', '1', %s)",
        (D64,),
    )
    owner_conn.execute(
        "INSERT INTO engine_p2.predicate_revision VALUES ('p', '1', 'm', '1', 'text', 'literal',"
        " 'one', 'none', NULL, 'valid_time', %s)",
        (D64,),
    )
    with pytest.raises(errors.RaiseException, match="temporal role mismatch"):
        owner_conn.execute(
            "INSERT INTO engine_p2.assertion_index (assertion_id, version, scope_id, known_from,"
            " source_record_id, subject_type, subject_type_version, predicate_id,"
            " predicate_version, value_kind, value_state, temporal_role, origin, polarity,"
            " projection_version, projection_status, projection_receipt_ref, support_state,"
            " activation_id, activation_version, lineage_ref, semantic_digest) VALUES"
            " ('a', '1', 's', 1, 'r', 't', '1', 'p', '1', 'text', 'present', 'record_time',"
            " 'native_field', 'asserts', 'pv', 'native_only', 'rcpt', 'supported', 'act', '1',"
            " 'lin', %s)",
            (D64,),
        )


# --- inherited J1 semantics: preserved, extended only as declared --------------------------


def _scope_and_commit(conn: Conn) -> None:
    conn.execute(
        "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
        " review_at) VALUES ('s1', 0, 'basis', now())"
    )
    conn.execute(
        "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
        " clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES"
        " ('s1', 1, 'commit-1', now(), 'measured_acceptance_point_inside_successful_transaction',"
        " 'unresolved', 'unknown', 'effect-1')"
    )


def test_schema_catalog_owner_set_gains_exactly_d201(admin_conn: Conn) -> None:
    insert = "INSERT INTO g2_contract.schema_catalog VALUES (%s, %s, %s, %s, 'id', false)"
    admin_conn.execute(insert.encode(), ("D201.Other", "D201", "urn:d201:other", D64))
    for owner in ("D202", "C201", "X"):
        rejects(admin_conn, insert, errors.CheckViolation, f"{owner}.T", owner, f"urn:{owner}", D64)
    rows = admin_conn.execute(
        "SELECT semantic_owner, count(*) FROM g2_contract.schema_catalog GROUP BY 1 ORDER BY 1"
    ).fetchall()
    assert {r[0] for r in rows} == {"D201", "F1", "F2", "F3", "F4", "F5", "F6"}


def test_the_d201_handle_registration_row_is_present(owner_conn: Conn) -> None:
    row = owner_conn.execute(
        "SELECT semantic_owner, schema_uri, artifact_sha256, identity_shape, tenant_private"
        " FROM g2_contract.schema_catalog WHERE record_type='D201.SourceRecordHandleV2'"
    ).fetchone()
    assert row == (
        "D201",
        "urn:enargeia:phase2:D201:contracts:1#/$defs/SourceRecordHandleV2",
        # Deliberate independent copy of D201_CONTRACTS_SHA256 (test_artifacts.py re-derives
        # that constant from the contracts file): the live row is compared with the pin itself.
        "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13",
        "id",
        False,
    )


def test_v2_handle_records_must_match_their_body_and_commit(admin_conn: Conn) -> None:
    _scope_and_commit(admin_conn)
    insert = (
        "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
        " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
        " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
        " VALUES (%s, 'D201.SourceRecordHandleV2', 'h1', %s, 0, NULL, 's1', 1, %s::jsonb,"
        " %s, %s, now(), 'ret')"
    )
    good = (
        '{"kind":"SourceRecordHandleV2","id":"h1","created_commit":{"scope_id":"s1","sequence":1}}'
    )
    admin_conn.execute(insert.encode(), ("st1", "", good, D64, D64))
    for storage_id, version_key, body in [
        ("st2", "v1", good),  # versioned
        ("st3", "", good.replace('"id":"h1"', '"id":"h2"')),  # body id is not the object id
        ("st4", "", good.replace("SourceRecordHandleV2", "SourceRecordHandle")),  # wrong kind
        ("st5", "", good.replace('"sequence":1', '"sequence":2')),  # wrong commit
        ("st6", "", good.replace('"scope_id":"s1"', '"scope_id":"s2"')),  # wrong scope
    ]:
        rejects(admin_conn, insert, errors.CheckViolation, storage_id, version_key, body, D64, D64)


def test_inherited_evidence_immutability_guards_new_platform_records(admin_conn: Conn) -> None:
    admin_conn.execute(
        "INSERT INTO platform_contract.schema_revision VALUES ('s','1',%s,%s,'root','',%s)",
        (D64, D64, D64),
    )
    rejects(
        admin_conn,
        "UPDATE platform_contract.schema_revision SET json_pointer = '/x'",
        errors.RaiseException,
    )


# --- AM-01 (ADR-014): the page-token guard compiles and checks every page_result insert ------

DA, DB, DC, DD = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)  # token digests
PAGE_INSERT = (
    "INSERT INTO platform_contract.page_result VALUES ('t1', %s, %s, %s, %s, 0, 0, 'eff-1')"
)


def _tenant(conn: Conn, tenant: str) -> None:
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
    conn.execute("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (tenant,))


def _sessions(conn: Conn, tenant: str, sessions: tuple[str, ...]) -> None:
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
    conn.execute(
        "INSERT INTO platform_contract.query_version VALUES (%s, %s, 'qv', 's', '1', '{}', 'vr-r')",
        (tenant, D64),
    )
    for session in sessions:
        conn.execute(
            "INSERT INTO platform_contract.discovery_session (tenant_id, session_id, snapshot_id,"
            " snapshot_version, query_fingerprint, query_version, schema_id, schema_version,"
            " auth_generation, projection_generation, policy_generation, manifest_sha256,"
            " selected_count, created_at, expires_at, status, window_kind, complete_group_count)"
            " VALUES (%s, %s, %s, '1', %s, 'qv', 's', '1', 0, 0, 0, %s, 0, now(),"
            " now() + interval '1 hour', 'active', 'baseline', 0)",
            (tenant, session, f"snap-{session}", D64, D64),
        )


def _authority(conn: Conn, digest: str, tenant: str, session: str) -> None:
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
    conn.execute(
        "INSERT INTO platform_contract.cursor_authority VALUES (%s, %s, %s, 'p-1', 'discover',"
        " 0, 0, %s, 0, now() + interval '1 hour')",
        (digest, tenant, session, D64),
    )


@pytest.fixture
def page_world(admin_conn: Conn, storage_db: Any) -> Conn:
    """FK-valid rows for page_result, then the connection acts as the NOSUPERUSER owner.

    The superuser seeds only the tenantless ``schema_revision`` and ``policy_vector`` rows that
    FORCE RLS hides from the owner; every tenant row and every page insert is made as the owner
    under ``app.tenant_id``.
    Authorities: DA, DB (t1/sess-1), DC (t1/sess-2), DD (t2/sess-1). Rolled back by the fixture.
    """
    conn = admin_conn
    conn.execute(
        "INSERT INTO platform_contract.schema_revision VALUES ('s','1',%s,%s,'root','',%s)",
        (D64, D64, D64),
    )
    conn.execute("INSERT INTO platform_contract.policy_vector VALUES (0, %s)", (D64,))
    conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(storage_db.migrator)))
    row = conn.execute("SELECT current_setting('is_superuser')").fetchone()
    assert row == ("off",)
    _tenant(conn, "t2")
    _tenant(conn, "t1")
    conn.execute(
        "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
        " review_at) VALUES ('s1', 0, 'basis', now())"
    )
    conn.execute(
        "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
        " clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES ('s1', 1,"
        " 'c-1', now(), 'measured_acceptance_point_inside_successful_transaction', 'unresolved',"
        " 'unknown', 'e-1')"
    )
    for storage_id, record_type in (
        ("vr-u", "F1.UseEvaluation"),
        ("vr-r", "F6.RetentionDisposition"),
    ):
        conn.execute(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " VALUES (%s, %s, %s, '', 0, 't1', 's1', 1, '{}', %s, %s, now(), 'retention')",
            (storage_id, record_type, storage_id, D64, D64),
        )
    body = '{"principal_id": "p-1", "security_generation": 0, "state": "suspended"}'
    conn.execute(
        "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body, body_sha256,"
        " tenant_id, policy_binding_id, retention_disposition_id, created_at) SELECT 'doc-p1',"
        " record_type, schema_uri, %s::jsonb, %s, 't1', 'vr-u', 'vr-r', now()"
        " FROM j1_contract.schema_catalog WHERE record_type = 'G3.Principal'",
        (body, D64),
    )
    conn.execute("INSERT INTO j1_contract.principal VALUES ('p-1', 'doc-p1', 0, 'suspended', NULL)")
    _sessions(conn, "t1", ("sess-1", "sess-2"))
    conn.execute(
        "INSERT INTO g2_contract.request_effect VALUES ('t1', 'page', 'idem-1', %s, 'eff-1',"
        " 'completed', now() + interval '1 hour')",
        (D64,),
    )
    _authority(conn, DA, "t1", "sess-1")
    _authority(conn, DB, "t1", "sess-1")
    _authority(conn, DC, "t1", "sess-2")
    _sessions(conn, "t2", ("sess-1",))
    _authority(conn, DD, "t2", "sess-1")
    conn.execute("SELECT set_config('app.tenant_id', 't1', true)")
    return conn


@pytest.mark.parametrize(
    ("input_digest", "output_digest"),
    [(DA, DA), (DA, DB)],
    ids=["equal digests, one authority", "distinct digests, both authorities"],
)
def test_matching_page_tokens_are_accepted(
    page_world: Conn, input_digest: str, output_digest: str
) -> None:
    page_world.execute(PAGE_INSERT.encode(), ("sess-1", input_digest, output_digest, D64))
    row = page_world.execute(
        "SELECT count(*) FROM platform_contract.page_result WHERE input_token_digest = %s",
        (input_digest,),
    ).fetchone()
    assert row == (1,)


@pytest.mark.parametrize(
    ("input_digest", "output_digest"),
    [
        (DA, "e" * 64),  # only one of two distinct digests has an authority row
        (DA, DC),  # the output digest belongs to another session of the same tenant
        (DA, DD),  # the output digest belongs to another tenant
        ("e" * 64, "e" * 64),  # no authority row at all
    ],
    ids=["one of two present", "other session", "other tenant", "no authority"],
)
def test_mismatching_page_tokens_are_rejected(
    page_world: Conn, input_digest: str, output_digest: str
) -> None:
    with (
        pytest.raises(errors.RaiseException, match="page token tenant/session mismatch"),
        page_world.transaction(),
    ):
        page_world.execute(PAGE_INSERT.encode(), ("sess-1", input_digest, output_digest, D64))


def test_the_guard_itself_rejects_another_tenants_token(page_world: Conn) -> None:
    """Isolates the trigger's own tenant predicate: as the superuser, RLS no longer hides DD
    (t2's authority), so only ``tenant_id=NEW.tenant_id`` in the guard can reject it."""
    page_world.execute("RESET ROLE")
    row = page_world.execute(
        "SELECT current_setting('is_superuser'),"
        " (SELECT count(*) FROM platform_contract.cursor_authority WHERE token_digest = %s)",
        (DD,),
    ).fetchone()
    assert row == ("on", 1)  # the other tenant's authority row is visible here
    with (
        pytest.raises(errors.RaiseException, match="page token tenant/session mismatch"),
        page_world.transaction(),
    ):
        page_world.execute(PAGE_INSERT.encode(), ("sess-1", DA, DD, D64))


def test_installation_writes_no_admission_control_or_runtime_record(admin_conn: Conn) -> None:
    """AC2: the install result is schema only. Apart from the declared catalog row it writes no
    row anywhere: no control scope, commit, admission/use evaluation, job, outbox or release."""
    rows = admin_conn.execute(
        "SELECT c.oid::regclass::text FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
        " WHERE n.nspname = ANY(%s) AND c.relkind IN ('r','p') ORDER BY 1",
        (["g2_contract", "j1_contract", *NEW_SCHEMAS],),
    ).fetchall()
    populated = []
    for (table,) in rows:
        count = admin_conn.execute(
            sql.SQL("SELECT count(*) FROM {}").format(sql.SQL(table))
        ).fetchone()
        if count != (0,):
            populated.append(table)
    assert populated == ["g2_contract.schema_catalog", "j1_contract.schema_catalog"]
    (added,) = admin_conn.execute(
        "SELECT array_agg(record_type::text) FROM g2_contract.schema_catalog"
        " WHERE semantic_owner = 'D201'"
    ).fetchone() or (None,)
    assert added == ["D201.SourceRecordHandleV2"]
