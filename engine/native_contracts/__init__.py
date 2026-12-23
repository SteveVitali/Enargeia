"""Versioned native contracts and connector capability qualification (C201 §§4, 7; C201-UI03).

* ``vocabulary``: record kinds, schema URIs and the closed C201/E201 enums;
* ``documents``: closed decoders of the C201 ``StreamContract``, ``NativeSchemaRevision`` and
  ``NativePreservationProfile`` and of C201 ``Capability`` claims;
* ``identity``: ``ContractRef`` and the version digest (through the sole codec);
* ``registry``: ``NativeContracts``, the in-process append-only registry of acquisition streams,
  native schemas, connector profiles and capability probe plans, and the stream member resolver
  of the one source catalog;
* ``qualification``: the sealed ``Qualification`` of a capability for one exact stream, deployment
  and epoch, and the ``CapabilityObservations`` seam of the probe executor;
* ``egress_planning``: the ``EgressPlan`` of a qualified stream plan over its independently
  admitted route (``AdmittedRoutes`` seam, bound with the registry), built with SEC01's type and
  no second guard, only inside ``NativeContracts.egress_plan`` (no builder is exported).

A library (layer ``native_contracts -> admission, source_catalog, use_policy, egress, codec``): no
HTTP, no Django, no database, no network. Native preservation precedes semantic interpretation:
nothing here installs canonical semantics, resolves identity or grants a use; documentation alone
never enables a capability (AC1, AC2; ADR-150).
"""

from .documents import (
    CAPABILITY_MEMBERS,
    FIELD_MEMBERS,
    NATIVE_SCHEMA_MEMBERS,
    PRESERVATION_MEMBERS,
    STREAM_CONTRACT_MEMBERS,
    USE_EVALUATION_REF_MEMBERS,
    ContractShapeError,
    NativeContractError,
    capability_problems,
    decode_native_schema,
    decode_preservation_profile,
    decode_stream_contract,
)
from .egress_planning import AdmittedRoute, AdmittedRoutes
from .identity import ContractRef, version_digest
from .qualification import (
    CapabilityObservation,
    CapabilityObservations,
    ContractRefusal,
    Qualification,
    QualificationRefused,
)
from .registry import ContractEvent, ContractRecord, ContractVersion, NativeContracts
from .vocabulary import (
    ACQUISITION_ACTS,
    CAPABILITY_NAMES,
    CAPABILITY_STATUSES,
    CONNECTOR_KIND,
    CONNECTOR_SCHEMA,
    DOCUMENTATION_STATUSES,
    DRIFT_CLASSES,
    KEY_ROLES,
    KEY_SEMANTICS,
    NATIVE_SCHEMA_KIND,
    NATIVE_SCHEMA_SCHEMA,
    PLATFORMS,
    PROBE_ACTS,
    PROBE_CLASSES,
    PROBE_KIND,
    PROBE_SCHEMA,
    SCHEMA_OF,
    STREAM_KIND,
    STREAM_SCHEMA,
    TEST_VERDICTS,
)

__all__ = [
    "ACQUISITION_ACTS",
    "CAPABILITY_MEMBERS",
    "CAPABILITY_NAMES",
    "CAPABILITY_STATUSES",
    "CONNECTOR_KIND",
    "CONNECTOR_SCHEMA",
    "DOCUMENTATION_STATUSES",
    "DRIFT_CLASSES",
    "FIELD_MEMBERS",
    "KEY_ROLES",
    "KEY_SEMANTICS",
    "NATIVE_SCHEMA_KIND",
    "NATIVE_SCHEMA_MEMBERS",
    "NATIVE_SCHEMA_SCHEMA",
    "PLATFORMS",
    "PRESERVATION_MEMBERS",
    "PROBE_ACTS",
    "PROBE_CLASSES",
    "PROBE_KIND",
    "PROBE_SCHEMA",
    "SCHEMA_OF",
    "STREAM_CONTRACT_MEMBERS",
    "STREAM_KIND",
    "STREAM_SCHEMA",
    "TEST_VERDICTS",
    "USE_EVALUATION_REF_MEMBERS",
    "AdmittedRoute",
    "AdmittedRoutes",
    "CapabilityObservation",
    "CapabilityObservations",
    "ContractEvent",
    "ContractRecord",
    "ContractRef",
    "ContractRefusal",
    "ContractShapeError",
    "ContractVersion",
    "NativeContractError",
    "NativeContracts",
    "Qualification",
    "QualificationRefused",
    "capability_problems",
    "decode_native_schema",
    "decode_preservation_profile",
    "decode_stream_contract",
    "version_digest",
]
