// The native-contract reads' closed predicates: a stream contract, a native
// schema revision and a connector profile are accepted exactly; an extra or
// missing member, an unknown capability status or an unknown key role is
// refused, never half-shown. A capability is enabled in the view only when the
// server's state names it qualified; any other state says why not.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  contractRoutes,
  isConnectorInspection,
  isSchemaInspection,
  isStreamInspection,
  qualificationOf,
} from "../../../src/workbench-client.ts";

const digest = {
  algorithm: "sha256",
  hex: "a".repeat(64),
  subject: "contract",
};
const ref = (kind: string) => ({ kind, id: kind + "-1", version: "1", digest });
const e201 = (kind: string) => ({
  schema_uri: "urn:x#/$defs/" + kind,
  kind,
  id: kind + "-1",
  version: "1",
  digest: "b".repeat(64),
});
const envelope = {
  id: "e",
  schema_version: "1",
  recorded_at: "2030-01-01T00:00:00Z",
  producer_id: "p",
  retention_ref: ref("RetentionClass"),
  input_refs: [],
};
const capability = {
  name: "bulk",
  status: "documented_only",
  deployment_ref: ref("publishing_system"),
  api_version: "v2",
  evidence_refs: [
    { kind: "metadata_observation", id: "doc", locator_id: null },
  ],
  limitation: "documented only",
  expires_at: null,
};
const stream = {
  envelope,
  ref: ref("acquisition_stream"),
  publisher_ref: ref("publisher"),
  system_ref: ref("publishing_system"),
  dataset_ref: ref("dataset"),
  distribution_refs: [],
  service_refs: [],
  native_namespace: "ns",
  source_epoch: "e1",
  grain_statement: "one row",
  universe_statement: "listed rows",
  schema_ref: ref("native_schema_revision"),
  projection_ref: ref("Projection"),
  connector_ref: ref("ConnectorDraft"),
  parser_ref: ref("Parser"),
  key_selectors: [],
  capabilities: [capability],
  clock_semantics_refs: [],
  deletion_semantics_refs: [],
  policy_evaluation: {
    contract_owner: "F1.UseEvaluation",
    id: "use",
    evidence_locator: "desk",
  },
  budget_ref: ref("BudgetRoot"),
  retention_ref: ref("RetentionClass"),
  allowed_claims: [],
  owner_id: "owner",
};
const schema = {
  envelope,
  ref: ref("native_schema_revision"),
  stream_id: "s",
  source_epoch: "e1",
  declared_schema_refs: [],
  observation_refs: [],
  fields: [
    {
      selector: "PERMIT_NUM",
      declared_type: null,
      observed_types: ["string"],
      units_claim: null,
      codebook_refs: [],
      required_for_contract: false,
      key_role: "candidate",
      missingness_states: [],
    },
  ],
  drift_class: "unknown",
  affected_contract_refs: [],
};
const connector = {
  name: "c",
  version: "1",
  implementation_ref: e201("ConnectorImplementation"),
  platform: "bulk_file",
  representation_mime_types: ["application/json"],
  schema_ref: e201("NativeSchema"),
  parser_ref: e201("Parser"),
  claimed_capabilities: [capability],
  origin_policy_ref: e201("OriginPolicy"),
  test_manifest_ref: e201("ConnectorTestManifest"),
  max_response_bytes: 1000,
  max_page_count: 5,
  expected_previous: null,
};
type State = Parameters<typeof qualificationOf>[0];
const state = (omissions: string[], links: State["links"] = []): State => ({
  ref: e201("StreamContract"),
  etag: '"e"',
  lifecycle: "active",
  observed_at: "2030-01-01T00:00:00Z",
  policy_epoch: "5",
  availability: omissions.length ? "partial" : "available",
  omissions,
  actions: [],
  links,
});

test("the native-contract documents are accepted exactly", () => {
  assert.ok(isStreamInspection({ state: state([]), document: stream }));
  assert.ok(isSchemaInspection({ state: state([]), document: schema }));
  assert.ok(isConnectorInspection({ state: state([]), document: connector }));
  const missing: Record<string, unknown> = { ...stream };
  delete missing.owner_id;
  assert.ok(!isStreamInspection({ state: state([]), document: missing }));
  assert.ok(
    !isStreamInspection({
      state: state([]),
      document: { ...stream, capabilities: [{ ...capability, status: "on" }] },
    }),
  );
  const field = { ...schema.fields[0], key_role: "primary" };
  assert.ok(
    !isSchemaInspection({
      state: state([]),
      document: { ...schema, fields: [field] },
    }),
  );
  assert.ok(
    !isConnectorInspection({
      state: state([]),
      document: { ...connector, extra: true },
    }),
  );
});

test("a capability is enabled only when the server names it qualified", () => {
  const partial = state(["capability_bulk:capability_documented_only"]);
  assert.equal(qualificationOf(partial, "bulk"), "capability_documented_only");
  const enabled = state(
    [],
    [{ rel: "qualified:bulk", operation_id: "c201_ui03_2", resource_id: "s" }],
  );
  assert.equal(qualificationOf(enabled, "bulk"), null);
  assert.equal(qualificationOf(state([]), "delta"), "not qualified");
});

test("the routes encode their path segments", () => {
  assert.equal(
    contractRoutes.stream("a/b"),
    "/v1/engine/stream-contracts/a%2Fb",
  );
  assert.equal(
    contractRoutes.probe("p 1"),
    "/v1/engine/authoring-artifacts/p%201",
  );
});
