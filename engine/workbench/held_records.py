"""What the readers of stored records ask of open repairs (canonical §13; ADR-310 §2, ADR-356).

The commit receipts, the native handles and the native batches are read by no causal graph, so they
are withheld when an open repair names them, or holds the whole of their scope
(``HeldNow.names``). A reader then answers as if the record were not there, and never says why.
Without an owner of repairs, or where what is stored about them contradicts itself, nobody knows
what may be told: every read is refused.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, GroupView
from engine.causal_lineage import Node
from engine.normalization import HeldNow, ReleaseHolds
from engine.repair_runs import accepted_by

from .commands import CommandRefusal

HANDLE: Final = "D201.SourceRecordHandleV2"
OBSERVATION: Final = "C201.NativeObservationV2"
BATCH: Final = "C201.NativeAcceptedBatchV2"
UNKNOWN: Final = "what_may_be_told_is_unknown"


@dataclass(frozen=True, slots=True)
class HeldRecords:
    """What the tenant's open repairs hold at the snapshot of ``conn``."""

    conn: Any
    now: HeldNow

    def any_of(self, nodes: Iterable[Node], scope_ids: Iterable[str]) -> bool:
        scopes = tuple(scope_ids)
        verdicts = [self.now.names(node, scope) for node in nodes for scope in scopes]
        if any(type(v) is not bool for v in verdicts):
            raise _unknown()
        return any(verdicts)

    def group(self, view: GroupView) -> bool:
        """Whether a repair names the group's receipt, its effect, or anything it accepted."""
        effect = view.receipt["effect_ref"]
        told = [(r["kind"], r["id"], r["version"]) for r in (effect, view.receipt_ref.to_json())]
        nodes = [*told, *sorted(accepted_by(self.conn, view.group_id))]
        return self.any_of(nodes, [scope for scope, _ in view.members])


def _unknown() -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, UNKNOWN)


def held_records(holds: ReleaseHolds | None, conn: Any, tenant_id: str) -> HeldRecords:
    """Read once, in the transaction in which the records are read."""
    try:
        now = None if holds is None else holds.held(conn, tenant_id)
    except (CommitRefusal, ValueError, KeyError, TypeError):  # a database error stays itself
        now = None
    if now is None:
        raise _unknown()
    return HeldRecords(conn, now)
