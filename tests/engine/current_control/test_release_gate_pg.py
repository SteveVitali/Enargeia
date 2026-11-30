"""The release predicate (``ReleaseGate``) and its consumers (AC2, AC1 integration, G5-OPS-10).

Only a completed mutation with no open intent, no global deny, a settled mirror and fresh direct
ready heads of the same revision allows; every read is fresh (no positive cache); the gate runs
inside the consumer's transaction and serializes with protocol transactions; the G4 kernel's
positive operations go through it.
"""

from __future__ import annotations

import secrets
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from engine.current_control import (
    CHUNK_BYTES,
    ControlRefusal,
    FreshRead,
    HeadKey,
    Mutation,
    release_chunks,
)
from engine.execution import CurrentContext, ExecutionRefusal, register_job
from tests.support.current_control import RECORDS, Connection, ControlWorld
from tests.support.execution import plan

pytestmark = pytest.mark.pg


def _complete(world: ControlWorld, conn: Connection, scope: str, *, available: bool) -> None:
    m = Mutation(world.session(conn, scope), world.controller(),
                 world.context(scope, available=available), world.claim)  # fmt: skip
    assert m.run() == "completed"
    m.session.close()


def _available(world: ControlWorld, conn: Connection, scope: str, **changes: object) -> bool:
    gate = world.gate(conn, scope, **changes)
    with conn.transaction():
        return gate.available("t1", world.clock())


@pytest.fixture
def opened(control_world: ControlWorld, control_conn: Connection) -> str:
    scope = control_world.scopes[0]
    assert not _available(control_world, control_conn, scope)  # unblocked never assumed
    _complete(control_world, control_conn, scope, available=True)
    return scope


def test_a_completed_unblock_allows_and_every_call_reads_afresh(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    before = control_world.witness.reads
    assert _available(control_world, control_conn, opened)
    assert _available(control_world, control_conn, opened)
    assert control_world.witness.reads == before + 4  # deployment + scope head, twice
    gate = control_world.gate(control_conn, opened)
    assert gate.available("t1", control_world.clock()) is False  # outside a transaction


def test_revocation_closes_the_next_check(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    _complete(control_world, control_conn, opened, available=False)
    assert not _available(control_world, control_conn, opened)


@pytest.mark.parametrize(
    "change",
    ["open_intent", "global_deny", "barrier", "tenant_suspended", "mirror_pending"],
)
def test_database_denials(
    control_world: ControlWorld, control_conn: Connection, opened: str, change: str
) -> None:
    w = control_world
    if change == "open_intent":
        m = Mutation(w.session(control_conn, opened), w.controller(), w.context(opened), w.claim)
        m.prepare()  # T1 committed: denied before any external write
        control_conn.execute(b"UPDATE g2_contract.control_scope SET control_available=true"
                             b" WHERE scope_id=%s", (opened,))  # fmt: skip
        # only the open intent denies
        control_conn.execute(b"UPDATE j1_contract.control_mirror SET pending=false"
                             b" WHERE scope_id=%s", (opened,))  # fmt: skip
    statements = {
        "global_deny": "UPDATE j1_contract.recovery_incarnation SET blocked=true"
        " WHERE deployment_id=%s",
        "barrier": "UPDATE g2_contract.control_scope SET barrier_installed=true WHERE scope_id=%s",
        "tenant_suspended": "UPDATE g2_contract.tenant SET state='suspended' WHERE tenant_id='t1'"
        " AND %s::text IS NOT NULL",
        "mirror_pending": "UPDATE j1_contract.control_mirror SET pending=true WHERE scope_id=%s",
    }
    if change in statements:
        arg = w.deployment if change == "global_deny" else opened
        control_conn.execute(statements[change].encode(), (arg,))
    assert not _available(w, control_conn, opened)
    control_conn.rollback()


def _fault(world: ControlWorld, kind: str) -> object:
    def fault(key: HeadKey, request_nonce: str) -> FreshRead | None:
        etag, head = world.witness.head(key)
        now = world.clock()
        read = FreshRead(request_nonce, secrets.token_hex(4), True, True, "controller:fixture",
                         now, now, etag, head)  # fmt: skip
        if kind == "stale":
            return replace(read, read_at=now - timedelta(seconds=3),
                           received_at=now - timedelta(seconds=3))  # fmt: skip
        if kind == "future":
            return replace(read, read_at=now + timedelta(seconds=1),
                           received_at=now + timedelta(seconds=1))  # fmt: skip
        if kind == "identity":
            return replace(read, controller_identity="controller:other")
        if kind == "cached":
            return replace(read, direct_uncached=False)
        if kind == "unauthenticated":
            return replace(read, authenticated_transport=False)
        if kind == "missing":
            return None
        if kind == "raises":
            raise TimeoutError("witness read timed out")
        raise AssertionError(kind)

    return fault


@pytest.mark.parametrize(
    "kind", ["stale", "future", "identity", "cached", "unauthenticated", "missing", "raises"]
)
def test_witness_read_faults_deny(
    control_world: ControlWorld, control_conn: Connection, opened: str, kind: str
) -> None:
    control_world.witness.read_fault = _fault(control_world, kind)  # type: ignore[assignment]
    assert not _available(control_world, control_conn, opened)


def test_wrong_request_nonce_reused_response_and_moved_head_deny(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    w = control_world
    fixed = {}

    def replay(key: HeadKey, request_nonce: str) -> FreshRead:
        etag, head = w.witness.head(key)
        return fixed.setdefault(key, FreshRead("n", "same", True, True, "controller:fixture",
                                               w.clock(), w.clock(), etag, head))  # fmt: skip

    w.witness.read_fault = replay  # echoes a request nonce that is not the gate's
    assert not _available(w, control_conn, opened)

    def same_response(key: HeadKey, request_nonce: str) -> FreshRead:
        etag, head = w.witness.head(key)
        return FreshRead(request_nonce, f"resp-{key.scope_id}", True, True, "controller:fixture",
                         w.clock(), w.clock(), etag, head)  # fmt: skip

    w.witness.read_fault = same_response  # a valid read, but its response nonce is reused
    gate = w.gate(control_conn, opened)
    with control_conn.transaction():
        assert gate.available("t1", w.clock())
        assert not gate.available("t1", w.clock())
    w.witness.read_fault = None
    key = HeadKey(w.deployment, opened)
    etag, head = w.witness.head(key)
    w.witness.heads[key] = (etag, replace(head, revision=head.revision + 1))  # not the mirror
    assert not _available(w, control_conn, opened)
    w.witness.heads[key] = (etag, head)
    assert _available(w, control_conn, opened)
    assert not _available(w, control_conn, opened, clock_uncertainty=timedelta(seconds=3))


def test_caller_time_far_from_the_witness_clock_denies(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    gate = control_world.gate(control_conn, opened)
    with control_conn.transaction():
        assert not gate.available("t1", control_world.clock() + timedelta(seconds=5))


def test_the_gate_serializes_with_protocol_transactions(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection, opened: str
) -> None:
    """A release holding its scope row lock blocks the next T1 until it ends."""
    w = control_world
    gate = w.gate(control_conn, opened)
    with control_conn.transaction():
        assert gate.available("t1", w.clock())
        other_conn.execute(b"SET lock_timeout = '300ms'")
        other_conn.commit()
        m = Mutation(w.session(other_conn, opened), w.controller(), w.context(opened), w.claim)
        with pytest.raises(ControlRefusal, match="prepare_not_committed") as refused:
            m.prepare()  # T1 waited on the release's row lock and gave up; nothing committed
        assert isinstance(refused.value.__cause__, psycopg.errors.LockNotAvailable)
    other_conn.rollback()
    assert m.state == "new"


def test_every_chunk_rechecks_and_a_revocation_stops_the_next(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    answers = iter([True, True, False])
    sent = []
    with pytest.raises(ControlRefusal, match="release_denied"):
        for chunk in release_chunks([b"x" * (2 * CHUNK_BYTES + 5)], lambda: next(answers)):
            sent.append(len(chunk))
    assert sent == [CHUNK_BYTES, CHUNK_BYTES]  # handed-off bytes are not recalled
    with pytest.raises(ControlRefusal, match="invalid_chunk"):
        list(release_chunks([b"x"], lambda: True, chunk_bytes=CHUNK_BYTES + 1))
    with pytest.raises(ControlRefusal, match="release_denied"):
        list(release_chunks([b"x"], lambda: "yes"))  # type: ignore[arg-type,return-value]


def test_the_g4_kernel_admits_work_only_through_the_real_gate(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    """The FUND06 kernel and the G5 controller together: positive G4 operations need it."""
    w = control_world
    gate = w.gate(control_conn, opened)
    job = plan(f"job-{w.uid}", scope_id=opened, lease_key=f"l-{w.uid}")
    registration = register_job(control_conn, job, RECORDS, CurrentContext(gate, opened, 0, "t1"))
    assert registration.job_id == job.job_id
    control_conn.commit()
    _complete(w, control_conn, opened, available=False)  # revoke
    second = plan(f"job2-{w.uid}", scope_id=opened, lease_key=f"l2-{w.uid}")
    with pytest.raises(ExecutionRefusal, match="control_unavailable"):
        register_job(control_conn, second, RECORDS, CurrentContext(gate, opened, 0, "t1"))


def test_a_faithful_fault_read_allows(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    """Control for the fault cases: the same builder without a fault allows."""
    w = control_world

    def faithful(key: HeadKey, request_nonce: str) -> FreshRead:
        etag, head = w.witness.head(key)
        return FreshRead(request_nonce, secrets.token_hex(4), True, True, "controller:fixture",
                         w.clock(), w.clock(), etag, head)  # fmt: skip

    w.witness.read_fault = faithful
    assert _available(w, control_conn, opened)


def test_the_gate_denies_instead_of_waiting_behind_recovery(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection, opened: str
) -> None:
    from engine.current_control import ControlSession

    recovery = ControlSession(other_conn, control_world.deployment, exclusive=True).open()
    assert not _available(control_world, control_conn, opened)
    recovery.close()
    assert _available(control_world, control_conn, opened)


def test_the_kernel_refuses_a_gate_bound_to_another_connection_or_scope(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection, opened: str
) -> None:
    """A connection-bound gate answers only for its own transaction and scope: the kernel asks
    ``engine.control.serves`` before it trusts the answer (ADR-112)."""
    w = control_world
    elsewhere = w.gate(other_conn, opened)
    job = plan(f"job-{w.uid}", scope_id=opened, lease_key=f"l-{w.uid}")
    with pytest.raises(ExecutionRefusal, match="another connection"):
        register_job(control_conn, job, RECORDS, CurrentContext(elsewhere, opened, 0, "t1"))
    control_conn.rollback()
    other_scope = w.gate(control_conn, "ops")
    with pytest.raises(ExecutionRefusal, match="another connection"):
        register_job(control_conn, job, RECORDS, CurrentContext(other_scope, opened, 0, "t1"))
    control_conn.rollback()
    own = w.gate(control_conn, opened)
    # The kernel passes the database clock: keep the gate's clock within its 1 s uncertainty
    # however long the fixtures above took on a loaded host.
    w.clock.now = datetime.now(UTC)
    assert register_job(control_conn, job, RECORDS, CurrentContext(own, opened, 0, "t1")).job_id


def test_serves_fails_closed_on_a_bound_witness_that_misanswers() -> None:
    from engine.control import CONTROL_UNAVAILABLE, serves

    class Raising:
        def available(self, tenant_id: str, now: object) -> bool:
            return True

        def bound_to(self, connection: object, scope_id: str) -> bool:
            raise RuntimeError("binding unknown")

    class Truthy(Raising):
        def bound_to(self, connection: object, scope_id: str) -> bool:
            return "yes"  # type: ignore[return-value]

    assert serves(CONTROL_UNAVAILABLE, object(), "s") is True
    assert serves(Raising(), object(), "s") is False
    assert serves(Truthy(), object(), "s") is False


def test_serves_refuses_unbound_witnesses_and_raising_lookups() -> None:
    """Only the unavailable sentinel itself (by identity) is served unbound: an unbound witness
    answering ``True``, an equal copy of the sentinel and a raising ``bound_to`` lookup are each
    refused, never trusted for another connection (ADR-113 §8)."""
    import copy

    from engine.control import CONTROL_UNAVAILABLE, serves

    class Unbound:
        def available(self, tenant_id: str, now: object) -> bool:
            return True

    class RaisingLookup(Unbound):
        @property
        def bound_to(self) -> object:
            raise RuntimeError("binding lookup failed")

    lookalike = copy.copy(CONTROL_UNAVAILABLE)
    assert lookalike == CONTROL_UNAVAILABLE and lookalike is not CONTROL_UNAVAILABLE
    assert serves(Unbound(), object(), "s") is False
    assert serves(lookalike, object(), "s") is False
    assert serves(RaisingLookup(), object(), "s") is False
    assert serves(CONTROL_UNAVAILABLE, object(), "s") is True


@pytest.mark.parametrize("which", ["deployment", "scope"])
@pytest.mark.parametrize("change", ["pending", "blocked", "expired", "retention_expired"])
def test_each_head_must_be_ready_and_unexpired(
    control_world: ControlWorld, control_conn: Connection, opened: str, which: str, change: str
) -> None:
    """The deployment head and the scope head each deny unless ``ready`` and unexpired (the ETag
    and the scope mirror are left matching, so only the phase or expiry decides)."""
    w = control_world
    key = HeadKey(w.deployment, opened)
    if which == "deployment":
        key = HeadKey.deployment(w.deployment)
    etag, head = w.witness.head(key)
    past = w.clock() - timedelta(seconds=1)
    changed = {
        "pending": replace(head, phase="pending"),
        "blocked": replace(head, phase="blocked"),
        "expired": replace(head, valid_until=past),
        "retention_expired": replace(head, retention_until=past),
    }[change]
    w.witness.heads[key] = (etag, changed)
    assert not _available(w, control_conn, opened)
    w.witness.heads[key] = (etag, head)
    assert _available(w, control_conn, opened)


@pytest.mark.parametrize("change", ["etag", "revision"])
def test_the_deployment_head_must_be_the_recorded_revision_and_etag(
    control_world: ControlWorld, control_conn: Connection, opened: str, change: str
) -> None:
    """A ready deployment head that is not the one ``recovery_incarnation`` records (another
    ETag, or another revision behind the same ETag) denies (ADR-113 §6)."""
    w = control_world
    key = HeadKey.deployment(w.deployment)
    etag, head = w.witness.head(key)
    if change == "etag":
        w.witness.heads[key] = ("etag-not-recorded", head)
    else:
        w.witness.heads[key] = (etag, replace(head, revision=head.revision + 1))
    assert not _available(w, control_conn, opened)
    w.witness.heads[key] = (etag, head)
    assert _available(w, control_conn, opened)
    control_conn.execute(b"UPDATE j1_contract.recovery_incarnation SET revision=revision+1"
                         b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
    assert not _available(w, control_conn, opened)
    control_conn.rollback()


def test_a_response_nonce_is_single_use_across_gates_on_one_connection(
    control_world: ControlWorld, control_conn: Connection, opened: str
) -> None:
    """Two gates in one transaction share one nonce book: a replayed response accepted by the
    first is refused by the second (ADR-113 §6)."""
    w = control_world

    def same_response(key: HeadKey, request_nonce: str) -> FreshRead:
        etag, head = w.witness.head(key)
        return FreshRead(request_nonce, f"replayed-{key.scope_id}", True, True,
                         "controller:fixture", w.clock(), w.clock(), etag, head)  # fmt: skip

    w.witness.read_fault = same_response
    first, second = w.gate(control_conn, opened), w.gate(control_conn, opened)
    with control_conn.transaction():
        assert first.available("t1", w.clock())
        assert not second.available("t1", w.clock())


def test_a_stream_releases_its_locks_between_chunks_so_a_revocation_lands_mid_stream(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection, opened: str
) -> None:
    """``chunk_gate`` holds no lock past each decision: during one release transaction, T1 of a
    revocation commits between two chunks (it would time out behind ``available``'s locks) and
    the next chunk is denied; the chunk already handed off is not recalled (ADR-113 §6)."""
    w = control_world
    gate = w.gate(control_conn, opened)
    sent: list[bytes] = []
    other_conn.execute(b"SET lock_timeout = '1s'")
    other_conn.commit()
    revoke = Mutation(w.session(other_conn, opened), w.controller(),
                      w.context(opened, operation="revoke", available=False), w.claim)  # fmt: skip
    with control_conn.transaction(), pytest.raises(ControlRefusal, match="release_denied"):
        for chunk in release_chunks([b"x" * (3 * CHUNK_BYTES)], gate.chunk_gate("t1")):
            sent.append(chunk)
            if len(sent) == 1:
                assert revoke.prepare() == "DB_prepare_denied"  # not blocked by the stream
    assert sent == [b"x" * CHUNK_BYTES]
    assert gate.chunk_gate("t1")() is False  # outside the caller's transaction: denied
