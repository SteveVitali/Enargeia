"""Controlled-copy retention, all-input policy lineage and propagation (the F6 authority).

The sole F6 lawful-retention, policy-lineage and propagation-run authority, in modules by
responsibility:

* ``records``: the F6 record definitions, their typed identities and ``accepted`` (the sole
  policy-record validator, ``engine.use_policy.validate``, plus each kind's semantic invariants);
* ``lineage``: lineage manifests, their completeness to admitted roots and bounded impact;
* ``barriers``: serving barriers, installed only under available current control and enforced at
  every gate;
* ``dispositions``: retention dispositions and the residual evidence each permits;
* ``propagation``: the twelve F6 layers, their consumer adapters and the propagation runs;
* ``recipients``: recipient repair duties with real notice evaluations and honest reach;
* ``recovery``: restore and replay decided from current state only (no resurrection);
* ``authority``: ``ProvenanceAuthority``, composing them with the current-control witness and
  the current policy source, and the all-input ``release`` check.

Library only: no route, worker, writer or grant. The physical copy and disposition handlers and
the semantic impact and recompute are consumers registered as adapters (absent until their owners
land, so no run completes). Fixture results are not source, runtime, human or production evidence.
Depends on ``engine.use_policy``, ``engine.control`` and nothing else (ADR-130).
"""

from .authority import (
    FRONTING_GATE,
    STAGE_GATES,
    SUPERSEDING,
    WITHDRAWING,
    ImpactReadout,
    ProvenanceAuthority,
    SemanticImpact,
    SemanticImpactReport,
    Withheld,
    evaluation_gap,
)
from .barriers import EFFECTIVE, Barrier, BarrierBook, barrier_problems, scope_problems
from .dispositions import (
    COARSE_RESIDUALS,
    RESIDUAL_KINDS,
    RETAINING,
    SUBJECT_RESIDUALS,
    Disposition,
    Residual,
    accept_disposition,
    disposition_problems,
    residual_refusal,
)
from .lineage import (
    DIRECTIONS,
    ROOT_ORIGINS,
    Completeness,
    Impact,
    LineageBook,
    Manifest,
    manifest_problems,
)
from .propagation import (
    CONTROLLED_LAYERS,
    LAYER_IDS,
    LAYERS,
    AdapterRegistry,
    BarrierBinding,
    LayerAdapter,
    LayerReport,
    LayerRequest,
    LayerSpec,
    PropagationRuns,
    ResidualBases,
    Run,
    layer_actions,
    outcome_problems,
    run_problems,
    settle,
)
from .recipients import KNOWN_SCOPES, accept_repair, repair_problems
from .records import (
    ARTIFACT_REF,
    CORRECTION_DIRECTIVE,
    EVIDENCE_REF,
    LAYER_OUTCOME,
    LINEAGE_MANIFEST,
    PROPAGATION_BUDGET,
    PROPAGATION_RUN,
    RECIPIENT_REPAIR,
    RETENTION_DISPOSITION,
    SERVING_BARRIER,
    ArtifactKey,
    ProvenanceError,
    RecordRejected,
    Refused,
    accepted,
    artifact_key,
    time_of,
    version_of,
)
from .recovery import (
    REPLAY_STATES,
    RESTORE_OUTCOMES,
    CurrentRetention,
    ReplayOutcome,
    RestoreVerdict,
    SnapshotItem,
    replay_outcome,
    restore_verdicts,
)

__all__ = [
    "ARTIFACT_REF",
    "COARSE_RESIDUALS",
    "CONTROLLED_LAYERS",
    "CORRECTION_DIRECTIVE",
    "DIRECTIONS",
    "EFFECTIVE",
    "EVIDENCE_REF",
    "FRONTING_GATE",
    "KNOWN_SCOPES",
    "LAYERS",
    "LAYER_IDS",
    "LAYER_OUTCOME",
    "LINEAGE_MANIFEST",
    "PROPAGATION_BUDGET",
    "PROPAGATION_RUN",
    "RECIPIENT_REPAIR",
    "REPLAY_STATES",
    "RESIDUAL_KINDS",
    "RESTORE_OUTCOMES",
    "RETAINING",
    "RETENTION_DISPOSITION",
    "ROOT_ORIGINS",
    "SERVING_BARRIER",
    "STAGE_GATES",
    "SUBJECT_RESIDUALS",
    "SUPERSEDING",
    "WITHDRAWING",
    "AdapterRegistry",
    "ArtifactKey",
    "Barrier",
    "BarrierBinding",
    "BarrierBook",
    "Completeness",
    "CurrentRetention",
    "Disposition",
    "Impact",
    "ImpactReadout",
    "LayerAdapter",
    "LayerReport",
    "LayerRequest",
    "LayerSpec",
    "LineageBook",
    "Manifest",
    "PropagationRuns",
    "ProvenanceAuthority",
    "ProvenanceError",
    "RecordRejected",
    "Refused",
    "ReplayOutcome",
    "Residual",
    "ResidualBases",
    "RestoreVerdict",
    "Run",
    "SemanticImpact",
    "SemanticImpactReport",
    "SnapshotItem",
    "Withheld",
    "accept_disposition",
    "accept_repair",
    "accepted",
    "artifact_key",
    "barrier_problems",
    "disposition_problems",
    "evaluation_gap",
    "layer_actions",
    "manifest_problems",
    "outcome_problems",
    "repair_problems",
    "replay_outcome",
    "residual_refusal",
    "restore_verdicts",
    "run_problems",
    "scope_problems",
    "settle",
    "time_of",
    "version_of",
]
