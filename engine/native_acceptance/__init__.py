"""Native acceptance and the V2 batch handoff (C201 R2, §§3, 9; F2 §§4-5; C201-UI13).

The completeness validator and acceptor of C201 §3: a finished acquisition run's retained evidence
becomes native-only ``NativeObservationV2`` records under a recorded ``NativePreservationProfile``
and a current ``extract`` evaluation; the run's independent coverage verdicts decide what the
intake may claim; a fenced acceptance under a separate current ``store`` evaluation writes the
``NativeAcceptedBatchV2``, its exact members, adapter records and ``NativeBatchReady`` outbox row
together, advancing the stream's comparable native head only for a complete comparable frame.
Native preservation is not canonical semantics: nothing here maps, resolves or activates meaning.

* ``vocabulary``: record kinds, schema URIs, decisions, the job kind and payload prefix;
* ``records``: inputs, recorded values and the one refusal type;
* ``documents``: the C201/F2 documents, built from recorded state or decoded closed;
* ``intake``: ``NativeIntake``, profiles, staged intakes (parse and re-extraction), coverage,
  proposals, decisions and rebaseline proposals (in process, D-DISC03C-1);
* ``acceptance``: ``accept_batch``, the fenced acceptance transaction over the native rows;
* ``stepping``: the kernel bridge (``KernelAcceptances``, ``NativeAcceptanceHandler``, ``decide``);
* ``reads``: the stored batch inspection and the handle-seed handoff to ``engine.native_handles``.

A library (layer ``native_acceptance -> acquisition, native_contracts, extraction, use_policy,
execution, control, schemas, codec``): no HTTP, no Django, no grant; its database writes are the
native acceptance rows of the installed storage schema (``engine_p2.native_*``, an
``object_representation`` per evidence object and one ``g2_contract.outbox`` row per batch). See
ADR-170.
"""

from .acceptance import Prepared, accept_batch, comparable_head, fingerprint, record
from .documents import CLAIMS, rebaseline_problems, store_binding_problems
from .intake import FINISHED, NativeIntake
from .reads import (
    BatchInspection,
    accepted_batch_ref,
    handle_seeds,
    read_corrections,
    read_native_batch,
    read_observation,
)
from .records import (
    AcceptanceError,
    AcceptanceOutcomeUnknown,
    AcceptanceRefusal,
    Decision,
    Draft,
    Event,
    IntakeSpec,
    Proposal,
    StagedBatch,
)
from .stepping import (
    KernelAcceptances,
    NativeAcceptanceHandler,
    decide,
    payload_of,
    proposal_of,
)
from .vocabulary import (
    ADAPTER_KIND,
    BATCH_KIND,
    BATCH_OWNER,
    BINDING_KIND,
    C201_SCHEMA,
    COVERAGE_KIND,
    DECISION_KIND,
    DECISIONS,
    E201_SCHEMA,
    EXTRACTION_KIND,
    F2_SCHEMA,
    JOB_KIND,
    OBSERVATION_KIND,
    PAYLOAD_PREFIX,
    PROFILE_KIND,
    REBASELINE_KIND,
    SCHEMA_OF,
)

__all__ = [
    "ADAPTER_KIND",
    "BATCH_KIND",
    "BATCH_OWNER",
    "BINDING_KIND",
    "C201_SCHEMA",
    "CLAIMS",
    "COVERAGE_KIND",
    "DECISIONS",
    "DECISION_KIND",
    "E201_SCHEMA",
    "EXTRACTION_KIND",
    "F2_SCHEMA",
    "FINISHED",
    "JOB_KIND",
    "OBSERVATION_KIND",
    "PAYLOAD_PREFIX",
    "PROFILE_KIND",
    "REBASELINE_KIND",
    "SCHEMA_OF",
    "AcceptanceError",
    "AcceptanceOutcomeUnknown",
    "AcceptanceRefusal",
    "BatchInspection",
    "Decision",
    "Draft",
    "Event",
    "IntakeSpec",
    "KernelAcceptances",
    "NativeAcceptanceHandler",
    "NativeIntake",
    "Prepared",
    "Proposal",
    "StagedBatch",
    "accept_batch",
    "accepted_batch_ref",
    "comparable_head",
    "decide",
    "fingerprint",
    "handle_seeds",
    "payload_of",
    "proposal_of",
    "read_corrections",
    "read_native_batch",
    "read_observation",
    "rebaseline_problems",
    "record",
    "store_binding_problems",
]
