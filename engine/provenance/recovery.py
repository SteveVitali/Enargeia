"""Restore and replay without resurrection (F6 §5).

A restore or rollback never replaces current control state with an old snapshot's. Every
restored item is decided from *current* state only: the current-control witness, the current
policy source, the current lineage, the barriers effective now, each manifest's current
retention disposition (the head of its disposition ID, not only the version the manifest pinned)
and its withdrawal state (``CurrentRetention.withdrawal``: erased once any version of its
disposition or any delete directive of a completed run erased it; withdrawn while a stop,
restrict or delete directive names it, ADR-133 §3; superseded once a correcting or replacing
directive names it, ADR-134 §3), held per output artifact as well as per manifest version
(``CurrentRetention.artifact_withdrawal``, ADR-134 §1). Whatever the snapshot itself says about
barriers, epochs or dispositions is not an input (``SnapshotItem`` carries none), and its pairing
of an artifact with a manifest is checked, never trusted: an item whose artifact is not its
manifest's output is withheld (``artifact_not_the_manifests``). So an old snapshot, a newer
permission, a retired barrier or another manifest's name cannot bring back an erased, withdrawn
or superseded body.
A tenant-private manifest anywhere in the closure binds the item to its tenant, as at release.
An item is at most ``rebuild_eligible``: serving it still needs a rebuilt projection and a fresh
current evaluation at the gate. Any missing current fact withholds.

``replay_outcome`` states what a replay of one output can yield, explicitly: ``available`` at its
disposition's replay level, ``erased`` (deleted under its disposition), ``corrected`` (a later
correction directive covers it and nothing stronger holds: the correction is replayed, never the
old body) or ``unavailable`` with its reasons (barrier, withdrawal, precision lost, retention
missing or expired, incomplete lineage, current control or policy unknown). The strongest state
decides, as at release: erased, then withdrawn (``unavailable``, its reasons then also name
``superseded_by_correction`` when a correction covers it too), then corrected (ADR-135 §4).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Protocol

from engine.control import CurrentControl, is_available
from engine.use_policy import PolicySource, RecordVersion, aware

from .barriers import BarrierBook
from .dispositions import Disposition
from .lineage import LineageBook, Manifest
from .records import ArtifactKey

RESTORE_OUTCOMES: Final = ("rebuild_eligible", "withheld")
REPLAY_STATES: Final = ("available", "erased", "corrected", "unavailable")
# A replay is ``corrected`` only while no stronger withdrawal holds for the manifest or its
# closure (the strongest state decides, as at release; ADR-135 §4).
WITHDRAWN_REASONS: Final = frozenset({"withdrawn", "input_withdrawn"})


class CurrentRetention(Protocol):
    """The F6 authority's current retention facts about a manifest (module docstring)."""

    def disposition_of(self, manifest: Manifest) -> Disposition | None:
        """The current head of the manifest's disposition ID (``None``: its pinned version or
        the ID is unknown)."""
        ...

    def withdrawal(self, ref: RecordVersion, tenant_id: str | None = None) -> str | None:
        """``"erased"``, ``"withdrawn"``, ``"superseded_by_correction"`` or ``None`` for one
        manifest (including the state of its output artifact as ``tenant_id`` sees it)."""
        ...

    def artifact_withdrawal(
        self, artifact: ArtifactKey, tenant_id: str | None = None
    ) -> str | None:
        """The same states for one artifact as ``tenant_id`` sees it: erasure from any manifest
        whose output it is, a withdrawal or supersession only from one it may see (ADR-135 §2)."""
        ...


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
    current: CurrentRetention,
    now: datetime,
) -> tuple[list[str], Disposition | None]:
    reasons = []
    completeness = lineage.completeness(manifest)
    if not completeness.complete:
        reasons.append("lineage_unreconciled")
    if any(m.tenant_id not in (None, tenant_id) for m in completeness.closure):
        reasons.append("tenant_scope")
    artifacts = completeness.artifacts | ({artifact} if artifact is not None else set())
    if barriers.covering(gate, frozenset(artifacts), completeness.resources, tenant_id):
        reasons.append("serving_barrier")
    found = lineage.get(manifest)
    if artifact is not None and found is not None and artifact != found.output:
        reasons.append("artifact_not_the_manifests")
    own = current.withdrawal(manifest, tenant_id)
    if own is not None:
        reasons.append(own)
    inputs = {
        current.withdrawal(m.ref, tenant_id) for m in completeness.closure if m.ref != manifest
    }
    own_output = None if found is None else found.output
    inputs |= {
        current.artifact_withdrawal(a, tenant_id) for a in completeness.artifacts if a != own_output
    }
    if inputs & {"erased", "withdrawn"}:
        reasons.append("input_withdrawn")
    if "superseded_by_correction" in inputs:
        reasons.append("input_superseded")
    disposition = None if found is None else current.disposition_of(found)
    if disposition is None:
        reasons.append("retention_missing")
    elif disposition.decision == "delete":
        if "erased" not in reasons:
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
    current: CurrentRetention,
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
            item.manifest, item.artifact, "restore", tenant_id, lineage, barriers, current, now,
        )  # fmt: skip
        found = ["tenant_scope"] if "tenant_scope" in reasons else sorted({*common, *reasons})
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
    current: CurrentRetention,
    control: CurrentControl,
    policy: PolicySource,
    now: datetime,
) -> ReplayOutcome:
    """What replaying ``manifest``'s output yields now (module docstring)."""
    now = aware(now)
    reasons, disposition = _current_reasons(
        manifest, None, "replay", tenant_id, lineage, barriers, current, now
    )
    if not is_available(control, tenant_id or "", now):
        reasons.append("current_control_unavailable")
    if policy.snapshot() is None:
        reasons.append("policy_epoch_unavailable")
    if "tenant_scope" in reasons:  # another tenant's: nothing more is said about it
        return ReplayOutcome("unavailable", "unavailable", ("tenant_scope",))
    if "erased" in reasons:
        return ReplayOutcome("erased", "unavailable", tuple(sorted(reasons)))
    if manifest in corrected or "superseded_by_correction" in reasons:
        if not WITHDRAWN_REASONS & set(reasons):
            return ReplayOutcome("corrected", "unavailable", ("superseded_by_correction",))
        # A stronger withdrawal holds too: the answer is release's (ADR-135 §4), with both.
        reasons.append("superseded_by_correction")
    level = "unavailable" if disposition is None else disposition.replay_level
    if level == "unavailable":
        reasons.append("replay_level_unavailable")
    if reasons:
        return ReplayOutcome("unavailable", "unavailable", tuple(sorted(set(reasons))))
    return ReplayOutcome("available", level, ())


__all__ = [
    "REPLAY_STATES",
    "RESTORE_OUTCOMES",
    "CurrentRetention",
    "ReplayOutcome",
    "RestoreVerdict",
    "SnapshotItem",
    "replay_outcome",
    "restore_verdicts",
]
