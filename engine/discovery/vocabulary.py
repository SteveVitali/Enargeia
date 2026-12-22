"""The closed discovery vocabulary: campaign and frontier states, the frontier transition table, the
rank tiers, the metadata acts, observation enums and the C201 → G4 budget-dimension map.

Each enum tuple is the exact ``enum`` of its C201 definition in
``docs/design/engine-phase2/C201-contracts.json`` (the candidate contract
``urn:enargeia:phase2:c201:candidate:1``: ``Campaign``, ``FrontierEntry``, ``MetadataObservation``,
``FieldObservation``, ``BudgetDimension``), in the contract's order; the tests re-derive each one
from the pinned file. The transitions are C201 §6's queue: ``queued → eligible → leased → fetching
→ observed → expanded | terminal`` with the side states ``retry_wait``, ``paused``, ``quarantined``,
``policy_blocked``, ``budget_exhausted`` and ``cancelled`` (ADR-142 §3).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.source_catalog import C201_SCHEMA

CAMPAIGN_SCHEMA: Final = C201_SCHEMA + "#/$defs/Campaign"
FRONTIER_ENTRY_SCHEMA: Final = C201_SCHEMA + "#/$defs/FrontierEntry"
OBSERVATION_SCHEMA: Final = C201_SCHEMA + "#/$defs/MetadataObservation"
CAMPAIGN_KIND: Final = "DiscoveryCampaign"
SEED_KIND: Final = "DiscoverySeed"
ITERATION_KIND: Final = "DiscoveryIteration"
OBSERVATION_KIND: Final = "MetadataObservation"
IMPACT_KIND: Final = "MetadataImpactEvent"
CHECK_KIND: Final = "MetadataCheckDraft"
SCHEMA_VERSION: Final = "c201-candidate/1"

CAMPAIGN_STATES: Final = (
    "draft",
    "ready",
    "running",
    "paused",
    "cancelled",
    "completed",
    "blocked",
)
FRONTIER_STATES: Final = (
    "queued",
    "eligible",
    "leased",
    "fetching",
    "observed",
    "expanded",
    "terminal",
    "retry_wait",
    "paused",
    "quarantined",
    "policy_blocked",
    "budget_exhausted",
    "cancelled",
)
HTTP_RESULTS: Final = ("new_representation", "not_modified", "failed", "restricted", "unavailable")
VALUE_STATES: Final = (
    "present",
    "explicit_null",
    "empty_string",
    "source_omitted",
    "not_in_schema",
    "policy_omitted",
    "xml_nil",
    "unavailable",
)
FRESHNESS: Final = ("current_for_check_contract", "stale", "unknown", "restricted")
BUDGET_DIMENSION_NAMES: Final = (
    "requests",
    "attempts",
    "wire_bytes",
    "decoded_bytes",
    "retained_bytes",
    "rows",
    "pages",
    "documents",
    "wall_seconds",
    "cpu_seconds",
    "children",
    "browser_actions",
    "browser_subrequests",
    "ocr_calls",
    "model_calls",
    "input_tokens",
    "output_tokens",
    "review_seconds",
    "money_minor_units",
)
SEED_KINDS: Final = ("catalog", "publisher", "search_result", "document", "dataset", "service")

# The C201 frontier queue (module docstring): every permitted (from, to) move. A child is inserted
# directly in one of ``INSERT_STATES``; nothing leaves a closed state.
TRANSITIONS: Final = frozenset(
    {
        ("queued", "eligible"),
        ("eligible", "leased"),
        ("leased", "fetching"),
        ("fetching", "observed"),
        ("observed", "expanded"),
        ("observed", "terminal"),
        ("leased", "retry_wait"),
        ("fetching", "retry_wait"),
        ("retry_wait", "eligible"),
        ("fetching", "quarantined"),
        ("eligible", "policy_blocked"),
        ("leased", "policy_blocked"),
        ("eligible", "terminal"),
        ("leased", "terminal"),
        *((open_state, "paused") for open_state in ("queued", "eligible", "retry_wait")),
        ("paused", "queued"),
        *((open_state, "budget_exhausted") for open_state in ("queued", "eligible", "retry_wait")),
        *(
            (open_state, "cancelled")
            for open_state in ("queued", "eligible", "retry_wait", "paused", "leased", "fetching")
        ),
    }
)
INSERT_STATES: Final = frozenset({"queued", "paused", "terminal", "budget_exhausted"})
OPEN_STATES: Final = frozenset({"queued", "eligible", "retry_wait"})
CLOSED_STATES: Final = frozenset(
    {"expanded", "terminal", "quarantined", "policy_blocked", "budget_exhausted", "cancelled"}
)

# The deterministic initial rank (C201 §6), lowest first: due metadata checks and current drift,
# overdue maintained cells, known institutional/catalog enumeration (the admitted seeds), then new
# candidates within the explicit exploration allocation.
RANK_TIERS: Final = MappingProxyType(
    {
        0: "due metadata check",
        1: "overdue maintained cell",
        2: "known enumeration",
        3: "new candidate",
    }
)
EXPLORATION_TIER: Final = 3

# The F1 acts a discovery fetch may perform: reading a published metadata representation. A seed's
# and a campaign's metadata use must be one of these; data acquisition never is (C201 I01).
METADATA_ACTS: Final = frozenset({"access_document"})

# Budget dimensions an executable campaign must bound (C201 I03: a null required limit disables
# execution; zero disables its dimension), and the G4 root-ledger dimension each one is charged to.
REQUIRED_DIMENSIONS: Final = ("requests", "attempts", "wire_bytes", "children")
G4_DIMENSION: Final = MappingProxyType(
    {
        "requests": "requests",
        "attempts": "attempts",
        "wire_bytes": "input_bytes",
        "decoded_bytes": "decoded_bytes",
        "retained_bytes": "output_bytes",
        "rows": "records",
        "children": "records",
        "model_calls": "model_calls",
        "input_tokens": "input_tokens",
        "output_tokens": "output_tokens",
        "review_seconds": "review_seconds",
    }
)

# Fields whose change in a new metadata representation is impactful (C201 §6): a changed download
# locator, schema, rights, grain, key, time or coverage evidence creates a typed impact event; a
# catalog-only title change does not.
IMPACT_FIELDS: Final = frozenset(
    {"download_locator", "schema", "rights", "grain", "key", "time", "coverage"}
)

# The one ranking policy this library implements (its explanation names the tier and the fair
# share it applied). A campaign must cite exactly it.
RANKING_POLICY_ID: Final = "deterministic-initial-rank"
RANKING_POLICY_VERSION: Final = "1"
