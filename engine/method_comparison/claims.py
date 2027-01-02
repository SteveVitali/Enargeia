"""What an approving promotion proposal must rest on (E201 SP-CLAIM), judged on the comparison.

``approval_problem`` names the first thing that stands against proposing one arm (422), or ``None``.
It only ever removes: no cost, no count and no reviewer turns an ineligible comparison into a claim.

0. The charter: one revised since the run supports no new claim, as it supports no new lock (409).
1. The comparison itself: every blocker it names. ``eligible_scoped`` is exactly no blocker.
2. The arm: the run owner decided ``pass`` under an adopted threshold policy; nothing here applies a
   threshold (none is adopted, and the packet's proposed ones are not used).
3. Its all-in cost (11 §3): a known amount charged to this arm alone, and a known whole. Nothing
   verifies a whole yet (D-EVAL03-2), so no cost supports an approval today. A cheaper arm is not
   thereby better, so costs are never ranked.
4. Least autonomy: when a less autonomous arm also passed, the more autonomous one needs a recorded
   incremental benefit under the same scope. No owner records one, so it is refused.
"""

from __future__ import annotations

from typing import Final

from .records import ComparedArm, Comparison
from .vocabulary import CHARTER_SUPERSEDED, METHODS, PASS

# The problems a cost owner's word removes: with no such owner they are unknown, not found.
COST_UNKNOWN: Final = frozenset({"candidate_cost_unknown", "candidate_whole_cost_unknown"})


def approval_problem(comparison: Comparison, candidate: ComparedArm) -> str | None:
    if comparison.charter_superseded:
        return CHARTER_SUPERSEDED
    if comparison.blockers:
        return f"claim_blocked:{comparison.blockers[0]}"
    if candidate.result != PASS:
        return f"candidate_result_{candidate.result}"
    if not candidate.cost_known:
        return "candidate_cost_unknown"
    if not candidate.whole_cost_known:
        return "candidate_whole_cost_unknown"
    rank = METHODS.index(candidate.method)
    if any(a.result == PASS and METHODS.index(a.method) < rank for a in comparison.arms):
        return "incremental_benefit_unrecorded"
    return None
