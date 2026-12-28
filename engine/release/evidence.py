"""Evidence classes: what layer an observation actually comes from (ADR-220 §1).

Every compatibility observation and operational record carries exactly one class. A check asks
for the class it needs and accepts that class only: a ``design`` (paper) record never passes, and
a ``fixture`` observation never stands in for ``staging``, ``live`` or ``human`` evidence. There
is no ordering in which one class implies another. This package only ever produces ``fixture``
observations; the other classes are recorded by their own gated owners (DEFERRALS D-OPS04-2…).
"""

from __future__ import annotations

from typing import Final

DESIGN: Final = "design"
FIXTURE: Final = "fixture"
STAGING: Final = "staging"
LIVE: Final = "live"
HUMAN: Final = "human"
EVIDENCE_CLASSES: Final = (DESIGN, FIXTURE, STAGING, LIVE, HUMAN)


class EvidenceClassError(ValueError):
    """An evidence class outside ``EVIDENCE_CLASSES``."""


def require_class(evidence_class: object) -> str:
    """``evidence_class`` when it is exactly one of ``EVIDENCE_CLASSES`` (a ``str``, never a
    subclass), else ``EvidenceClassError``."""
    if type(evidence_class) is not str or evidence_class not in EVIDENCE_CLASSES:
        raise EvidenceClassError(f"unknown evidence class {evidence_class!r}")
    return evidence_class


def satisfies(evidence_class: str, required: str) -> bool:
    """Whether evidence of ``evidence_class`` is the ``required`` class: exact equality only, and
    a design record satisfies nothing."""
    require_class(required)
    return evidence_class != DESIGN and evidence_class == required


__all__ = [
    "DESIGN",
    "EVIDENCE_CLASSES",
    "FIXTURE",
    "HUMAN",
    "LIVE",
    "STAGING",
    "EvidenceClassError",
    "require_class",
    "satisfies",
]
