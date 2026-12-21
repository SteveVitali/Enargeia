"""Restore and replay without resurrection (F6 §5).

A restore or rollback never replaces current control state with an old snapshot's. Every
restored item is decided from *current* state only: the current-control witness, the current
policy source, the current lineage, the barriers effective now and each manifest's current
retention disposition. Whatever the snapshot itself says about barriers, epochs or dispositions
is not an input (``SnapshotItem`` carries none), so an old snapshot cannot remove a newer barrier
or bring back an erased body. An item is at most ``rebuild_eligible``: serving it still needs a
rebuilt projection and a fresh current evaluation at the gate. Any missing current fact withholds.

``replay_outcome`` states what a replay of one output can yield, explicitly: ``available`` at its
disposition's replay level, ``erased`` (deleted under its disposition), ``corrected`` (a later
correction directive covers it: the correction is replayed, never the old body) or
``unavailable`` with its reasons (barrier, precision lost, retention missing or expired,
incomplete lineage, current control or policy unknown).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from engine.control import CurrentControl, is_available
from engine.use_policy import PolicySource, RecordVersion, aware

from .barriers import BarrierBook
from .dispositions import Disposition
from .lineage import LineageBook
from .records import ArtifactKey

RESTORE_OUTCOMES: Final = ("rebuild_eligible", "withheld")
REPLAY_STATES: Final = ("available", "erased", "corrected", "unavailable")


@dataclass(frozen=True, slots=True)
class SnapshotItem:
    """One output an old snapshot holds: its artifact and its lineage manifest (nothing else)."""

    artifact: ArtifactKey
    manifest: RecordVersion


@dataclass(frozen=True, slots=True)
class RestoreVerdict:
    item: SnapshotItem
    outcome: str
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReplayOutcome:
    state: str
    level: str
    reasons: tuple[str, ...]


def _current_reasons(
    manifest: RecordVersion,
    artifact: ArtifactKey | None,
    gate: str,
    tenant_id: str | None,
    lineage: LineageBook,
    barriers: BarrierBook,
    dispositions: Callable[[RecordVersion], Disposition | None],
    now: datetime,
) -> tuple[list[str], Disposition | None]:
    reasons = []
    completeness = lineage.completeness(manifest)
    if not completeness.complete:
        reasons.append("lineage_unreconciled")
    artifacts = completeness.artifacts | ({artifact} if artifact is not None else set())
    if barriers.covering(gate, frozenset(artifacts), completeness.resources, tenant_id):
        reasons.append("serving_barrier")
    found = lineage.get(manifest)
    disposition = None if found is None else dispositions(found.retention_ref)
    if disposition is None:
        reasons.append("retention_missing")
    elif disposition.decision == "delete":
        reasons.append("erased")
    else:
        if disposition.precision != "subject":
            reasons.append("precision_lost")
        if not disposition.retains_now(now):
            reasons.append("retention_not_current")
    return reasons, disposition


def restore_verdicts(
    items: Iterable[SnapshotItem],
    *,
    tenant_id: str | None,
    lineage: LineageBook,
    barriers: BarrierBook,
    dispositions: Callable[[RecordVersion], Disposition | None],
    control: CurrentControl,
    policy: PolicySource,
    now: datetime,
) -> tuple[RestoreVerdict, ...]:
    """Each restored item decided from current state only (module docstring)."""
    now = aware(now)
    common: list[str] = []
    if not is_available(control, tenant_id or "", now):
        common.append("current_control_unavailable")
    if policy.snapshot() is None:
        common.append("policy_epoch_unavailable")
    verdicts = []
    for item in items:
        reasons, _ = _current_reasons(
            item.manifest, item.artifact, "restore", tenant_id, lineage, barriers, dispositions,
            now,
        )  # fmt: skip
        found = sorted({*common, *reasons})
        verdicts.append(RestoreVerdict(item, "withheld" if found else "rebuild_eligible",
                                       tuple(found)))  # fmt: skip
    return tuple(verdicts)


def replay_outcome(
    manifest: RecordVersion,
    *,
    tenant_id: str | None,
    corrected: Sequence[RecordVersion],
    lineage: LineageBook,
    barriers: BarrierBook,
    dispositions: Callable[[RecordVersion], Disposition | None],
    control: CurrentControl,
    policy: PolicySource,
    now: datetime,
) -> ReplayOutcome:
    """What replaying ``manifest``'s output yields now (module docstring)."""
    now = aware(now)
    reasons, disposition = _current_reasons(
        manifest, None, "replay", tenant_id, lineage, barriers, dispositions, now
    )
    if not is_available(control, tenant_id or "", now):
        reasons.append("current_control_unavailable")
    if policy.snapshot() is None:
        reasons.append("policy_epoch_unavailable")
    if "erased" in reasons:
        return ReplayOutcome("erased", "unavailable", tuple(sorted(reasons)))
    if manifest in corrected:
        return ReplayOutcome("corrected", "unavailable", ("superseded_by_correction",))
    level = "unavailable" if disposition is None else disposition.replay_level
    if level == "unavailable":
        reasons.append("replay_level_unavailable")
    if reasons:
        return ReplayOutcome("unavailable", "unavailable", tuple(sorted(set(reasons))))
    return ReplayOutcome("available", level, ())


__all__ = [
    "REPLAY_STATES",
    "RESTORE_OUTCOMES",
    "ReplayOutcome",
    "RestoreVerdict",
    "SnapshotItem",
    "replay_outcome",
    "restore_verdicts",
]
