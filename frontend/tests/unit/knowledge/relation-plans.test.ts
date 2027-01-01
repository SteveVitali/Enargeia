// The forms of the relation plan view: a new plan starts from the open one, and
// an apply states only what the plan itself says.
import assert from "node:assert/strict";
import { test } from "node:test";
import { RELATION_PLANS } from "../../../src/knowledge/relation-plan-records.ts";

type Current = Parameters<typeof RELATION_PLANS.template>[1];
const formed = (operation: string, current: Current) =>
  RELATION_PLANS.template(operation, current, undefined as never);
const ref = { kind: "RelationPlan", id: "p", version: "1", digest: "d" };
const current = (effect: unknown) =>
  ({
    document: { artifact: ref, effect },
    state: { ref },
  }) as unknown as Current;

test("an apply leaves blank what others must say, and names the plan's own activation", () => {
  const activation_ref = {
    kind: "ActivationBinding",
    id: "a",
    version: "1",
    digest: "e",
    schema_version: "1",
  };
  const asked = formed("res_c07_5", current({ activation_ref }));
  assert.deepEqual(asked, {
    plan_ref: ref,
    validation_ref: null,
    review_refs: [],
    evaluation_refs: [],
    impact_ref: null,
    expected_heads: [],
    activation_binding_ref: {
      schema_uri: "urn:enargeia:design:phase2:C202:contracts:1",
      kind: "ActivationBinding",
      id: "a",
      version: "1",
      digest: "e",
    },
  });
  const without = formed("res_c07_5", current(null));
  assert.equal(
    (without as { activation_binding_ref: unknown }).activation_binding_ref,
    null,
  );
});

test("a new plan starts from the open one, or from nothing", () => {
  const open = current(null);
  assert.equal(formed("res_c07_4", open), open!.document);
  assert.deepEqual(formed("res_c07_4", null), {});
});

test("a row leads to its own plan, and a malformed one nowhere", () => {
  assert.deepEqual(RELATION_PLANS.leads!({ artifact: ref }), {
    family: "relation-plans",
    part: "",
    id: "p",
  });
  assert.equal(RELATION_PLANS.leads!({ artifact: { id: 7 } }), null);
  assert.equal(RELATION_PLANS.leads!({}), null);
});
