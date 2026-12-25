"""The kernel write guard of a subtype's phases (ADR-193 §4, ADR-194 §1).

A subtype's ``validate``, ``apply`` and ``then`` phases may not change the kernel's rows of any
scope or tenant, except the records the kernel itself lets a phase write for its own change:

* a sealed logical artifact through ``artifacts.store_artifact``, only in one of the change's
  owning scopes (``phase_write_scope``, forbidden, for any other);
* an acceptance through ``artifacts.accept_artifact``, only after the commits are assigned, only
  of an artifact stored with its exact digest in an owning scope, and only at that scope's
  assigned commit.

Those calls are counted here, per table, while a phase runs (``PhaseGuard.inserted``). Around
the phases the guard reads one snapshot of every table in ``KERNEL_TABLES``: PostgreSQL's
per-transaction tuple counters (inserts, updates, deletes) and whether this backend holds an
``AccessExclusiveLock`` on it. The baseline is read once, at the kernel's first statement after
dispatch and before any validator code runs on the connection (``start``); the only later reading
that replaces it is taken right after the kernel's own writes (``kernel_wrote``), which run
between ``validate`` and ``apply``, and only after the snapshot was checked again right before
them (``require_unwritten``), so validator code run between phases (an attribute it serves, such
as ``allocation_bounds`` or ``apply``) is never absorbed; entering a phase never reads it. After
every phase that returns, the snapshot must equal the baseline, except that a ``changes`` table's
inserts may exceed it by exactly the kernel-path inserts counted since. Anything else is
``subtype_kernel_write`` (unavailable):

* an insert, update or delete of an ``all`` table, or an update or delete of a ``changes`` table;
* an insert into ``artifact_version`` or ``accepted_artifact`` that did not go through the
  kernel's path (an unsealed copy, a row of another scope, an acceptance the kernel did not
  make), in any scope or tenant;
* a TRUNCATE (directly, by CASCADE, or inside a savepoint), which the counters do not see (it
  resets them): it takes an ``AccessExclusiveLock``, held to the end of the transaction unless
  its savepoint is rolled back, which also undoes it; so does any DDL.

A kernel-path insert is counted once it returned. The server counts an attempted tuple even when
its statement or savepoint is rolled back, so a rolled-back or failed kernel-path insert never
covers a raw insert made afterwards.

A baseline taken while this backend already holds an ``AccessExclusiveLock`` on a kernel table
cannot tell a phase's TRUNCATE apart, and is ``phase_integrity_unavailable``, as is a server
without ``track_counts``. Nothing is added to the shipped installation (no trigger, grant, policy
or schema object; F-018): the counters and locks are the server's own. A concurrent
writer is another transaction and is never counted.

Detection, not prevention, and in-process: a phase is Python code in the engine process and can
reach this module by reflection (ADR-194 §2).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

import psycopg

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
_SNAPSHOT: Final = (
    "SELECT current_setting('track_counts'), t.name,"
    " pg_stat_get_xact_tuples_inserted(r.oid), pg_stat_get_xact_tuples_updated(r.oid),"
    " pg_stat_get_xact_tuples_deleted(r.oid),"
    " EXISTS (SELECT 1 FROM pg_locks l WHERE l.pid = pg_backend_pid()"
    " AND l.locktype = 'relation' AND l.relation = r.oid AND l.mode = 'AccessExclusiveLock')"
    " FROM unnest(%s::text[]) AS t(name) LEFT JOIN LATERAL (SELECT to_regclass(t.name) AS oid) r"
    " ON true ORDER BY t.name"
)

# (table, inserted, updated, deleted, exclusively locked); a dropped table reads ``None`` counters.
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


def _int(value: object) -> int | None:
    return None if value is None else int(str(value))


def _written(guard: PhaseGuard, now: Sequence[TableState]) -> bool:
    """Whether ``now`` differs from the guard's baseline by anything but its counted inserts."""
    if len(now) != len(guard.baseline):
        return True
    for (name, ins, upd, dele, locked), base in zip(now, guard.baseline, strict=True):
        if locked or name != base[0] or (upd, dele) != base[2:4]:
            return True
        allowed = guard.inserted.get(name, 0) if KERNEL_TABLES[name] == "changes" else 0
        if ins is None or base[1] is None or ins - base[1] != allowed:
            return True
    return False


def _require_unwritten(conn: Connection, guard: PhaseGuard) -> None:
    """Refuse unless the kernel's rows are as the guard's baseline allows (module docstring)."""
    if _written(guard, kernel_writes(conn)):
        raise CommitRefusal(
            "subtype_kernel_write", "unavailable", "a subtype wrote the kernel's rows"
        )


@dataclass(slots=True)
class PhaseGuard:
    """One acceptance's phase state on its connection (module docstring)."""

    owning_scopes: frozenset[str]
    started: bool = False  # a phase started
    assigned: bool = False  # a post-assignment phase (``apply``, ``then``) started
    in_phase: bool = False
    cuts: Mapping[str, int] | None = None
    baseline: tuple[TableState, ...] = ()
    inserted: dict[str, int] = field(default_factory=dict)

    def start(self, conn: Connection) -> None:
        """Read the baseline: once, at the kernel's first statement after dispatch, before any
        validator code runs on the connection (module docstring)."""
        self._rebase(conn)

    def _rebase(self, conn: Connection) -> None:
        self.baseline = kernel_writes(conn)
        if any(state[4] for state in self.baseline):
            raise CommitRefusal(
                "phase_integrity_unavailable", "unavailable",
                "a kernel table is already exclusively locked",
            )  # fmt: skip
        self.inserted = {}

    @contextmanager
    def phase(self, conn: Connection) -> Iterator[None]:
        """Run one subtype phase (the baseline is never read here): a phase that returns must
        leave the transaction open and usable (else ``subtype_phase_escaped``, which the caller's
        escape check turns into ``CommitOutcomeUnknown`` if the transaction ended) and is then
        checked (``_require_unwritten``); one that raises propagates."""
        self.started = True
        self.assigned = self.assigned or self.cuts is not None
        self.in_phase = True
        try:
            yield
        finally:
            self.in_phase = False
        if conn.closed or conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
            # judged by the caller's escape check first (ADR-193 §3): unknown if it ended
            raise CommitRefusal(
                "subtype_phase_escaped", "unavailable", "a subtype phase left the transaction"
            )
        _require_unwritten(conn, self)

    def require_unwritten(self, conn: Connection) -> None:
        """Check the baseline outside a phase: right before the kernel's own writes, so that
        validator code run between phases (an attribute it serves) is never absorbed."""
        _require_unwritten(conn, self)

    def kernel_wrote(self, conn: Connection, cuts: Mapping[str, int]) -> None:
        """The kernel's own writes are done and the commits assigned: the one later reading of
        the baseline (module docstring)."""
        self.cuts = MappingProxyType(dict(cuts))
        self._rebase(conn)

    def count(self, table: str, rows: int) -> None:
        self.inserted[table] = self.inserted.get(table, 0) + rows


_ACTIVE: dict[int, tuple[Connection, PhaseGuard]] = {}


@contextmanager
def guarding(conn: Connection, owning_scopes: Sequence[str]) -> Iterator[PhaseGuard]:
    """The guard of one acceptance on ``conn`` for the duration of the call; a phase cannot
    start another acceptance on the same connection."""
    if id(conn) in _ACTIVE:
        raise CommitRefusal(
            "subtype_kernel_write", "unavailable", "a subtype phase started another acceptance"
        )
    guard = PhaseGuard(frozenset(owning_scopes))
    _ACTIVE[id(conn)] = (conn, guard)
    try:
        yield guard
    finally:
        del _ACTIVE[id(conn)]


def active(conn: Connection) -> PhaseGuard | None:
    """The guard of the acceptance running on ``conn``, if any."""
    found = _ACTIVE.get(id(conn))
    return None if found is None or found[0] is not conn else found[1]
