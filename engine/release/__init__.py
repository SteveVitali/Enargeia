"""Runtime qualification, bounded repair and release control (OPS04; ADR-220).

Modules by responsibility:

* ``evidence``: the evidence classes (``design``, ``fixture``, ``staging``, ``live``,
  ``human``); a check accepts exactly the class it needs and a design record never passes;
* ``compatibility``: the sole runtime, configuration, schema and role compatibility matrix
  (historical pins are candidates; observed lock, runtime, database and roles are recorded);
* ``records``: the closed G4 ``RepairProposal``, ``ApprovalEvidence``, ``ReleaseDecision``,
  ``AgentTask`` and ``AgentResult`` and the G4 proposal digest and time guard;
* ``guard``: the G4 release guard (``check_release``) before and after deploy;
* ``repair``: the nine-step bounded repair protocol (``RepairLedger``) and the agent task limits;
* ``operational``: migration, release, runbook, canary, restore and incident records that keep
  their evidence class (``OperationalBook``);
* ``licenses``: the separate software, data and fixture license inventory and the exact
  public-artifact release control.

Layer ``release -> control, codec``. Django-free, in process, fixture layer: nothing here
deploys, publishes, merges, grants or contacts a source, provider or person. The staging,
live, public and human legs are DEFERRALS D-OPS04-2…D-OPS04-9.
"""

from __future__ import annotations

from .compatibility import (
    CANDIDATES,
    PLANES,
    CompatibilityMatrix,
    CompatibilityRefused,
    RoleObservation,
    build_matrix,
    observe_database,
    observe_installed,
    observe_roles,
    observe_runtime,
    require_canonical_authority,
    require_verified,
)
from .evidence import DESIGN, EVIDENCE_CLASSES, FIXTURE, HUMAN, LIVE, STAGING
from .guard import POSTDEPLOY, PREDEPLOY, Current, Registries, Signer, Verdict, check_release
from .licenses import (
    NO_PUBLICATION,
    ArtifactFile,
    ArtifactManifest,
    LicenseEntry,
    LicenseInventory,
    PublicationAuthorization,
    check_public_artifact,
    software_from_lock,
)
from .operational import OperationalBook, OperationalRefused, measured_only
from .records import (
    RecordError,
    ReleaseDecision,
    RepairProposal,
    decode_agent_result,
    decode_agent_task,
    decode_approval,
    decode_decision,
    decode_proposal,
    parse_instant,
    proposal_digest,
)
from .repair import (
    REPAIR_STEPS,
    RegressionResult,
    RepairLedger,
    RepairRefused,
    authorize_tool,
    check_agent_result,
    decision_digest,
    regression_manifest_digest,
)

__all__ = [
    "CANDIDATES",
    "DESIGN",
    "EVIDENCE_CLASSES",
    "FIXTURE",
    "HUMAN",
    "LIVE",
    "NO_PUBLICATION",
    "PLANES",
    "POSTDEPLOY",
    "PREDEPLOY",
    "REPAIR_STEPS",
    "STAGING",
    "ArtifactFile",
    "ArtifactManifest",
    "CompatibilityMatrix",
    "CompatibilityRefused",
    "Current",
    "LicenseEntry",
    "LicenseInventory",
    "OperationalBook",
    "OperationalRefused",
    "PublicationAuthorization",
    "RecordError",
    "Registries",
    "RegressionResult",
    "ReleaseDecision",
    "RepairLedger",
    "RepairProposal",
    "RepairRefused",
    "RoleObservation",
    "Signer",
    "Verdict",
    "authorize_tool",
    "build_matrix",
    "check_agent_result",
    "check_public_artifact",
    "check_release",
    "decision_digest",
    "decode_agent_result",
    "decode_agent_task",
    "decode_approval",
    "decode_decision",
    "decode_proposal",
    "measured_only",
    "observe_database",
    "observe_installed",
    "observe_roles",
    "observe_runtime",
    "parse_instant",
    "proposal_digest",
    "regression_manifest_digest",
    "require_canonical_authority",
    "require_verified",
    "software_from_lock",
]
