"""The closed values the check reads, each the contracts' own (C202, 07 §8, 10 "realms")."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

ACTIVATION_KIND: Final = "ActivationBinding"
PROMOTION_KIND: Final = "PromotionDecision"
REPLAY_KIND: Final = "ReplayImpact"
REVIEW_KIND: Final = "SemanticReviewDecision"
EVALUATION_KIND: Final = "EvaluationBinding"
ASSERTION_KIND: Final = "AssertionProposalV2"

# The one activation environment each realm runs under. A realm not listed has none, so a
# synthetic realm never authorizes production and production never takes a fixture activation.
SYNTHETIC: Final = "synthetic_contract_fixture"
PRODUCTION: Final = "production"
ENVIRONMENT_OF: Final = MappingProxyType(
    {
        "synthetic": SYNTHETIC,
        "synthetic-fixture": SYNTHETIC,
        "evaluation": "evaluation",
        "production": PRODUCTION,
    }
)
# The run environments whose observations are fixtures only (E201 evaluation run environments):
# "never an actual study result" (engine.evaluation_runs).
FIXTURE_RUNS: Final = frozenset({"synthetic", "runtime_fixture"})
UNEXECUTED: Final = "design_expected_unexecuted"
# The discretion modes whose recurring work runs no model (07 §8.1: D0, D1).
MODEL_FREE_MODES: Final = frozenset({"D0", "D1"})
MODEL_METHODS: Final = frozenset({"fixed_model", "adaptive_proposal"})
# The study readout's word that supports a claim in its scope (E201); every other word, and no
# study readout at all, is descriptive or undecided.
ELIGIBLE: Final = "eligible_scoped"
# The evaluation owner's reasons that only name something (ADR-256 §7, ADR-257). Every other
# reason, one nobody has listed here too, stands against relying on the result.
CHARTER_SUPERSEDED: Final = "charter_superseded"
NAMED_ONLY: Final = frozenset({CHARTER_SUPERSEDED, "lock_milestone_readout_superseded"})
