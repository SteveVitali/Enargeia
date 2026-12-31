"""The current control of the act's scopes, read under lock in the caller's transaction.

``StoredControls.current`` takes each scope's ``control_scope`` row, ascending by scope, as the
canonical kernel does (ADR-162 §4, ADR-267 §3): ``FOR UPDATE`` for a scope the caller's change
owns and ``FOR SHARE`` for one it only reads, so the kernel, which takes the same rows afterwards
in the same transaction, never upgrades a lock another caller shares. It requires control available,
no barrier and a witness that serves this connection and scope and answers available now, and reads
the stored policy epoch. Only when every row is held does it ask for a control generation, so
whatever that owner locks comes after every scope row (ADR-268 §4). No landed owner states which
stored value is the C202 ``control_generation``, so it is asked of the ``ControlGenerations`` port
and an unconnected port is unknown (``control_generation_unknown``, D-SEM04E-1).

``StoredControls.stored`` and ``observed`` read the same row by the same rules for a reader and take
no lock of their own, so what they say never authorizes a write (ADR-281 §1). ``stored`` is the row
alone and fits a read-only transaction. ``observed`` asks the witness too, and the landed one
(``engine.current_control.ReleaseGate``) locks the row for share: it needs a transaction that may
write.
"""

from __future__ import annotations

from collections.abc import Callable, Set
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Final

from engine.control import CurrentControl, is_available, serves

from .ports import Connection, ControlGenerations
from .records import ControlState, EligibilityRefusal, answered

Witness = Callable[[Connection, str], CurrentControl]
_ROW: Final = (
    b"SELECT policy_epoch, control_available, barrier_installed"
    b" FROM g2_contract.control_scope WHERE scope_id = %s"
)
OWNING: Final = _ROW + b" FOR UPDATE"
READING: Final = _ROW + b" FOR SHARE"


@dataclass(frozen=True, slots=True)
class ObservedControl:
    """One scope's control as a reader sees it. ``available``: the stored row says so and, where it
    was asked, the current witness too."""

    policy_epoch: int
    barrier_installed: bool
    available: bool


@dataclass(frozen=True, slots=True)
class StoredControls:
    witness: Witness
    generations: ControlGenerations

    def current(
        self, conn: Connection, tenant_id: str, owned: Set[str], read: Set[str], now: datetime
    ) -> dict[str, ControlState]:
        """The state of every scope, in the order their rows were locked: ascending over both
        kinds, the kernel's one lock order."""
        epochs = {
            scope: self._locked(conn, tenant_id, scope, now, owning=scope in owned)
            for scope in sorted(owned | read)
        }
        return {s: ControlState(epoch, self._generation(conn, s)) for s, epoch in epochs.items()}

    def _locked(
        self, conn: Connection, tenant_id: str, scope_id: str, now: datetime, *, owning: bool
    ) -> int:
        """The scope's policy epoch, once its row is held and its control is available."""
        state = self._row(conn, OWNING if owning else READING, scope_id)
        witnessed = self._witnessed(conn, tenant_id, scope_id, now)
        if state.barrier_installed or not (state.available and witnessed):
            raise EligibilityRefusal("unavailable", "control_unavailable")
        return state.policy_epoch

    def stored(self, conn: Connection, scope_id: str) -> ObservedControl:
        """What the scope's row says in the caller's snapshot (module docstring)."""
        return self._row(conn, _ROW, scope_id)

    def observed(
        self, conn: Connection, tenant_id: str, scope_id: str, now: datetime
    ) -> ObservedControl:
        """What the scope's row and its current witness say (module docstring): the witness first,
        so that the row is read under whatever lock it took."""
        witnessed = self._witnessed(conn, tenant_id, scope_id, now)
        state = self.stored(conn, scope_id)
        return replace(state, available=state.available and witnessed)

    def _row(self, conn: Connection, query: bytes, scope_id: str) -> ObservedControl:
        row = answered(
            lambda: conn.execute(query, (scope_id,)).fetchone(), "control_unavailable", "/"
        )
        if row is None or type(row[0]) is not int or type(row[2]) is not bool:
            raise EligibilityRefusal("unavailable", "control_unavailable")
        return ObservedControl(row[0], row[2], row[1] is True)

    def _witnessed(self, conn: Connection, tenant_id: str, scope_id: str, now: datetime) -> bool:
        control = answered(lambda: self.witness(conn, scope_id), "control_unavailable", "/")
        return serves(control, conn, scope_id) and is_available(control, tenant_id, now)

    def _generation(self, conn: Connection, scope_id: str) -> int:
        generation = answered(
            lambda: self.generations.generation(conn, scope_id),
            "control_generation_unknown", "/control_generation",
        )  # fmt: skip
        if type(generation) is not int:
            raise EligibilityRefusal(
                "unavailable", "control_generation_unknown", "/control_generation"
            )
        return generation
