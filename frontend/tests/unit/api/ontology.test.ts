// The ONT-REG and ARCH-C01 read predicates accept exactly their closed E201,
// D201 and G5 shapes: a changed response is refused, never half-shown.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  isComponent,
  isMetricObservation,
  isOntologyPage,
  isOntologyVersion,
} from "../../../src/api/ontology.ts";

const E201 = "urn:enargeia:phase2:E201:contracts:1";
const ref = (kind: string, id: string) => ({ schema_uri: E201, kind, id });
const version = () => ({
  module_id: "permits",
  version: "1",
  parent_ref: null,
  horizon_ids: ["H3"],
  type_signatures: [
    {
      type_id: "permit",
      definition: "A permit.",
      parent_type_refs: [],
      identity_policy_ref: ref("IdentityPolicy", "permit"),
    },
  ],
  predicate_signatures: [
    {
      predicate_id: "work_status",
      definition: "The status.",
      subject_type_ref: ref("OntologyType", "permits/permit"),
      object_type_ref: null,
      literal_type: "concept",
      cardinality: "one",
      temporal_policy_ref: ref("TemporalPolicy", "state_interval"),
      evidence_requirement_ref: ref("EvidenceRequirement", "source_locator"),
    },
  ],
  dependency_refs: [],
  compatibility_plan_ref: ref("InitialVersion", "permits-initial"),
});

test("an exact ontology version is accepted, in a page too", () => {
  assert.ok(isOntologyVersion(version()));
  const page = {
    items: [version()],
    next_cursor: null,
    snapshot_ref: ref("OntologyVersionPage", "p"),
    completeness: "complete_in_frame",
    omission_codes: [],
    policy_epoch: "5",
  };
  assert.ok(isOntologyPage(page));
});

test("any other ontology version shape is refused", () => {
  const cases: [string, (v: Record<string, unknown>) => void][] = [
    ["extra member", (v) => (v.extension = {})],
    ["missing member", (v) => delete v.dependency_refs],
    ["application as family", (v) => (v.horizon_ids = ["D8"])],
    ["no family", (v) => (v.horizon_ids = [])],
    [
      "unknown cardinality",
      (v) =>
        ((v.predicate_signatures as Record<string, unknown>[])[0]!.cardinality =
          "several"),
    ],
    [
      "versioned ref without digest",
      (v) =>
        (v.compatibility_plan_ref = {
          ...ref("BreakingMigration", "m"),
          version: "1",
        }),
    ],
  ];
  for (const [name, change] of cases) {
    const v = version() as unknown as Record<string, unknown>;
    change(v);
    assert.equal(isOntologyVersion(v), false, name);
  }
});

const component = () => ({
  component_id: "serving",
  kind: "pg_serving",
  required: true,
  snapshot_id: "s1",
  schema_ref: {
    kind: "SchemaVersion",
    id: "s",
    version: "1",
    digest: "d".repeat(64),
  },
  digest: "f".repeat(64),
  safe_locator_ref: "loc",
  validation_receipt: {
    kind: "Receipt",
    id: "r",
    version: "1",
    digest: "e".repeat(64),
  },
});

test("a D201 component and a G5 observation are accepted only exactly", () => {
  assert.ok(isComponent(component()));
  assert.equal(isComponent({ ...component(), digest: "F".repeat(64) }), false);
  assert.equal(isComponent({ ...component(), extra: 1 }), false);
  const metric = {
    metric: "m",
    window_start: "2026-01-01T00:00:00Z",
    window_end: "2026-01-01T00:05:00Z",
    eligible: 1,
    success: 1,
    failed: 0,
    unknown: 0,
    excluded_invalid: 0,
    p50: null,
    p95: null,
    unit: "ms",
    clock_basis: "fixture",
    scope: "serving",
    status: "synthetic",
  };
  assert.ok(isMetricObservation(metric));
  assert.equal(isMetricObservation({ ...metric, status: "healthy" }), false);
  assert.equal(isMetricObservation({ ...metric, eligible: -1 }), false);
});
