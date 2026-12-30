"""What an approving promotion proposal must rest on (E201 SP-CLAIM), judged on the comparison.

``approval_problem`` names the first thing that stands against proposing one arm (422), or ``None``.
It only ever removes: no cost, no count and no reviewer turns an ineligible comparison into a claim.

1. The comparison itself: every blocker it names, then its own claim eligibility.
2. The arm: the run owner decided ``pass`` under an adopted threshold policy; nothing here applies a
   threshold (none is adopted, and the packet's proposed ones are not used).
3. Its cost: at least one actual readout of this arm alone. A cheaper arm is not thereby better, so
   costs are never ranked.
4. Least autonomy: when a less autonomous arm also passed, the more autonomous one needs a recorded
   incremental benefit under the same scope. No owner records one, so it is refused.
"""

from __future__ import annotations

from .records import ComparedArm, Comparison
from .vocabulary import ELIGIBLE, METHODS, PASS


def approval_problem(comparison: Comparison, candidate: ComparedArm) -> str | None:
    if comparison.blockers:
        return f"claim_blocked:{comparison.blockers[0]}"
    if comparison.eligibility != ELIGIBLE:
        return f"claim_{comparison.eligibility}"
    if candidate.result != PASS:
        return f"candidate_result_{candidate.result}"
    if not candidate.cost_known:
        return "candidate_cost_unknown"
    rank = METHODS.index(candidate.method)
    if any(a.result == PASS and METHODS.index(a.method) < rank for a in comparison.arms):
        return "incremental_benefit_unrecorded"
    return None
