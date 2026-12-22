"""Retention dispositions and the residual evidence each one permits (F6 §5).

Every retained payload *and* residual identifier, map, hash, evaluation, recipient log, locator,
reason or aggregate needs its own disposition. ``disposition_problems`` states the F6 invariants
of one ``RetentionDisposition``: a retain/restrict decision needs actual basis evidence, scoped
fields, readers and copies and a finite ``review_at``; delete and requires_decision keep nothing;
``identification_precision`` bounds which residual classes may be listed.

``Residual`` names one representation a layer keeps after its action (a tombstone, a lookup hash,
a coarse barrier, a process outcome), and ``residual_refusal`` says why its disposition does not
permit it now (``None``: permitted). The three F6 cases are: subject-level residuals only under
``subject`` precision; only coarse scope and process outcome under ``coarse``; nothing under
``none``. A hash is subject-level: equality of a hashed representation is no exemption. A passed
``review_at`` needs a fresh disposition, never permanent custody; a passed ``hard_expiry`` ends it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.use_policy import RecordVersion, aware

from .records import RETENTION_DISPOSITION, accepted, time_of

RETAINING: Final = ("retain", "restrict_retained")
SUBJECT_RESIDUALS: Final = frozenset({"subject_selector", "lookup_hash", "recoverable_map"})
COARSE_RESIDUALS: Final = frozenset({"coarse_scope", "process_outcome"})
RESIDUAL_KINDS: Final = SUBJECT_RESIDUALS | COARSE_RESIDUALS
_PERMITTED_BY_PRECISION: Final = {
    "subject": RESIDUAL_KINDS,
    "coarse": COARSE_RESIDUALS,
    "none": frozenset(),
}


def disposition_problems(record: Mapping[str, Any]) -> list[str]:
    """The F6 semantic invariants of one ``RetentionDisposition`` (empty: none violated)."""
    problems = []
    decision = record["decision"]
    retained = set(record["retained_fields_or_classes"])
    if decision in RETAINING:
        for name in ("basis_evidence", "policy_or_authority_refs", "retained_fields_or_classes",
                     "readers_processors", "copy_scope"):  # fmt: skip
            if not record[name]:
                problems.append(f"{decision}_needs_{name}")
        if record["review_at"] is None:
            problems.append(f"{decision}_needs_finite_review_at")
    else:
        if retained:
            problems.append(f"{decision}_keeps_no_retained_class")
    if decision == "requires_decision" and not (
        record["conflicts"] or record["unknown_owner_reason"]
    ):
        problems.append("requires_decision_names_its_conflict_or_unknown_owner")
    review, expiry = time_of(record["review_at"]), time_of(record["hard_expiry"])
    if review is not None and expiry is not None and review > expiry:
        problems.append("review_after_hard_expiry")
    forbidden = (retained & RESIDUAL_KINDS) - _PERMITTED_BY_PRECISION[
        record["identification_precision"]
    ]
    for kind in sorted(forbidden):
        problems.append(f"precision_{record['identification_precision']}_forbids_{kind}")
    return problems


@dataclass(frozen=True, slots=True)
class Disposition:
    """One accepted ``RetentionDisposition`` (read-only record)."""

    record: Mapping[str, Any]

    @property
    def ref(self) -> RecordVersion:
        ref = self.record["ref"]
        return RecordVersion(ref["id"], ref["version"])

    @property
    def decision(self) -> str:
        return str(self.record["decision"])

    @property
    def precision(self) -> str:
        return str(self.record["identification_precision"])

    @property
    def replay_level(self) -> str:
        return str(self.record["replay_level"])

    def retains_now(self, now: datetime) -> bool:
        """Whether this disposition currently permits keeping what it lists."""
        return _expiry_refusal(self.record, aware(now)) is None and self.decision in RETAINING


def accept_disposition(raw: object) -> Disposition:
    """``raw`` as an accepted disposition (``RecordRejected`` otherwise)."""
    return Disposition(accepted(RETENTION_DISPOSITION, raw, disposition_problems))


@dataclass(frozen=True, slots=True)
class Residual:
    """One representation a layer keeps after acting, under its own disposition. ``manifest``
    names the affected lineage manifest whose subject or selector it keeps (ADR-134 §4); only a
    coarse residual resting on the barrier's own control disposition may name none."""

    kind: str
    disposition: RecordVersion
    description: str
    manifest: RecordVersion | None = None

    def __post_init__(self) -> None:
        if self.kind not in RESIDUAL_KINDS:
            raise ValueError(f"unknown residual kind {self.kind!r}")
        if type(self.disposition) is not RecordVersion:
            raise TypeError("a residual names its disposition's exact RecordVersion")
        if self.manifest is not None and type(self.manifest) is not RecordVersion:
            raise TypeError("a residual names its manifest's exact RecordVersion")


def _expiry_refusal(record: Mapping[str, Any], now: datetime) -> str | None:
    expiry = time_of(record["hard_expiry"])
    if expiry is not None and now >= expiry:
        return "hard_expiry_passed"
    review = time_of(record["review_at"])
    if review is not None and now >= review:
        return "review_overdue"
    return None


def residual_refusal(
    residual: Residual, disposition: Disposition | None, now: datetime
) -> str | None:
    """Why ``disposition`` does not permit ``residual`` at ``now`` (``None``: it does)."""
    if disposition is None or disposition.ref != residual.disposition:
        return "disposition_missing"
    record = disposition.record
    if disposition.decision not in RETAINING:
        return "disposition_does_not_retain"
    if residual.kind not in _PERMITTED_BY_PRECISION[disposition.precision]:
        return f"precision_{disposition.precision}_forbids_{residual.kind}"
    if residual.kind not in record["retained_fields_or_classes"]:
        return "class_not_retained"
    return _expiry_refusal(record, aware(now))


__all__ = [
    "COARSE_RESIDUALS",
    "RESIDUAL_KINDS",
    "RETAINING",
    "SUBJECT_RESIDUALS",
    "Disposition",
    "Residual",
    "accept_disposition",
    "disposition_problems",
    "residual_refusal",
]
