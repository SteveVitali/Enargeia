// The served module list: the shell reads the server's JSON element and
// declares no copy of its own; a missing or malformed list is null, which the
// shell reports as an unknown state.
import assert from "node:assert/strict";
import { test } from "node:test";
import { MODULES_ELEMENT, servedModules } from "../../../src/shell/modules.ts";

const page = (text: string | null) =>
  ({
    getElementById: (id: string) =>
      id === MODULES_ELEMENT && text !== null ? { textContent: text } : null,
  }) as unknown as Document;

test("the served pairs are read in order and frozen", () => {
  const modules = servedModules(
    page('[["catalog","Catalog"],["access","Access"]]'),
  );
  assert.deepEqual(modules, [
    ["catalog", "Catalog"],
    ["access", "Access"],
  ]);
  assert.ok(Object.isFrozen(modules) && Object.isFrozen(modules[0]));
});

test("a missing, unparsable or malformed list is reported as no list (null)", () => {
  for (const text of [
    null,
    "",
    "{",
    "[]",
    '{"catalog":"Catalog"}',
    '[["catalog"]]',
    '[["catalog",""]]',
    '[["a","b","c"]]',
    "[[1,2]]",
    // A repeated key would give two links and two React children one key.
    '[["catalog","Catalog"],["catalog","Again"]]',
    // A key becomes a URL path segment: route keys only.
    '[["__proto__","Proto"]]',
    '[["../signin","Up"]]',
    '[["Catalog","Upper"]]',
    '[["a b","Space"]]',
    '[["","Empty"]]',
  ])
    assert.equal(servedModules(page(text)), null, String(text));
});
