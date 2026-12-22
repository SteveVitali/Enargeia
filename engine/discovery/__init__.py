"""Finite discovery campaigns, their crash-safe frontier and per-field metadata freshness (library).

Modules by responsibility:

* ``vocabulary``: the closed C201 campaign, frontier and observation enums, the frontier
  transition table, the rank tiers, the metadata acts and the C201 → G4 budget-dimension map;
* ``documents``: the closed C201 ``Campaign`` decoder and the record digest;
* ``records``: inputs, recorded values and ``DiscoveryRefusal``;
* ``sources``: the ``MetadataSource`` seam a discovery read goes through (no network here);
* ``frontier``: one iteration's frontier: caps before enqueue, the deterministic fair rank,
  fence-guarded leases and the atomic observation + disposition + children commit;
* ``freshness``: per-field metadata observations, the exact-representation 304 rule, typed drift
  events, and metadata check drafts;
* ``campaigns``: ``DiscoveryCampaigns``: seeds, campaigns, iterations and candidates over the one
  admission desk, evaluator, catalog and kernel;
* ``stepping``: the kernel bridge: each iteration attempt a child job of the campaign's budget
  root, and the ``FrontierStepHandler`` the one scheduler runs.

In process (D-DISC02-1); nothing reads a network, grants a privilege or is mounted in the shipped
runtime. Fixture results are never source, runtime or human evidence (ADR-142).
"""

from .campaigns import (
    BOUNDARIES,
    RANKING_POLICY_REF,
    CampaignState,
    DiscoveryCampaigns,
)
from .documents import CAMPAIGN_MEMBERS, decode_campaign, record_digest
from .freshness import CHECK_SCHEMA, CheckVersion, ImpactEvent, MetadataFreshness, Observation
from .frontier import EntryView, Frontier, FrontierLimits, frontier_document
from .records import (
    CampaignEvent,
    CampaignVersion,
    Crash,
    DiscoveryError,
    DiscoveryRefusal,
    Iteration,
    IterationStart,
    IterationSummary,
    Seed,
    SeedInput,
    StepReport,
)
from .sources import MAX_LINKS, Fetched, FetchRequest, FieldValue, Link, MetadataSource
from .stepping import (
    JOB_KIND,
    FrontierStepHandler,
    KernelIterations,
    iteration_of,
    payload_of,
)
from .vocabulary import (
    CAMPAIGN_KIND,
    CAMPAIGN_SCHEMA,
    CAMPAIGN_STATES,
    CHECK_KIND,
    FRONTIER_ENTRY_SCHEMA,
    FRONTIER_STATES,
    METADATA_ACTS,
    OBSERVATION_SCHEMA,
    SEED_KINDS,
    TRANSITIONS,
)

__all__ = [
    "BOUNDARIES",
    "CAMPAIGN_KIND",
    "CAMPAIGN_MEMBERS",
    "CAMPAIGN_SCHEMA",
    "CAMPAIGN_STATES",
    "CHECK_KIND",
    "CHECK_SCHEMA",
    "FRONTIER_ENTRY_SCHEMA",
    "FRONTIER_STATES",
    "JOB_KIND",
    "MAX_LINKS",
    "METADATA_ACTS",
    "OBSERVATION_SCHEMA",
    "RANKING_POLICY_REF",
    "SEED_KINDS",
    "TRANSITIONS",
    "CampaignEvent",
    "CampaignState",
    "CampaignVersion",
    "CheckVersion",
    "Crash",
    "DiscoveryCampaigns",
    "DiscoveryError",
    "DiscoveryRefusal",
    "EntryView",
    "FetchRequest",
    "Fetched",
    "FieldValue",
    "Frontier",
    "FrontierLimits",
    "FrontierStepHandler",
    "ImpactEvent",
    "Iteration",
    "IterationStart",
    "IterationSummary",
    "KernelIterations",
    "Link",
    "MetadataFreshness",
    "MetadataSource",
    "Observation",
    "Seed",
    "SeedInput",
    "StepReport",
    "decode_campaign",
    "frontier_document",
    "iteration_of",
    "payload_of",
    "record_digest",
]
