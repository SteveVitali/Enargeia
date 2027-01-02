"""The closed names of evaluation charters, runs and trusted study readouts (E201, C202, F201)."""

from __future__ import annotations

from typing import Final

from engine.evaluation_design import MILESTONE_ROLES as _ROLE_MEMBERS

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
O207: Final = "urn:enargeia:phase2:O207:contracts:1"
C202: Final = "urn:enargeia:design:phase2:C202:contracts:1"
CHARTER_KIND: Final = "EvaluationCharter"
RUN_KIND: Final = "EvaluationRunRequest"
BINDING_KIND: Final = "EvaluationBinding"
READOUT_KIND: Final = "StudyReadout"
REVIEW_KIND: Final = "ReviewInput"
CONTROL_KIND: Final = "ControlInput"
# An eligible readout whose promotion predicate defines no expiry is served ``inconclusive``.
PROMOTION_BLOCKED: Final = "promotion_blocked:expires_after_seconds_undefined"
STUDY_PROTOCOL_KIND: Final = "StudyProtocolV1"
MILESTONE_PROTOCOL_KIND: Final = "MilestoneProtocolV1"
MILESTONE_READOUT_KIND: Final = "MilestoneReadoutV1"

TRUTH_BASES: Final = (
    "synthetic_expected",
    "independent_native",
    "independent_human",
    "model_proxy",
)
# The effective O207 + O208 study roles, from their one owner (``x-milestone-study-roles``).
MILESTONE_ROLES: Final = tuple(_ROLE_MEMBERS)
ENVIRONMENTS: Final = ("synthetic", "runtime_fixture", "admitted_source", "human_study")
# Environments whose observations are an actual source or human act: no gate admits one in this
# build, so a run there fails closed (ADR-246 §4).
GATED_ENVIRONMENTS: Final = frozenset({"admitted_source", "human_study"})
EVIDENCE_CLASS: Final = {
    "synthetic": "runtime_observed",
    "runtime_fixture": "runtime_observed",
    "admitted_source": "source_observed",
    "human_study": "human_observed",
}

# One arm's observation of one opportunity (the producer's report; never a verdict).
OBSERVATIONS: Final = ("emitted", "abstained", "failed", "cancelled", "unexecuted")
# 11 §3 / evaluation_owner_binding.outcome_accounting: mutually exclusive, summing to the
# opportunity count.
BUCKETS: Final = ("correct", "incorrect", "abstained", "unknown_truth", "failed", "unexecuted")
# The original truth verdicts (11 §3); only supported and contradicted resolve an outcome.
TRUTH_VERDICTS: Final = (
    "supported", "contradicted", "uncertain", "undecidable", "unavailable", "not_applicable",
)  # fmt: skip

ESTIMATORS: Final = (
    "census_ratio",
    "hajek_ipw_ratio",
    "horvitz_thompson_total",
    "descriptive_only",
)
DISPOSITIONS: Final = ("descriptive", "eligible_scoped", "inconclusive", "invalidated")
# StudyMetricResult.reason_codes, in the contract's order (a readout lists them in this order).
REASON_CODES: Final = (
    "none", "unknown_truth", "insufficient_independent_groups", "exposure", "missing_power",
    "unadopted_budget", "protocol_mismatch", "expired", "harm_stopped", "invalid_sampling_design",
)  # fmt: skip
STOPS: Final = ("planned_complete", "harm_stop", "budget_stop", "cancelled", "unavailable")
ELIGIBILITY: Final = ("eligible_scoped", "descriptive_only", "inconclusive", "invalidated")
DESCRIPTIVE_ROLES: Final = frozenset({"development", "calibration", "purposive_challenge"})

# G4 §3's closed kind list has no evaluation kind: a run is a ``normalize`` job told apart by its
# exact payload prefix, composed with the semantic task owner's through ``PayloadHandlers``
# (ADR-247 §2, D-EVAL02A-2, as D-SEM03B-5).
JOB_KIND: Final = "normalize"
# The refusal of an admission whose job exists already and will run no attempt (ADR-269 §1).
JOB_ENDED: Final = "run_job_ended"
RUN_SCHEMA_URI: Final = f"{E201}#/$defs/{RUN_KIND}"
PAYLOAD_PREFIX: Final = "evaluation-run:"
