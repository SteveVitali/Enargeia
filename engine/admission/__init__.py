"""Candidate triage and exact per-use admission (C201 §5, C201-UI06).

* ``records``: the typed inputs (``TriageInput``, ``UseReviewInput``, ``ProposalBody``,
  ``ActivationInput``), the recorded values (``AdmissionEvent``, ``UseReview``,
  ``ProposalVersion``, ``Activation``, ``Reliance``) and ``AdmissionRefusal``;
* ``desk``: ``CandidateAdmission``, the in-process desk over the source catalog and the sole
  policy registry and evaluator.

A library (layer ``admission -> source_catalog, use_policy, control, codec``): no HTTP, no Django,
no database. Catalog readiness, per-use admission, operational health and evidence availability
stay independent axes; metadata review never acquires a row or grants a use (C201 I01), and every
use fact is the policy registry's (no second evaluator, registry or hold store).
"""

from engine.use_policy import RecordVersion  # the F1 VersionRef the inputs name

from .desk import CandidateAdmission, catalog_cited
from .records import (
    DECISION_KIND,
    DECISION_SCHEMA,
    DECISIONS,
    DISPOSITIONS,
    E201_SCHEMA,
    EVALUATION_KIND,
    EVALUATION_SCHEMA,
    FIELD_POLICY_KIND,
    FIELD_POLICY_SCHEMA,
    PROPOSAL_KIND,
    PROPOSAL_SCHEMA,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    Activation,
    ActivationInput,
    AdmissionEvent,
    AdmissionRefusal,
    CandidateAdmissionState,
    Cited,
    ProposalBody,
    ProposalVersion,
    Reliance,
    TriageInput,
    UseReview,
    UseReviewInput,
    plain,
    use_scope_shape_valid,
)

__all__ = [
    "DECISIONS",
    "DECISION_KIND",
    "DECISION_SCHEMA",
    "DISPOSITIONS",
    "E201_SCHEMA",
    "EVALUATION_KIND",
    "EVALUATION_SCHEMA",
    "FIELD_POLICY_KIND",
    "FIELD_POLICY_SCHEMA",
    "PROPOSAL_KIND",
    "PROPOSAL_SCHEMA",
    "RESOURCE_KIND",
    "RESOURCE_SCHEMA",
    "Activation",
    "ActivationInput",
    "AdmissionEvent",
    "AdmissionRefusal",
    "CandidateAdmission",
    "CandidateAdmissionState",
    "Cited",
    "ProposalBody",
    "ProposalVersion",
    "RecordVersion",
    "Reliance",
    "TriageInput",
    "UseReview",
    "UseReviewInput",
    "catalog_cited",
    "plain",
    "use_scope_shape_valid",
]
