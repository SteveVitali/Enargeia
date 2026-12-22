"""Serving barriers: proposed, installed under current control, enforced at every gate (F6 §3).

A barrier does not wait for a complete impact inventory, semantic repair or physical erasure: it
is installed first and every later cleanup, read and release is checked against it.
``barrier_problems`` states the F6 invariants: a proposed barrier has no installation time; an
installed one has its installation time and containment evidence; an asserted effective time
cites its basis; installation is never backdated before the condition was learned; the scope is
a non-empty enforceable domain, and an unknown extent needs a containing scope (resource, tenant
use or product), never an invented exact artifact set.

``BarrierBook.install`` installs a proposed barrier only when the current-control witness
(``engine.control``, the one OPS01 controller implements) answers exactly ``True`` for its scope
now; otherwise nothing changes and every gate stays closed by that witness anyway. It records the
current policy epoch when the policy source answers (``None`` stays fail-closed, never inferred).
A barrier without containment evidence for its gated paths is ``containment_unverified``: still
effective, never released. ``retire`` needs a superseding current control decision and successful
rechecks. ``covering`` answers which effective barriers withhold a release at a gate; a
``resource_use`` scope covers every version of each resource id it names (ADR-133 §10).

Barrier identities: the proposal is version ``1``; each state change appends the next decimal
version of the same barrier ID, so history is never rewritten. In-process store.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from threading import Lock
from typing import Any, Final

from engine.control import CurrentControl, is_available
from engine.use_policy import PolicySource, RecordVersion, aware, format_time, sealable_epoch, thaw

from .records import (
    SERVING_BARRIER,
    ArtifactKey,
    Refused,
    accepted,
    artifact_key,
    time_of,
    version_of,
)

EFFECTIVE: Final = ("installed", "containment_unverified")


def scope_problems(scope: Mapping[str, Any]) -> list[str]:
    precision = scope["precision"]
    problems = []
    if precision == "artifact_set" and not scope["artifact_refs"]:
        problems.append("artifact_set_needs_artifacts")
    if precision == "resource_use" and not scope["resource_refs"]:
        problems.append("resource_use_needs_resources")
    if precision == "tenant_use" and (
        scope["tenant_id"] is None or scope["use_profile_ref"] is None
    ):
        problems.append("tenant_use_needs_tenant_and_use_profile")
    if precision == "product" and scope["product_scope_ref"] is None:
        problems.append("product_needs_product_scope")
    if scope["unknown_extent"] is True and precision == "artifact_set":
        problems.append("unknown_extent_needs_containing_scope")
    return problems


def barrier_problems(record: Mapping[str, Any]) -> list[str]:
    """The F6 semantic invariants of one ``ServingBarrier`` (empty: none violated)."""
    problems = scope_problems(record["scope"])
    state, installed = record["state"], time_of(record["installed_at"])
    if state == "proposed" and installed is not None:
        problems.append("proposed_has_no_installation_time")
    if state != "proposed" and installed is None:
        problems.append(f"{state}_needs_installation_time")
    if state == "installed" and not record["containment_evidence"]:
        problems.append("installed_needs_containment_evidence")
    if record["asserted_effective_at"] is not None and not record["effective_time_basis"]:
        problems.append("asserted_effective_time_needs_basis")
    learned = time_of(record["learned_at"])
    if installed is not None and learned is not None and installed < learned:
        problems.append("installation_backdated_before_learning")
    return problems


@dataclass(frozen=True, slots=True)
class Barrier:
    """One version of a ``ServingBarrier`` (read-only record)."""

    record: Mapping[str, Any]

    @property
    def ref(self) -> RecordVersion:
        return version_of(self.record["ref"])

    @property
    def state(self) -> str:
        return str(self.record["state"])

    @property
    def effective(self) -> bool:
        return self.state in EFFECTIVE

    @property
    def tenant_id(self) -> str | None:
        tenant = self.record["scope"]["tenant_id"]
        return None if tenant is None else str(tenant)

    def covers(
        self,
        gate: str,
        artifacts: frozenset[ArtifactKey],
        resources: frozenset[RecordVersion],
        tenant_id: str | None,
        product: str | None,
    ) -> bool:
        """Whether this barrier withholds a release at ``gate`` of what these name."""
        if not self.effective or gate not in self.record["enforcement_gates"]:
            return False
        scope = self.record["scope"]
        precision = scope["precision"]
        if precision == "artifact_set":
            return bool(artifacts & {artifact_key(a) for a in scope["artifact_refs"]})
        if precision == "resource_use":
            # Every version of each named resource id (ADR-133 §10; ADR-108's SourceHold reading).
            named = {str(r["id"]) for r in scope["resource_refs"]}
            return any(r.id in named for r in resources)
        if precision == "tenant_use":
            return tenant_id is not None and tenant_id == str(scope["tenant_id"])
        # A product barrier covers its product and any release whose product is not known.
        return product is None or product == str(scope["product_scope_ref"])


class BarrierBook:
    """Every barrier's versions, by barrier ID (module docstring)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._history: dict[str, list[Barrier]] = {}

    def propose(self, raw: object) -> Barrier:
        """Accept a proposed barrier (version ``1`` of a new barrier ID)."""
        barrier = Barrier(accepted(SERVING_BARRIER, raw, barrier_problems))
        if barrier.state != "proposed":
            raise Refused("barrier_not_proposed", "a new barrier starts proposed")
        if barrier.ref.version != "1":
            raise Refused("barrier_version", "a proposal is version 1")
        with self._lock:
            if barrier.ref.id in self._history:
                raise Refused("barrier_exists", barrier.ref.id)
            self._history[barrier.ref.id] = [barrier]
        return barrier

    def current(self, barrier_id: str) -> Barrier | None:
        with self._lock:
            history = self._history.get(barrier_id)
            return None if not history else history[-1]

    def history(self, barrier_id: str) -> tuple[Barrier, ...]:
        with self._lock:
            return tuple(self._history.get(barrier_id, ()))

    def barriers(self) -> tuple[Barrier, ...]:
        with self._lock:
            return tuple(h[-1] for h in self._history.values())

    def install(
        self,
        barrier_id: str,
        *,
        expected: RecordVersion,
        control: CurrentControl,
        policy: PolicySource,
        containment_evidence: Sequence[Mapping[str, Any]],
        now: datetime,
        control_basis: Sequence[Mapping[str, Any]] = (),
    ) -> Barrier:
        """Install the proposed barrier under available current control (module docstring).
        ``control_basis`` adds cited control basis; only ``containment_evidence`` (per gate,
        from the gates' owners) makes a barrier ``installed`` rather than unverified."""
        now = aware(now)
        with self._lock:
            current = self._head(barrier_id, expected)
            if current.state != "proposed":
                raise Refused("barrier_state", f"{barrier_id} is {current.state}")
            if not is_available(control, current.tenant_id or "", now):
                raise Refused("current_control_unavailable")
            snapshot = policy.snapshot()
            epoch = None if snapshot is None else snapshot.epoch
            record = dict(thaw(current.record))
            record |= {
                "ref": {"id": barrier_id, "version": str(int(current.ref.version) + 1)},
                "installed_at": format_time(now),
                # An epoch the codec cannot seal is unknown: null, fail closed (ADR-131).
                "policy_epoch": epoch if sealable_epoch(epoch) else None,
                "control_basis_refs": [
                    *thaw(current.record["control_basis_refs"]),
                    *(thaw(b) for b in control_basis),
                ],
                "state": "installed" if containment_evidence else "containment_unverified",
                "containment_evidence": [thaw(e) for e in containment_evidence],
            }
            return self._append(record)

    def retire(
        self,
        barrier_id: str,
        *,
        expected: RecordVersion,
        superseding_basis: Sequence[Mapping[str, Any]],
        rechecks_passed: bool,
        control: CurrentControl,
        now: datetime,
    ) -> Barrier:
        """Retire an effective barrier: a superseding current decision and passed rechecks."""
        now = aware(now)
        with self._lock:
            current = self._head(barrier_id, expected)
            if not current.effective:
                raise Refused("barrier_state", f"{barrier_id} is {current.state}")
            if not superseding_basis or rechecks_passed is not True:
                raise Refused("retirement_unsupported", "needs a superseding basis and rechecks")
            if not is_available(control, current.tenant_id or "", now):
                raise Refused("current_control_unavailable")
            record = dict(thaw(current.record))
            record |= {
                "ref": {"id": barrier_id, "version": str(int(current.ref.version) + 1)},
                "state": "retired",
                "control_basis_refs": [
                    *thaw(current.record["control_basis_refs"]),
                    *(thaw(b) for b in superseding_basis),
                ],
            }
            return self._append(record)

    def covering(
        self,
        gate: str,
        artifacts: frozenset[ArtifactKey],
        resources: frozenset[RecordVersion],
        tenant_id: str | None,
        product: str | None = None,
    ) -> tuple[Barrier, ...]:
        """Every effective barrier that withholds this release at ``gate``."""
        return tuple(
            b for b in self.barriers() if b.covers(gate, artifacts, resources, tenant_id, product)
        )

    def _head(self, barrier_id: str, expected: RecordVersion) -> Barrier:
        history = self._history.get(barrier_id)
        if not history:
            raise Refused("barrier_absent", barrier_id)
        if history[-1].ref != expected:
            raise Refused("barrier_stale", f"{barrier_id} head is {history[-1].ref.version}")
        return history[-1]

    def _append(self, record: dict[str, Any]) -> Barrier:
        barrier = Barrier(accepted(SERVING_BARRIER, record, barrier_problems))
        self._history[barrier.ref.id].append(barrier)
        return barrier


__all__ = ["EFFECTIVE", "Barrier", "BarrierBook", "barrier_problems", "scope_problems"]
