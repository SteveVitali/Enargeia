// The acquisition reads' envelopes and the command route table: a page and an
// inspection are accepted only with their closed E201 envelope members (the
// producer document itself is the server's, shown whole); every command route
// is one of the ten UI08/UI09/UI11 mutations and names its item only once.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACQUISITION_COMMANDS,
  ACQUISITION_FAMILIES,
  isAcquisitionInspection,
  isAcquisitionPage,
} from "../../../src/workbench-client.ts";

const ref = {
  schema_uri: "urn:x#/$defs/RunPlan",
  kind: "RunPlan",
  id: "acquisition-run-1",
  version: "1",
  digest: "a".repeat(64),
};
const page = {
  items: [{ kind: "RunPlan", id: "acquisition-run-1" }],
  next_cursor: null,
  snapshot_ref: ref,
  completeness: "complete_in_frame",
  omission_codes: [],
  policy_epoch: "5",
};
const state = {
  ref,
  etag: '"e"',
  lifecycle: "staged",
  observed_at: "2030-01-01T00:00:00Z",
  policy_epoch: "5",
  availability: "available",
  omissions: [],
  actions: [],
  links: [],
};

void test("a page needs exactly its E201 envelope", async (t) => {
  await t.test("the closed page is accepted", () => {
    assert.equal(isAcquisitionPage(page), true);
  });
  await t.test("an extra or missing envelope member is refused", () => {
    assert.equal(isAcquisitionPage({ ...page, extra: 1 }), false);
    const missing: Record<string, unknown> = { ...page };
    delete missing.policy_epoch;
    assert.equal(isAcquisitionPage(missing), false);
  });
  await t.test("a non-object item is refused", () => {
    assert.equal(isAcquisitionPage({ ...page, items: ["x"] }), false);
  });
});

void test("an inspection needs a closed resource state", async (t) => {
  await t.test("accepted", () => {
    assert.equal(
      isAcquisitionInspection({ state, document: { id: "x" } }),
      true,
    );
  });
  await t.test("a state without its lifecycle is refused", () => {
    const broken: Record<string, unknown> = { ...state };
    delete broken.lifecycle;
    assert.equal(
      isAcquisitionInspection({ state: broken, document: {} }),
      false,
    );
  });
});

void test("the command table is exactly the ten mutations", () => {
  const ops = Object.keys(ACQUISITION_COMMANDS).sort();
  assert.equal(ops.length, 10);
  for (const route of Object.values(ACQUISITION_COMMANDS))
    assert.ok(route.split("{id}").length <= 2, route);
  assert.deepEqual(Object.keys(ACQUISITION_FAMILIES), [
    "refresh-schedules",
    "runs",
    "evidence",
  ]);
});
