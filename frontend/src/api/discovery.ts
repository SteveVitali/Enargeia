// The closed wire of the C201-UI05 discovery campaign and C201-UI07 metadata
// freshness reads (E201 `Wire_c201_ui05_1`/`_2`/`_10`, `Wire_c201_ui07_1`: the
// C201 `Campaign`, `FrontierEntry` and `MetadataObservation` documents) and the
// routes of their commands. Each predicate accepts exactly the members its C201
// definition requires and nothing else, so a changed response is refused (a
// transport refusal), never half-shown.
import {
  anyText,
  evidences,
  id,
  isC201Ref,
  isDigest,
  isEnvelope,
  isEvidence,
  type C201Digest,
  type C201Ref,
  type Envelope,
  type EvidenceRef,
} from "./catalog.ts";
import {
  all,
  closed,
  count,
  flag,
  isHistoryEntry,
  isInspected,
  isPage,
  nullable,
  oneOf,
} from "./resources.ts";

export const CAMPAIGN_STATES = [
  "draft",
  "ready",
  "running",
  "paused",
  "cancelled",
  "completed",
  "blocked",
] as const;
export const FRONTIER_STATES = [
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
] as const;
export const SEED_KINDS = [
  "catalog",
  "publisher",
  "search_result",
  "document",
  "dataset",
  "service",
] as const;
const HTTP_RESULTS = [
  "new_representation",
  "not_modified",
  "failed",
  "restricted",
  "unavailable",
] as const;
const VALUE_STATES = [
  "present",
  "explicit_null",
  "empty_string",
  "source_omitted",
  "not_in_schema",
  "policy_omitted",
  "xml_nil",
  "unavailable",
] as const;
const FRESHNESS = [
  "current_for_check_contract",
  "stale",
  "unknown",
  "restricted",
] as const;
const DIMENSIONS = [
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
] as const;
const ROLES = [
  "source_asserted_modified",
  "source_asserted_published",
  "observed",
  "checked",
  "extracted",
  "recorded",
  "source_occurrence",
  "source_effective",
  "source_load",
  "inference_created",
] as const;
const PRECISIONS = [
  "year",
  "month",
  "day",
  "second",
  "fractional_second",
  "unknown",
] as const;
const BASES = ["source_assertion", "system_observation", "unknown"] as const;

export type BudgetDimension = {
  name: (typeof DIMENSIONS)[number];
  limit: number | null;
  spent: number;
  reserved: number;
  unit: string;
  currency: string | null;
  unknown_expenditure: boolean;
};
export type Campaign = {
  envelope: Envelope;
  ref: C201Ref;
  purpose: string;
  workload_refs: C201Ref[];
  coverage_cell_refs: C201Ref[];
  seed_refs: EvidenceRef[];
  allowed_route_refs: C201Ref[];
  metadata_admission: {
    contract_owner: "F1.UseEvaluation";
    id: string;
    evidence_locator: string;
  };
  ranking_policy_ref: C201Ref;
  max_depth: number;
  max_new_origins: number;
  max_candidates: number;
  exploration_share: number;
  discovery_disabled: boolean;
  budget: {
    root_id: string;
    revision: string;
    absolute_deadline: string;
    dimensions: BudgetDimension[];
    owner_id: string;
    execution_enabled: boolean;
  };
  schedule_ref: C201Ref | null;
  state: (typeof CAMPAIGN_STATES)[number];
  stop_rule: string;
};
export type FrontierEntry = {
  envelope: Envelope;
  campaign_ref: C201Ref;
  iteration_id: string;
  locator_ref: EvidenceRef;
  parent_entry_id: string | null;
  seed_ref: EvidenceRef;
  depth: number;
  coverage_cell_ref: C201Ref;
  discovery_reason: string;
  priority_policy_ref: C201Ref;
  priority_explanation: string;
  next_eligible_at: string;
  route_ref: C201Ref;
  robots_evidence_ref: EvidenceRef | null;
  dedup_fingerprint: C201Digest;
  state: (typeof FRONTIER_STATES)[number];
  attempt_count: number;
  stop_reason: string | null;
};
export type Clock = {
  literal: string | null;
  role: (typeof ROLES)[number];
  precision: (typeof PRECISIONS)[number];
  timezone: string | null;
  basis: (typeof BASES)[number];
  evidence_refs: EvidenceRef[];
};
export type FieldObservation = {
  selector: string;
  value_state: (typeof VALUE_STATES)[number];
  literal: string | null;
  native_type: string | null;
  source_clock: Clock | null;
  observed_at: string;
  last_checked_at: string;
  last_changed_at: string | null;
  next_due_at: string;
  evidence_refs: EvidenceRef[];
  freshness: (typeof FRESHNESS)[number];
};
export type MetadataObservation = {
  envelope: Envelope;
  object_ref: C201Ref;
  representation_ref: EvidenceRef | null;
  observation_interval_start: string;
  observation_interval_end: string;
  fields: FieldObservation[];
  http_result: (typeof HTTP_RESULTS)[number];
  validator: string | null;
  validator_variant_fingerprint: C201Digest | null;
  previous_observation_id: string | null;
  row_freshness_claim: false;
};

const time = (v: unknown): v is string => typeof v === "string";
const amount = (v: unknown): v is number =>
  typeof v === "number" && Number.isFinite(v) && v >= 0;
const isDimension = closed<BudgetDimension>({
  name: oneOf(DIMENSIONS),
  limit: nullable(amount),
  spent: amount,
  reserved: amount,
  unit: anyText,
  currency: nullable(anyText),
  unknown_expenditure: flag,
});
const refs = (v: unknown) => all(v, isC201Ref);
export const isCampaign = closed<Campaign>({
  envelope: isEnvelope,
  ref: isC201Ref,
  purpose: anyText,
  workload_refs: refs,
  coverage_cell_refs: refs,
  seed_refs: evidences,
  allowed_route_refs: refs,
  metadata_admission: closed<Campaign["metadata_admission"]>({
    contract_owner: (v) => v === "F1.UseEvaluation",
    id,
    evidence_locator: anyText,
  }),
  ranking_policy_ref: isC201Ref,
  max_depth: count,
  max_new_origins: count,
  max_candidates: count,
  exploration_share: (v) => amount(v) && v <= 1,
  discovery_disabled: flag,
  budget: closed<Campaign["budget"]>({
    root_id: id,
    revision: anyText,
    absolute_deadline: time,
    dimensions: (v) => all(v, isDimension),
    owner_id: id,
    execution_enabled: flag,
  }),
  schedule_ref: nullable(isC201Ref),
  state: oneOf(CAMPAIGN_STATES),
  stop_rule: anyText,
});
export const isFrontierEntry = closed<FrontierEntry>({
  envelope: isEnvelope,
  campaign_ref: isC201Ref,
  iteration_id: id,
  locator_ref: isEvidence,
  parent_entry_id: nullable(id),
  seed_ref: isEvidence,
  depth: count,
  coverage_cell_ref: isC201Ref,
  discovery_reason: anyText,
  priority_policy_ref: isC201Ref,
  priority_explanation: anyText,
  next_eligible_at: time,
  route_ref: isC201Ref,
  robots_evidence_ref: nullable(isEvidence),
  dedup_fingerprint: isDigest,
  state: oneOf(FRONTIER_STATES),
  attempt_count: count,
  stop_reason: nullable(anyText),
});
const isClock = closed<Clock>({
  literal: nullable(anyText),
  role: oneOf(ROLES),
  precision: oneOf(PRECISIONS),
  timezone: nullable(anyText),
  basis: oneOf(BASES),
  evidence_refs: evidences,
});
const isField = closed<FieldObservation>({
  selector: anyText,
  value_state: oneOf(VALUE_STATES),
  literal: nullable(anyText),
  native_type: nullable(anyText),
  source_clock: nullable(isClock),
  observed_at: time,
  last_checked_at: time,
  last_changed_at: nullable(time),
  next_due_at: time,
  evidence_refs: evidences,
  freshness: oneOf(FRESHNESS),
});
export const isObservation = closed<MetadataObservation>({
  envelope: isEnvelope,
  object_ref: isC201Ref,
  representation_ref: nullable(isEvidence),
  observation_interval_start: time,
  observation_interval_end: time,
  fields: (v) => all(v, isField),
  http_result: oneOf(HTTP_RESULTS),
  validator: nullable(anyText),
  validator_variant_fingerprint: nullable(isDigest),
  previous_observation_id: nullable(id),
  row_freshness_claim: (v) => v === false,
});

export const isCampaignPage = isPage(isCampaign);
export const isCampaignInspection = isInspected(isCampaign);
export const isCampaignHistory = isPage(isHistoryEntry);
export const isFrontierPage = isPage(isFrontierEntry);
export const isFreshnessInspection = isInspected(isObservation);

const segment = (value: string) => encodeURIComponent(value);

// The C201-UI05 discovery campaign and C201-UI07 metadata freshness routes.
export const discoveryRoutes = {
  campaigns: "/v1/engine/discovery-campaigns",
  campaign: (id: string) => "/v1/engine/discovery-campaigns/" + segment(id),
  history: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/history",
  revise: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/revisions",
  iterate: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/iterations",
  pause: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/pause",
  resume: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/resume",
  cancel: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/cancel",
  frontier: (id: string) =>
    "/v1/engine/discovery-campaigns/" + segment(id) + "/frontier",
  seeds: "/v1/engine/seeds",
  freshness: (objectId: string) =>
    "/v1/engine/catalog/objects/" + segment(objectId) + "/freshness",
  metadataChecks: "/v1/engine/metadata-checks",
} as const;
