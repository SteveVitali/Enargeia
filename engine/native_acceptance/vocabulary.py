"""Record kinds, schema identities and the closed values of native acceptance (C201 R2; F2 §§4-5).

C201 is the native intake candidate contract (``urn:enargeia:phase2:c201:candidate:1``), F2 the
frozen source-contract schema (``urn:enargeia:schema:F2:1.0.0``) and E201 the workbench contract
(``urn:enargeia:phase2:E201:contracts:1``). See ADR-170.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"
F2_SCHEMA: Final = "urn:enargeia:schema:F2:1.0.0"
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"

OBSERVATION_KIND: Final = "NativeObservationV2"
BATCH_KIND: Final = "NativeAcceptedBatchV2"
BINDING_KIND: Final = "NativeAcceptancePolicyBinding"
ADAPTER_KIND: Final = "NativeIntakeAdapterRecord"
PROFILE_KIND: Final = "NativePreservationProfile"
COVERAGE_KIND: Final = "CoverageAssessment"
DECISION_KIND: Final = "AcceptanceDecision"
REBASELINE_KIND: Final = "RebaselineDraft"
# The parse manifest of one native intake (``parseNativeV2``'s parse/coverage manifest; C201 R2):
# the record an observation's ``extraction_ref`` and a proposal's extraction receipts name.
EXTRACTION_KIND: Final = "NativeIntakeExtraction"
BATCH_OWNER: Final = "C201.NativeAcceptedBatchV2"
EVALUATION_OWNER: Final = "F1.UseEvaluation"
# The E201 ``Ref.schema_uri`` of each record kind: its owning document's URI and the exact
# definition (as every other owner names it). The parse manifest has no registered definition
# (C201 R2 names a "parse/coverage manifest" and defines none): its refs name the C201 document
# only (D-DISC03C-2; ADR-170 §2).
SCHEMA_OF: Final = MappingProxyType(
    {
        OBSERVATION_KIND: f"{C201_SCHEMA}#/$defs/{OBSERVATION_KIND}",
        BATCH_KIND: f"{C201_SCHEMA}#/$defs/{BATCH_KIND}",
        BINDING_KIND: f"{C201_SCHEMA}#/$defs/{BINDING_KIND}",
        ADAPTER_KIND: f"{C201_SCHEMA}#/$defs/{ADAPTER_KIND}",
        PROFILE_KIND: f"{C201_SCHEMA}#/$defs/{PROFILE_KIND}",
        COVERAGE_KIND: f"{C201_SCHEMA}#/$defs/{COVERAGE_KIND}",
        EXTRACTION_KIND: C201_SCHEMA,
        DECISION_KIND: f"{F2_SCHEMA}#/$defs/{DECISION_KIND}",
        REBASELINE_KIND: f"{E201_SCHEMA}#/$defs/{REBASELINE_KIND}",
    }
)

ADAPTER_VERSION: Final = "F2-to-native-v2/1"
PRODUCER: Final = "native acceptance"
# The F2 ``AcceptanceDecision.decision`` values, and those that record an accepted batch.
DECISIONS: Final = ("accept_observation", "accept_comparable", "reject", "quarantine", "suspend")
ACCEPTING: Final = frozenset({"accept_observation", "accept_comparable"})
# The F2 run terminal state each decision moves an accepted intake to.
RUN_STATE_OF: Final = MappingProxyType(
    {
        "accept_observation": "accepted_observation",
        "accept_comparable": "accepted_comparable",
        "reject": "failed",
        "quarantine": "quarantined",
        "suspend": "suspended",
    }
)
# The C201 ``NativeObservationV2.key_status`` values a native intake assigns.
KEY_STATUSES: Final = (
    "candidate_unique_in_frame",
    "documented_key",
    "duplicate_identical",
    "conflicting",
    "missing",
    "unresolved_reuse",
)
# The G4 job kind and payload prefix of an acceptance attempt (composed with the other owners'
# jobs by exact payload prefix, ``engine.scheduling.PayloadHandlers``).
JOB_KIND: Final = "accept"
PAYLOAD_PREFIX: Final = "native-acceptance:"
# The effect key of an accepted batch names its acceptance class, so the comparable head is
# derived from the stored batches alone (ADR-170 §4).
COMPARABLE_EFFECT: Final = "native-accepted:comparable:"
OBSERVATION_EFFECT: Final = "native-accepted:observation:"
