"""The closed vocabulary of the E201 evaluation design kinds this package records.

Every member list and enumeration is copied from the pinned E201 contracts (``$defs``
``FrameDraft``, ``LabelDecision``, ``EvaluationMetricPolicy``, ``EvaluationSplitPolicy``,
``EvaluationRubric``, ``EvaluationOpportunityManifest``, ``StrataPolicy``, ``EvaluationRuleSet``,
``MinimumSamplePolicy``, ``ConfidenceMethod``, ``PromotionPredicate`` and the shared ``Ref``); the
tests check each closed decoder against the one schema validator over a registry extended with that
definition. Nothing here is a default value of a threshold, budget, label or appointment.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
C202: Final = "urn:enargeia:design:phase2:C202:contracts:1"

# The six closed authoring kinds (E201 ``AuthoringArtifactInput`` oneOf 2-7): each version is an
# ``AuthoredDocument`` whose mutable draft head moves only by ``expected_previous`` CAS.
MANIFEST_KIND: Final = "EvaluationOpportunityManifest"
STRATA_KIND: Final = "StrataPolicy"
RULES_KIND: Final = "EvaluationRuleSet"
MINIMUM_SAMPLE_KIND: Final = "MinimumSamplePolicy"
CONFIDENCE_KIND: Final = "ConfidenceMethod"
PROMOTION_KIND: Final = "PromotionPredicate"
AUTHORED_KINDS: Final = (
    MANIFEST_KIND,
    STRATA_KIND,
    RULES_KIND,
    MINIMUM_SAMPLE_KIND,
    CONFIDENCE_KIND,
    PROMOTION_KIND,
)

# The five operation-owned kinds (their own E201 routes).
FRAME_KIND: Final = "FrameDraft"
LABEL_KIND: Final = "LabelDecision"
METRIC_KIND: Final = "EvaluationMetricPolicy"
SPLIT_KIND: Final = "EvaluationSplitPolicy"
RUBRIC_KIND: Final = "EvaluationRubric"
OWNED_KINDS: Final = (FRAME_KIND, LABEL_KIND, METRIC_KIND, SPLIT_KIND, RUBRIC_KIND)

# Derived records: their refs are server-made, never authored.
OPPORTUNITY_KIND: Final = "EvaluationOpportunity"
ASSIGNMENT_MANIFEST_KIND: Final = "EvaluationAssignmentManifest"
PARTITION_KIND: Final = "EvaluationPartition"
STRATUM_KIND: Final = "EvaluationStratum"
CONTAMINATION_KIND: Final = "EvaluationContaminationCheck"
FREEZE_DECISION_KIND: Final = "EvaluationFreezeDecision"
ADJUDICATION_KIND: Final = "LabelAdjudication"

QUERY_IDS: Final = tuple(f"Q{n:02d}" for n in range(1, 18))
CORRECTION_IDS: Final = tuple(f"C{n:02d}" for n in range(1, 15))

VERDICTS: Final = ("supported", "unsupported", "unknown", "disputed", "not_applicable")
TRUTH_BASES: Final = (
    "synthetic_expected",
    "independent_native",
    "independent_human",
    "model_proxy",
)
# Only these bases are independent truth; a model proxy or a synthetic expected answer never is.
INDEPENDENT_BASES: Final = frozenset({"independent_native", "independent_human"})
TRUTH_VERDICTS: Final = (
    "supported",
    "contradicted",
    "uncertain",
    "undecidable",
    "unavailable",
    "not_applicable",
)
REASON_REQUIRED: Final = frozenset({"uncertain", "undecidable", "unavailable"})

METRICS: Final = (
    "forbidden_leakage",
    "fabrication",
    "grain_error",
    "equality_error",
    "temporal_error",
    "correction_error",
    "unsupported_meaning",
    "precision",
    "recall",
    "yield",
    "abstention",
    "latency",
    "cash_cost",
    "human_work",
)
AGGREGATIONS: Final = ("count", "ratio", "mean", "p50", "p95", "sum")
DIRECTIONS: Final = ("at_most", "at_least", "report_only")
# A metric with one of these directions decides; its threshold must be an adopted value.
GATING_DIRECTIONS: Final = frozenset({"at_most", "at_least"})
UNKNOWN_RULE: Final = "report_separately_never_zero"
FIXED_ERROR_PRIORITY: Final = (
    "forbidden/evidence/fabrication; grain/equality/time/correction; unsupported meaning; "
    "missed links/useful coverage; latency/cost at fixed quality"
)

GROUPING_DIMENSIONS: Final = (
    "source",
    "publisher",
    "jurisdiction",
    "domain",
    "time_window",
    "entity_cluster",
    "document_family",
)
PARTITIONS: Final = ("training", "development", "heldout")
CONTAMINATION_STATES: Final = ("passed", "failed", "unknown", "unexecuted")

RULE_OPERATORS: Final = ("eq", "in", "before", "after", "known", "unknown")
COMBINATIONS: Final = ("all", "any")
CONFIDENCE_METHODS: Final = ("exact_binomial", "wilson", "bootstrap_grouped", "descriptive_only")

# The opportunity members an eligibility rule or a stratum dimension may read (the scalar members
# of an ``EvaluationOpportunityManifest`` opportunity), and the manifest member each split grouping
# dimension is judged by. ``publisher`` has no manifest member: a split grouped by it cannot be
# verified and is never frozen (ADR-225 §4). ``domain`` is judged by ``family_id`` (the
# opportunity's record family; a reading routed to the operator, ADR-226 §8, D-EVAL01A-6).
OPPORTUNITY_FIELDS: Final = (
    "opportunity_id",
    "family_id",
    "jurisdiction",
    "time_window",
    "entity_cluster",
    "document_family",
    "task_kind",
)
DIMENSION_MEMBER: Final = MappingProxyType(
    {
        "source": "source_refs",
        "publisher": None,
        "jurisdiction": "jurisdiction",
        "domain": "family_id",
        "time_window": "time_window",
        "entity_cluster": "entity_cluster",
        "document_family": "document_family",
    }
)

LIST_MAX: Final = 1000
SHORT: Final = 256
LONG: Final = 4096
