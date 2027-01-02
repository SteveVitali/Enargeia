"""Same-frame method comparisons, promotion proposals and bounded investigations (ADR-259).

``MethodComparisons`` (``registry``) judges, on every read, the one E201 ``EvaluationComparison`` of
each completed evaluation run and appends independent promotion proposals and bounded
investigations. ``frames`` proves that arms were measured on the same frame, ``metrics`` states the
run owner's accounting as ``MetricReadout``s, ``costs`` checks the cost evidence cited beside them,
``comparison`` names everything that stands against a scoped claim, ``claims`` what an approving
proposal must rest on and ``investigations`` the record of an unresolved method. ``records`` holds
the values and the two seams (``ArmMethods``, ``ArmCosts``; none connected in production).

Nothing here computes a metric or a cost, applies a threshold, promotes, activates or confers a
scope: C202's promotion owner stays the only writer of those.
Layer ``method_comparison -> evaluation_runs, evaluation_design, economics``.
"""

from .claims import approval_problem
from .comparison import comparison_id_of
from .frames import FrameIdentity, accounting_problems, frame_differences, frame_identity
from .metrics import INTERVAL_METRICS, interval_readouts, study_readouts
from .records import (
    ArmCosts,
    ArmMethods,
    ComparedArm,
    Comparison,
    InvestigationDraft,
    InvestigationState,
    PromotionProposal,
)
from .registry import MethodComparisons
from .vocabulary import COMPARISON_KIND, INVESTIGATION_KIND, METHODS

__all__ = [
    "COMPARISON_KIND",
    "INTERVAL_METRICS",
    "INVESTIGATION_KIND",
    "METHODS",
    "ArmCosts",
    "ArmMethods",
    "ComparedArm",
    "Comparison",
    "FrameIdentity",
    "InvestigationDraft",
    "InvestigationState",
    "MethodComparisons",
    "PromotionProposal",
    "accounting_problems",
    "approval_problem",
    "comparison_id_of",
    "frame_differences",
    "frame_identity",
    "interval_readouts",
    "study_readouts",
]
