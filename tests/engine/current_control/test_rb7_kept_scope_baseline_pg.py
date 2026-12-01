"""RB7's kept (controller) scope: what its fresh baseline may and may not carry (ADR-119).

* The rebaseline never lowers a semantic barrier installed on the kept scope (it is not control
  state the protocol lifts); it raises one its definition installs.
* The kept scope must be control-only: RB7 restores no old data for service, so it refuses
  (``kept_scope_holds_data``) while the scope holds any servable row of any installed
  scope-keyed column or a non-initial high-water mark: at the deny (nothing written), under the
  row lock of the kept scope's T1, and under the scope row locks of the finalize; the deployment
  stays denied and nothing is released. An unreadable scope-keyed column refuses too
  (``kept_scope_unverifiable``).
* A baseline epoch keeps headroom in its ``bigint`` column (``policy_epoch_no_headroom``).
* RB7 cites only decisions recorded after the recovery fence it runs under (G5 RB7: "establish
  new ... decisions"), F1/F6 by ``validated_at`` and G3 by ``created_at``.
* The kept scope's session lost at any rebaseline step, a conflict at its pending write and a
  stopped RB7 are each finished by a later RB7; an old-epoch G4 context is refused afterwards.

One database per test: the controller's scope is mirrored by exactly one deployment per database.
Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    CONTROL_PLANE_COLUMNS,
    LEDGER_ROWS,
    POLICY_EPOCH_LIMIT,
    POLICY_EPOCH_STEP,
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    ScopeDefinition,
    fence_abandoned,
    fence_recorded_at,
    global_deny,
    kept_scope_data,
    readmission_record,
)
from tests.support.current_control import (
    CITED,
    INCARNATION,
    OPS_SCOPE,
    ControlWorld,
    controller_role,
    row,
    scope_state,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"
FAR = "2999-01-01T00:00:00Z"


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test: the controller's own scope is mirrored by one deployment."""
    return control_db_factory()


@pytest.fixture
def admin(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Callable[[], Any]:
    """``with admin() as conn``: a superuser connection to this test's database (committed by
    the block that uses it)."""

    @contextmanager
    def connect() -> Iterator[Connection]:
        with pg_cluster.role_conn(control_db.name, None) as conn:
            yield conn

    return connect


def _code(run: Callable[[], Any]) -> str:
    try:
        return f"ok:{run()}"
    except ControlRefusal as refusal:
        return refusal.code


def _mirror_ops(w: ControlWorld, conn: Connection) -> None:
    """Make the controller's own scope part of this deployment's inventory, with a ready head."""
    head = w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1]
    w.witness.put(replace(head, scope_id=OPS_SCOPE, mutation_nonce="n-ops"))
    conn.execute(
        b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, %s, 'n-ops', %s, %s, false,"
        b" 0, 0)",
        (OPS_SCOPE, w.deployment, INCARNATION, head.revision, head.snapshot_digest,
         head.coverage_manifest_digest),
    )  # fmt: skip
    conn.commit()


def _epoch(conn: Connection) -> int:
    return int(row(conn, "SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s",
                   OPS_SCOPE))  # fmt: skip


def _blocked(w: ControlWorld, conn: Connection) -> Any:
    return row(conn, "SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
               " WHERE deployment_id=%s", w.deployment)  # fmt: skip


def _second_rb7(w: ControlWorld, connect_writer: Callable[[], Connection], first: Any,
                incarnation: str = "inc-3", **changes: Any) -> tuple[str, Any]:  # fmt: skip
    """Re-fence and run a later RB7 retiring everything non-controller (old + first's admitted)."""
    later = w.exclusive(connect_writer())
    again = global_deny(later, w.controller())
    assert again is not None
    if scope_state(w.conn, OPS_SCOPE)[4] is not None:
        assert fence_abandoned(later, w.controller(), OPS_SCOPE) == "blocked"
    for s in first.request.scope_ids:
        if s != OPS_SCOPE and scope_state(w.conn, s) and scope_state(w.conn, s)[4] is not None:
            assert fence_abandoned(later, w.controller(), s) == "blocked"
    retired = tuple(sorted({*w.inventory(), *w.scopes} - {OPS_SCOPE}))
    fresh = tuple(sorted(f"{s}.again" for s in retired))
    if changes.pop("replay_epoch", None):
        changes["definitions"] = (w.kept_definition(OPS_SCOPE, policy_epoch=_epoch(w.conn)),)
    request = w.deployment_request(next_incarnation=incarnation, operation=RB7, retired=retired,
                                   scopes=fresh, **changes)  # fmt: skip
    dm = DeploymentMutation(later, w.controller(), request, w.claim, recovery_fence=again)
    out = _code(dm.run)
    later.close()
    return out, request


def _start(w: ControlWorld, connect_writer: Callable[[], Connection],
           **changes: Any) -> tuple[Any, Any, Any]:  # fmt: skip
    conn = connect_writer()
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7, **changes)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    return conn, dm, request


# --- MAJOR 1: the semantic barrier is never lowered ---------------------------------------------


def test_the_rebaseline_never_lowers_an_installed_semantic_barrier(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 5, P1 (inverted): the controller scope is contained by an installed semantic
    barrier before the loss; RB7's rebaseline (definition without a barrier) used to clear it and
    release the scope. The barrier stays installed and the scope stays unreleased, while RB7
    itself completes and reopens the deployment."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    control_conn.execute(b"UPDATE g2_contract.control_scope SET barrier_installed=true"
                         b" WHERE scope_id=%s", (OPS_SCOPE,))  # fmt: skip
    control_conn.commit()
    assert not w.released(other_conn, OPS_SCOPE)  # contained pre-loss by its semantic barrier
    conn, dm, request = _start(w, connect_writer)
    kept = next(d for d in request.definitions if d.scope_id == OPS_SCOPE)
    assert kept.barrier_installed is False  # the definition does not install one
    assert _code(dm.run) == "ok:completed"
    conn.close()
    barrier = row(other_conn, "SELECT barrier_installed FROM g2_contract.control_scope"
                  " WHERE scope_id=%s", OPS_SCOPE)  # fmt: skip
    released = w.released(other_conn, OPS_SCOPE)
    assert (barrier, released) == (True, False), (barrier, released)
    assert _blocked(w, other_conn) == (NEW, False)  # RB7 itself completed


def test_the_rebaseline_installs_a_barrier_its_definition_names(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The other half of the barrier rule: a definition that installs a barrier raises it on a
    scope that had none, so the kept scope is not released after RB7."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    assert w.released(other_conn, OPS_SCOPE)
    conn, dm, _ = _start(w, connect_writer,
                         definitions=(w.kept_definition(OPS_SCOPE, barrier=True),))  # fmt: skip
    assert _code(dm.run) == "ok:completed"
    conn.close()
    barrier = row(other_conn, "SELECT barrier_installed FROM g2_contract.control_scope"
                  " WHERE scope_id=%s", OPS_SCOPE)  # fmt: skip
    assert (barrier, w.released(other_conn, OPS_SCOPE)) == (True, False)


# --- MAJOR 2: the kept scope is control-only ----------------------------------------------------


def _land(admin: Connection, w: ControlWorld, kind: str) -> str:
    """Write one kind of servable data (or a high-water mark) for the controller scope as the
    superuser; returns the name ``kept_scope_data`` reports for it."""
    u = w.uid

    def commit_point() -> None:
        admin.execute(
            b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            b" clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES"
            b" (%s, 1, %s, now(), 'measured_acceptance_point_inside_successful_transaction',"
            b" 'unresolved', 'unknown', %s)",
            (OPS_SCOPE, f"cp-ops-{u}", f"ek-ops-{u}"),
        )

    def record(scope: str, storage: str) -> None:
        admin.execute(
            b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            b" body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            b" VALUES (%s, 'F1.UseEvaluation', %s, '', 0, 't1', %s, 1, %s::jsonb,"
            b" repeat('a', 64), repeat('b', 64), now(), 'retention')",
            (storage, storage, scope, json.dumps({"id": storage, "result": "permit",
                                                  "valid_until": FAR})),
        )  # fmt: skip

    if kind in ("knowledge_high_water", "publication_high_water"):
        admin.execute(f"UPDATE g2_contract.control_scope SET {kind}=1 WHERE scope_id=%s".encode(),
                      (OPS_SCOPE,))  # fmt: skip
        return kind
    if kind == "commit_point":
        commit_point()
    elif kind == "validated_record":
        commit_point()
        record(OPS_SCOPE, f"rec-ops-{u}")
    elif kind == "semantic_head":  # the head of a record stored in s1, kept in the ops scope
        record("s1", f"rec-s1-{u}")
        admin.execute(b"INSERT INTO g2_contract.semantic_head VALUES (%s, 'F1.UseEvaluation',"
                      b" %s, '', %s)", (OPS_SCOPE, f"rec-s1-{u}", f"rec-s1-{u}"))  # fmt: skip
    elif kind == "staging_bundle":
        admin.execute(
            b"INSERT INTO g2_contract.staging_bundle (bundle_id, scope_id, job_id, fence,"
            b" expected_policy_epoch, input_manifest_hash, proposal_object_ref, impact_complete,"
            b" lineage_complete, state, effect_key) VALUES (%s, %s, %s, 1, 0, repeat('c', 64),"
            b" 'proposal', false, false, 'staged', %s)",
            (f"bundle-{u}", OPS_SCOPE, w.root_job, f"ek-bundle-{u}"),
        )
    elif kind == "publication":
        commit_point()
        record(OPS_SCOPE, f"pub-rec-{u}")
        admin.execute(
            b"INSERT INTO g2_contract.publication (publication_id, version, scope_id,"
            b" accepted_sequence, visibility_evidence, policy_epoch, state, payload_availability,"
            b" publication_record_storage_id, effect_key) VALUES (%s, '1', %s, 1, 'unresolved',"
            b" 0, 'prepared', 'not_published', %s, %s)",
            (f"pub-{u}", OPS_SCOPE, f"pub-rec-{u}", f"ek-pub-{u}"),
        )
    elif kind == "outbox":
        admin.execute(
            b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            b" dependency_id, state, fence, max_attempts, deadline) VALUES (%s, %s, 't1',"
            b" 'delivery', %s, 'dep', 'pending', 0, 1, now() + interval '1 day')",
            (f"outbox-{u}", OPS_SCOPE, f"ek-outbox-{u}"),
        )
    elif kind == "read_snapshot":
        admin.execute(
            b"INSERT INTO g2_contract.read_snapshot (snapshot_id, tenant_id, scope_id,"
            b" publication_high_water, selection_manifest_ref, selection_digest, selected_count,"
            b" created_at, expires_at) VALUES (%s, 't1', %s, 0, 'manifest', repeat('d', 64), 0,"
            b" now(), now() + interval '1 day')",
            (f"snap-{u}", OPS_SCOPE),
        )
    elif kind == "platform_publication":  # the platform overlay's publication of the scope
        commit_point()
        admin.execute(
            b"INSERT INTO g2_contract.staging_bundle (bundle_id, scope_id, job_id, fence,"
            b" expected_policy_epoch, input_manifest_hash, proposal_object_ref, impact_complete,"
            b" lineage_complete, state, effect_key) VALUES (%s, %s, %s, 1, 0, repeat('c', 64),"
            b" 'proposal', false, false, 'staged', %s)",
            (f"pbundle-{u}", OPS_SCOPE, w.root_job, f"ek-pbundle-{u}"),
        )
        admin.execute(
            b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            b" dependency_id, state, fence, max_attempts, deadline) VALUES (%s, 's1', 't1',"
            b" 'publish', %s, 'dep', 'pending', 0, 1, now() + interval '1 day')",
            (f"pob-{u}", f"ek-pob-{u}"),
        )
        admin.execute(b"INSERT INTO j1_contract.outbox_binding VALUES (%s, %s, repeat('e', 64))",
                      (f"pob-{u}", w.root_job))  # fmt: skip
        admin.execute(
            b"INSERT INTO platform_contract.publication (publication_id, publication_version,"
            b" scope_id, accepted_sequence, policy_generation, projection_generation,"
            b" manifest_sha256, effect_key, state, visibility_evidence, bundle_id, outbox_id,"
            b" executor_job_id) VALUES (%s, '1', %s, 1, 0, 0, repeat('e', 64), %s, 'prepared',"
            b" 'unresolved', %s, %s, %s)",
            (f"ppub-{u}", OPS_SCOPE, f"ek-ppub-{u}", f"pbundle-{u}", f"pob-{u}", w.root_job),
        )
        return "platform_contract.publication.scope_id"
    elif kind == "artifact_version":  # an engine artifact stored in the scope
        admin.execute(
            b"INSERT INTO engine_p2.schema_revision VALUES (%s, '1', repeat('a', 64),"
            b" repeat('b', 64), 'id') ON CONFLICT DO NOTHING",
            (f"urn:test:{u}",),
        )
        admin.execute(
            b"INSERT INTO engine_p2.artifact_version (scope_id, kind, artifact_id, version,"
            b" schema_uri, schema_version, body, digest, digest_subject, digest_codec,"
            b" producer_ref, retention_ref, recorded_at, producer) VALUES (%s, 'k', %s, '1', %s,"
            b" '1', '{}'::jsonb, repeat('c', 64), 'subject', 'codec', '{}'::jsonb, 'retention',"
            b" now(), 'producer')",
            (OPS_SCOPE, f"art-{u}", f"urn:test:{u}"),
        )
        return "engine_p2.artifact_version.scope_id"
    else:
        raise AssertionError(kind)
    return f"g2_contract.{kind}.scope_id"


DATA_KINDS = (
    "knowledge_high_water", "publication_high_water", "commit_point", "validated_record",
    "semantic_head", "staging_bundle", "publication", "outbox", "read_snapshot",
    "platform_publication", "artifact_version",
)  # fmt: skip


@pytest.mark.parametrize("kind", DATA_KINDS)
def test_rb7_refuses_while_the_kept_scope_holds_data(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, kind: str,
) -> None:  # fmt: skip
    """Review round 5, MAJOR 2: the kept controller scope's servable rows and high-water marks
    survived RB7 and were served afterwards. Now RB7 refuses at the deny, before anything is
    written: the deployment stays denied (offline), and no scope is released."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [],
        [],
    )  # control-only so far
    other_conn.rollback()
    with admin() as conn:
        name = _land(conn, w, kind)
        conn.commit()
    held, unreadable = kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)
    other_conn.rollback()
    assert name in held and unreadable == [], (held, unreadable)
    conn, dm, request = _start(w, connect_writer)
    writes = len(w.witness.writes)
    assert (_code(dm.run), dm.state, len(w.witness.writes)) == (
        "kept_scope_holds_data", "new", writes)  # fmt: skip
    conn.close()
    assert _blocked(w, other_conn) == (INCARNATION, True)  # the recovery fence: still denied
    assert not any(w.released(other_conn, s) for s in (*w.inventory(), *request.scope_ids))


@pytest.mark.parametrize("when", ["before_kept_t1", "before_finalize"])
def test_data_landing_mid_rb7_stops_it(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, when: str,
) -> None:  # fmt: skip
    """A row landing in the kept scope after the deny is caught under the kept scope's T1 row
    lock (``before_kept_t1``: T1 rolls back, no intent) or under the finalize's scope row locks
    (``before_finalize``: after every scope settled and the deployment ready write); either way
    the deployment stays denied and nothing is released."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    conn, dm, request = _start(w, connect_writer)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    if when == "before_finalize":
        assert [dm.step(), dm.step()] == ["scopes_settled", "deployment_ready"]
    with admin() as admin_conn:
        _land(admin_conn, w, "commit_point")
        admin_conn.commit()
    state = dm.state
    assert (_code(dm.step), dm.state) == ("kept_scope_holds_data", state)
    if when == "before_kept_t1":
        admitted = next(s for s in request.scope_ids if s != OPS_SCOPE)
        assert dm.scope_mutations[admitted].state == "completed"  # admitted first (sorted)
        assert dm.scope_mutations[OPS_SCOPE].state == "new"  # the kept T1 refused
        assert scope_state(other_conn, OPS_SCOPE)[4] is None  # T1 rolled back: no intent
    conn.close()
    assert _blocked(w, other_conn) == (INCARNATION, True)
    assert not any(w.released(other_conn, s) for s in (*w.inventory(), *request.scope_ids))
    assert readmission_record(other_conn, w.deployment) is None
    other_conn.rollback()


def test_every_installed_scope_keyed_column_is_checked(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """The check is over the installed catalog, not a list: a table added later with a
    ``scope_id`` column, or a column under another name referencing ``control_scope``, is checked
    too. One the controller cannot read refuses (``kept_scope_unverifiable``); once readable, a
    row in it refuses (``kept_scope_holds_data``). Only the named control-plane columns (the
    control row, mirror, intents and floor) and the G4 job, lease and effect-witness rows of the
    controller's own root ledger (``LEDGER_ROWS``, ADR-120 §1) are never data."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    writer = control_conn.execute(b"SELECT current_user").fetchone()
    control_conn.rollback()
    assert writer is not None
    with admin() as conn:
        conn.execute(b"CREATE SCHEMA later_owner")
        conn.execute(b"CREATE TABLE later_owner.thing (owner_scope text REFERENCES"
                     b" g2_contract.control_scope, note text)")  # fmt: skip
        conn.execute(b"INSERT INTO later_owner.thing VALUES (%s, 'x')", (OPS_SCOPE,))
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [],
        ["later_owner.thing.owner_scope"],
    )
    other_conn.rollback()
    conn, dm, _ = _start(w, connect_writer)
    assert (_code(dm.run), dm.state) == ("kept_scope_unverifiable", "new")
    conn.close()
    with admin() as conn:
        conn.execute(f'GRANT USAGE ON SCHEMA later_owner TO "{writer[0]}"'.encode())
        conn.execute(f'GRANT SELECT ON later_owner.thing TO "{writer[0]}"'.encode())
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        ["later_owner.thing.owner_scope"],
        [],
    )
    other_conn.rollback()
    conn, dm, _ = _start(w, connect_writer)
    assert (_code(dm.run), dm.state) == ("kept_scope_holds_data", "new")
    conn.close()
    with admin() as conn:  # a plain ``scope_id`` column, no foreign key, not readable
        conn.execute(b"DELETE FROM later_owner.thing")
        conn.execute(b"CREATE TABLE later_owner.other (scope_id text)")
        conn.execute(b"INSERT INTO later_owner.other VALUES (%s)", (OPS_SCOPE,))
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [],
        ["later_owner.other.scope_id"],
    )
    other_conn.rollback()
    with admin() as conn:
        conn.execute(b"DROP SCHEMA later_owner CASCADE")
        conn.commit()
    # Control-plane rows (the controller's own G4 root job and leases, its mirror and control
    # row) are not data: the scope is control-only, and RB7 completes.
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == ([], [])
    other_conn.rollback()
    installed = {
        tuple(r)
        for r in other_conn.execute(
            b"SELECT table_schema, table_name, column_name FROM information_schema.columns"
            b" WHERE column_name = 'scope_id'"
        ).fetchall()
    }
    other_conn.rollback()
    assert installed >= CONTROL_PLANE_COLUMNS | set(LEDGER_ROWS)
    conn, dm, _ = _start(w, connect_writer)
    assert _code(dm.run) == "ok:completed"
    conn.close()


def test_a_column_the_catalog_cannot_check_is_unverifiable(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """Two ways a scope-keyed column can be unreadable besides its privileges: its schema may not
    be used (review round 6, mutant M05: the table is granted but the schema is not), and its
    type may hold no scope ID (review round 6, NIT 7: an ``integer`` ``scope_id`` made every RB7
    refuse with the misleading ``prepare_not_committed``). Both are now
    ``kept_scope_unverifiable``, typed, before anything is written. A ``varchar`` column or a
    domain over ``text`` is checked like ``text``."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    writer = control_conn.execute(b"SELECT current_user").fetchone()
    control_conn.rollback()
    assert writer is not None
    with admin() as conn:
        conn.execute(b"CREATE SCHEMA later_kinds")
        conn.execute(b"CREATE TABLE later_kinds.granted (scope_id text)")
        conn.execute(f'GRANT SELECT ON later_kinds.granted TO "{writer[0]}"'.encode())
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [], ["later_kinds.granted.scope_id"])  # fmt: skip
    other_conn.rollback()
    with admin() as conn:
        conn.execute(b"DROP TABLE later_kinds.granted")
        conn.execute(f'GRANT USAGE ON SCHEMA later_kinds TO "{writer[0]}"'.encode())
        conn.execute(b"CREATE TABLE later_kinds.numbered (scope_id integer)")
        conn.execute(f'GRANT SELECT ON later_kinds.numbered TO "{writer[0]}"'.encode())
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [], ["later_kinds.numbered.scope_id"])  # fmt: skip
    other_conn.rollback()
    conn, dm, _ = _start(w, connect_writer)
    writes = len(w.witness.writes)
    assert (_code(dm.run), dm.state, len(w.witness.writes)) == (
        "kept_scope_unverifiable", "new", writes)  # fmt: skip
    conn.close()
    with admin() as conn:
        conn.execute(b"DROP TABLE later_kinds.numbered")
        conn.execute(b"CREATE DOMAIN later_kinds.label AS text")
        conn.execute(b"CREATE DOMAIN later_kinds.inner_label AS later_kinds.label")
        conn.execute(
            b"CREATE TABLE later_kinds.texts (scope_id varchar(64),"
            b" owner_scope later_kinds.inner_label REFERENCES g2_contract.control_scope)"
        )
        conn.execute(b"INSERT INTO later_kinds.texts VALUES (%s, %s)", (OPS_SCOPE, OPS_SCOPE))
        conn.execute(f'GRANT SELECT ON later_kinds.texts TO "{writer[0]}"'.encode())
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        ["later_kinds.texts.owner_scope", "later_kinds.texts.scope_id"], [])  # fmt: skip
    other_conn.rollback()
    with admin() as conn:
        conn.execute(b"DROP SCHEMA later_kinds CASCADE")
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == ([], [])
    other_conn.rollback()


def test_a_blank_padded_character_column_is_unverifiable(
    admin: Callable[[], Any], control_conn: Connection, other_conn: Connection
) -> None:
    """Review round 7 (mutant H, run in round 7): a ``character(n)`` scope column compares with
    a scope ID only after its trailing blanks are stripped, so a scope ID ending in a blank
    (``nonempty`` allows one) is never found there: its absence is unproven. It is unverifiable,
    like any other type that is not ``text`` or ``varchar``, whatever rows it holds."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    writer = control_conn.execute(b"SELECT current_user").fetchone()
    control_conn.rollback()
    assert writer is not None
    with admin() as conn:
        conn.execute(b"CREATE SCHEMA later_kinds")
        conn.execute(f'GRANT USAGE ON SCHEMA later_kinds TO "{writer[0]}"'.encode())
        conn.execute(b"CREATE TABLE later_kinds.padded (scope_id character(64))")
        conn.execute(b"INSERT INTO later_kinds.padded VALUES (%s)", (f"{OPS_SCOPE} ",))
        conn.execute(f'GRANT SELECT ON later_kinds.padded TO "{writer[0]}"'.encode())
        conn.commit()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        [], ["later_kinds.padded.scope_id"])  # fmt: skip
    other_conn.rollback()


def test_a_row_security_table_the_caller_cannot_fully_see_proves_nothing(
    pg_cluster: PgCluster, control_db: RowSecurityDb, admin: Callable[[], Any],
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """Round-5 follow-up (ADR-119 §7): a kept-scope row in a forced row-security table, owned by
    another tenant, is invisible to the plain validated writer, so its ``EXISTS`` is false and
    proves nothing. As that caller every row-security column is unverifiable and RB7 refuses
    ``kept_scope_unverifiable`` (nothing written or released). The test controller role
    (BYPASSRLS, never a superuser) sees the row: RB7 refuses ``kept_scope_holds_data``."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    with admin() as conn:
        conn.execute(b"INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
        conn.execute(
            b"INSERT INTO g2_contract.read_snapshot (snapshot_id, tenant_id, scope_id,"
            b" publication_high_water, selection_manifest_ref, selection_digest, selected_count,"
            b" created_at, expires_at) VALUES (%s, 't2', %s, 0, 'manifest', repeat('d', 64), 0,"
            b" now(), now() + interval '1 day')",
            (f"hidden-{w.uid}", OPS_SCOPE),
        )
        conn.commit()
    writer = control_db.binding.role("validated_writer")
    with pg_cluster.role_conn(control_db.name, writer) as plain:
        plain.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        plain.commit()
        hidden = plain.execute(b"SELECT count(*) FROM g2_contract.read_snapshot WHERE scope_id=%s",
                               (OPS_SCOPE,)).fetchone()  # fmt: skip
        plain.rollback()
        assert hidden == (0,)  # row security hides it from this caller
        held, unreadable = kept_scope_data(plain, OPS_SCOPE, ledger_id=w.ledger)
        plain.rollback()
        assert held == []
        assert {"g2_contract.read_snapshot.scope_id", "g2_contract.serving_projection.scope_id",
                "g2_contract.cursor_session.scope_id",
                "g2_contract.validated_record.scope_id"} <= set(unreadable), unreadable  # fmt: skip
        session = w.exclusive(plain)
        fence = global_deny(session, w.controller())
        assert fence is not None
        request = w.deployment_request(next_incarnation=NEW, operation=RB7)
        dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
        writes = len(w.witness.writes)
        assert (_code(dm.run), dm.state, len(w.witness.writes)) == (
            "kept_scope_unverifiable", "new", writes)  # fmt: skip
        session.close()
    assert _blocked(w, other_conn) == (INCARNATION, True)
    assert not any(w.released(other_conn, s) for s in (*w.inventory(), *request.scope_ids))
    # The controller role sees every row: the same row is data.
    held, unreadable = kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)
    other_conn.rollback()
    assert (held, unreadable) == (["g2_contract.read_snapshot.scope_id"], [])
    conn, dm, _ = _start(w, connect_writer)
    assert (_code(dm.run), dm.state) == ("kept_scope_holds_data", "new")
    conn.close()
    assert _blocked(w, other_conn) == (INCARNATION, True)
    assert not w.released(other_conn, OPS_SCOPE)


def test_the_row_security_predicate_follows_postgresql(
    pg_cluster: PgCluster, control_db: RowSecurityDb, admin: Callable[[], Any],
    control_conn: Connection, other_conn: Connection,
) -> None:  # fmt: skip
    """The three ways a caller sees every row, on a later table with row security: the table's
    owner sees every row while it does not force row security and is unverifiable once it
    does; a role without BYPASSRLS that is not the owner is unverifiable; disabling row security
    makes it readable again."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    owner = pg_cluster.role("ops01_owner", attributes="NOLOGIN NOSUPERUSER NOBYPASSRLS")
    plain = control_db.binding.role("validated_writer")
    name = "later_rls.thing.scope_id"
    with admin() as conn:
        conn.execute(b"CREATE SCHEMA later_rls")
        conn.execute(b"CREATE TABLE later_rls.thing (scope_id text)")
        conn.execute(b"ALTER TABLE later_rls.thing ENABLE ROW LEVEL SECURITY")
        for role in (owner, plain):
            conn.execute(f'GRANT USAGE ON SCHEMA later_rls TO "{role}"'.encode())
        conn.execute(f'ALTER TABLE later_rls.thing OWNER TO "{owner}"'.encode())
        conn.execute(f'GRANT SELECT ON later_rls.thing TO "{plain}"'.encode())
        conn.execute(f'GRANT "{plain}" TO "{owner}"'.encode())  # the writer's grants too
        conn.commit()

    def verdict(role: str) -> str:
        with pg_cluster.role_conn(control_db.name, role) as conn:
            conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
            held, unreadable = kept_scope_data(conn, OPS_SCOPE, ledger_id=w.ledger)
        if name in unreadable:
            return "unverifiable"
        return "held" if name in held else "absent"

    with admin() as conn:
        conn.execute(b"INSERT INTO later_rls.thing VALUES (%s)", (OPS_SCOPE,))
        conn.commit()
    # Row security enabled, no policy: everyone but the owner and BYPASSRLS sees nothing.
    assert verdict(plain) == "unverifiable"
    assert verdict(owner) == "held"  # the owner, not forced
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)[0] == [name]  # BYPASSRLS
    other_conn.rollback()
    with admin() as conn:
        conn.execute(b"ALTER TABLE later_rls.thing FORCE ROW LEVEL SECURITY")
        conn.commit()
    assert verdict(owner) == "unverifiable"  # forced: the owner is filtered too
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)[0] == [name]
    other_conn.rollback()
    with admin() as conn:
        conn.execute(b"ALTER TABLE later_rls.thing DISABLE ROW LEVEL SECURITY")
        conn.commit()
    assert verdict(plain) == "held"
    with admin() as conn:
        conn.execute(b"DROP SCHEMA later_rls CASCADE")
        conn.execute(f'REVOKE "{plain}" FROM "{owner}"'.encode())
        conn.commit()


# --- MINOR 3: epoch headroom --------------------------------------------------------------------


def test_a_baseline_epoch_without_headroom_is_refused(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 5, P4 (inverted): a kept definition at the ``bigint`` maximum completed RB7,
    and every later RB7 then failed untyped (``prepare_not_committed``): wedged. Now a
    definition's epoch is at most ``POLICY_EPOCH_LIMIT`` (typed at construction) and a baseline
    advances the epoch by at most ``POLICY_EPOCH_STEP`` (typed at the deny, before anything is
    written); after the largest allowed advance a later RB7 still advances it."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    for epoch in (2**63 - 1, 2**63, POLICY_EPOCH_LIMIT + 1):
        with pytest.raises(ControlRefusal) as refused:
            w.kept_definition(OPS_SCOPE, policy_epoch=epoch)
        assert refused.value.code == "policy_epoch_no_headroom"
    assert w.kept_definition(OPS_SCOPE, policy_epoch=POLICY_EPOCH_LIMIT).policy_epoch == (
        POLICY_EPOCH_LIMIT
    )
    e0 = _epoch(other_conn)
    jump = w.kept_definition(OPS_SCOPE, policy_epoch=e0 + POLICY_EPOCH_STEP + 1)
    conn, dm, _ = _start(w, connect_writer, definitions=(jump,))
    writes = len(w.witness.writes)
    assert (_code(dm.run), dm.state, len(w.witness.writes)) == (
        "policy_epoch_no_headroom", "new", writes)  # fmt: skip
    conn.close()
    widest = w.kept_definition(OPS_SCOPE, policy_epoch=e0 + POLICY_EPOCH_STEP)
    conn, dm, _ = _start(w, connect_writer, definitions=(widest,))
    assert _code(dm.run) == "ok:completed"
    conn.close()
    assert _epoch(other_conn) == e0 + POLICY_EPOCH_STEP
    # A later loss: fence and RB7 again from the new incarnation; the epoch still advances.
    later = w.exclusive(connect_writer())
    again = global_deny(later, w.controller())
    assert again is not None
    retired = tuple(sorted(set(w.inventory()) - {OPS_SCOPE}))
    req2 = w.deployment_request(next_incarnation="inc-3", old_incarnation=NEW, operation=RB7,
                                retired=retired,
                                scopes=tuple(f"{s}.x" for s in retired))  # fmt: skip
    dm2 = DeploymentMutation(later, w.controller(), req2, w.claim, recovery_fence=again)
    assert _code(dm2.run) == "ok:completed"
    later.close()
    assert _epoch(other_conn) == e0 + POLICY_EPOCH_STEP + 1
    assert _blocked(w, other_conn) == ("inc-3", False)


def test_the_kept_scopes_t1_rechecks_the_epoch_step_under_its_row_lock(
    admin: Callable[[], Any], connect_writer: Callable[[], Connection], other_conn: Connection,
    control_conn: Connection,
) -> None:  # fmt: skip
    """The epoch is lowered between the deny and the kept scope's T1, so the definition's advance
    exceeds the step: T1 refuses under the row lock and rolls back; the deployment stays denied."""
    with admin() as conn:
        conn.execute(b"UPDATE g2_contract.control_scope SET policy_epoch=5 WHERE scope_id=%s",
                     (OPS_SCOPE,))  # fmt: skip
        conn.commit()
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    wide = w.kept_definition(OPS_SCOPE, policy_epoch=5 + POLICY_EPOCH_STEP)
    conn, dm, _ = _start(w, connect_writer, definitions=(wide,))
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    with admin() as a:
        a.execute(b"UPDATE g2_contract.control_scope SET policy_epoch=4 WHERE scope_id=%s",
                  (OPS_SCOPE,))  # fmt: skip
        a.commit()
    assert _code(dm.step) == "policy_epoch_no_headroom"
    assert dm.scope_mutations[OPS_SCOPE].state == "new"
    assert scope_state(other_conn, OPS_SCOPE)[4] is None
    conn.close()
    assert _blocked(w, other_conn) == (INCARNATION, True)
    assert not w.released(other_conn, OPS_SCOPE)


# --- MINOR 4: citations are new decisions -------------------------------------------------------


def _principal(
    admin: Connection, name: str, created_at: datetime, *, tenant: str | None = None
) -> str:
    """An active principal whose current G3.Principal document (of ``tenant``, default
    tenantless) was recorded at ``created_at``; returns that document's ID."""
    document = f"doc-{name}"
    for identifier, kind, body in (
        (f"mb-{name}", "J1.MailboxVerification",
         {"principal_id": name, "mailbox_ref": "mb", "method": "single_use_mailbox_challenge"}),
        (document, "G3.Principal", {"principal_id": name, "security_generation": 0,
                                    "state": "active", "verified_email_ref": "mb"}),
    ):  # fmt: skip
        admin.execute(
            b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            b" SELECT %s, record_type, schema_uri, %s::jsonb, repeat('a', 64), %s,"
            b" 'vr-policy', 'vr-retention', %s FROM j1_contract.schema_catalog"
            b" WHERE record_type = %s",
            (identifier, json.dumps(body), tenant if kind == "G3.Principal" else None,
             created_at, kind),
        )  # fmt: skip
    admin.execute(b"INSERT INTO j1_contract.principal VALUES (%s, %s, 0, 'active', %s)",
                  (name, document, f"mb-{name}"))  # fmt: skip
    return document


def _membership(admin: Connection, name: str, created_at: datetime, tenant: str) -> str:
    """An active membership in ``tenant`` of an active principal; its current (tenantless)
    G3.Membership document was recorded at ``created_at``; returns that document's ID."""
    principal = f"p-{name}"
    _principal(admin, principal, created_at)
    document = f"doc-{name}"
    admin.execute(
        b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        b" SELECT %s, record_type, schema_uri, '{\"state\": \"active\"}'::jsonb, repeat('a', 64),"
        b" NULL, 'vr-policy', 'vr-retention', %s FROM j1_contract.schema_catalog"
        b" WHERE record_type = 'G3.Membership'",
        (document, created_at),
    )
    admin.execute(b"INSERT INTO j1_contract.membership VALUES (%s, %s, %s, 'tenant_owner',"
                  b" 'active', 0, %s)", (f"m-{name}", principal, tenant, document))  # fmt: skip
    return document


def _use(admin: Connection, storage: str, validated_at: datetime, tenant: str | None = "t1") -> str:
    admin.execute(
        b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
        b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
        b" body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
        b" VALUES (%s, 'F1.UseEvaluation', %s, '', 0, %s, 's1', 1, %s::jsonb,"
        b" repeat('a', 64), repeat('b', 64), %s, 'retention')",
        (storage, storage, tenant,
         json.dumps({"id": storage, "result": "permit", "valid_until": FAR}), validated_at),
    )  # fmt: skip
    admin.execute(b"INSERT INTO g2_contract.semantic_head VALUES ('s1', 'F1.UseEvaluation', %s,"
                  b" '', %s)", (storage, storage))  # fmt: skip
    return storage


def test_rb7_cites_only_decisions_recorded_after_its_fence(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """Review round 5, MINOR 4: RB7 accepted current decisions recorded before the loss; G5 RB7
    asks for *new* decisions from current authorized evidence. Each citation must be recorded
    strictly after the recovery fence plus the controller's clock uncertainty: an F1/F6 record by
    ``validated_at``, a G3 document by ``created_at``. The fixture's seeded ``CITED`` decisions
    predate every fence. Follow-up (ADR-119 §7): a citation is this deployment's (tenantless or
    the caller's tenant) by an explicit clause, so the BYPASSRLS controller, which sees every
    tenant's rows, still refuses another tenant's record, document or membership."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    fenced_at = fence_recorded_at(other_conn, w.deployment, INCARNATION, fence)
    other_conn.rollback()
    assert fenced_at is not None
    u, ms = w.uid, timedelta(milliseconds=1)
    with admin() as conn:
        conn.execute(b"INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
        cases = {
            "seeded_before_the_loss": (CITED, False),
            "use_of_another_tenant": ((_use(conn, f"t2u-{u}", fenced_at + ms, "t2"),), False),
            "principal_of_another_tenant": (
                (_principal(conn, f"t2p-{u}", fenced_at + ms, tenant="t2"),),
                False,
            ),
            "principal_of_this_tenant": (
                (_principal(conn, f"t1p-{u}", fenced_at + ms, tenant="t1"),),
                True,
            ),
            "membership_of_another_tenant": (
                (_membership(conn, f"t2m-{u}", fenced_at + ms, "t2"),),
                False,
            ),
            "membership_of_this_tenant": (
                (_membership(conn, f"t1m-{u}", fenced_at + ms, "t1"),),
                True,
            ),
            "use_at_the_fence": ((_use(conn, f"at-{u}", fenced_at),), False),
            "use_after_the_fence": ((_use(conn, f"after-{u}", fenced_at + ms),), True),
            "principal_before": ((_principal(conn, f"pb-{u}", fenced_at - ms),), False),
            "principal_at_the_fence": ((_principal(conn, f"pat-{u}", fenced_at),), False),
            "principal_after": ((_principal(conn, f"pa-{u}", fenced_at + ms),), True),
            "uncertain_use": ((_use(conn, f"unc-{u}", fenced_at + 2 * ms),), "uncertain"),
        }
        conn.commit()
    outcomes = {}
    for name, (refs, _) in cases.items():
        uncertain = name == "uncertain_use"
        controller = w.controller(clock_uncertainty=timedelta(seconds=1) if uncertain
                                  else timedelta(0))  # fmt: skip
        definitions = tuple(
            w.kept_definition(s, refs=refs) if s == OPS_SCOPE else w.definition(s, refs=refs)
            for s in sorted({f"{w.scopes[0]}.{NEW}", OPS_SCOPE})
        )
        request = w.deployment_request(next_incarnation=NEW, operation=RB7,
                                       definitions=definitions)  # fmt: skip
        dm = DeploymentMutation(session, controller, request, w.claim, recovery_fence=fence)
        outcomes[name] = _code(dm.deny)  # a passing deny writes nothing external: the next
        # case's deny runs over the same recorded head and fence
    session.close()
    assert outcomes == {
        "seeded_before_the_loss": "citation_invalid",
        "use_of_another_tenant": "citation_invalid",
        "principal_of_another_tenant": "citation_invalid",
        "principal_of_this_tenant": "ok:denied",
        "membership_of_another_tenant": "citation_invalid",
        "membership_of_this_tenant": "ok:denied",
        "use_at_the_fence": "citation_invalid",
        "use_after_the_fence": "ok:denied",
        "principal_before": "citation_invalid",
        "principal_at_the_fence": "citation_invalid",
        "principal_after": "ok:denied",
        "uncertain_use": "citation_invalid",  # within the 1 s clock uncertainty of the fence
    }


@pytest.mark.parametrize("tenant_context", ["unset", "empty"])
def test_without_a_tenant_context_only_tenantless_decisions_may_be_cited(
    pg_cluster: PgCluster, control_db: RowSecurityDb, admin: Callable[[], Any],
    control_conn: Connection, tenant_context: str,
) -> None:  # fmt: skip
    """The production controller sets no ``app.tenant_id`` (review round 6, mutant M04): with the
    context unset or empty, the explicit tenant clause accepts only tenantless decisions; a
    tenant's decision is refused, never accepted because no tenant is named (ADR-120 §3)."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    conn = pg_cluster.connect(control_db.name, role=controller_role(control_db))
    if tenant_context == "empty":
        conn.execute(b"SELECT set_config('app.tenant_id', '', false)")
    conn.commit()
    try:
        session = w.exclusive(conn)
        fence = global_deny(session, w.controller())
        assert fence is not None
        fenced_at = fence_recorded_at(conn, w.deployment, INCARNATION, fence)
        conn.rollback()
        assert fenced_at is not None
        u, ms = w.uid, timedelta(milliseconds=1)
        with admin() as a:
            cases = {
                "tenant_decision": (_use(a, f"t1u-{u}", fenced_at + ms, "t1"), "citation_invalid"),
                "tenantless_decision": (_use(a, f"shu-{u}", fenced_at + ms, None), "ok:denied"),
            }
            a.commit()
        outcomes = {}
        for name, (ref, _) in cases.items():
            definitions = tuple(
                w.kept_definition(s, refs=(ref,)) if s == OPS_SCOPE
                else w.definition(s, refs=(ref,))
                for s in sorted({f"{w.scopes[0]}.{NEW}", OPS_SCOPE})
            )  # fmt: skip
            request = w.deployment_request(next_incarnation=NEW, operation=RB7,
                                           definitions=definitions)  # fmt: skip
            dm = DeploymentMutation(session, w.controller(), request, w.claim,
                                    recovery_fence=fence)  # fmt: skip
            outcomes[name] = _code(dm.deny)
        session.close()
        assert outcomes == {name: expected for name, (_, expected) in cases.items()}
    finally:
        conn.close()


def test_a_decision_recorded_before_the_current_fence_is_refused_after_an_earlier_one(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection,
) -> None:  # fmt: skip
    """The fence time is the current fence's own (review round 6, mutant M14): after one RB7
    completed, a later loss fences the deployment again a minute later. A decision recorded
    between the earlier fence and the current one predates the current loss and is refused; one
    recorded after the current fence is accepted."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    conn = connect_writer()
    session = w.exclusive(conn)
    first = global_deny(session, w.controller())
    assert first is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=first)
    assert _code(dm.run) == "ok:completed"
    conn.close()
    first_at = fence_recorded_at(other_conn, w.deployment, INCARNATION, first)
    other_conn.rollback()
    assert first_at is not None
    w.clock.advance(60)
    later = w.exclusive(connect_writer())
    again = global_deny(later, w.controller())
    assert again is not None
    again_at = fence_recorded_at(other_conn, w.deployment, NEW, again)
    other_conn.rollback()
    assert again_at is not None and again_at - first_at >= timedelta(seconds=60)
    u = w.uid
    with admin() as a:
        between = _use(a, f"between-{u}", first_at + timedelta(seconds=30))
        after = _use(a, f"after-{u}", again_at + timedelta(milliseconds=1))
        a.commit()
    retired = tuple(sorted(set(w.inventory()) - {OPS_SCOPE}))
    fresh = tuple(f"{s}.x" for s in retired)
    outcomes = {}
    for name, ref in (("between_the_fences", between), ("after_the_current_fence", after)):
        definitions = tuple(
            w.kept_definition(s, refs=(ref,)) if s == OPS_SCOPE else w.definition(s, refs=(ref,))
            for s in sorted({*fresh, OPS_SCOPE})
        )
        req = w.deployment_request(next_incarnation="inc-3", old_incarnation=NEW, operation=RB7,
                                   retired=retired, scopes=fresh,
                                   definitions=definitions)  # fmt: skip
        dm2 = DeploymentMutation(later, w.controller(), req, w.claim, recovery_fence=again)
        outcomes[name] = _code(dm2.deny)
    later.close()
    assert outcomes == {"between_the_fences": "citation_invalid",
                        "after_the_current_fence": "ok:denied"}  # fmt: skip


# --- the kept scope's partial runs are always finished -----------------------------------------


@pytest.mark.parametrize(
    "stop", ["after_t1", "after_pending", "after_t2", "after_ready", "after_t3"]
)
def test_a_kept_scope_lost_mid_rebaseline_is_finished_by_a_later_rb7(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection,
    stop: str,
) -> None:  # fmt: skip
    """Review round 5, P2 (passed; kept as a regression): the kept scope's session is lost at
    each rebaseline step. A later RB7 reusing the first's applied epoch is refused; one that
    advances it completes, and the scope is served only from that baseline."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    e0 = _epoch(other_conn)
    conn, dm, request = _start(w, connect_writer)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    for s in request.retired:
        assert dm._retire(s) == "retired"
    for c, d in zip(request.scopes, request.definitions, strict=True):
        m = Mutation(dm.session, w.controller(), c, w.claim, hold=dm, admit=d)
        dm.scope_mutations[c.mutation.scope_id] = m
        if c.mutation.scope_id != OPS_SCOPE:
            assert m.run() == "completed"
            continue
        steps = {"after_t1": 1, "after_pending": 2, "after_t2": 3, "after_ready": 4,
                 "after_t3": 99}[stop]  # fmt: skip
        n = 0
        while m.state != "completed" and n < steps:
            m.step()
            n += 1
    conn.close()  # lost
    assert not w.released(other_conn, OPS_SCOPE)
    e1 = _epoch(other_conn)
    assert e1 == e0 + 1
    # A later RB7 reusing the first's (already applied) epoch must be refused.
    out, _ = _second_rb7(w, connect_writer, dm, replay_epoch=True)
    assert out == "policy_epoch_not_advanced", out
    assert not w.released(other_conn, OPS_SCOPE)
    out, req2 = _second_rb7(w, connect_writer, dm, incarnation="inc-4")
    assert out == "ok:completed", out
    ctx = next(c for c in req2.scopes if c.mutation.scope_id == OPS_SCOPE)
    assert w.witness.head(HeadKey(w.deployment, OPS_SCOPE))[1] == ctx.head(
        "ready", ctx.intended.mutation_nonce)  # fmt: skip
    assert w.released(other_conn, OPS_SCOPE)
    assert _epoch(other_conn) > e1
    rec = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert rec is not None and rec.kept == (OPS_SCOPE,)


def test_a_conflict_at_the_kept_scopes_pending_write_is_finished_by_a_later_rb7(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 5, P3 (passed; kept as a regression): another writer moves the kept scope's
    head after the deny, so its pending write meets a stale ETag. The first RB7 stops with the
    scope unreleased, and a later RB7 (whose kept context is built over the moved head) finishes;
    never a wedge."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    conn, dm, _ = _start(w, connect_writer)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    key = HeadKey(w.deployment, OPS_SCOPE)
    head = w.witness.head(key)[1]
    w.witness.put(replace(head, revision=head.revision + 5, mutation_nonce="intruder"))
    out = _code(dm.run)
    conn.close()
    assert out in ("ok:conflict", "revision_conflict", "mirror_mismatch") or out.startswith(
        "ok:"
    ), out
    assert not w.released(other_conn, OPS_SCOPE)
    st = scope_state(other_conn, OPS_SCOPE)
    out2, _ = _second_rb7(w, connect_writer, dm)
    assert out2 in ("ok:completed", "revision_conflict"), (out, st, out2)
    if out2 != "ok:completed":
        pytest.fail(f"WEDGE? first={out} state={st} second={out2}")


def test_an_old_epoch_g4_context_is_refused_after_the_rebaseline(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 5, P5 (passed; kept as a regression): after RB7 advanced the controller
    scope's epoch, a G4 positive operation under the pre-loss epoch is ``policy_epoch_changed``."""
    from engine.execution import ExecutionRefusal, register_job
    from tests.support.current_control import RECORDS
    from tests.support.execution import context, plan

    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    e0 = _epoch(other_conn)
    conn, dm, _ = _start(w, connect_writer)
    assert _code(dm.run) == "ok:completed"
    conn.close()
    job = plan(f"late-{w.uid}", scope_id=OPS_SCOPE, ledger_id=f"l2-{w.uid}",
               lease_key=f"k2-{w.uid}")  # fmt: skip
    with pytest.raises(ExecutionRefusal) as refused:
        register_job(control_conn, job, RECORDS, context(OPS_SCOPE, e0))
    control_conn.rollback()
    assert refused.value.code == "policy_epoch_changed"


def test_a_stopped_rb7_with_a_rebaselined_scope_is_not_reopened_by_ordinary_mutations(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 5, P6 (passed; kept as a regression): RB7 stops after the kept scope
    completed (authority lapses at the deployment ready write). Neither an ordinary single-scope
    unblock of the kept scope nor a non-RB7 cross-scope unblock reopens it."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    conn, dm, _ = _start(w, connect_writer)
    while dm.state != "scopes_settled":
        dm.step()
    w.authority.answer = False
    assert _code(dm.step) == "authority_not_current"
    w.authority.answer = True
    conn.close()
    c2 = connect_writer()
    um = Mutation(w.session(c2, OPS_SCOPE), w.controller(), w.context(OPS_SCOPE), w.claim)
    assert _code(um.run) in ("deployment_denied", "revision_conflict", "scope_busy")
    c2.close()
    s3 = w.exclusive(connect_writer())
    plain = w.deployment_request(scopes=tuple(sorted({*w.inventory()})))
    pm = DeploymentMutation(s3, w.controller(), plain, w.claim)
    out = _code(pm.run)
    s3.close()
    assert not out.startswith("ok:completed"), out
    assert not w.released(other_conn, OPS_SCOPE)


def test_scope_definition_bounds_are_typed() -> None:
    """The headroom bound is the definition's own validation (no database needed)."""
    from datetime import UTC

    at = datetime.now(UTC)
    assert ScopeDefinition("s", POLICY_EPOCH_LIMIT, "b", at, False, ("d",)).policy_epoch == (
        POLICY_EPOCH_LIMIT
    )
    with pytest.raises(ControlRefusal) as refused:
        ScopeDefinition("s", POLICY_EPOCH_LIMIT + 1, "b", at, False, ("d",))
    assert refused.value.code == "policy_epoch_no_headroom"
