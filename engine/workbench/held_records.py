"""What the readers of stored records ask of open repairs (canonical §13; ADR-310 §2, ADR-356).

The commit receipts, the native handles and the native batches are read by no causal graph, so they
are withheld when an open repair names them, or a record that they name, or holds the whole of their
scope (``HeldNow.names``). A reader then answers as if the record were not there, and never says
why. Without an owner of repairs, or where what is stored about them contradicts itself, nobody
knows what may be told: every read is refused. Where no repair holds anything nothing is asked.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, GroupView
from engine.causal_lineage import Node
from engine.codec import VersionRef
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

    @property
    def nothing(self) -> bool:
        """No open repair holds anything."""
        found = self.now.nothing
        if type(found) is not bool:
            raise _unknown()
        return found

    def any_of(self, nodes: Iterable[Node], scope_ids: Iterable[str]) -> bool:
        if self.nothing:
            return False
        scopes = tuple(scope_ids)
        verdicts = [self.now.names(node, scope) for node in nodes for scope in scopes]
        if any(type(v) is not bool for v in verdicts):
            raise _unknown()
        return any(verdicts)

    def group(self, view: GroupView) -> bool:
        """Whether a repair names the group's receipt, its effect, or anything it accepted."""
        return self.weighed(view)[0]

    def weighed(self, view: GroupView) -> tuple[bool, int]:
        """As ``group``, and how many records had to be read for it: none when nothing is held, or
        when the receipt itself says it already."""
        if self.nothing:
            return False, 0
        scopes = [scope for scope, _ in view.members]
        effect = VersionRef.from_json(view.receipt["effect_ref"])
        if self.any_of([(r.kind, r.id, r.version) for r in (effect, view.receipt_ref)], scopes):
            return True, 0
        accepted = sorted(accepted_by(self.conn, view.group_id))
        return self.any_of(accepted, scopes), len(accepted)

    def batch(self, document: Mapping[str, Any], scope_id: str) -> bool:
        """Whether a repair names the native batch of this inspection, or an observation of it."""
        batch = document["batch"]
        members = ((OBSERVATION, str(one), "") for one in batch["observation_refs"])
        return self.any_of([(BATCH, str(batch["id"]), ""), *members], [scope_id])

    def handle(self, name: str, document: Mapping[str, Any], scope_id: str) -> bool:
        """Whether a repair names the native handle, or an observation or batch of its document."""
        named = [(HANDLE, name, "")]
        for kind, member in ((OBSERVATION, "observation_refs"), (BATCH, "accepted_batch_refs")):
            named += [(kind, str(one["id"]), "") for one in document.get(member, ())]
        return self.any_of(named, [scope_id])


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
