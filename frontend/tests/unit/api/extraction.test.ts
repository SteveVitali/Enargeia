// The extraction command and part tables: both commands are the two UI12
// collection mutations (no item in their route), and each collection's parts
// are the read routes the owner serves (a document has its own record; a
// locator is read only through its resolution).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  EXTRACTION_COMMANDS,
  EXTRACTION_FAMILIES,
} from "../../../src/workbench-client.ts";

void test("the command table is exactly the two UI12 mutations", () => {
  assert.deepEqual(EXTRACTION_COMMANDS, {
    c201_ui12_5: "extraction-plans",
    c201_ui12_6: "extraction-reviews",
  });
  for (const route of Object.values(EXTRACTION_COMMANDS))
    assert.ok(!route.includes("{id}"), route);
});

void test("each collection lists only the parts its owner serves", () => {
  assert.deepEqual(EXTRACTION_FAMILIES, {
    documents: ["", "pages", "segments", "extractions"],
    locators: ["resolve"],
  });
});
