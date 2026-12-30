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
# The run environments that observe something outside a fixture, each with the one evidence class
# its results carry (E201 evaluation runs). A run environment not listed here, a fixture one or
# one nobody declared, is "never an actual study result" (engine.evaluation_runs).
OBSERVED_AS: Final = MappingProxyType(
    {"admitted_source": "source_observed", "human_study": "human_observed"}
)
UNEXECUTED: Final = "design_expected_unexecuted"
# The discretion modes whose recurring work runs no model (07 §8.1: D0, D1).
MODEL_FREE_MODES: Final = frozenset({"D0", "D1"})
MODEL_METHODS: Final = frozenset({"fixed_model", "adaptive_proposal"})
# The study readout's word that supports a claim in its scope (E201); every other word, and no
# study readout at all, is descriptive or undecided.
ELIGIBLE: Final = "eligible_scoped"
# What an emitting rule's program may say of where its assertion came from (D202 ``origin``): a
# program that runs no model maps; one that runs a model may also infer. A native field and an
# adjudication are never a program's own output.
MAPPED: Final = "source_semantic_mapping"
ORIGINS_OF: Final = MappingProxyType(
    {True: frozenset({MAPPED}), False: frozenset({MAPPED, "inference"})}
)
# The D201 extent words of each inherited F3 one: the lossless bridge of C202. A word without a
# counterpart ("()") bridges nothing.
BOUNDS_AS: Final = MappingProxyType(
    {
        "closed_point": "closed_point",
        "closed_open": "[)",
        "open_closed": "(]",
        "closed_closed": "[]",
        "unknown": "unknown",
    }
)
DOMAIN_AS: Final = MappingProxyType(
    {"calendar_date": "date", "local_datetime": "local", "absolute_instant": "instant"}
)
# The evaluation owner's reasons that only name something (ADR-256 §7, ADR-257). Every other
# reason, one nobody has listed here too, stands against relying on the result.
CHARTER_SUPERSEDED: Final = "charter_superseded"
NAMED_ONLY: Final = frozenset({CHARTER_SUPERSEDED, "lock_milestone_readout_superseded"})
