// The rate and capacity predicates accept exactly the closed E201
// `RateInspection`: an unknown value is null, and a departing one is refused.
import assert from "node:assert/strict";
import { test } from "node:test";
import { isRateInspection, isRateState } from "../../../src/api/origins.ts";
import { refusesEachMember } from "../closed-record.ts";

const exact = {
  schema_uri: "u",
  kind: "Origin",
  id: "origin-a",
  version: "1",
  digest: "b".repeat(64),
};
const rate = () => ({
  origin_ref: exact,
  policy_ref: exact,
  observed_at: "2026-11-12T12:00:00Z",
  requests_in_window: 4,
  window_seconds: 60,
  remaining_requests: null as number | null,
  retry_after: null as string | null,
  queue_depth: 0,
  active_workers: 0,
  capacity: null as number | null,
  unknown_codes: ["remaining_requests_unknown"],
});

test("a rate inspection is accepted exactly and its departures are refused", () => {
  refusesEachMember(rate, isRateInspection);
  for (const wrong of [
    { window_seconds: 0 },
    { requests_in_window: null },
    { queue_depth: -1 },
    { retry_after: "soon" },
    { policy_ref: null },
    { observed_at: "2026-11-12T12:00:00" },
  ])
    assert.equal(isRateInspection({ ...rate(), ...wrong }), false);
  assert.equal(
    isRateInspection({
      ...rate(),
      retry_after: "2026-11-12T12:00:00Z",
      capacity: 0,
    }),
    true,
  );
  assert.equal(isRateState({ state: {}, document: rate() }), false);
});
