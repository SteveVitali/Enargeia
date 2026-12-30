"""The E201 ``ResourceState`` of a baseline comparison.

It names the exact comparison judged now, everything that stands between it and a scoped claim, each
recorded promotion proposal with how it stands now, and the bounded investigation of an unresolved
method: its next action, or ``investigation_unrecorded``. Its one action is a promotion proposal,
blocked for this caller by whatever would refuse any proposal of theirs now.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import bounded_omission
from engine.method_comparison import (
    Comparison,
    InvestigationState,
    MethodComparisons,
    PromotionProposal,
)

from ..capability_catalog import Catalog
from ..evaluation_runs import etag, wire_ref
from ..registration import GrantScope
from ..resources import action, wire_time

PROPOSAL_ROLE: Final = "independent evaluation reviewer"
_ELIGIBLE: Final = "eligible_scoped"


def comparison_omissions(
    comparison: Comparison,
    proposals: Sequence[PromotionProposal],
    investigations: Sequence[InvestigationState],
) -> list[str]:
    """What the read must keep naming (module docstring), each within the wire's 256 characters."""
    named = list(comparison.omissions)
    named += [f"remaining_obligation:{r['kind']}:{r['id']}" for r in comparison.obligations]
    for proposal in proposals:
        standing = MethodComparisons.standing(proposal, comparison)
        identifier = proposal.review.ref["id"]
        named.append(f"proposal:{proposal.decision}:{standing}:{proposal.arm_id}:{identifier}")
    for state in investigations:
        named.append(f"investigation:{state.head.body['action']}:{state.investigation_id}")
        study = state.head.body["next_study_ref"]
        if study is not None:
            named.append(f"next_study:{study['id']}:{study['version']}")
    if not investigations and comparison.eligibility != _ELIGIBLE:
        named.append("investigation_unrecorded")
    return list(dict.fromkeys(bounded_omission(text) for text in named))


def comparison_state(
    comparison: Comparison,
    omissions: Sequence[str],
    grant: GrantScope,
    now: datetime,
    operations: Catalog,
    blocked: str | None,
) -> dict[str, Any]:
    heads = tuple(wire_ref(ref) for arm in comparison.arms
                  for ref in (arm.outcome.binding.ref, arm.readout_ref))  # fmt: skip
    return {
        "ref": wire_ref(comparison.ref).wire(),
        "etag": etag(comparison.ref),
        "lifecycle": comparison.eligibility,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": [
            action(
                operations,
                grant,
                "c201_ui18_4",
                None if blocked is None else bounded_omission(blocked),
                PROPOSAL_ROLE,
                tuple(dict.fromkeys(heads)),
            )
        ],
        "links": [
            {
                "rel": "evaluation",
                "operation_id": "sem_c07_2",
                "resource_id": str(arm.outcome.binding.ref["id"]),
            }
            for arm in comparison.arms
        ],
    }
