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

from engine.foundation.fund02_1 import NEW_SCHEMAS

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


def test_the_deferred_page_token_guard_fails_closed(admin_conn: Conn) -> None:
    """The one uncompilable canonical body (ADR-005): every page_result insert is refused."""
    with pytest.raises(errors.SyntaxError) as raised:
        admin_conn.execute(
            "INSERT INTO platform_contract.page_result VALUES"
            " ('t', 's', %s, %s, %s, 0, 0, 'effect')",
            (D64, D64, D64),
        )
    assert "check_page_tokens" in (raised.value.diag.context or "")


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
