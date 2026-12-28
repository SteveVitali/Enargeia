"""Migration, release, runbook, canary, restore and incident records that keep their evidence class
(ADR-220 §6; OPS04 AC4; G5 §§4-6).

``OperationalBook`` is append-only. Each ``OperationalRecord`` names its kind, its exact subject
(a release digest, a migration, a runbook), the evidence class that produced it
(``evidence.EVIDENCE_CLASSES``), whether it was actually observed, its outcome and its observer.
A ``design`` record is a plan or a paper check: it is recorded, never observed, and never passes.

``require_pass(kind, subject, evidence_class)`` is the one operational reliance check: the
latest record of that kind and subject at exactly that evidence class, observed or not, is an
observed ``passed`` one, and no failed record of that kind and subject (any class) was recorded
after it: a later failed record, or a later unobserved one at the class, invalidates an earlier
pass, which never stays green
(ADR-222 §4). A fixture record never satisfies a staging, live or human requirement. Records are
minted only at the ``design`` and ``fixture`` classes (``evidence.require_mintable``, D-OPS04-11).

Incidents follow G5 §6: detected → contained → assessed → recovering → scoped_canary →
resolved, with awaiting_authority reachable from any open state. ``resolved`` needs evidence
recorded after the detection: a passing canary for the incident's subject at the required class
observed after the incident was detected (``canary_unobserved``) and a passing post-incident
review recorded after that canary (``review_unobserved``). The resolved incident keeps the class
it was resolved under (``Incident.resolved_class``) and the two records it relied on; queue
closure or a model's answer never resolves one.

Runbooks are G5 §5's RB1-RB7; a restore record names its runbook. Metric observations are G5
``MetricObservation``s: ``measured_only`` keeps ``measured`` ones; a ``synthetic`` or
``unknown`` observation never counts as measured.

Fixture layer, in process: the actual staging, live and human observations are their owners'
gated legs (D-OPS04-4).
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from .evidence import DESIGN, require_class, require_mintable, satisfies

KINDS: Final = ("migration", "release", "runbook_exercise", "canary", "restore", "incident_review")
OUTCOMES: Final = ("passed", "failed", "unknown")
RUNBOOKS: Final = ("RB1", "RB2", "RB3", "RB4", "RB5", "RB6", "RB7")
INCIDENT_STATES: Final = (
    "detected", "contained", "assessed", "recovering", "scoped_canary", "resolved",
    "awaiting_authority",
)  # fmt: skip
SEVERITIES: Final = ("P0", "P1", "P2")
_NEXT: Final = {
    "detected": frozenset({"contained", "awaiting_authority"}),
    "contained": frozenset({"assessed", "awaiting_authority"}),
    "assessed": frozenset({"recovering", "awaiting_authority"}),
    "recovering": frozenset({"scoped_canary", "awaiting_authority"}),
    "scoped_canary": frozenset({"resolved", "recovering", "awaiting_authority"}),
    "awaiting_authority": frozenset({"contained", "assessed", "recovering"}),
    "resolved": frozenset(),
}


class OperationalRefused(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class OperationalRecord:
    sequence: int
    kind: str
    subject: str
    evidence_class: str
    observed: bool
    outcome: str
    observer_id: str
    at: datetime
    evidence_refs: tuple[str, ...]
    runbook: str | None = None


@dataclass(frozen=True, slots=True)
class Incident:
    incident_id: str
    subject: str
    severity: str
    state: str
    history: tuple[tuple[str, datetime, str], ...]  # (state, at, actor)
    resolved_class: str | None = None
    resolved_on: tuple[int, ...] = ()  # the canary and review record sequences relied on


class OperationalBook:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[OperationalRecord] = []
        self._incidents: dict[str, Incident] = {}

    def record(
        self,
        kind: str,
        subject: str,
        evidence_class: str,
        *,
        observed: bool,
        outcome: str,
        observer_id: str,
        at: datetime,
        evidence_refs: Iterable[str] = (),
        runbook: str | None = None,
    ) -> OperationalRecord:
        require_mintable(evidence_class)
        if type(at) is not datetime or at.tzinfo is None or at.utcoffset() is None:
            raise OperationalRefused("time_invalid")
        if kind not in KINDS:
            raise OperationalRefused("kind_unknown")
        if outcome not in OUTCOMES:
            raise OperationalRefused("outcome_unknown")
        if type(observed) is not bool:
            raise OperationalRefused("observed_not_boolean")
        if evidence_class == DESIGN and observed:
            raise OperationalRefused("design_never_observed")
        if not subject or not observer_id:
            raise OperationalRefused("subject_and_observer_required")
        if kind == "restore" and runbook not in RUNBOOKS:
            raise OperationalRefused("runbook_required")
        refs = tuple(evidence_refs)
        if observed and not refs:
            raise OperationalRefused("evidence_required")
        with self._lock:
            entry = OperationalRecord(
                len(self._records) + 1, kind, subject, evidence_class, observed, outcome,
                observer_id, at, refs, runbook,
            )  # fmt: skip
            self._records.append(entry)
            return entry

    def records(self, kind: str | None = None) -> tuple[OperationalRecord, ...]:
        with self._lock:
            return tuple(r for r in self._records if kind is None or r.kind == kind)

    def passes(self, kind: str, subject: str, evidence_class: str) -> bool:
        """Whether the kind and subject pass at exactly this class (module docstring)."""
        return self._deciding_pass(kind, subject, evidence_class) is not None

    def _deciding_pass(
        self, kind: str, subject: str, evidence_class: str, *, after: datetime | None = None
    ) -> OperationalRecord | None:
        """The observed passed record that decides ``passes``, observed after ``after`` when
        given; ``None`` when the latest record at the class is not one, or a failed record of the
        kind and subject is later than it."""
        require_class(evidence_class)
        with self._lock:
            mine = [r for r in self._records if (r.kind, r.subject) == (kind, subject)]
        latest = None
        for r in mine:
            if r.evidence_class == evidence_class:
                latest = r
        if latest is None or not (
            latest.observed and latest.outcome == "passed"
            and satisfies(latest.evidence_class, evidence_class)
        ):  # fmt: skip
            return None
        if any(r.outcome == "failed" and r.sequence > latest.sequence for r in mine):
            return None
        if after is not None and not latest.at > after:
            return None
        return latest

    def require_pass(self, kind: str, subject: str, evidence_class: str) -> None:
        if not self.passes(kind, subject, evidence_class):
            raise OperationalRefused(f"{kind}_unobserved")

    # --- incidents ----------------------------------------------------------------------------

    def detect(
        self, incident_id: str, subject: str, severity: str, actor: str, at: datetime
    ) -> Incident:
        if severity not in SEVERITIES:
            raise OperationalRefused("severity_unknown")
        with self._lock:
            if incident_id in self._incidents:
                raise OperationalRefused("incident_exists")
            incident = Incident(
                incident_id, subject, severity, "detected", (("detected", at, actor),)
            )
            self._incidents[incident_id] = incident
            return incident

    def incident(self, incident_id: str) -> Incident:
        with self._lock:
            found = self._incidents.get(incident_id)
        if found is None:
            raise OperationalRefused("incident_unknown")
        return found

    def advance(
        self, incident_id: str, state: str, actor: str, at: datetime, *, evidence_class: str
    ) -> Incident:
        """Move an incident one G5 step; ``resolved`` needs the observed canary and review."""
        current = self.incident(incident_id)
        if state not in _NEXT.get(current.state, frozenset()):
            raise OperationalRefused("transition_undeclared")
        if type(at) is not datetime or at.tzinfo is None or at.utcoffset() is None:
            raise OperationalRefused("time_invalid")
        resolved_class: str | None = None
        resolved_on: tuple[int, ...] = ()
        if state == "resolved":
            require_class(evidence_class)
            detected = current.history[0][1]
            canary = self._deciding_pass("canary", current.subject, evidence_class, after=detected)
            if canary is None:
                raise OperationalRefused("canary_unobserved")
            review = self._deciding_pass(
                "incident_review", incident_id, evidence_class, after=canary.at
            )
            if review is None or not review.at <= at:
                raise OperationalRefused("review_unobserved")
            resolved_class, resolved_on = evidence_class, (canary.sequence, review.sequence)
        with self._lock:
            moved = Incident(
                current.incident_id, current.subject, current.severity, state,
                (*current.history, (state, at, actor)), resolved_class, resolved_on,
            )  # fmt: skip
            self._incidents[incident_id] = moved
            return moved


def measured_only(observations: Iterable[Mapping[str, Any]]) -> tuple[Mapping[str, Any], ...]:
    """The G5 metric observations whose status is exactly ``measured``."""
    return tuple(o for o in observations if o.get("status") == "measured")


__all__ = [
    "INCIDENT_STATES",
    "KINDS",
    "OUTCOMES",
    "RUNBOOKS",
    "SEVERITIES",
    "Incident",
    "OperationalBook",
    "OperationalRecord",
    "OperationalRefused",
    "measured_only",
]
