// The discovery reads' closed C201 predicates: a campaign, a frontier entry and
// a metadata observation are accepted exactly; an extra or missing member, an
// unknown state, a share above one or a claimed row freshness is refused, never
// half-shown. The routes encode their path segments.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  discoveryRoutes,
  isCampaignInspection,
  isFreshnessInspection,
  isFrontierPage,
} from "../../../src/workbench-client.ts";

const digest = {
  algorithm: "sha256",
  hex: "0".repeat(64),
  subject: "contract",
};
const ref = (kind: string) => ({ kind, id: kind + "-1", version: "1", digest });
const envelope = {
  id: "e",
  schema_version: "c201-candidate/1",
  recorded_at: "2030-01-01T00:00:00Z",
  producer_id: "p",
  retention_ref: ref("RetentionClass"),
  input_refs: [],
};
const campaign = {
  envelope,
  ref: ref("DiscoveryCampaign"),
  purpose: "find sources",
  workload_refs: [],
  coverage_cell_refs: [ref("CoverageCell")],
  seed_refs: [{ kind: "evidence_object", id: "seed", locator_id: null }],
  allowed_route_refs: [ref("RoutePolicy")],
  metadata_admission: {
    contract_owner: "F1.UseEvaluation",
    id: "use",
    evidence_locator: "desk",
  },
  ranking_policy_ref: ref("RankingPolicy"),
  max_depth: 2,
  max_new_origins: 1,
  max_candidates: 10,
  exploration_share: 0.5,
  discovery_disabled: false,
  budget: {
    root_id: "root",
    revision: "0",
    absolute_deadline: "2030-02-01T00:00:00Z",
    dimensions: [
      {
        name: "requests",
        limit: null,
        spent: 0,
        reserved: 0,
        unit: "count",
        currency: null,
        unknown_expenditure: false,
      },
    ],
    owner_id: "owner",
    execution_enabled: true,
  },
  schedule_ref: null,
  state: "ready",
  stop_rule: "frontier exhausted",
};
const state = {
  ref: {
    schema_uri: "urn:c201#/$defs/Campaign",
    kind: "DiscoveryCampaign",
    id: "c",
    version: "1",
    digest: "0".repeat(64),
  },
  etag: '"c.1"',
  lifecycle: "ready",
  observed_at: "2030-01-01T00:00:00Z",
  policy_epoch: "5",
  availability: "available",
  omissions: [],
  actions: [],
  links: [],
};
const entry = {
  envelope,
  campaign_ref: ref("DiscoveryCampaign"),
  iteration_id: "it",
  locator_ref: { kind: "evidence_object", id: "loc", locator_id: "https://p" },
  parent_entry_id: null,
  seed_ref: { kind: "evidence_object", id: "seed", locator_id: null },
  depth: 0,
  coverage_cell_ref: ref("CoverageCell"),
  discovery_reason: "seed",
  priority_policy_ref: ref("RankingPolicy"),
  priority_explanation: "tier 2",
  next_eligible_at: "2030-01-01T00:00:00Z",
  route_ref: ref("RoutePolicy"),
  robots_evidence_ref: null,
  dedup_fingerprint: digest,
  state: "expanded",
  attempt_count: 1,
  stop_reason: null,
};
const observation = {
  envelope,
  object_ref: ref("dataset"),
  representation_ref: null,
  observation_interval_start: "2030-01-01T00:00:00Z",
  observation_interval_end: "2030-01-01T00:00:00Z",
  fields: [
    {
      selector: "title",
      value_state: "present",
      literal: "Permits",
      native_type: null,
      source_clock: null,
      observed_at: "2030-01-01T00:00:00Z",
      last_checked_at: "2030-01-01T00:00:00Z",
      last_changed_at: null,
      next_due_at: "2030-01-02T00:00:00Z",
      evidence_refs: [],
      freshness: "current_for_check_contract",
    },
  ],
  http_result: "not_modified",
  validator: "v1",
  validator_variant_fingerprint: null,
  previous_observation_id: "o0",
  row_freshness_claim: false,
};
const page = (items: unknown[]) => ({
  items,
  next_cursor: null,
  snapshot_ref: {
    schema_uri: "urn:e201#/$defs/Ref",
    kind: "FrontierPage",
    id: "p",
    version: "5",
    digest: "0".repeat(64),
  },
  completeness: "complete_in_frame",
  omission_codes: [],
  policy_epoch: "5",
});

void test("a campaign is accepted exactly and any change refused", () => {
  assert.ok(isCampaignInspection({ state, document: campaign }));
  for (const change of [
    { extra: 1 },
    { exploration_share: 1.5 },
    { state: "done" },
    { max_depth: -1 },
  ])
    assert.ok(
      !isCampaignInspection({ state, document: { ...campaign, ...change } }),
      JSON.stringify(change),
    );
  const missing: Record<string, unknown> = { ...campaign };
  delete missing.stop_rule;
  assert.ok(!isCampaignInspection({ state, document: missing }));
});

void test("a frontier entry is accepted exactly", () => {
  assert.ok(isFrontierPage(page([entry])));
  assert.ok(!isFrontierPage(page([{ ...entry, state: "fetched" }])));
  assert.ok(!isFrontierPage(page([{ ...entry, depth: "0" }])));
});

void test("an observation never claims row freshness", () => {
  assert.ok(isFreshnessInspection({ state, document: observation }));
  assert.ok(
    !isFreshnessInspection({
      state,
      document: { ...observation, row_freshness_claim: true },
    }),
  );
});

void test("the routes encode their path segments", () => {
  assert.equal(
    discoveryRoutes.frontier("a/b"),
    "/v1/engine/discovery-campaigns/a%2Fb/frontier",
  );
  assert.equal(
    discoveryRoutes.freshness("x y"),
    "/v1/engine/catalog/objects/x%20y/freshness",
  );
});
