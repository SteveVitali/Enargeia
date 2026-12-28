"""Evidence classes: what layer an observation actually comes from (ADR-220 §1).

Every compatibility observation and operational record carries exactly one class. A check asks
for the class it needs and accepts that class only: a ``design`` (paper) record never passes, and
a ``fixture`` observation never stands in for ``staging``, ``live`` or ``human`` evidence. There
is no ordering in which one class implies another.

Minting (ADR-222 §3): this package records only ``design`` and ``fixture`` evidence
(``MINTABLE``; ``require_mintable``). A ``staging``, ``live`` or ``human`` class is never the
caller's word: it needs a sealed observation from its named owner seam (``OBSERVATION_OWNERS``:
the G5 staging and live observers and the appointed human reviewer), and none is connected in
this ticket, so every such record is refused (``evidence_owner_unconnected``; DEFERRALS
D-OPS04-11). A check may still *ask* for those classes: nothing here can satisfy it.
"""

from __future__ import annotations

from typing import Final

DESIGN: Final = "design"
FIXTURE: Final = "fixture"
STAGING: Final = "staging"
LIVE: Final = "live"
HUMAN: Final = "human"
EVIDENCE_CLASSES: Final = (DESIGN, FIXTURE, STAGING, LIVE, HUMAN)
MINTABLE: Final = frozenset({DESIGN, FIXTURE})
# The owner seam that would seal each observed class; none is connected (D-OPS04-11).
OBSERVATION_OWNERS: Final = {
    STAGING: "G5 staging observer",
    LIVE: "G5 live observer",
    HUMAN: "appointed human reviewer",
}


class EvidenceClassError(ValueError):
    """An evidence class outside ``EVIDENCE_CLASSES``."""


def require_class(evidence_class: object) -> str:
    """``evidence_class`` when it is exactly one of ``EVIDENCE_CLASSES`` (a ``str``, never a
    subclass), else ``EvidenceClassError``."""
    if type(evidence_class) is not str or evidence_class not in EVIDENCE_CLASSES:
        raise EvidenceClassError(f"unknown evidence class {evidence_class!r}")
    return evidence_class


def require_mintable(evidence_class: object) -> str:
    """``evidence_class`` when this package may record it (``MINTABLE``); a ``staging``,
    ``live`` or ``human`` class is refused until its owner seam is connected (module docstring).
    """
    found = require_class(evidence_class)
    if found not in MINTABLE:
        raise EvidenceClassError(
            f"evidence_owner_unconnected: {found} evidence needs a sealed observation from the"
            f" {OBSERVATION_OWNERS[found]}, which is not connected (D-OPS04-11)"
        )
    return found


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
    "MINTABLE",
    "OBSERVATION_OWNERS",
    "STAGING",
    "EvidenceClassError",
    "require_class",
    "require_mintable",
    "satisfies",
]
