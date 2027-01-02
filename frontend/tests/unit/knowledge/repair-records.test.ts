// The forms of the repair view: what a step rests on is never filled in, a command
// names the record that is shown at its present version, and an obligation, which
// states no identifier, is opened by the one that its run's state or its page gives.
import assert from "node:assert/strict";
import { test } from "node:test";
import { REPAIRS } from "../../../src/knowledge/repair-records.ts";

type Current = NonNullable<Parameters<typeof REPAIRS.template>[1]>;
const ref = { kind: "RepairRun", id: "repair-1", version: "3", digest: "d" };
const owed = { layer: "P03", action_id: "disposition-P03", state: "pending" };
const run = {
  document: { job_state: "waiting", plan: { id: "p" }, obligations: [owed] },
  state: {
    ref,
    links: [
      { rel: "history", operation_id: "res_c09_3", resource_id: "repair-1" },
      {
        rel: "obligation P03: disposition-P03",
        operation_id: "res_c14_2",
        resource_id: "o-1",
      },
    ],
  },
} as unknown as Current;

test("a control names the shown run and nothing that it rests on", () => {
  for (const operation of ["res_c09_5", "res_c09_6", "res_c09_7"])
    assert.deepEqual(REPAIRS.template(operation, run, []), {
      target_ref: ref,
      checkpoint_ref: null,
      basis_refs: [],
    });
  const { basis_refs: basis } = REPAIRS.template("res_c09_8", run, []) as {
    basis_refs: unknown[];
  };
  assert.deepEqual(basis, [
    {
      schema_uri: "urn:enargeia:engine-phase2:D202:contracts:1",
      kind: "RepairPlan",
      id: "",
      version: "",
      digest: "",
    },
  ]);
});

test("a disposition settles nothing by itself", () => {
  assert.deepEqual(REPAIRS.template("res_c14_5", run, []), {
    obligation_ref: ref,
    owner_id: "",
    next_due_at: "",
    disposition: "assigned",
    effect_receipt_refs: [],
    remaining_children: [],
  });
});

test("a repair is asked for with a whole plan, never a made up one", () => {
  assert.deepEqual(REPAIRS.template("res_c09_4", null, []), {});
  assert.deepEqual(REPAIRS.template("res_c09_4", run, []), { id: "p" });
});

test("a run shows each obligation by its name and opens it", () => {
  const shown = REPAIRS.shown!(run);
  assert.deepEqual(shown.document, {
    job_state: "waiting",
    plan: { id: "p" },
    "obligation P03: disposition-P03": owed,
  });
  assert.deepEqual(shown.opens, [
    {
      family: "repair-obligations",
      part: "",
      id: "o-1",
      label: "Open obligation P03: disposition-P03",
    },
  ]);
  assert.deepEqual(REPAIRS.leads!({ run_id: "repair-1" }), {
    family: "repair-runs",
    part: "",
    id: "repair-1",
  });
});

test("a listed obligation opens by what its page says of exactly this item", () => {
  const said = [
    "each_item_is_named_here_because_its_record_has_no_identifier",
    "item 1: o-1",
    "item 1 is of the repair repair-1",
    "item 11: o-11",
    "item 2 has no identifier: no path could carry its name",
  ];
  const place = (id: string) => ({
    family: "repair-obligations",
    part: "",
    id,
  });
  assert.deepEqual(REPAIRS.leads!(owed, said, 1), place("o-1"));
  assert.deepEqual(REPAIRS.leads!(owed, said, 11), place("o-11"));
  for (const number of [2, 3])
    assert.equal(REPAIRS.leads!(owed, said, number), null);
  assert.equal(REPAIRS.leads!(owed), null);
});
