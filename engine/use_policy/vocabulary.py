"""Closed use-policy vocabularies: the exact F1/F6 enums plus the declared policy readings.

Every enum here is read from the exact packaged record schemas, never retyped. The enums are
resolved on first access (PEP 562 ``__getattr__``), so importing this module reads no resource;
each is resolved once (under a lock, also when threads race) and then bound in this module, so
every later read is that same tuple (``ACTS is ACTS``) and no later change can reach it. The
schema view it is read from is deep-frozen (``record_schemas``, ADR-087).
The declared readings are the only places policy meaning is added (provisional, ADR-009..012):

* ``ACT_DIMENSIONS``: which of the 13 F1 permission dimensions are mandatory for each act. Only
  mandatory dimensions are consulted, so an unknown *unrelated* dimension never blocks an
  independently allowed act (REQ-POL-0001); a mandatory one that is ``withheld``, ``unknown`` or
  ``not_applicable`` always denies.
* ``UNRESOLVED_USES``: F1 U01-U06 exactly (owner/before/landing), each with the acts it guards.
  A decision that still lists a U-id cannot permit a guarded act.
* ``ROLES`` / ``FORWARD_TRANSITIONS``: the F1 section 5 lifecycle authority.

Every module-level table is immutable (frozensets, tuples, ``MappingProxyType``).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from .record_schemas import F1_URI, F6_URI, definition_uri, enum_values

USE_SCOPE: Final = definition_uri(F1_URI, "UseScope")
DIMENSION_DECISION: Final = definition_uri(F1_URI, "DimensionDecision")

# The schema-derived enums: (definition, pointer to the enum's property). Declared here for the
# type checker and bound by ``__getattr__`` below on the first access of each.
_SCHEMA_ENUMS: Final[Mapping[str, tuple[str, tuple[str, ...]]]] = MappingProxyType(
    {
        "ACTS": (USE_SCOPE, ("properties", "act")),
        "CHANNELS": (USE_SCOPE, ("properties", "channels")),
        "DIMENSIONS": (DIMENSION_DECISION, ("properties", "dimension")),
        "DIMENSION_STATUSES": (DIMENSION_DECISION, ("properties", "status")),
        "LIFECYCLE_STATES": (definition_uri(F1_URI, "SourceResource"), ("properties", "lifecycle")),
        "DECISION_RECORD_STATES": (
            definition_uri(F1_URI, "AdmissionDecision"),
            ("properties", "record_state"),
        ),
        "DATA_CLASSES": (definition_uri(F1_URI, "FieldPolicy"), ("properties", "data_class")),
        "EXCEPTION_STATES": (definition_uri(F1_URI, "ExceptionCase"), ("properties", "state")),
        "DEPENDENCY_ROLES": (
            definition_uri(F6_URI, "LineageInput"),
            ("properties", "dependency_roles"),
        ),
    }
)
ACTS: tuple[str, ...]
CHANNELS: tuple[str, ...]
DIMENSIONS: tuple[str, ...]
DIMENSION_STATUSES: tuple[str, ...]
LIFECYCLE_STATES: tuple[str, ...]
DECISION_RECORD_STATES: tuple[str, ...]
DATA_CLASSES: tuple[str, ...]
EXCEPTION_STATES: tuple[str, ...]
DEPENDENCY_ROLES: tuple[str, ...]


_RESOLVING: Final = threading.Lock()


def __getattr__(name: str) -> tuple[str, ...]:
    """A schema-derived enum, read from the packaged record schemas on its first use and bound
    here, so it is resolved once and every later read is the same object."""
    spec = _SCHEMA_ENUMS.get(name)
    if spec is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    namespace = globals()
    with _RESOLVING:
        value: tuple[str, ...] | None = namespace.get(name)
        if value is None:
            definition, pointer = spec
            value = enum_values(definition, *pointer)
            namespace[name] = value
    return value


INTERNAL_CHANNELS: Final = frozenset({"internal_design", "internal_research"})
# Channels whose recipient is a customer (tenant) and which need a current entitlement.
CUSTOMER_CHANNELS: Final = frozenset(
    {"pull_api", "console", "json_download", "csv_download", "customer_embedded"}
)
CUSTOMER_ACTS: Final = frozenset({"serve", "download", "embed", "resell"})

# Purpose classes: every request and every recorded decision names one. The three restricted
# classes need their own recorded decision (exact purpose and class) plus the contact/personal
# dimension (REQ-POL-0004); a general-purpose decision never covers them.
GENERAL: Final = "general"
RESTRICTED_PURPOSE_CLASSES: Final = frozenset({"contact_enrichment", "eligibility", "campaign"})
PURPOSE_CLASSES: Final = frozenset({GENERAL}) | RESTRICTED_PURPOSE_CLASSES

ACT_DIMENSIONS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        "access_document": frozenset({"ordinary_access"}),
        "acquire_once": frozenset({"ordinary_access", "accounts_fees_agreements"}),
        "acquire_recurring": frozenset(
            {"ordinary_access", "automated_bulk", "accounts_fees_agreements"}
        ),
        "store": frozenset({"raw_storage_cache_backup", "suppression_deletion_withdrawal"}),
        "extract": frozenset({"extraction_normalization"}),
        "derive": frozenset({"derivative_events_aggregates"}),
        "serve": frozenset(
            {
                "row_subset_redistribution",
                "attribution_branding_currentness",
                "suppression_deletion_withdrawal",
            }
        ),
        "download": frozenset(
            {
                "row_subset_redistribution",
                "embedding_reusable_copies_resale",
                "attribution_branding_currentness",
                "suppression_deletion_withdrawal",
            }
        ),
        "embed": frozenset(
            {
                "embedding_reusable_copies_resale",
                "attribution_branding_currentness",
                "suppression_deletion_withdrawal",
            }
        ),
        "resell": frozenset(
            {
                "embedding_reusable_copies_resale",
                "row_subset_redistribution",
                "attribution_branding_currentness",
                "suppression_deletion_withdrawal",
            }
        ),
        "import_tenant_reference": frozenset(
            {"extraction_normalization", "raw_storage_cache_backup"}
        ),
        "process_external": frozenset({"external_processing_release"}),
        "notify_service": frozenset({"contact_personal"}),
        "notify_correction": frozenset({"contact_personal", "suppression_deletion_withdrawal"}),
        "release_public": frozenset(
            {
                "external_processing_release",
                "row_subset_redistribution",
                "attribution_branding_currentness",
            }
        ),
    }
)
# Added to an act's mandatory set by what the request actually uses.
DERIVATIVE_DIMENSION: Final = "derivative_events_aggregates"  # any non-value dependency role
CONTACT_DIMENSION: Final = "contact_personal"  # personal fields or restricted purpose class


@dataclass(frozen=True, slots=True)
class UnresolvedUse:
    id: str
    owner: str
    before: str
    landing: str
    guarded_acts: frozenset[str]
    guarded_channels: frozenset[str] = frozenset()
    guards_personal: bool = False


# F1 contract /unresolved_uses (owner/before/landing exact); guarded_* is the declared reading
# of each "before" clause.
UNRESOLVED_USES: Final[Mapping[str, UnresolvedUse]] = MappingProxyType({
    u.id: u
    for u in (
        UnresolvedUse(
            "U01", "F1/B1/C17 source owner", "customer serving/preview/embedding/copy",
            "F6/H2/H3/H4 admission/offer/rendering",
            frozenset({"serve", "download", "embed", "resell"}),
            CUSTOMER_CHANNELS | {"docs_preview"},
        ),
        UnresolvedUse(
            "U02", "F1/F2/G3/G5", "recurrence or expanded historical act",
            "F2 source contract and G5 operation", frozenset({"acquire_recurring"}),
        ),
        UnresolvedUse(
            "U03", "G3/H2/H4 with F1/F3", "actual tenant import",
            "G3 private-data lifecycle and H4 watchlist", frozenset({"import_tenant_reference"}),
        ),
        UnresolvedUse(
            "U04", "G3/H2/H3/H4/G5 with F6", "actual service/correction send",
            "H2/H4/G5 notice and delivery audit",
            frozenset({"notify_service", "notify_correction"}),
            frozenset({"service_notice", "correction_notice"}),
        ),
        UnresolvedUse(
            "U05", "G3/G7/H2/H4", "new processor/publication",
            "G3 processor and G7 release inventory",
            frozenset({"process_external", "release_public"}),
            frozenset({"public_release", "docs_preview"}),
        ),
        UnresolvedUse(
            "U06", "F1/B1/operator", "affected personal-data commerce/expansion",
            "F1 exact applicability decision; existing OBS-A1-03", frozenset(),
            guards_personal=True,
        ),
    )
})  # fmt: skip

# Lifecycle authority (F1 section 5). Roles are appointments supplied by the caller; the policy
# authority never infers one. Collectors and discovery agents can execute delegated envelopes
# and narrow (quarantine) but cannot review, admit, qualify or activate.
ROLES: Final = frozenset(
    {
        "source_assessor",
        "independent_reviewer",
        "researcher",
        "collector",
        "discovery_agent",
        "quality_owner",
        "accountable_operator",
        "policy_evaluator",
    }
)
AGENT_ROLES: Final = frozenset({"collector", "discovery_agent"})
DECISION_RECORDING_ROLES: Final = frozenset({"source_assessor", "accountable_operator"})
FORWARD_TRANSITIONS: Final[Mapping[tuple[str, str], frozenset[str]]] = MappingProxyType(
    {
        ("discovered", "provenance_checked"): frozenset({"source_assessor"}),
        ("provenance_checked", "access_reviewed"): frozenset({"source_assessor"}),
        ("access_reviewed", "rights_reviewed"): frozenset({"source_assessor"}),
        ("rights_reviewed", "sampled"): frozenset({"researcher", "collector"}),
        ("sampled", "qualified"): frozenset({"quality_owner"}),
        ("qualified", "active"): frozenset({"accountable_operator"}),
    }
)
FORWARD_ORDER: Final = (
    "discovered",
    "provenance_checked",
    "access_reviewed",
    "rights_reviewed",
    "sampled",
    "qualified",
    "active",
)
QUARANTINE_ROLES: Final = ROLES  # any appointed worker/operator may narrow immediately
SUSPEND_ROLES: Final = frozenset({"accountable_operator", "policy_evaluator"})
RETIRE_ROLES: Final = frozenset({"accountable_operator"})
# Lifecycle states in which a resource version cannot support any act.
BLOCKING_STATES: Final = frozenset({"quarantined", "suspended", "retired"})
# The declared reading of F1 section 5 (ADR-010): the lifecycle never grants, but an act needs the
# resource version to have reached its stage. Document access needs verified provenance; other
# internal finite acts need recorded rights decisions; recurring/operational acts and every
# sharing channel need operator activation (qualified -> active for a named use).
DOCUMENT_STATES: Final = frozenset(
    {"provenance_checked", "access_reviewed", "rights_reviewed", "sampled", "qualified", "active"}
)
INTERNAL_STATES: Final = frozenset({"rights_reviewed", "sampled", "qualified", "active"})
OPERATIONAL_STATES: Final = frozenset({"active"})
OPERATIONAL_ACTS: Final = frozenset(
    {
        "acquire_recurring", "serve", "download", "embed", "resell", "import_tenant_reference",
        "process_external", "notify_service", "notify_correction", "release_public",
    }
)  # fmt: skip


def lifecycle_admits(state: str, act: str, sharing: bool) -> bool:
    if act in OPERATIONAL_ACTS or sharing:
        return state in OPERATIONAL_STATES
    if act == "access_document":
        return state in DOCUMENT_STATES
    return state in INTERNAL_STATES


# Safe reason codes: no object id, field name, count or value ever appears in a reason.
REASONS: Final = frozenset(
    {
        "permitted",
        "invalid_request",
        "material_unknown",
        "lineage_incomplete",
        "unknown_resource",
        "resource_unavailable",
        "lifecycle_not_admitted",
        "request_window",
        "source_hold",
        "unknown_field",
        "no_matching_decision",
        "conflicting_decisions",
        "decision_expired",
        "review_overdue",
        "unresolved_use",
        "prohibited_use",
        "dimension_withheld",
        "dimension_unknown",
        "dimension_not_applicable",
        "dimension_missing",
        "dimension_expired",
        "no_affirmative_basis",
        "condition_unmet",
        "blocked_act",
        "field_withheld",
        "required_field_blocked",
        "restricted_control_input",
        "empty_projection",
        "open_exception",
        "delegation_invalid",
        "no_entitlement",
        "tenant_scope",
    }
)

__all__ = [
    "ACTS",
    "ACT_DIMENSIONS",
    "AGENT_ROLES",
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
    "EXCEPTION_STATES",
    "FORWARD_ORDER",
    "FORWARD_TRANSITIONS",
    "GENERAL",
    "INTERNAL_CHANNELS",
    "LIFECYCLE_STATES",
    "PURPOSE_CLASSES",
    "QUARANTINE_ROLES",
    "REASONS",
    "RESTRICTED_PURPOSE_CLASSES",
    "RETIRE_ROLES",
    "ROLES",
    "SUSPEND_ROLES",
    "UNRESOLVED_USES",
    "UnresolvedUse",
    "lifecycle_admits",
]
