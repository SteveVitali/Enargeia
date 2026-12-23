// The catalog reads' closed C201 predicates: exact members, enums, digest
// pattern and a group's constant `authority_union: false`; any change is
// refused, never half-shown.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  catalogRoutes,
  isCatalogObject,
  isSourceGroup,
} from "../../../src/workbench-client.ts";

const digest = (subject: string) => ({
  algorithm: "sha256",
  hex: "0".repeat(64),
  subject,
});
const ref = (kind: string) => ({
  kind,
  id: "catalog-object-1",
  version: "1",
  digest: digest("selected_projection"),
});
const envelope = {
  id: "catalog-object-1@1",
  schema_version: "1",
  recorded_at: "2030-01-01T00:00:00Z",
  producer_id: "principal",
  retention_ref: ref("RetentionClass"),
  input_refs: [{ kind: "metadata_observation", id: "o", locator_id: null }],
};
const object = {
  envelope,
  ref: ref("dataset"),
  kind: "dataset",
  names: ["Permits", "Permits"],
  native_identities: [
    { namespace: "portal", epoch: "1", literal: "a", evidence_refs: [] },
  ],
  parent_refs: [],
  authority_scope_claims: [],
  metadata_observation_refs: [],
  readiness: "discovered",
  health: "unknown",
  expected_prior_ref: null,
};
const group = {
  envelope,
  ref: ref("source_group"),
  purpose: "refresh",
  selection_expression_ref: null,
  members: [ref("dataset")],
  resolved_at: "2030-01-01T00:00:00Z",
  membership_digest: digest("manifest"),
  authority_union: false,
};

test("an exact catalog object and source group are accepted", () => {
  assert.ok(isCatalogObject(object));
  assert.ok(isSourceGroup(group));
});

test("a changed catalog object is refused", async (t) => {
  const changed: [string, unknown][] = [
    ["extra member", { ...object, extra: 1 }],
    ["unknown kind", { ...object, kind: "mirror" }],
    ["unknown readiness", { ...object, readiness: "active" }],
    ["empty name", { ...object, names: [""] }],
    [
      "uppercase digest",
      {
        ...object,
        ref: {
          ...object.ref,
          digest: { ...digest("schema"), hex: "A".repeat(64) },
        },
      },
    ],
    ["missing member", { ...object, health: undefined }],
  ];
  for (const [label, value] of changed)
    await t.test(label, () => assert.equal(isCatalogObject(value), false));
});

test("a group claiming union authority is refused", () => {
  assert.equal(isSourceGroup({ ...group, authority_union: true }), false);
});

test("catalog routes escape identifiers", () => {
  assert.equal(catalogRoutes.object("a/b"), "/v1/engine/catalog/objects/a%2Fb");
  assert.equal(
    catalogRoutes.resolve("g 1"),
    "/v1/engine/source-groups/g%201/resolve-members",
  );
});
