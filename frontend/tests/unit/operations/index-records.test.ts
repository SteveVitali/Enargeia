// The forms of the index view: a command names the index at the generation that is
// shown, and only an index that has one leads to its components.
import assert from "node:assert/strict";
import { test } from "node:test";
import { INDEXES } from "../../../src/operations/index-records.ts";

type Current = Parameters<typeof INDEXES.template>[1];
const ref = { kind: "Index", id: "key", version: "generation-1", digest: "d" };
const current = (id: unknown, ...rels: string[]) =>
  ({
    document: { id: "key", generation_ref: { id } },
    state: { ref, links: rels.map((rel) => ({ rel })) },
  }) as unknown as NonNullable<Current>;

test("a command names the index as it is shown, and nothing else", () => {
  const shown = current("generation-1", "history", "components");
  for (const operation of Object.keys(INDEXES.commands))
    assert.deepEqual(INDEXES.template(operation, shown, []), {
      target_ref: ref,
      checkpoint_ref: null,
      basis_refs: [],
    });
  assert.deepEqual(INDEXES.template("arch_c10_4", null, []), {
    target_ref: null,
    checkpoint_ref: null,
    basis_refs: [],
  });
});

test("an index leads to the components of the generation it has", () => {
  const opened = (found: NonNullable<Current>) => INDEXES.shown!(found).opens;
  assert.deepEqual(
    opened(current("generation-1", "components")).map(
      ({ family, part, id }) => [family, part, id],
    ),
    [["generations", "components", "generation-1"]],
  );
  assert.deepEqual(opened(current("none", "history")), []);
  assert.deepEqual(opened(current(7, "components")), []);
});
