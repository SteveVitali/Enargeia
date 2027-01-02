"""What is asked about a release now, whoever asks (D201 rule 15; ADR-325, ADR-326).

The publisher asks inside TX-P, after its locks; a reader asks each time it is about to tell of a
release. The functions here refuse with the reason; what a reader is told is decided in ``reading``:
a release that may not be told now is as if it never was, and one of which nobody can say is
unavailable. A release stays as it was published whatever the answer is.

Each serve use of the release is judged in the publication scope and in every scope it includes,
at the stored policy epoch of each, and no scope may have a barrier. No open repair may hold
anything that it was built from.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

import psycopg

from engine.canonical_commits import CommitRefusal, UseGate, visible_group
from engine.causal_lineage import ASSERTION
from engine.control import CurrentControl, is_available, serves

from .manifests import Cuts, Doc
from .record_store import Connection

Named = tuple[str, str, str]  # kind, ID and version
HELD_MAX: Final = 100_000  # accepted assertions of one tenant that one question may be about


class HeldNow(Protocol):
    def blocks(self, node: Named, domain: str | None = None) -> bool: ...


class Holds(Protocol):
    """The owner of open repairs (``engine.repair_runs``)."""

    def held(self, conn: Connection, tenant_id: str) -> HeldNow | None: ...


@dataclass(frozen=True, slots=True)
class ReleaseGates:
    """Who is asked. ``None``: not connected, and then nothing is published or told."""

    witness: Callable[[Connection, str], CurrentControl]
    use: UseGate | None
    holds: Holds | None


_SCOPE: Final = (
    "SELECT policy_epoch, control_available, barrier_installed"
    " FROM g2_contract.control_scope WHERE scope_id = %s"
)
_ASSERTIONS: Final = (
    "SELECT v.assertion_id, v.version, v.scope_id, v.known_from FROM engine_p2.assertion_version v"
    " JOIN engine_p2.commit_group_member k ON k.scope_id = v.scope_id"
    " AND k.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = k.group_id WHERE"
    + visible_group("%(tenant)s") + " LIMIT %(most)s"
).encode()  # fmt: skip


def scope_epochs(
    conn: Connection, gates: ReleaseGates, tenant_id: str, scopes: Iterable[str], now: datetime,
    *, owned: str | None = None,
) -> dict[str, int]:  # fmt: skip
    """The stored policy epoch of each scope, each with current control and no barrier. With
    ``owned``, which is the scope to write, their rows are locked in the one ascending order in
    which every owner takes them: that one to write and the others to share, so that nothing is
    accepted in them until the caller ends. A reader locks nothing."""
    epochs = {}
    for scope in sorted(set(scopes)):
        mode = "" if owned is None else " FOR UPDATE" if scope == owned else " FOR SHARE"
        row = conn.execute((_SCOPE + mode).encode(), (scope,)).fetchone()
        if row is None or row[1] is not True:
            raise CommitRefusal("control_unavailable", "unavailable", scope)
        if row[2] is not False:
            raise CommitRefusal("scope_barrier", "forbidden", scope)
        try:
            witness = gates.witness(conn, scope)
        except psycopg.Error:
            raise
        except Exception:
            raise CommitRefusal("control_unavailable", "unavailable", scope) from None
        if not serves(witness, conn, scope) or not is_available(witness, tenant_id, now):
            raise CommitRefusal("control_unavailable", "unavailable", scope)
        epochs[scope] = int(row[0])
    return epochs


def require_served(
    gates: ReleaseGates, tenant_id: str, bindings: Sequence[Doc], epochs: Mapping[str, int],
    now: datetime,
) -> None:  # fmt: skip
    """Refuse unless every serve use stands now in every scope of ``epochs``."""
    if gates.use is None or not bindings:
        raise CommitRefusal("current_use_unavailable", "unavailable")
    for scope, epoch in sorted(epochs.items()):
        for binding in bindings:
            if binding["gate_act"] != "serve":
                raise CommitRefusal("use_act_mismatch", "forbidden", scope)
            if binding["current_policy_epoch_at_gate"] != epoch:
                raise CommitRefusal("policy_epoch_changed", "stale", scope)
            try:  # a copy: nothing that the gate does changes what was stored
                said = gates.use.judge(copy.deepcopy(dict(binding)), scope, tenant_id, now)
            except psycopg.Error:
                raise
            except Exception:
                said = None
            if type(said) is not bool:
                raise CommitRefusal("current_use_unknown", "unavailable", scope)
            if said is not True:
                raise CommitRefusal("use_denied", "forbidden", scope)


def held_cuts(
    conn: Connection, gates: ReleaseGates, tenant_id: str, most: int = HELD_MAX
) -> tuple[tuple[str, int], ...]:
    """Where the accepted assertions of the tenant are that an open repair holds: the scope and the
    commit of each. Refused when nobody can say, and with more than ``most`` assertions nobody
    can. One reading serves every release of the tenant."""
    try:
        held = None if gates.holds is None else gates.holds.held(conn, tenant_id)
    except psycopg.Error:
        raise
    except Exception:
        held = None
    if held is None:
        raise CommitRefusal("repairs_unknown", "unavailable")
    rows = conn.execute(_ASSERTIONS, {"tenant": tenant_id, "most": most + 1}).fetchall()
    if len(rows) > most:
        raise CommitRefusal("release_exceeds_bound", "unavailable", "assertions")
    found = set()
    for name, version, scope, accepted in rows:
        try:
            said: Any = held.blocks((ASSERTION, str(name), str(version)))
        except Exception:
            said = None
        if type(said) is not bool:
            raise CommitRefusal("repairs_unknown", "unavailable")
        if said:
            found.add((str(scope), int(accepted)))
    return tuple(sorted(found))


def require_free(held: Iterable[tuple[str, int]], vector: Cuts) -> None:
    """Refuse while an open repair holds anything that was accepted by the cut."""
    cut = dict(vector)
    if any(accepted <= cut.get(scope, 0) for scope, accepted in held):
        raise CommitRefusal("release_content_held", "forbidden")


__all__ = [
    "HELD_MAX",
    "HeldNow",
    "Holds",
    "ReleaseGates",
    "held_cuts",
    "require_free",
    "require_served",
    "scope_epochs",
]
