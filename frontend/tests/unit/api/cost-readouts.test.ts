// The cost predicate accepts exactly the closed E201 `CostReadout`: an unknown
// amount, time or count is null, and a departing value is refused.
import assert from "node:assert/strict";
import { test } from "node:test";
import { isCostReadout } from "../../../src/api/cost-readouts.ts";
import { refusesEachMember } from "../closed-record.ts";

const ref = { schema_uri: "u", kind: "Origin", id: "origin-a" };
const exact = { ...ref, version: "1", digest: "b".repeat(64) };
const line = () => ({
  line_id: "line-a",
  effect_key: null as string | null,
  attempt_id: "attempt-a",
  scenario_ref: null,
  stage: "acquire",
  cash: null as number | null,
  currency: null as string | null,
  active_seconds: null as number | null,
  wait_seconds: 1080 as number | null,
  basis: "unknown",
  receipt_ref: ref,
});
const cost = () => ({
  basis: "actual",
  period_start: "2026-11-01T00:00:00Z",
  period_end: "2026-12-01T00:00:00Z",
  root_refs: [exact],
  lines: [line()],
  known_subtotals: [{ currency: "USD", amount: 12.34 }],
  unpriced_categories: ["acquire"],
  whole_cost_known: false,
  correct_useful_count: null as number | null,
  cost_per_correct_useful: null as number | null,
  allocation_policy_ref: exact,
});

test("a cost readout is accepted exactly and its departures are refused", () => {
  refusesEachMember(cost, isCostReadout);
  refusesEachMember(line, (v) => isCostReadout({ ...cost(), lines: [v] }));
  for (const wrong of [
    { basis: "estimate" },
    { lines: [{ ...line(), basis: "mixed_explicit" }] },
    { lines: [{ ...line(), active_seconds: -1 }] },
    { lines: [{ ...line(), cash: "12.34" }] },
    { known_subtotals: [{ currency: "USD", amount: 1, extra: 1 }] },
    { whole_cost_known: null },
    { correct_useful_count: 1.5 },
    { allocation_policy_ref: null },
  ])
    assert.equal(isCostReadout({ ...cost(), ...wrong }), false);
  // A refund is a negative amount; zero is a known amount.
  assert.equal(
    isCostReadout({ ...cost(), lines: [{ ...line(), cash: -2.5 }] }),
    true,
  );
});
