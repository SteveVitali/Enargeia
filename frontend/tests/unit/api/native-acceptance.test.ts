// The coverage and native acceptance tables: both commands are the two UI13
// collection mutations (no item in their route), each collection is read as a
// record, and only coverage and acceptance decisions have a list and a history
// read (a native batch is read by identifier only, e201_native_intake_inspect).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  NATIVE_ACCEPTANCE_COMMANDS,
  NATIVE_ACCEPTANCE_FAMILIES,
  NATIVE_ACCEPTANCE_LISTED,
} from "../../../src/workbench-client.ts";

void test("the command table is exactly the two UI13 mutations", () => {
  assert.deepEqual(NATIVE_ACCEPTANCE_COMMANDS, {
    c201_ui13_7: "acceptance-proposals",
    c201_ui13_8: "rebaseline-plans",
  });
  for (const route of Object.values(NATIVE_ACCEPTANCE_COMMANDS))
    assert.ok(!route.includes("{id}"), route);
});

void test("each collection is a record; a native batch has no list or history", () => {
  assert.deepEqual(NATIVE_ACCEPTANCE_FAMILIES, {
    coverage: [""],
    "acceptance-decisions": [""],
    "native-batches": [""],
  });
  assert.deepEqual(NATIVE_ACCEPTANCE_LISTED, [
    "coverage",
    "acceptance-decisions",
  ]);
});
