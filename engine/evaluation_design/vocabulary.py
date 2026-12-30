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

# --- the prospective study protocol (E201 ``StudyProtocolV1``, EVAL01B, ADR-230) ----------------
# A closed authoring kind (``AuthoringArtifactInput`` oneOf 9) with its own relational checks
# (``x-study-protocol``; ``study_methods``, ``study_frame``): it is not one of the six generic
# authored kinds, though it shares their ``expected_previous`` compare-and-set.
PROTOCOL_KIND: Final = "StudyProtocolV1"
READOUT_KIND: Final = "StudyReadout"
ANALYTIC_ROLES: Final = (
    "development",
    "calibration",
    "untouched_representative",
    "purposive_challenge",
)
UNTOUCHED: Final = "untouched_representative"
CHALLENGE: Final = "purposive_challenge"
SAMPLING_DESIGNS: Final = ("finite_census", "probability_sample", "purposive_challenge")
SELECTION_METHODS: Final = (
    "complete_enumeration",
    "independent_bernoulli",
    "stratified_cluster_probability",
    "purposive_selection",
)
WEIGHT_RULES: Final = ("unit_census", "inverse_inclusion_probability", "none_descriptive")
CLAIM_SCOPES: Final = ("finite_frame_only", "sampled_population", "descriptive_only")
EXPOSURE_STATES: Final = ("unexposed", "exposed", "unknown")
EXPOSURE_KINDS: Final = (
    "none",
    "public_diagnostic",
    "candidate_training",
    "candidate_selection",
    "prior_evaluation",
    "unknown",
)
TEMPORAL_CLAIMS: Final = ("prospective", "retrospective_descriptive")
ESTIMATORS: Final = (
    "census_ratio",
    "hajek_ipw_ratio",
    "horvitz_thompson_total",
    "descriptive_only",
)
OUTCOME_CODINGS: Final = (
    "correct_is_one",
    "material_error_is_one",
    "useful_is_one",
    "numeric_measure",
)
UNKNOWN_HANDLING: Final = "retain_identification_bounds"
INTERVAL_METHODS: Final = (
    "none_descriptive",
    "finite_census_bounds",
    "exact_binomial_independent",
    "grouped_design_bootstrap",
)
# The interval methods that make a confidence claim (they need alpha, a confidence level, a
# tail and a multiplicity allocation); the other two are descriptive or identification bounds.
INFERENTIAL_METHODS: Final = frozenset({"exact_binomial_independent", "grouped_design_bootstrap"})
TAILS: Final = ("none", "lower", "upper", "two_sided")
STUDY_GROUPING_DIMENSIONS: Final = (
    "publisher_lineage",
    "copy_cluster",
    "entity_cluster",
    "revision_family",
    "correction_family",
    "sampling_unit",
    "source_cycle",
)
VARIANCE_BASES: Final = ("not_applicable", "independent_units", "sampling_design_clusters")
INSUFFICIENT_GROUPS_ACTION: Final = "descriptive_inconclusive"
MULTIPLICITY_METHODS: Final = ("fixed_bonferroni", "no_inferential_claim")
STOPPING_MODES: Final = ("fixed_n", "fixed_end_time")
LOOK_PURPOSES: Final = ("final_inference", "harm_only")
HARM_STOP_RESULT: Final = "inconclusive_preserve_all_attempts"
POWER_CLAIMS: Final = ("superiority", "noninferiority")
UNKNOWN_POLICY: Final = "preserve_unknown_and_block_dependent_claim"
# The protected groups of an opportunity (E201 ``StudyOpportunity``): none may span two
# analytic roles or two physical partitions (``required_group_disjointness``).
PROTECTED_GROUPS: Final = (
    "dependence_group_id",
    "copy_cluster_id",
    "entity_cluster_id",
    "revision_family_id",
    "correction_family_id",
)
# What a protocol row states it depends on: rows sharing any of these values are one independent
# group (``independence``; ADR-263 §1). ``None`` joins nothing.
UNIT_MEMBERS: Final = ("sampling_unit_id", *PROTECTED_GROUPS)
# The opportunity member that carries each grouping dimension an interval plan may resample
# (``None``: no ``StudyOpportunity`` member carries it, so it names no exact sampled group;
# ADR-231 §3).
GROUPING_MEMBER: Final = MappingProxyType(
    {
        "publisher_lineage": "publisher_lineage_id",
        "copy_cluster": "copy_cluster_id",
        "entity_cluster": "entity_cluster_id",
        "revision_family": "revision_family_id",
        "correction_family": "correction_family_id",
        "sampling_unit": "sampling_unit_id",
        "source_cycle": None,
    }
)

# --- the first-complete milestone protocol (O207 ``MilestoneProtocolV1`` with the O208 overlay,
# PROOF03A, ADR-238) -----------------------------------------------------------------------------
# The one milestone kind a browser or API client may author (E201 ``AuthoringArtifactInput``
# oneOf 10, ``x-milestone-storage.authorable_kinds``): its ref names the O207 schema URI and its
# digest is the SHA-256 of the whole body's engine-cjson bytes (``x-milestone-storage.identity``:
# "whole-body engine-cjson excluding no fields"). ``DraftProductionV1`` and ``MilestoneReadoutV1``
# are trusted worker outputs, never authored here.
O207: Final = "urn:enargeia:phase2:O207:contracts:1"
O208: Final = "urn:enargeia:phase2:O208:contracts:1"
MILESTONE_KIND: Final = "MilestoneProtocolV1"
# ``x-milestone-study-roles`` (effective O207 + O208): the stored task kind that selects each role
# and the protocol members that bind its study, frame, metric policy and truth rubric (a dotted
# path is an exact nested member: the business role's members live in ``business_protocol``).
MILESTONE_ROLES: Final = MappingProxyType(
    {
        "draft": MappingProxyType(
            {
                "task_kind": "milestone_source_drafting",
                "study": ("draft_study_ref",),
                "frame": ("draft_frame_ref",),
                "metric": ("draft_metric_policy_ref",),
                "rubric": ("draft_truth_rubric_ref",),
            }
        ),
        "resolution": MappingProxyType(
            {
                "task_kind": "milestone_entity_resolution",
                "study": ("resolution_study_ref",),
                "frame": ("resolution_frame_ref",),
                "metric": ("resolution_metric_policy_ref",),
                "rubric": ("resolution_truth_rubric_ref",),
            }
        ),
        "business": MappingProxyType(
            {
                "task_kind": "milestone_business_relationship",
                "study": ("business_protocol", "study_ref"),
                "frame": ("business_protocol", "frame_ref"),
                "metric": ("business_protocol", "metric_policy_ref"),
                "rubric": ("business_protocol", "rubric_ref"),
            }
        ),
    }
)
# ``Threshold`` (effective O207): its ``duty`` is the role whose metric policy it binds.
THRESHOLD_DUTIES: Final = ("draft", "resolution", "business")
THRESHOLD_METRICS: Final = (
    "correctness",
    "useful_yield",
    "minor_edit_work",
    "major_rewrite_rate",
    "candidate_recall",
    "pair_correctness",
    "group_correctness",
    "ambiguity_handling",
    "human_work",
    "cash_cost",
    "all_attempt_work",
)
THRESHOLD_DIRECTIONS: Final = ("at_least", "at_most")
POPULATION_ROLES: Final = ("contributing", "truth_only")
POPULATION_RELATIONSHIPS: Final = ("independent_publication", "shared_origin", "mirror", "unknown")
IDENTITY_CLAIM: Final = "same_scoped_entity"
FORBIDDEN_SUBSTITUTES: Final = ("native_key_dedup", "record_copy", "cross_domain_relation")
EXCLUSION_APPLIES_TO: Final = (
    "direct_inputs",
    "retrieval",
    "demonstrations",
    "cache",
    "reusable_rules",
)
REQUIRED_COST_STAGES: Final = (
    "source_admission",
    "onboarding",
    "truth_review",
    "query_baseline_ablation",
    "runtime_attempts",
    "refresh",
    "correction_recovery",
    "api_admin",
    "maintenance",
)
# D201 ``Extent`` and ``Point`` (the identity scope's ``valid_scope``).
EXTENT_SHAPES: Final = ("point", "state_interval", "change_window", "unknown")
EXTENT_STATES: Final = ("known", "unknown", "unbounded")
EXTENT_BOUNDS: Final = ("[)", "[]", "(]", "()", "closed_point", "unknown")
POINT_DOMAINS: Final = ("date", "local", "instant")
POINT_PRECISIONS: Final = ("year", "month", "day", "second", "fractional_second")
D201_ID_MAX: Final = 512
