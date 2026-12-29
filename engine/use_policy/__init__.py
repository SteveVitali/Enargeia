"""Source-use authority: exact intended-use evaluation, the gate and the policy registry.

The sole F1 UseEvaluation evaluator and F6 all-input policy composition (REQ-POL-0001/0003/
0004/0009), in modules by responsibility:

* ``record_schemas``: the exact F1/F2/F3/F6 record schemas (J1-catalog-pinned sources) and the
  closed policy-record validator, distinct from ``engine.schemas`` (see its docstring);
* ``vocabulary``: the exact enums plus the declared policy readings (act -> mandatory
  dimensions, U01-U06 guards, lifecycle authority, safe reason codes; ADR-009);
* ``records``: typed F1 views parsed after validation, with the F1 semantic invariants;
* ``registry`` and ``registry_records``: the append-only versioned policy registry and its
  value types (delegation, holds, lifecycle, customer entitlements); ``registry_facts``: the
  one fact each accepted write records (ADR-219);
* ``durable_records``: the registry's durable store: the F1 records the core schema holds as
  validated records (ADR-132) and every write's fact in the policy-registry journal, from which
  ``PolicyRegistry.load`` rebuilds the registry (operator decision B71, ADR-219);
* ``scope_rules`` and ``entitlement``: exact scope matching, mandatory dimensions and the
  upstream-bounded entitlement comparison;
* ``evaluation``: ``evaluate_use`` (real permit/deny/needs_review or the exact F3
  PolicyGateFailure) and the identity adapters;
* ``gate``: the sealed outcomes, their one seal, ``gate`` (F2 PolicyBinding recheck) and
  ``release_policy`` (the security release check's ``current_policy``).

The public API is the public names of these modules, imported here. The names derived from the
packaged record schemas (the enums and ``SCHEMAS``) resolve on first use (PEP 562
``__getattr__``), so importing this package reads no resource and loads no Django. The package
root binds the function ``gate``, which shadows the submodule attribute of the same name (ADR-087
§5): reach the module through ``from engine.use_policy.gate import ...``,
``importlib.import_module("engine.use_policy.gate")`` or ``unittest.mock.patch``; a plain
``import engine.use_policy.gate [as g]`` and pytest's dotted ``monkeypatch.setattr`` target reach
the function instead.

Library and test entry points only: no route, writer, job, message or provider is mounted, and
with the shipped current-control witness ``engine.control.CONTROL_UNAVAILABLE`` every evaluation
is a PolicyGateFailure. Fixture results are not source, runtime, human or commercial evidence.
Every consumer reuses this implementation and never adds a second evaluator. See ADR-009 and
ADR-069.
"""

from __future__ import annotations

from importlib import import_module
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

from .durable_records import (
    DURABLE_TYPES,
    IN_PROCESS,
    JOURNAL,
    UNSTORED_WRITES,
    DatabaseRecordStore,
    JournalReaderRefused,
    PersistedRecord,
    PolicyWrite,
    RecordStore,
    StoreConflict,
    StoredRecord,
    StoreUnavailable,
    TenantContextRefused,
    body_sha256,
)
from .entitlement import (
    entitlement_excess,
)
from .evaluation import (
    ARTIFACT_REF,
    NEEDS_REVIEW_REASONS,
    ContributingInput,
    UseRequest,
    artifact_ref,
    evaluate_use,
    evaluation_ref,
    field_disposition,
    storage_identity,
)
from .gate import (
    F1_SCHEMA_CONTRACT_VERSION,
    POLICY_BINDING,
    POLICY_GATE_FAILURE,
    STAGES,
    UNAVAILABLE_POLICY,
    Binding,
    Evaluation,
    GateFailure,
    PolicySource,
    Projection,
    ReleaseAudience,
    gate,
    gate_failure,
    release_policy,
    sealable_epoch,
)
from .record_schemas import (
    F1_URI,
    F2_URI,
    F3_URI,
    F6_URI,
    RECORD_SCHEMAS_RESOURCE,
    RECORD_SCHEMAS_SHA256,
    SOURCE_SHA256,
    SchemaError,
    definition_uri,
    enum_values,
    sources,
    validate,
)
from .records import (
    USE_EVALUATION,
    AdmissionDecision,
    Condition,
    DimensionDecision,
    ExceptionCase,
    FieldPolicy,
    KnownValue,
    LifecycleTransition,
    RecordError,
    RecordVersion,
    SourceResource,
    UseScope,
    aware,
    format_time,
    freeze,
    parse_time,
    thaw,
)
from .registry import (
    NON_DELEGABLE_ROLES,
    AuthorityError,
    EpochChanged,
    HistoryError,
    PolicyRegistry,
    ReplayRefused,
    StaleRegistry,
)
from .registry_facts import (
    FACT_KINDS,
    RegistryFact,
    SourceIdentity,
)
from .registry_records import (
    CustomerEntitlement,
    DecisionEntry,
    Delegation,
    PolicySnapshot,
    SourceHold,
)
from .scope_rules import (
    decision_problems,
    dimension_problems,
    mandatory_dimensions,
    scope_covers,
    sharing,
    unresolved_use_guarded,
)
from .vocabulary import (
    ACT_DIMENSIONS,
    AGENT_ROLES,
    BLOCKING_STATES,
    CONTACT_DIMENSION,
    CUSTOMER_ACTS,
    CUSTOMER_CHANNELS,
    DECISION_RECORDING_ROLES,
    DERIVATIVE_DIMENSION,
    FORWARD_ORDER,
    FORWARD_TRANSITIONS,
    GENERAL,
    INTERNAL_CHANNELS,
    PURPOSE_CLASSES,
    QUARANTINE_ROLES,
    REASONS,
    RESTRICTED_PURPOSE_CLASSES,
    RETIRE_ROLES,
    ROLES,
    SUSPEND_ROLES,
    UNRESOLVED_USES,
    UnresolvedUse,
    lifecycle_admits,
)

if TYPE_CHECKING:  # the type checker sees the lazy names; at run time they resolve on first use
    from .record_schemas import (
        SCHEMAS,
    )
    from .vocabulary import (
        ACTS,
        CHANNELS,
        DATA_CLASSES,
        DECISION_RECORD_STATES,
        DEPENDENCY_ROLES,
        DIMENSION_STATUSES,
        DIMENSIONS,
        EXCEPTION_STATES,
        LIFECYCLE_STATES,
    )

# Each lazily resolved public name -> the module that owns it.
_LAZY: Final = MappingProxyType(
    {
        "ACTS": "vocabulary",
        "CHANNELS": "vocabulary",
        "DIMENSIONS": "vocabulary",
        "DIMENSION_STATUSES": "vocabulary",
        "LIFECYCLE_STATES": "vocabulary",
        "DECISION_RECORD_STATES": "vocabulary",
        "DATA_CLASSES": "vocabulary",
        "EXCEPTION_STATES": "vocabulary",
        "DEPENDENCY_ROLES": "vocabulary",
        "SCHEMAS": "record_schemas",
    }
)


def __getattr__(name: str) -> Any:
    owner = _LAZY.get(name)
    if owner is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return getattr(import_module(f".{owner}", __name__), name)


__all__ = [
    "ACTS",
    "ACT_DIMENSIONS",
    "AGENT_ROLES",
    "ARTIFACT_REF",
    "BLOCKING_STATES",
    "CHANNELS",
    "CONTACT_DIMENSION",
    "CUSTOMER_ACTS",
    "CUSTOMER_CHANNELS",
    "DATA_CLASSES",
    "DECISION_RECORDING_ROLES",
    "DECISION_RECORD_STATES",
    "DEPENDENCY_ROLES",
    "DERIVATIVE_DIMENSION",
    "DIMENSIONS",
    "DIMENSION_STATUSES",
    "DURABLE_TYPES",
    "EXCEPTION_STATES",
    "F1_SCHEMA_CONTRACT_VERSION",
    "F1_URI",
    "F2_URI",
    "F3_URI",
    "F6_URI",
    "FACT_KINDS",
    "FORWARD_ORDER",
    "FORWARD_TRANSITIONS",
    "GENERAL",
    "INTERNAL_CHANNELS",
    "IN_PROCESS",
    "JOURNAL",
    "LIFECYCLE_STATES",
    "NEEDS_REVIEW_REASONS",
    "NON_DELEGABLE_ROLES",
    "POLICY_BINDING",
    "POLICY_GATE_FAILURE",
    "PURPOSE_CLASSES",
    "QUARANTINE_ROLES",
    "REASONS",
    "RECORD_SCHEMAS_RESOURCE",
    "RECORD_SCHEMAS_SHA256",
    "RESTRICTED_PURPOSE_CLASSES",
    "RETIRE_ROLES",
    "ROLES",
    "SCHEMAS",
    "SOURCE_SHA256",
    "STAGES",
    "SUSPEND_ROLES",
    "UNAVAILABLE_POLICY",
    "UNRESOLVED_USES",
    "UNSTORED_WRITES",
    "USE_EVALUATION",
    "AdmissionDecision",
    "AuthorityError",
    "Binding",
    "Condition",
    "ContributingInput",
    "CustomerEntitlement",
    "DatabaseRecordStore",
    "DecisionEntry",
    "Delegation",
    "DimensionDecision",
    "EpochChanged",
    "Evaluation",
    "ExceptionCase",
    "FieldPolicy",
    "GateFailure",
    "HistoryError",
    "JournalReaderRefused",
    "KnownValue",
    "LifecycleTransition",
    "PersistedRecord",
    "PolicyRegistry",
    "PolicySnapshot",
    "PolicySource",
    "PolicyWrite",
    "Projection",
    "RecordError",
    "RecordStore",
    "RecordVersion",
    "RegistryFact",
    "ReleaseAudience",
    "ReplayRefused",
    "SchemaError",
    "SourceHold",
    "SourceIdentity",
    "SourceResource",
    "StaleRegistry",
    "StoreConflict",
    "StoreUnavailable",
    "StoredRecord",
    "TenantContextRefused",
    "UnresolvedUse",
    "UseRequest",
    "UseScope",
    "artifact_ref",
    "aware",
    "body_sha256",
    "decision_problems",
    "definition_uri",
    "dimension_problems",
    "entitlement_excess",
    "enum_values",
    "evaluate_use",
    "evaluation_ref",
    "field_disposition",
    "format_time",
    "freeze",
    "gate",
    "gate_failure",
    "lifecycle_admits",
    "mandatory_dimensions",
    "parse_time",
    "release_policy",
    "scope_covers",
    "sealable_epoch",
    "sharing",
    "sources",
    "storage_identity",
    "thaw",
    "unresolved_use_guarded",
    "validate",
]
