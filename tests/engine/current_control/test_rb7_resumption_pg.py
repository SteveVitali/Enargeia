"""A later RB7 always finishes what an aborted one started, and lost context is always fenced
(ADR-117 §§1-3, the round-3 review and audit of D-OPS01-11).

* After a lost session at any RB7 step (some, all or none of the old scopes retired; a new scope
  admitted, or its first create dropped or delayed) a new recovery fence and a later RB7 complete:
  its retired scopes cover the inventory and may name the scopes the aborted RB7 retired; a
  headless admitted scope is fenced by a create-if-absent blocked head, so a late create never
  lands. No scope is released in between, and only the later RB7's new scopes are released.
* A recovery fence whose head could not be read records a lost-context marker: the incarnation is
  fenced (no plain cross-scope mutation lifts it) and RB7 binds to the marker exactly.
* A retirement whose commit acknowledgement was lost is still reported; each retirement and fence
  attempt records its own evidence; the finalize rechecks every retired head and locks every row
  in one order; tampering behind the protocol is refused.

Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    CasResult,
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    fence_abandoned,
    fence_recorded,
    global_deny,
    lost_context_fence,
    readmission_record,
    recovery_fenced,
    retired_sql,
    scope_retired,
)
from tests.support.current_control import INCARNATION, OPS_SCOPE, ControlWorld, row

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"


@pytest.fixture
def world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "a", "b", "c")


def _deployment(w: ControlWorld, conn: Connection) -> Any:
    return row(conn, "SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
               " WHERE deployment_id=%s", w.deployment)  # fmt: skip


def _rb7(w: ControlWorld, conn: Connection, *, fence: str | None = None,
         **changes: Any) -> DeploymentMutation:  # fmt: skip
    session = w.exclusive(conn)
    if fence is None:
        fence = global_deny(session, w.controller())
        assert fence is not None
    changes.setdefault("next_incarnation", NEW)
    request = w.deployment_request(operation=RB7, **changes)
    return DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)


def _code(run: Callable[[], Any]) -> str:
    try:
        return f"ok:{run()}"
    except ControlRefusal as refusal:
        return refusal.code


def _released(w: ControlWorld, conn: Connection, ids: tuple[str, ...]) -> list[str]:
    return [s for s in ids if w.released(conn, s)]


def _retired_on_old(w: ControlWorld, conn: Connection) -> tuple[str, ...]:
    """The scopes an aborted RB7 already retired on the active incarnation."""
    found = conn.execute(
        ("SELECT scope_id FROM j1_contract.control_mirror m WHERE deployment_id=%s"
         f" AND incarnation=%s AND {retired_sql('m.scope_id')}").encode(),
        (w.deployment, INCARNATION),
    ).fetchall()  # fmt: skip
    conn.rollback()
    return tuple(r[0] for r in found)


def _open_intent_scopes(conn: Connection, ids: tuple[str, ...]) -> list[str]:
    found = conn.execute(
        b"SELECT scope_id FROM j1_contract.control_intent WHERE scope_id = ANY(%s)"
        b" AND phase NOT IN ('completed','blocked')",
        (list(ids),),
    ).fetchall()
    conn.rollback()
    return [r[0] for r in found]


def _finish_with_a_later_rb7(
    w: ControlWorld, connect_writer: Callable[[], Connection], other: Connection,
    aborted: tuple[str, ...], incarnation: str = NEW,
) -> DeploymentMutation:  # fmt: skip
    """Fence again, fence every abandoned intent, then an RB7 retiring the inventory and the
    scopes the aborted RB7 retired, into ``incarnation``."""
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    for scope in _open_intent_scopes(other, (*w.inventory(), *aborted)):
        assert fence_abandoned(session, w.controller(), scope) == "blocked"
    retired = tuple(sorted({*w.inventory(), *_retired_on_old(w, other)} - {OPS_SCOPE}))
    fresh = tuple(sorted(f"{s}.again" for s in retired))  # never an ID the aborted RB7 used
    request = w.deployment_request(next_incarnation=incarnation, operation=RB7, retired=retired,
                                   scopes=fresh)  # fmt: skip
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert dm.run() == "completed"
    session.close()
    return dm


def _stop(stage: str, dm: DeploymentMutation, w: ControlWorld) -> None:
    """Drive the first RB7 to ``stage`` (its session is lost right after)."""
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    retired = dm.request.retired
    if stage == "after_pending":
        return
    for scope in retired[: 1 if stage == "one_retired" else len(retired)]:
        dm.require_direct_pending(dm._nonces)
        assert dm._retire(scope) == "retired"
    if stage in ("one_retired", "all_retired"):
        return
    context, definition = dm.request.scopes[0], dm.request.definitions[0]
    admission = Mutation(dm.session, dm.controller, context, w.claim, hold=dm, admit=definition)
    if stage == "one_admitted":
        assert admission.run() == "completed"
        return
    getattr(w.witness, {"create_dropped": "drop_next", "create_delayed": "delay_next"}[stage])()
    assert admission.run() == "pending_unknown"


# --- MAJOR 1/2: a later RB7 finishes from any partial state ---------------------------------------


@pytest.mark.parametrize(
    "stage",
    ["after_pending", "one_retired", "all_retired", "one_admitted", "create_dropped",
     "create_delayed"],
)  # fmt: skip
def test_a_later_rb7_finishes_whatever_an_aborted_one_retired_or_admitted(
    stage: str,
    world: ControlWorld,
    connect_writer: Callable[[], Connection],
    other_conn: Connection,
) -> None:
    w = world
    first = _rb7(w, connect_writer())
    _stop(stage, first, w)
    first.session.close()  # the session is lost
    if stage == "create_delayed":
        w.witness.land_delayed()  # lands before anyone fences it: a pending head, never ready
    touched = (*w.scopes, *first.request.scope_ids)
    assert _deployment(w, other_conn) == (INCARNATION, True)
    assert _released(w, other_conn, touched) == []
    aborted = first.retirement_recorded
    later = _finish_with_a_later_rb7(w, connect_writer, other_conn, aborted)
    assert _deployment(w, other_conn) == (NEW, False)
    assert _released(w, other_conn, touched) == []  # nothing old or of the aborted RB7
    assert _released(w, other_conn, later.request.scope_ids) == list(later.request.scope_ids)
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None and record.retired == later.request.retired
    assert record.admitted == later.request.scope_ids


def test_after_every_old_scope_is_retired_only_rb7_moves_and_it_completes(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """P08: the inventory is empty after the last retirement. Plain mutations stay refused; an
    RB7 naming the retired scopes completes (it used to need a non-empty inventory)."""
    w = world
    first = _rb7(w, connect_writer())
    _stop("all_retired", first, w)
    first.session.close()
    assert w.inventory() == ()
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    unblock = w.deployment_request(scopes=())
    assert _code(DeploymentMutation(session, w.controller(), unblock, w.claim).run) == (
        "context_invalid"
    )  # no scope to unblock; and a fenced incarnation refuses anyway
    nothing = w.deployment_request(next_incarnation=NEW, operation=RB7, retired=(),
                                   scopes=(f"fresh-{w.uid}",))  # fmt: skip
    assert _code(DeploymentMutation(session, w.controller(), nothing, w.claim,
                                    recovery_fence=fence).deny) == "context_invalid"  # fmt: skip
    again = w.deployment_request(next_incarnation=NEW, operation=RB7, retired=w.scopes,
                                 scopes=(f"fresh-{w.uid}",))  # fmt: skip
    dm = DeploymentMutation(session, w.controller(), again, w.claim, recovery_fence=fence)
    assert dm.run() == "completed"
    session.close()
    assert dm.retirement_recorded == tuple(sorted(w.scopes))  # each re-fenced by this RB7
    assert _released(w, other_conn, w.scopes) == []
    assert w.released(other_conn, f"fresh-{w.uid}")


def test_rb7_may_name_only_inventory_or_scopes_already_retired_on_the_old_incarnation(
    world: ControlWorld, control_conn: Connection, connect_writer: Callable[[], Connection],
    other_conn: Connection,
) -> None:  # fmt: skip
    w = world
    elsewhere = ControlWorld(connect_writer(), "z")
    stray = _rb7(w, control_conn, retired=(*w.scopes, elsewhere.scopes[0]))
    assert _code(stray.deny) == "coverage_incomplete"  # another deployment's scope
    stray.session.close()
    short = _rb7(w, control_conn, retired=w.scopes[1:])
    assert _code(short.deny) == "coverage_incomplete"  # the inventory is not covered
    short.session.close()
    assert _deployment(w, other_conn) == (INCARNATION, True)


def test_a_dropped_first_create_is_fenced_so_a_late_create_never_lands(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """P09: an admitted scope whose create was delayed past the lost session has no head. The
    new lock owner fences it by a create-if-absent blocked head (a negative read proves
    nothing); the late create then answers 412 and never lands."""
    w = world
    first = _rb7(w, connect_writer())
    _stop("create_delayed", first, w)
    first.session.close()
    n1 = first.request.scope_ids[0]
    key = HeadKey(w.deployment, n1)
    assert key not in w.witness.heads
    session = w.exclusive(connect_writer())
    assert global_deny(session, w.controller()) is not None
    assert fence_abandoned(session, w.controller(), n1) == "blocked"
    blocked = w.witness.head(key)
    assert (blocked[1].phase, blocked[1].revision) == ("blocked", 1)
    assert row(other_conn, "SELECT witness_revision, mutation_nonce, pending FROM"
               " j1_contract.control_mirror WHERE scope_id=%s", n1) == (
        1, blocked[1].mutation_nonce, True)  # fmt: skip
    w.witness.land_delayed()  # the lost session's create arrives: 412, nothing changes
    assert w.witness.head(key) == blocked
    session.close()
    assert not w.released(other_conn, n1)


def test_fencing_a_headless_scope_reads_a_create_that_landed_first(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The fencing create answers 412 when the lost create landed unseen: that head is read and
    fenced; when the head cannot be read either, the fence stays unknown."""
    w = world
    first = _rb7(w, connect_writer())
    _stop("create_dropped", first, w)
    first.session.close()
    n1 = first.request.scope_ids[0]
    key = HeadKey(w.deployment, n1)
    session = w.exclusive(connect_writer())
    assert global_deny(session, w.controller()) is not None
    context = first.request.scopes[0]
    pending = context.head("pending", context.intended.mutation_nonce)
    w.witness.put(pending)  # it landed, but the first read fails: the fence's create gets 412
    reads: list[int] = []
    original = w.witness.read

    def read(k: HeadKey, nonce: str) -> Any:
        if k == key and not reads:
            reads.append(1)
            return None
        return original(k, nonce)

    w.witness.read = read  # type: ignore[method-assign]
    assert fence_abandoned(session, w.controller(), n1) == "blocked"
    head = w.witness.head(key)[1]
    assert (head.phase, head.revision) == ("blocked", pending.revision + 1)
    w.witness.read = lambda k, nonce: None  # type: ignore[method-assign]
    assert fence_abandoned(session, w.controller(), n1) == "none"  # already fenced
    session.close()


def test_a_lost_retirement_acknowledgement_still_reports_the_retired_scope(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """P10: the retirement evidence committed but its acknowledgement was lost: the scope is
    retired for good, so the outcome names it (it was omitted)."""
    w = world
    dm = _rb7(w, connect_writer())
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    record = dm._record_retirement

    def lost(scope: str, blocked: Any) -> None:
        record(scope, blocked)
        raise psycopg.OperationalError("commit acknowledgement lost (injected)")

    dm._record_retirement = lost  # type: ignore[method-assign]
    first = dm.request.retired[0]
    dm.step()
    dm.session.close()
    assert scope_retired(other_conn, first)
    other_conn.rollback()
    assert first in dm.retirement_recorded


def test_a_retirement_whose_commit_rolled_back_is_not_reported(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = world
    dm = _rb7(w, connect_writer())
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]

    def failed(scope: str, blocked: Any) -> None:
        raise psycopg.OperationalError("the transaction rolled back (injected)")

    dm._record_retirement = failed  # type: ignore[method-assign]
    writes = len(w.witness.writes)
    assert dm.step() == "retire_unknown"
    dm.session.close()
    assert dm.retirement_recorded == () and len(w.witness.writes) == writes
    assert not scope_retired(other_conn, dm.request.retired[0])
    other_conn.rollback()


# --- MAJOR 3: lost context is fenced even when the head cannot be read ---------------------------


def test_an_unreadable_head_records_a_lost_context_marker_only_rb7_lifts(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(connect_writer())
    w.witness.read_fault = lambda key, nonce: None
    assert global_deny(session, w.controller()) is None
    w.witness.read_fault = None
    assert w.witness.writes == []  # nothing written: the head was never read
    assert recovery_fenced(other_conn, w.deployment, INCARNATION)
    other_conn.rollback()
    for operation, available in (("unblock", True), ("restrict", False)):
        plain = w.deployment_request(operation=operation, available=available)
        assert _code(DeploymentMutation(session, w.controller(), plain, w.claim).run) == (
            "recovery_fenced"
        )
    session.close()
    assert _released(w, other_conn, w.scopes) == []
    etag = w.witness.head(HeadKey.deployment(w.deployment))[0]
    marker = lost_context_fence(other_conn, w.deployment, etag)
    other_conn.rollback()
    assert marker is not None
    assert fence_recorded(other_conn, w.deployment, INCARNATION, marker)
    other_conn.rollback()
    wrong = _rb7(w, connect_writer(), fence="not-the-marker")
    assert _code(wrong.deny) == "fence_differs"
    wrong.session.close()
    dm = _rb7(w, connect_writer(), fence=marker)
    assert dm.run() == "completed"
    dm.session.close()
    assert _deployment(w, other_conn) == (NEW, False)
    assert _released(w, other_conn, w.scopes) == []
    assert _released(w, other_conn, dm.request.scope_ids) == list(dm.request.scope_ids)


def test_a_marker_binds_only_the_recorded_head_it_was_taken_over(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """A late write that moved the direct head after the marker: the marker no longer binds it
    (RB7 refuses), and a readable fence is the way on."""
    w = world
    session = w.exclusive(connect_writer())
    w.witness.read_fault = lambda key, nonce: None
    assert global_deny(session, w.controller()) is None
    w.witness.read_fault = None
    session.close()
    key = HeadKey.deployment(w.deployment)
    etag, head = w.witness.head(key)
    marker = lost_context_fence(other_conn, w.deployment, etag)
    other_conn.rollback()
    assert marker is not None
    moved = replace(head, mutation_nonce="late", revision=head.revision + 1)
    assert w.witness.writer().compare_and_set(key, etag, moved).state == "written"
    assert lost_context_fence(other_conn, w.deployment, w.witness.head(key)[0]) is None
    other_conn.rollback()
    late = _rb7(w, connect_writer(), fence=marker)
    assert _code(late.deny) in ("revision_conflict", "fence_differs")
    late.session.close()
    assert _deployment(w, other_conn) == (INCARNATION, True)


def test_a_second_fence_attempt_records_its_own_evidence_before_writing(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The head moved between the fence's read and its write (412): the next attempt records
    its own evidence first, so RB7 can bind to the fence actually written."""
    w = world
    key = HeadKey.deployment(w.deployment)
    original = w.witness.cas
    moved: list[int] = []

    def racing(k: HeadKey, expected: str, envelope: Any) -> CasResult:
        if k == key and not moved:
            moved.append(1)
            head = w.witness.head(key)[1]
            w.witness.heads[key] = ("raced", replace(head, mutation_nonce="raced"))
        return original(k, expected, envelope)

    w.witness.cas = racing  # type: ignore[method-assign,assignment]
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    w.witness.cas = original  # type: ignore[method-assign]
    assert fence is not None and moved == [1]
    assert w.witness.head(key)[1].mutation_nonce == fence
    assert fence_recorded(other_conn, w.deployment, INCARNATION, fence)
    other_conn.rollback()
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert dm.run() == "completed"
    session.close()


# --- retirement attempts, rechecks and the finalize -----------------------------------------------


def test_a_retirement_retries_a_412_with_its_own_evidence(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = world
    dm = _rb7(w, connect_writer())
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    first = dm.request.retired[0]
    key = HeadKey(w.deployment, first)
    original = w.witness.cas
    raced: list[int] = []

    def racing(k: HeadKey, expected: str, envelope: Any) -> CasResult:
        if k == key and not raced:
            raced.append(1)
            head = w.witness.head(key)[1]
            w.witness.heads[key] = ("raced", head)  # same head, another ETag: a 412
        return original(k, expected, envelope)

    w.witness.cas = racing  # type: ignore[method-assign,assignment]
    assert dm.run() == "completed"
    w.witness.cas = original  # type: ignore[method-assign]
    dm.session.close()
    assert raced == [1]
    assert row(other_conn, "SELECT count(*) FROM j1_contract.document WHERE"
               " starts_with(document_id, 'retired-scope:') AND body->>'scope_id'=%s",
               first) == 2  # fmt: skip


@pytest.mark.parametrize("tamper", ["open_intent", "foreign_mirror"])
def test_a_retirement_rechecks_the_scope_under_its_row_lock(
    tamper: str, world: ControlWorld, connect_writer: Callable[[], Connection],
    other_conn: Connection, pg_cluster: Any, control_db: Any,
) -> None:  # fmt: skip
    """Defence in depth behind the global deny: an intent opened, or a mirror moved to another
    deployment, behind the protocol's back refuses the retirement before anything is written."""
    w = world
    dm = _rb7(w, connect_writer())
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    first = dm.request.retired[0]
    with pg_cluster.role_conn(control_db.name, None) as admin:
        if tamper == "open_intent":
            body = json.dumps({"phase": "prepared", "scope_id": first, "mutation_id": "forged",
                               "fingerprint": "0" * 64})  # fmt: skip
            admin.execute(
                b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
                b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id,"
                b" created_at) SELECT %s, record_type, schema_uri, %s::jsonb, repeat('a', 64),"
                b" NULL, 'vr-policy', 'vr-retention', now() FROM j1_contract.schema_catalog"
                b" WHERE record_type = 'G5.ControlMutation'",
                (f"forged-{w.uid}", body),
            )
            admin.execute(
                b"INSERT INTO j1_contract.control_intent (scope_id, mutation_id, fingerprint,"
                b" prepare_generation, evidence_id, phase) VALUES (%s, 'forged', %s, 99, %s,"
                b" 'DB_prepare_denied')",
                (first, "0" * 64, f"forged-{w.uid}"),
            )
        else:
            other = ControlWorld(admin, "y")
            admin.execute(b"UPDATE j1_contract.control_mirror SET deployment_id=%s"
                          b" WHERE scope_id=%s", (other.deployment, first))  # fmt: skip
        admin.commit()
    writes = len(w.witness.writes)
    expected = {"open_intent": "open_intent", "foreign_mirror": "coverage_mismatch"}[tamper]
    assert _code(dm.step) == expected
    dm.session.close()
    assert len(w.witness.writes) == writes
    assert not scope_retired(other_conn, first)
    other_conn.rollback()


def test_the_retired_head_advances_past_the_mirrored_revision(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The head revision is bound on the retirement path: each blocked head is one above the head
    it fences, and a blocked head that would not advance the mirror is refused."""
    w = world
    before = {s: w.witness.head(HeadKey(w.deployment, s))[1].revision for s in w.scopes}
    dm = _rb7(w, connect_writer())
    assert dm.run() == "completed"
    dm.session.close()
    for scope in w.scopes:
        head = w.witness.head(HeadKey(w.deployment, scope))[1]
        assert (head.phase, head.revision) == ("blocked", before[scope] + 1)
    again = ControlWorld(connect_writer(), "r")
    stale = _rb7(again, connect_writer())
    assert [stale.step(), stale.step()] == ["denied", "deployment_pending"]
    scope = stale.request.retired[0]
    head = again.witness.head(HeadKey(again.deployment, scope))[1]
    flat = replace(head, phase="blocked", mutation_nonce="flat", revision=head.revision)
    assert _code(lambda: stale._record_retirement(scope, flat)) == "revision_conflict"
    stale.session.close()


def test_write_ready_refuses_unless_every_old_scope_was_retired(
    world: ControlWorld, connect_writer: Callable[[], Connection]
) -> None:
    """The coverage check names a missing retirement even for a scope outside the inventory (one
    an aborted RB7 already retired, which this RB7 must re-fence): a state-machine bug can never
    reopen with it unfenced by this RB7."""
    w = world
    first = _rb7(w, connect_writer())
    _stop("all_retired", first, w)
    first.session.close()
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    again = w.deployment_request(next_incarnation=NEW, operation=RB7, retired=w.scopes,
                                 scopes=(f"fresh-{w.uid}",))  # fmt: skip
    dm = DeploymentMutation(session, w.controller(), again, w.claim, recovery_fence=fence)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    context, definition = again.scopes[0], again.definitions[0]
    admitted = Mutation(session, w.controller(), context, w.claim, hold=dm, admit=definition)
    assert admitted.run() == "completed"
    dm.scope_mutations[context.mutation.scope_id] = admitted
    dm.state = "scopes_settled"  # forced past every re-fencing
    assert _code(dm.write_ready) == "coverage_mismatch"
    session.close()


def test_the_finalize_needs_every_retired_head_readable(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = world
    dm = _rb7(w, connect_writer())
    while dm.state != "deployment_ready":
        dm.step()
    retired = HeadKey(w.deployment, dm.request.retired[-1])
    w.witness.read_fault = lambda key, nonce: None if key == retired else _read(w, key, nonce)
    assert _code(dm.step) == "witness_unavailable"
    w.witness.read_fault = None
    assert _deployment(w, other_conn) == (INCARNATION, True)
    assert dm.step() == "completed"
    dm.session.close()


def _read(w: ControlWorld, key: HeadKey, nonce: str) -> Any:
    fault, w.witness.read_fault = w.witness.read_fault, None
    try:
        return w.witness.read(key, nonce)
    finally:
        w.witness.read_fault = fault


class _Recording:
    """A connection proxy recording the rows a finalize locks, in order."""

    def __init__(self, conn: Connection, seen: list[str]) -> None:
        self._conn, self._seen = conn, seen

    def execute(self, query: Any, params: Any = None) -> Any:
        text = bytes(query).decode() if isinstance(query, bytes | bytearray) else str(query)
        if "FOR UPDATE" in text and "g2_contract.control_scope" in text:
            self._seen.append(params[0])
        elif "FOR UPDATE" in text and "recovery_incarnation" in text:
            self._seen.append("@deployment")
        return self._conn.execute(query, params)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)


def test_the_rb7_finalize_locks_retired_and_admitted_rows_in_one_order(
    control_conn: Connection,
) -> None:
    w = ControlWorld(control_conn, "a", "B", "c")
    dm = _rb7(w, control_conn, scopes=("A.new", "b.new", "d.new"))
    while dm.state != "deployment_ready":
        dm.step()
    seen: list[str] = []
    original = dm.session.transaction

    @contextmanager
    def recording() -> Iterator[Any]:
        with original() as conn:
            yield _Recording(conn, seen)

    dm.session.transaction = recording  # type: ignore[method-assign]
    assert dm.step() == "completed"
    dm.session.transaction = original  # type: ignore[method-assign]
    dm.session.close()
    every = sorted({*w.scopes, "A.new", "b.new", "d.new"})
    assert seen[: len(every) + 1] == [*every, "@deployment"]


def test_rb7_from_a_fence_whose_denial_was_lifted_behind_its_back_is_refused(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection,
    pg_cluster: Any, control_db: Any,
) -> None:  # fmt: skip
    w = world
    dm = _rb7(w, connect_writer())
    with pg_cluster.role_conn(control_db.name, None) as admin:
        admin.execute(b"UPDATE j1_contract.recovery_incarnation SET blocked=false"
                      b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
        admin.commit()
    assert _code(dm.deny) == "recovery_fence_absent"
    dm.session.close()


# --- the controller's own budget scope ------------------------------------------------------------


def test_rb7_never_retires_the_controllers_own_budget_scope(
    world: ControlWorld, connect_writer: Callable[[], Connection], other_conn: Connection,
    control_conn: Connection,
) -> None:  # fmt: skip
    """The controller's original root budget lives in its own scope and runs every later
    recovery (G5: no fresh budget), so RB7 keeps it: it is not retired, and naming it refuses."""
    w = world
    head = w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1]
    w.witness.put(replace(head, scope_id=OPS_SCOPE, mutation_nonce="n-ops"))
    control_conn.execute(
        b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, %s, 'n-ops', %s, %s, false,"
        b" 0, 0)",
        (OPS_SCOPE, w.deployment, INCARNATION, head.revision, head.snapshot_digest,
         head.coverage_manifest_digest),
    )  # fmt: skip
    control_conn.commit()
    assert OPS_SCOPE in w.inventory()
    # ADR-118 §1 (flagged): a request retiring it keeps nothing (else it is ``scope_reused``).
    named = _rb7(w, connect_writer(), retired=tuple(sorted((*w.scopes, OPS_SCOPE))), kept=())
    assert _code(named.deny) == "controller_scope"
    named.session.close()
    dm = _rb7(w, connect_writer())
    assert OPS_SCOPE not in dm.request.retired
    assert dm.run() == "completed"
    dm.session.close()
    assert not scope_retired(other_conn, OPS_SCOPE)
    other_conn.rollback()
    assert row(other_conn, "SELECT incarnation FROM j1_contract.control_mirror WHERE"
               " scope_id=%s", OPS_SCOPE) == NEW  # fmt: skip
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None and OPS_SCOPE not in (*record.retired, *record.admitted)
    assert record.kept == (OPS_SCOPE,)  # ADR-118 §1: kept and rebaselined
