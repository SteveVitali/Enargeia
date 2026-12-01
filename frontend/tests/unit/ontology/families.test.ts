// The ontology families: the shell reads the server's JSON element (owner
// engine.ontology) and declares no copy; a missing or malformed table is null,
// which the view reports as an unknown state.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  FAMILIES_ELEMENT,
  servedFamilies,
} from "../../../src/ontology/families.ts";

const page = (text: string | null) =>
  ({
    getElementById: (id: string) =>
      id === FAMILIES_ELEMENT && text !== null ? { textContent: text } : null,
  }) as unknown as Document;

const horizons = Array.from({ length: 8 }, (_, i) => [
  `H${i + 1}`,
  `family ${i + 1}`,
  i >= 6,
]);
const applications = [
  ["D1", "Food service", ["H1", "H4", "H5"], false],
  ["D8", "Normalized records", horizons.map((h) => h[0]), true],
];

test("the served families and applications are read as served", () => {
  const families = servedFamilies(
    page(JSON.stringify({ horizons, applications })),
  );
  assert.deepEqual(families, { horizons, applications });
});

test("a missing, unparsable or malformed table is reported as no table (null)", () => {
  for (const text of [
    null,
    "",
    "{",
    "[]",
    JSON.stringify({ horizons: horizons.slice(1), applications }),
    JSON.stringify({ horizons, applications: [["D1", "x", "H1", false]] }),
    JSON.stringify({
      horizons: horizons.map(([id, label]) => [id, label, "no"]),
      applications,
    }),
    JSON.stringify({ horizons }),
    JSON.stringify({ horizons, applications, extra: [] }),
  ])
    assert.equal(servedFamilies(page(text)), null, String(text));
});
