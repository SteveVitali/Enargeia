"""Acquisition vocabulary: record kinds, schema URIs, the F2 run and partition state machines and
the C201 checkpoint consistency classes.

The contracts this package produces records of are named once here: the E201 workbench contract
(``ScheduleDraft``, the known-stream refresh schedule), the F2 source-contract design schema
(``urn:enargeia:schema:F2:1.0.0``: ``RunPlan``, ``PartitionPlan``, ``FetchAttempt``,
``EvidenceObject``, ``TemporalAvailability``) and the C201 discovery and acquisition contract
(``urn:enargeia:phase2:c201:candidate:1``: ``Checkpoint``). Every value is the contract's own;
nothing here widens an enum.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
F2_SCHEMA: Final = "urn:enargeia:schema:F2:1.0.0"
C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"

SCHEDULE_KIND: Final = "RefreshSchedule"
RUN_KIND: Final = "RunPlan"
PARTITION_KIND: Final = "PartitionPlan"
ATTEMPT_KIND: Final = "FetchAttempt"
EVIDENCE_KIND: Final = "EvidenceObject"
CHECKPOINT_KIND: Final = "Checkpoint"
AVAILABILITY_KIND: Final = "TemporalAvailability"
REPLAY_KIND: Final = "ReplayPlan"
RETENTION_KIND: Final = "RetentionAction"

SCHEMA_OF: Final = MappingProxyType(
    {
        SCHEDULE_KIND: f"{E201_SCHEMA}#/$defs/ScheduleDraft",
        RUN_KIND: f"{F2_SCHEMA}#/$defs/RunPlan",
        PARTITION_KIND: f"{F2_SCHEMA}#/$defs/PartitionPlan",
        ATTEMPT_KIND: f"{F2_SCHEMA}#/$defs/FetchAttempt",
        EVIDENCE_KIND: f"{F2_SCHEMA}#/$defs/EvidenceObject",
        CHECKPOINT_KIND: f"{C201_SCHEMA}#/$defs/Checkpoint",
        AVAILABILITY_KIND: f"{F2_SCHEMA}#/$defs/TemporalAvailability",
        REPLAY_KIND: f"{E201_SCHEMA}#/$defs/ReplayRequest",
        RETENTION_KIND: f"{E201_SCHEMA}#/$defs/DispositionRequest",
    }
)

# F2 ``state_machines.run`` and ``.partition``: normal paths and terminal states, exactly.
RUN_NORMAL: Final = ("planned", "leased", "fetching", "captured", "parsing", "validating", "staged")
RUN_TERMINAL: Final = (
    "accepted_observation",
    "accepted_comparable",
    "partial",
    "failed",
    "quarantined",
    "suspended",
    "cancelled",
)
PARTITION_NORMAL: Final = ("planned", "requesting", "received", "parsed", "validated")
PARTITION_ALTERNATIVES: Final = ("failed", "partial", "quarantined", "cancelled")
PARTITION_DONE: Final = frozenset({"validated", *PARTITION_ALTERNATIVES})

# C201 ``Checkpoint.consistency``.
CONSISTENCY: Final = ("immutable_object", "source_snapshot_proven", "mutable_sweep", "unknown")

# The schedule lifecycle (E201 UI08: pause and resume are owner-declared transitions).
SCHEDULE_STATES: Final = ("active", "paused")
SLOT_STATES: Final = ("triggered", "missed", "coalesced")

# The capabilities a refresh run may acquire a stream through, in the comparison order of C201
# §7 (structured bulk or snapshot first, then paging): the first one the stream has qualified now
# is the run's. A run never selects a capability the stream does not qualify.
RUN_CAPABILITIES: Final = (
    "bulk",
    "snapshot",
    "keyset_paging",
    "opaque_paging",
    "offset_paging",
    "delta",
    "updated_at",
)
# A template parameter a partition pages by: an offset (rows consumed) or an opaque cursor.
OFFSET_PARAMETERS: Final = frozenset({"offset"})
CURSOR_PARAMETERS: Final = frozenset({"cursor"})

# The G4 job kind of an acquisition run attempt and its payload (composed with discovery's
# ``acquire`` handler by payload, ``engine.scheduling.PayloadHandlers``).
JOB_KIND: Final = "acquire"
PAYLOAD_PREFIX: Final = "acquisition-run:"

# What one job attempt may read at most (pages); its reservation is that many requests at the
# plan's byte and row bounds (unknown spend is reserved conservatively, never zero).
PAGES_PER_ATTEMPT: Final = 8

PRODUCER: Final = "acquisition runs"
