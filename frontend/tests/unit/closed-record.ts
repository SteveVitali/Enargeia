// A closed record is accepted whole, and refused with an extra member or
// without any one of its own.
import assert from "node:assert/strict";

export function refusesEachMember(
  complete: () => Record<string, unknown>,
  accepts: (v: unknown) => boolean,
) {
  assert.equal(accepts(complete()), true);
  assert.equal(accepts({ ...complete(), extra: 1 }), false);
  for (const name of Object.keys(complete())) {
    const without = complete();
    delete without[name];
    assert.equal(accepts(without), false, `without ${name}`);
  }
}
