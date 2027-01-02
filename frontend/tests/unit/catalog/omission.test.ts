// What a record view says of a code: words for every code, also for one with a
// colon in it, and the exact identifier where a page names its item.
import assert from "node:assert/strict";
import { test } from "node:test";
import { omission } from "../../../src/catalog/omission.ts";

test("a code reads as words, whatever stands before its colon", () => {
  for (const [code, words] of [
    ["schema_unbound", "schema unbound"],
    [
      "pass near is unavailable: no_rule_that_normalizes_a_geometry_is_registered",
      "pass near is unavailable: no rule that normalizes a geometry is registered",
    ],
    ["stopped:retry_after_pending", "stopped:retry after pending"],
    ["an item 1: not_a_name", "an item 1: not a name"],
    ["item one: not_a_name", "item one: not a name"],
  ] as const)
    assert.equal(omission(code), words);
});

test("the identifier of a listed item is shown as it is", () => {
  const named = "item 12: repair_obligation:repair_1:P03:ab_cd";
  assert.equal(omission(named), named);
});
