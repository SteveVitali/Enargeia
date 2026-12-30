"""The closed vocabulary of the economics owner, each value pinned to its E201 or F201 source.

The stage, rate-basis, readout-basis and line-basis enums are the E201 ``EconomicScenario`` and
``CostReadout`` definitions' (``docs/design/engine-phase2/E201-contracts.json``). The categories a
scenario readout always leaves unpriced are the F201 E201 binding's (``F201-economics.json``
``/E201_binding/static_profiles/*/expected_readout/unpriced_categories``): an ``EconomicScenario``
has no field that could price them. The lifecycle and runtime dimensions of a method decision are
O208 §6's (REQ-P2-REFINE-0003). Nothing here is a price, rate, volume, cap or threshold.
"""

from __future__ import annotations

from typing import Final

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
SCENARIO_KIND: Final = "EconomicScenario"
READOUT_KIND: Final = "CostReadout"
SCENARIO_BASIS: Final = "scenario_not_actual"
SHORT: Final = 256
LONG: Final = 4096
LIST_MAX: Final = 1000

STAGES: Final = (
    "discovery", "acquisition", "extraction", "semantic", "resolution", "query", "storage",
    "egress", "review", "correction", "recovery", "deletion", "backfill",
)  # fmt: skip
RATE_BASES: Final = ("assumed", "quoted", "observed", "unknown")
READOUT_BASES: Final = ("actual", "scenario", "mixed_explicit")
LINE_BASES: Final = ("actual", "scenario", "unknown")

# The stage of the clause "One matching volume joins exactly one semantic rate per scenario" (F201
# ``scenario_unit_mapping``, ADR-253 §1).
SEMANTIC_STAGE: Final = "semantic"
# The two names of the packet's all-attempt volume, taken from F201 ``scenario_unit_mapping``: the
# owner dimension and its legacy name ("Legacy name means ALL attempted_task including retries").
# Such a volume already counts first attempts, retries, failed and unsettled attempts, so its
# scenario's retry multiplier is 1 (F201 retry convention). No other name is known to count every
# attempt: what any other volume counts is the caller's declaration (ADR-252 §2).
ALL_ATTEMPT_DIMENSIONS: Final = frozenset({"attempted_task", "semantic_tasks_month"})
# The unit the same mapping gives that volume: one stage has one price per attempt (F201-R3).
ATTEMPT_UNIT: Final = "attempt"
# Stored work a retry does not repeat: the scenario multiplier never applies to it (ADR-250 §3).
NOT_RETRIED_STAGES: Final = frozenset({"storage"})

# The categories every scenario readout lists unpriced, in the F201 oracle's order (ADR-250 §2).
# ``recovery``, ``deletion`` and ``backfill`` are also stages: a scenario that prices that stage
# prices that category. ``all_other_stages`` stands for the stages the scenario names no rate for.
SCENARIO_UNPRICED: Final = (
    "source_fees", "independent_evaluation", "onboarding", "tax_FX", "paid_human_staff",
    "incidents_other_than_stipulated_hours", "recovery", "deletion", "backfill",
    "fixed_overhead_not_in_semantic_only_owner_scenario", "all_other_stages",
)  # fmt: skip
ALL_OTHER_STAGES: Final = "all_other_stages"

# The F201 ``cash`` model's categories of an all-in account (``C_all``); an unpriced one makes
# the whole cost unknown.
CASH_CATEGORIES: Final = (
    "hosting", "storage", "requests", "network", "OCR", "model", "browser", "geocode",
    "source_fees", "backfill", "backup", "security", "tools", "research_build", "support",
    "acquisition", "tax_FX", "oneoffs",
)  # fmt: skip

# A cash entry's statuses (G6 ``CashEntry``); only ``paid`` and ``reconciled`` are paid cash.
CASH_STATUSES: Final = ("estimated", "committed", "paid", "reconciled", "unknown", "disputed")
PAID_STATUSES: Final = frozenset({"paid", "reconciled"})
CASH_DIRECTIONS: Final = ("outflow", "refund", "inflow")

# An attempt's outcome as the accounting reads it; an unresolved one reserves its exposure.
ATTEMPT_STATES: Final = (
    "succeeded", "failed", "cancelled", "retried", "rejected", "outcome_unknown", "unsettled",
)  # fmt: skip
UNRESOLVED_ATTEMPTS: Final = frozenset({"outcome_unknown", "unsettled"})

# What every result resting on evidence, adoption or readout references says about them: each was
# decoded as a full E201 ``Ref`` and none was resolved, so the thing it names may not exist or may
# not say what the caller claims (ADR-252 §3; the resolver is owed, D-EVAL03-4, D-EVAL03-5).
EVIDENCE_UNRESOLVED: Final = "evidence_references_decoded_not_resolved"

# A figure's evidence basis; only ``actual`` is measured.
FIGURE_BASES: Final = ("actual", "scenario", "unknown")

# O208 §6: what a shared-versus-specialized method decision compares.
RUNTIME_DIMENSIONS: Final = (
    "precision", "recall", "useful_coverage", "retrieval_group_behavior",
    "inference_index_compute_storage_cost", "uncertainty", "scale",
)  # fmt: skip
LIFECYCLE_DIMENSIONS: Final = (
    "onboarding_configuration", "shared_specialized_code_and_tests",
    "labels_training_calibration", "monitoring_drift", "dependency_provider_upgrades",
    "maintenance_migration", "correction_repair_labor",
)  # fmt: skip
POLICY_CLASSES: Final = ("shared", "domain_conditioned", "family_specific", "specialized")
