// A root's recorded overspend and an attempt's reported result, in words
// (operator decisions B70 and B57; ADR-128 §§2, 6).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  attemptResult,
  overspendWords,
  pastLimit,
} from "../../../src/jobs/budget-words.ts";
import {
  BUDGET_DIMENSIONS,
  type Attempt,
  type BudgetLedger,
} from "../../../src/workbench-client.ts";

const counts = (n: number) =>
  Object.fromEntries(BUDGET_DIMENSIONS.map((d) => [d, n])) as Record<
    (typeof BUDGET_DIMENSIONS)[number],
    number
  >;

const ledger = (spent: number, reserved: number): BudgetLedger =>
  ({
    ledger_id: "ledger-1",
    root_job_id: "job-1",
    approved_limits: {
      ...counts(2),
      cash_minor_units: null,
      cash_currency: null,
      wall_seconds: 900,
      adoption_ref: "decision-1",
      expires_at: "2026-12-31T00:00:00Z",
    },
    spent: { ...counts(0), requests: spent, cash_minor_units: 0 },
    reserved: { ...counts(0), requests: reserved, cash_minor_units: 0 },
    unknown_reservations: [],
    last_updated_at: "2026-12-21T00:00:00Z",
    effect_certainty: "known",
    authority_to_increase: false,
  }) as BudgetLedger;

test("a root within its limits is not overspent", () => {
  assert.deepEqual(pastLimit(ledger(1, 1)), []);
  assert.equal(overspendWords(ledger(2, 0)), null);
});

test("spent and reserved past the approved count are the overspend", () => {
  assert.deepEqual(pastLimit(ledger(3, 1)), [["requests", 2]]);
  const words = overspendWords(ledger(3, 0));
  assert.ok(
    words?.startsWith("Overspent: past its approved limits by 1 requests"),
  );
});

const attempt = (result_ref: string | null): Attempt => ({
  attempt_id: "a1",
  job_id: "job-1",
  ordinal: 1,
  fence: 1,
  effect_key: "effect-1",
  request_digest: "d".repeat(64),
  budget_reservation_ref: "r1",
  started_at: "2026-12-21T00:00:00Z",
  finished_at: "2026-12-21T00:00:01Z",
  effect_state: "committed",
  failure_class: null,
  result_ref,
  observed_clock_basis: "db_ack",
});

test("an attempt's result is shown only when the operation lists it", () => {
  assert.equal(attemptResult(attempt(null), new Set()), "none");
  assert.equal(attemptResult(attempt("res-1"), new Set(["res-1"])), "res-1");
  const held = attemptResult(attempt("res-1"), new Set());
  assert.notEqual(held, "res-1");
  assert.match(held, /^not a result: reported res-1, unconfirmed$/);
});
