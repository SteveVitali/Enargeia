"""The kernel write guard of a subtype's phases (ADR-193 §4, ADR-194 §1, ADR-197, ADR-199).

What it is (ADR-197 §1): a fail-closed, in-process detector of kernel-row and kernel-definition
changes made by cooperating subtype owners' code (mistakes, and misuse without deliberate
evasion). It is not a sandbox: a phase is Python code holding the caller's connection and its
privileges. Containment by the database (the phases under a role with no DDL and no kernel-table
DML) needs a role and grants, the operator's F-018 decision (DEFERRALS D-DATA02C-6).

A subtype's ``validate``, ``apply`` and ``then`` phases may not change the kernel's rows of any
scope or tenant, except the records the kernel itself lets a phase write for its own change:

* a sealed logical artifact through ``artifacts.store_artifact``, only in one of the change's
  owning scopes (``phase_write_scope``, forbidden, for any other);
* an acceptance through ``artifacts.accept_artifact``, only after this transaction assigned the
  commits (never on a replay), only of an artifact stored with its exact digest in an owning
  scope and produced for the dispatched validator (ADR-197 §4), and only at that scope's
  assigned commit.

Those calls are counted while a phase runs, per table, through the one counting call
``counter()`` issues once, to ``artifacts`` (the rule of the seals, ADR-194 §2): no module
attribute holds it, and ``active(conn)`` returns only an immutable ``PhaseView``. The guard's
state lives in the closures of this module's registry and of the ``Guard`` handle it yields to
the acceptance.

Around the phases the guard reads one snapshot of every table in ``KERNEL_TABLES``:
PostgreSQL's per-transaction tuple counters (inserts, updates, deletes) and whether this backend
holds a relation lock on it in any mode but ``ROW_LOCK_MODES`` (the modes plain reads, row locks
and DML take, with a SERIALIZABLE read's predicate lock, and the only ones the kernel takes). The
baseline is read once, at the kernel's first statement after dispatch (``start``), before any
validator code runs on the connection;
the only later reading of the counters that replaces it is taken right after the kernel's own
writes (``kernel_wrote``), and only after the snapshot was checked again right before them
(``require_unwritten``). Entering a phase never reads it. With the counters the baseline also
records one fingerprint of the kernel tables' definitions (``kernel_definitions``: their
inheritance children, triggers with their enabled state and functions, rewrite rules, policies,
indexes and catalog rows), which is never read again: the kernel's own writes change no
definition. After every phase that returns, and once more after every deferred trigger was fired
(``settle_deferred``), the snapshot must equal the baseline, except that a ``changes`` table's
inserts may exceed it by exactly the kernel-path inserts counted since, and the fingerprint must
be unchanged. Anything else is ``subtype_kernel_write`` (unavailable):

* an insert, update or delete of an ``all`` table, or an update or delete of a ``changes`` table;
* an insert into ``artifact_version`` or ``accepted_artifact`` that did not go through the
  kernel's path (an unsealed copy, a row of another scope, an acceptance the kernel did not
  make), in any scope or tenant;
* a TRUNCATE (directly, by CASCADE, or inside a savepoint), which the counters do not see (it
  resets them), and any DDL that locks a kernel table (``CREATE TABLE ... INHERITS``,
  ``CREATE TRIGGER``, ``CREATE INDEX``, ``ALTER TABLE``): its lock is held to the end of the
  transaction unless its savepoint is rolled back, which also undoes it;
* any changed definition of a kernel table, also one that takes no lock on it (a replaced
  trigger function);
* a kernel write made by a deferred trigger: before the acceptance returns, ``settle_deferred``
  fires every pending deferred trigger (``SET CONSTRAINTS ALL IMMEDIATE``) in a savepoint that is
  then rolled back (so the caller's constraint modes and pending checks are as they were) and
  checks again; a deferred check that fails there is left to the caller's COMMIT, which refuses it.

A kernel-path insert is counted once it returned. The server counts an attempted tuple even when
its statement or savepoint is rolled back, so a rolled-back or failed kernel-path insert never
covers a raw insert made afterwards.

A baseline taken while this backend already holds such a lock on a kernel table, or while a
kernel table has an inheritance child, cannot tell a phase's change apart, and is
``phase_integrity_unavailable``, as is a server without ``track_counts``. Nothing is added to the
shipped installation (no trigger, grant, policy or schema object; F-018): the counters, locks
and catalogs are the server's own. A concurrent writer is another transaction and is never
counted; a concurrent administrator's definition change of a kernel table is refused like a
phase's (fail-closed).

Residuals (ADR-197 §1; none of them is a cooperating owner's mistake): a phase that commits
inside itself makes its rows durable before any check (the caller then sees
``CommitOutcomeUnknown``); a second connection opened from ``conn.info``, or a thread left
writing on ``conn`` after the last check, is not this transaction's or is not yet written; and
deliberate reflection (closure cells, frames, ``gc``) reaches the guard's state and the seals.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.codec import VersionRef

from .refusals import CommitRefusal

Connection = psycopg.Connection[Any]

# The kernel's own tables (module docstring): a subtype's code may write none of them ("all"),
# or insert into them only through the kernel's path ("changes").
KERNEL_TABLES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "g2_contract.control_scope": "all",
        "g2_contract.commit_point": "all",
        "g2_contract.outbox": "all",
        "g2_contract.worker_lease": "all",
        "j1_contract.job": "all",
        "j1_contract.root_budget": "all",
        "j1_contract.cancellation_scope": "all",
        "j1_contract.lease_scope": "all",
        "engine_p2.schema_revision": "all",
        "engine_p2.artifact_head": "all",
        "engine_p2.canonical_head": "all",
        "engine_p2.commit_group": "all",
        "engine_p2.commit_group_member": "all",
        "engine_p2.change_set": "all",
        "engine_p2.commit_requirement": "all",
        "engine_p2.operation_effect": "all",
        "engine_p2.operation_effect_outcome": "all",
        "engine_p2.artifact_version": "changes",
        "engine_p2.accepted_artifact": "changes",
    }
)
ARTIFACTS: Final = "engine_p2.artifact_version"
ACCEPTANCES: Final = "engine_p2.accepted_artifact"
# The relation lock modes a plain read, a row lock (``FOR ... SHARE/UPDATE``, a foreign-key
# check) and DML take, and the predicate lock of a read at SERIALIZABLE (``SIReadLock``: it
# blocks nothing; every serializable transaction's reads take it, the kernel's own
# ``commit_change`` included; ADR-199 §1): every other mode on a kernel table is DDL, TRUNCATE
# or LOCK TABLE.
ROW_LOCK_MODES: Final = ("AccessShareLock", "RowShareLock", "RowExclusiveLock", "SIReadLock")
_SNAPSHOT: Final = (
    "SELECT current_setting('track_counts'), t.name,"
    " pg_stat_get_xact_tuples_inserted(r.oid), pg_stat_get_xact_tuples_updated(r.oid),"
    " pg_stat_get_xact_tuples_deleted(r.oid),"
    " EXISTS (SELECT 1 FROM pg_locks l WHERE l.pid = pg_backend_pid()"
    " AND l.locktype = 'relation' AND l.relation = r.oid AND l.mode NOT IN ("
    + ", ".join(f"'{mode}'" for mode in ROW_LOCK_MODES)
    + "))"
    " FROM unnest(%s::text[]) AS t(name) LEFT JOIN LATERAL (SELECT to_regclass(t.name) AS oid) r"
    " ON true ORDER BY t.name"
)
# One text over every catalog row that defines how a kernel table behaves (module docstring):
# each row's identity and ``xmin`` (a changed row is a new tuple), plus the enabled states.
_DEFINITIONS: Final = (
    "WITH k AS (SELECT to_regclass(t.name) AS oid FROM unnest(%s::text[]) AS t(name))"
    " SELECT (SELECT count(*) FROM pg_inherits i WHERE i.inhparent IN (SELECT oid FROM k)),"
    " concat_ws(' | ',"
    " 'inherits:' || coalesce((SELECT string_agg(i.inhrelid::text || '<' || i.inhparent::text"
    " || '@' || i.xmin::text, ',' ORDER BY i.inhrelid, i.inhparent) FROM pg_inherits i"
    " WHERE i.inhparent IN (SELECT oid FROM k) OR i.inhrelid IN (SELECT oid FROM k)), ''),"
    " 'triggers:' || coalesce((SELECT string_agg(g.oid::text || '@' || g.xmin::text || ':'"
    " || g.tgenabled::text || ':' || coalesce(p.xmin::text, '-'), ',' ORDER BY g.oid)"
    " FROM pg_trigger g LEFT JOIN pg_proc p ON p.oid = g.tgfoid"
    " WHERE g.tgrelid IN (SELECT oid FROM k)), ''),"
    " 'rules:' || coalesce((SELECT string_agg(w.oid::text || '@' || w.xmin::text || ':'"
    " || w.ev_enabled::text, ',' ORDER BY w.oid) FROM pg_rewrite w"
    " WHERE w.ev_class IN (SELECT oid FROM k)), ''),"
    " 'policies:' || coalesce((SELECT string_agg(o.oid::text || '@' || o.xmin::text, ','"
    " ORDER BY o.oid) FROM pg_policy o WHERE o.polrelid IN (SELECT oid FROM k)), ''),"
    " 'indexes:' || coalesce((SELECT string_agg(x.indexrelid::text || '@' || x.xmin::text, ','"
    " ORDER BY x.indexrelid) FROM pg_index x WHERE x.indrelid IN (SELECT oid FROM k)), ''),"
    " 'tables:' || coalesce((SELECT string_agg(c.oid::text || '@' || c.xmin::text, ','"
    " ORDER BY c.oid) FROM pg_class c WHERE c.oid IN (SELECT oid FROM k)), ''))"
)

# (table, inserted, updated, deleted, locked beyond ROW_LOCK_MODES); a dropped table reads
# ``None`` counters.
type TableState = tuple[str, int | None, int | None, int | None, bool]


def kernel_writes(conn: Connection) -> tuple[TableState, ...]:
    """This transaction's snapshot of every kernel table (module docstring), in table order."""
    rows = conn.execute(_SNAPSHOT.encode(), (list(KERNEL_TABLES),)).fetchall()
    if any(row[0] != "on" for row in rows):
        raise CommitRefusal(
            "phase_integrity_unavailable", "unavailable", "the server does not count writes"
        )
    return tuple(
        (str(name), _int(ins), _int(upd), _int(dele), bool(locked))
        for _, name, ins, upd, dele, locked in rows
    )


def kernel_definitions(conn: Connection) -> tuple[int, str]:
    """The kernel tables' inheritance-child count and definition fingerprint (module docstring)."""
    row = conn.execute(_DEFINITIONS.encode(), (list(KERNEL_TABLES),)).fetchone()
    if row is None:  # pragma: no cover - the server always answers
        raise CommitRefusal("phase_integrity_unavailable", "unavailable", "no catalog answer")
    return int(row[0]), str(row[1])


def _int(value: object) -> int | None:
    return None if value is None else int(str(value))


@dataclass(slots=True)
class _State:
    """One acceptance's phase state: held only by this module's closures (module docstring)."""

    owning_scopes: frozenset[str]
    validator: VersionRef
    validator_type: type
    started: bool = False  # a phase started
    assigned: bool = False  # a post-assignment phase (``apply``, ``then``) started
    post_assignment: bool = False  # the commits exist (assigned here, or a replay's)
    in_phase: bool = False
    cuts: Mapping[str, int] | None = None  # the commits this transaction assigned
    baseline: tuple[TableState, ...] = ()
    definitions: str = ""
    inserted: dict[str, int] = field(default_factory=dict)


def _written(state: _State, now: Sequence[TableState]) -> bool:
    """Whether ``now`` differs from the baseline by anything but its counted inserts."""
    if len(now) != len(state.baseline):
        return True
    for (name, ins, upd, dele, locked), base in zip(now, state.baseline, strict=True):
        if locked or name != base[0] or (upd, dele) != base[2:4]:
            return True
        allowed = state.inserted.get(name, 0) if KERNEL_TABLES[name] == "changes" else 0
        if ins is None or base[1] is None or ins - base[1] != allowed:
            return True
    return False


def _require_unwritten(conn: Connection, state: _State) -> None:
    """Refuse unless the kernel's rows and definitions are as the baseline allows."""
    if _written(state, kernel_writes(conn)) or kernel_definitions(conn)[1] != state.definitions:
        raise CommitRefusal(
            "subtype_kernel_write", "unavailable", "a subtype wrote the kernel's rows"
        )


def _rebase(conn: Connection, state: _State) -> None:
    state.baseline = kernel_writes(conn)
    if any(table[4] for table in state.baseline):
        raise CommitRefusal(
            "phase_integrity_unavailable", "unavailable",
            "a kernel table is already locked beyond its rows",
        )  # fmt: skip
    state.inserted = {}


@dataclass(frozen=True, slots=True)
class PhaseView:
    """What a kernel path may read of the acceptance running on a connection (immutable):
    whether a phase runs, the change's owning scopes, the commits this transaction assigned
    (``None`` before the kernel's writes and on a replay) and the dispatched validator's exact
    reference and type (as installed, ADR-197 §5)."""

    in_phase: bool
    owning_scopes: frozenset[str]
    cuts: Mapping[str, int] | None
    validator: VersionRef
    validator_type: type


@dataclass(frozen=True, slots=True)
class Guard:
    """The acceptance's handle on its guard (module docstring): closures over the state."""

    start: Callable[[Connection], None]
    phase: Callable[[Connection], AbstractContextManager[None]]
    require_unwritten: Callable[[Connection], None]
    kernel_wrote: Callable[[Connection, Mapping[str, int]], None]
    replaying: Callable[[], None]
    settle_deferred: Callable[[Connection], None]
    assigned: Callable[[], bool]


def _handle(state: _State) -> Guard:
    def start(conn: Connection) -> None:
        """Read the baseline: once, at the kernel's first statement after dispatch, before any
        validator code runs on the connection (module docstring)."""
        children, state.definitions = kernel_definitions(conn)
        if children:
            raise CommitRefusal(
                "phase_integrity_unavailable", "unavailable", "a kernel table has a child table"
            )
        _rebase(conn, state)

    @contextmanager
    def phase(conn: Connection) -> Iterator[None]:
        """Run one subtype phase (the baseline is never read here): a phase that returns must
        leave the transaction open and usable (else ``subtype_phase_escaped``, which the caller's
        escape check turns into ``CommitOutcomeUnknown`` if the transaction ended) and is then
        checked; one that raises propagates."""
        state.started = True
        state.assigned = state.assigned or state.post_assignment
        state.in_phase = True
        try:
            yield
        finally:
            state.in_phase = False
        if conn.closed or conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
            # judged by the caller's escape check first (ADR-193 §3): unknown if it ended
            raise CommitRefusal(
                "subtype_phase_escaped", "unavailable", "a subtype phase left the transaction"
            )
        _require_unwritten(conn, state)

    def require_unwritten(conn: Connection) -> None:
        """Check outside a phase: right before the kernel's own writes, so that validator code
        run between phases (an attribute it serves) is never absorbed."""
        _require_unwritten(conn, state)

    def kernel_wrote(conn: Connection, cuts: Mapping[str, int]) -> None:
        """The kernel's own writes are done and the commits assigned: the one later reading of
        the counters (never of the definitions; module docstring)."""
        state.cuts = MappingProxyType(dict(cuts))
        state.post_assignment = True
        _rebase(conn, state)

    def replaying() -> None:
        """A replay: the commits exist (a phase now may have committed them), but this
        transaction assigned none, so no artifact is accepted (ADR-197 §4)."""
        state.post_assignment = True

    def settle_deferred(conn: Connection) -> None:
        """Fire every pending deferred trigger and check again, in a savepoint rolled back
        afterwards (module docstring)."""
        try:
            with conn.transaction():
                conn.execute(b"SET CONSTRAINTS ALL IMMEDIATE")
                _require_unwritten(conn, state)
                raise _Settled
        except _Settled:
            return
        except (psycopg.errors.IntegrityError, psycopg.errors.RaiseException):
            # a deferred check that fails now fails at the caller's COMMIT too (commit_refused)
            if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
                raise
            _require_unwritten(conn, state)

    return Guard(
        start, phase, require_unwritten, kernel_wrote, replaying, settle_deferred,
        lambda: state.assigned,
    )  # fmt: skip


class _Settled(Exception):
    """Rolls the deferred-trigger probe back (``settle_deferred``)."""


def _registry() -> tuple[
    Callable[..., AbstractContextManager[Guard]],
    Callable[[Connection], PhaseView | None],
    Callable[[], Callable[[Connection, str, int], None]],
]:
    """``guarding``, ``active`` and ``counter`` over one registry of running acceptances that
    only these closures hold (module docstring)."""
    running: dict[int, tuple[Connection, _State]] = {}
    issued: list[bool] = []

    @contextmanager
    def guarding(
        conn: Connection, owning_scopes: Sequence[str], *, validator: VersionRef,
        validator_type: type,
    ) -> Iterator[Guard]:  # fmt: skip
        """The guard of one acceptance on ``conn`` for the duration of the call; a phase cannot
        start another acceptance on the same connection."""
        if id(conn) in running:
            raise CommitRefusal(
                "subtype_kernel_write", "unavailable", "a subtype phase started another acceptance"
            )
        state = _State(frozenset(owning_scopes), validator, validator_type)
        running[id(conn)] = (conn, state)
        try:
            yield _handle(state)
        finally:
            del running[id(conn)]

    def found(conn: Connection) -> _State | None:
        entry = running.get(id(conn))
        return None if entry is None or entry[0] is not conn else entry[1]

    def active(conn: Connection) -> PhaseView | None:
        """An immutable view of the acceptance running on ``conn``, if any."""
        state = found(conn)
        if state is None:
            return None
        return PhaseView(
            state.in_phase, state.owning_scopes, state.cuts, state.validator,
            state.validator_type,
        )  # fmt: skip

    def counter() -> Callable[[Connection, str, int], None]:
        """The one counting call of the kernel's path, issued once per process (to
        ``artifacts`` at its import; module docstring)."""
        if issued:
            raise RuntimeError("the phase guard's counter is already issued")
        issued.append(True)

        def count(conn: Connection, table: str, rows: int) -> None:
            """Count ``rows`` kernel-path inserts into ``table`` of the running phase."""
            state = found(conn)
            if state is not None and state.in_phase and KERNEL_TABLES.get(table) == "changes":
                state.inserted[table] = state.inserted.get(table, 0) + max(rows, 0)

        return count

    return guarding, active, counter


guarding, active, counter = _registry()
