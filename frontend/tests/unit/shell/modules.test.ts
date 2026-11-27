// The served module list: the shell reads the server's JSON element and
// declares no copy of its own; a malformed list yields no modules.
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

test("a missing, unparsable or malformed list yields no modules", () => {
  for (const text of [
    null,
    "",
    "{",
    '{"catalog":"Catalog"}',
    '[["catalog"]]',
    '[["catalog",""]]',
    '[["a","b","c"]]',
    "[[1,2]]",
  ])
    assert.deepEqual(servedModules(page(text)), [], String(text));
});
