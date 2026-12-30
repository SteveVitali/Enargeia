"""The E201 evaluation design: frozen opportunity frames, independent labels and exact rubric,
metric and split policies (EVAL01A, ADR-225).

``EvaluationDesigns`` (``registry``) is the one in-process registry (tenant-private, per realm,
D-EVAL01A-1) of the six closed authored kinds (opportunity manifests, strata policies, rule sets,
minimum-sample policies, confidence methods, promotion predicates), metric policies, split policies,
rubrics, frame drafts and their frozen versions, labels and adjudications, and the prospective study
protocols (E201 ``StudyProtocolV1``, EVAL01B, ADR-230: ``study_documents`` decodes one,
``study_methods`` checks its weights, roles, groups, estimands, intervals, alphas, looks, stopping
and exact power, ``study_frame`` joins it to its frozen frame) and the first-complete milestone
protocols (O207 ``MilestoneProtocolV1`` with the O208 overlay, PROOF03A, ADR-238:
``milestone_documents`` decodes one, ``milestone_rules`` holds the role table and MP-AUTHOR's body
rules, the registry binds it to each role's exact frozen frame, study, metric policy and rubric
and answers a run's or lock's role inputs, ``milestone_inputs``). ``freezing`` holds the
pure derivations (split inspection, frozen frame), ``independence`` the one count of independent
groups (``EvaluationDesigns.study_groups``; ADR-263); ``documents`` the closed decoders and the
server's identities; ``records`` the refusal, versions, history and the two seams it reads but never
owns (``ReviewerAuthorities``: actual human appointments, none connected in production;
``EvidenceAccess``; ``CitedReferences``, the optional owner of a milestone protocol's outside
references). No threshold, budget, label, appointment or truth value has a default: a null
stays a draft and disables the act that depends on it. Layer ``evaluation_design -> codec``.
"""

from .documents import (
    AUTHORED_DECODERS,
    FIELDS,
    METRIC_POLICY_REFS,
    OWNED_DECODERS,
    content_digest,
    decode_confidence,
    decode_frame,
    decode_label,
    decode_manifest,
    decode_metric_policy,
    decode_minimum_sample,
    decode_promotion,
    decode_rubric,
    decode_rules,
    decode_split_policy,
    decode_strata,
    digest_of,
    same,
)
from .freezing import (
    FROZEN_VERSION,
    cell_matches,
    confidence_undefined,
    derive_split,
    freeze_frame,
    gating_thresholds_undefined,
    promotion_undefined,
)
from .independence import StudyGroups, stated_groups, study_groups, unstated_dimensions
from .milestone_documents import decode_milestone_protocol, milestone_ref
from .milestone_rules import ROLES as MILESTONE_ROLE_NAMES
from .milestone_rules import MilestoneRoleInputs, role_of_task_kind
from .records import (
    Access,
    CitedReferences,
    DesignRefusal,
    Event,
    EvidenceAccess,
    RefusalKind,
    ReviewerAuthorities,
    Standing,
    Version,
)
from .registry import DECISIONS, EvaluationDesigns, OutcomeExposure, RecordState, ResolvedTruth
from .study_documents import decode_study_protocol, instant_of, parse_instant
from .study_methods import (
    EXACT_POWER_BITS,
    cited_evidence,
    method_problems,
    protocol_blockers,
    tail_probability,
)
from .vocabulary import (
    AUTHORED_KINDS,
    CONFIDENCE_KIND,
    E201,
    FRAME_KIND,
    INDEPENDENT_BASES,
    LABEL_KIND,
    MANIFEST_KIND,
    METRIC_KIND,
    MILESTONE_KIND,
    MILESTONE_ROLES,
    MINIMUM_SAMPLE_KIND,
    O207,
    O208,
    OPPORTUNITY_KIND,
    OWNED_KINDS,
    PARTITION_KIND,
    PROMOTION_KIND,
    PROTOCOL_KIND,
    READOUT_KIND,
    RUBRIC_KIND,
    RULES_KIND,
    SPLIT_KIND,
    STRATA_KIND,
    STRATUM_KIND,
    UNTOUCHED,
)

__all__ = [
    "AUTHORED_DECODERS",
    "AUTHORED_KINDS",
    "CONFIDENCE_KIND",
    "DECISIONS",
    "E201",
    "EXACT_POWER_BITS",
    "FIELDS",
    "FRAME_KIND",
    "FROZEN_VERSION",
    "INDEPENDENT_BASES",
    "LABEL_KIND",
    "MANIFEST_KIND",
    "METRIC_KIND",
    "METRIC_POLICY_REFS",
    "MILESTONE_KIND",
    "MILESTONE_ROLES",
    "MILESTONE_ROLE_NAMES",
    "MINIMUM_SAMPLE_KIND",
    "O207",
    "O208",
    "OPPORTUNITY_KIND",
    "OWNED_DECODERS",
    "OWNED_KINDS",
    "PARTITION_KIND",
    "PROMOTION_KIND",
    "PROTOCOL_KIND",
    "READOUT_KIND",
    "RUBRIC_KIND",
    "RULES_KIND",
    "SPLIT_KIND",
    "STRATA_KIND",
    "STRATUM_KIND",
    "UNTOUCHED",
    "Access",
    "CitedReferences",
    "DesignRefusal",
    "EvaluationDesigns",
    "Event",
    "EvidenceAccess",
    "MilestoneRoleInputs",
    "OutcomeExposure",
    "RecordState",
    "RefusalKind",
    "ResolvedTruth",
    "ReviewerAuthorities",
    "Standing",
    "StudyGroups",
    "Version",
    "cell_matches",
    "cited_evidence",
    "confidence_undefined",
    "content_digest",
    "decode_confidence",
    "decode_frame",
    "decode_label",
    "decode_manifest",
    "decode_metric_policy",
    "decode_milestone_protocol",
    "decode_minimum_sample",
    "decode_promotion",
    "decode_rubric",
    "decode_rules",
    "decode_split_policy",
    "decode_strata",
    "decode_study_protocol",
    "derive_split",
    "digest_of",
    "freeze_frame",
    "gating_thresholds_undefined",
    "instant_of",
    "method_problems",
    "milestone_ref",
    "parse_instant",
    "promotion_undefined",
    "protocol_blockers",
    "role_of_task_kind",
    "same",
    "stated_groups",
    "study_groups",
    "tail_probability",
    "unstated_dimensions",
]
