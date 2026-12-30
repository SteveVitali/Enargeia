"""The closed terms of the method comparison (E201 ``EvaluationComparison``, 11 §3-§4)."""

from __future__ import annotations

from typing import Final

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
COMPARISON_KIND: Final = "EvaluationComparison"
REVIEW_KIND: Final = "ReviewInput"
COST_KIND: Final = "CostReadout"
INVESTIGATION_KIND: Final = "MethodInvestigation"

LEAST_AUTONOMOUS: Final = "A0_least_autonomous"
# The experimental arms from the least to the most autonomous (11 §2).
METHODS: Final = (LEAST_AUTONOMOUS, "A1_fixed_model", "A2_bounded_adaptive_proposal")

APPROVE: Final = "approve"
DECISIONS: Final = (APPROVE, "reject", "abstain", "request_changes")

ELIGIBLE: Final = "eligible_scoped"
INCONCLUSIVE: Final = "inconclusive"
INVALIDATED: Final = "invalidated"
UNEXECUTED: Final = "unexecuted"
PASS: Final = "pass"  # C202 ``EvaluationBinding.result``: only the run owner's word

# The engineering owners a bounded investigation can name as its method executor (17 §5).
EXECUTORS: Final = ("C201", "C202", "D202")
ACTIONS: Final = ("adopt", "reject", "continue")
EARLY_INSTANT: Final = "instant_before_record"
CHANGED: Final = "evaluation_changed"
CHARTER_SUPERSEDED: Final = "charter_superseded"
# The most any count travels as: the largest integer every JSON reader holds exactly.
SAFE_INTEGER: Final = 2**53 - 1
