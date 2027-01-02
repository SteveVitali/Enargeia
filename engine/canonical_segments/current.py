"""What is asked now before a file is planned, sealed or read (ADR-335, ADR-338).

The order of locks, for everything in this package: the advisory lock of the scope, then its
control row, then what the execution kernel locks (the cancellation scope, the lease, the job and
the ledger). The clock is read after each wait. An owner that raises or answers anything but a
plain yes or no has not answered. All of it runs at READ COMMITTED only: with one snapshot for the
whole transaction, a barrier or a set that came after its first statement would never be seen.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, CurrentGates, conforms
from engine.control import CurrentControl, is_available, serves
from engine.execution import CurrentContext, require_effect_authority
from engine.schemas import C201

from .accepted import Connection, Retention
from .record_store import database_now

# One scope's sets are planned and sealed by one transaction at a time.
_LOCK: Final = b"SELECT pg_advisory_xact_lock(hashtextextended(%s, 163))"
_CONTROL: Final = (
    "SELECT policy_epoch, control_available, barrier_installed"
    " FROM g2_contract.control_scope WHERE scope_id = %s"
)


@dataclass(frozen=True, slots=True)
class Authority:
    """Under what the caller writes: its running job with its fence, and the current F1 use that
    permits to store these records again. ``policy_epoch``: the one that the caller acts at."""

    job_id: str
    fence: int
    policy_epoch: int
    use: Mapping[str, Any] = field(repr=False)


def _require_read_committed(conn: Connection) -> None:
    row = conn.execute(b"SHOW transaction_isolation").fetchone()
    if row is None or row[0] != "read committed":
        raise CommitRefusal("read_committed_required", "invalid", "what is asked now is asked twice")


def lock_scope(conn: Connection, scope_id: str) -> None:
    conn.execute(_LOCK, (scope_id,))


def require_open(
    conn: Connection, gates: CurrentGates, tenant_id: str, scope_id: str, *, lock: bool = False
) -> tuple[int, CurrentControl]:
    """The stored policy epoch of the scope and its witness, if the scope has current control and no
    barrier. ``lock``: nobody changes that until the transaction ends."""
    _require_read_committed(conn)
    query = _CONTROL + (" FOR SHARE" if lock else "")
    row = conn.execute(query.encode(), (scope_id,)).fetchone()
    now = database_now(conn)
    if row is None or row[1] is not True:
        raise CommitRefusal("control_unavailable", "unavailable", scope_id)
    if row[2] is not False:
        raise CommitRefusal("scope_barrier", "forbidden", scope_id)
    try:
        witness = gates.witness(conn, scope_id)
    except psycopg.Error:
        raise
    except Exception:
        raise CommitRefusal("control_unavailable", "unavailable", scope_id) from None
    if not serves(witness, conn, scope_id) or not is_available(witness, tenant_id, now):
        raise CommitRefusal("control_unavailable", "unavailable", scope_id)
    return int(row[0]), witness


def require_writable(
    conn: Connection, gates: CurrentGates, tenant_id: str, scope_id: str, authority: Authority,
    retention: Retention | None,
) -> datetime:  # fmt: skip
    """Refuse unless the caller may store the scope's records again now: control, the epoch, the
    job with its fence, and the use. What is returned is the time at which all of that held."""
    epoch, witness = require_open(conn, gates, tenant_id, scope_id, lock=True)
    if epoch != authority.policy_epoch:
        raise CommitRefusal("policy_epoch_changed", "stale", scope_id)
    context = CurrentContext(witness, scope_id, epoch, tenant_id)
    require_effect_authority(conn, authority.job_id, authority.fence, context)
    now = database_now(conn)
    _require_use(gates, tenant_id, scope_id, authority.use, retention, epoch, now)
    return now


def _require_use(
    gates: CurrentGates, tenant_id: str, scope_id: str, use: Mapping[str, Any],
    retention: Retention | None, epoch: int, now: datetime,
) -> None:  # fmt: skip
    if gates.use is None:
        raise CommitRefusal("current_use_unavailable", "unavailable")
    if not conforms(use, C201, "F2_PolicyBinding"):
        raise CommitRefusal("use_binding_invalid", "invalid", scope_id)
    if (use["gate_act"], use["f1_evaluation"]["request_scope"]["act"]) != ("store", "store"):
        raise CommitRefusal("use_act_mismatch", "forbidden", scope_id)
    kept = use["retention_ref"]
    if retention is None or (kept["id"], kept["version"]) != (
        retention.policy_id, retention.version,
    ):  # fmt: skip
        raise CommitRefusal("use_retention_differs", "invalid", scope_id)
    try:  # a copy: nothing that the gate does changes what the caller has
        said: Any = gates.use.judge(copy.deepcopy(dict(use)), scope_id, tenant_id, now)
    except psycopg.Error:
        raise
    except Exception:
        said = None
    if type(said) is not bool:
        raise CommitRefusal("current_use_unknown", "unavailable", scope_id)
    if not said:  # before its epoch is told (ADR-165 §6)
        raise CommitRefusal("use_denied", "forbidden", scope_id)
    if use["current_policy_epoch_at_gate"] != epoch:
        raise CommitRefusal("policy_epoch_changed", "stale", scope_id)


__all__ = ["Authority", "lock_scope", "require_open", "require_writable"]
