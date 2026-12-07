// The job and root-budget read predicates accept exactly the closed E201/G4
// shapes the server answers: a changed or widened response is refused, never
// half-shown, and a budget that claims authority to increase is refused.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  BUDGET_DIMENSIONS,
  isBudgetLedger,
  isJobInspection,
  jobRoutes,
} from "../../../src/api/jobs.ts";
import { isCostPage } from "../../../src/api/cost-readouts.ts";
import { isRatePage } from "../../../src/api/origins.ts";

const G4 = "urn:enargeia:schema:G4:1.0.0";
const SHA = "a".repeat(64);
const usage = (n = 0) => ({
  ...Object.fromEntries(BUDGET_DIMENSIONS.map((d) => [d, n])),
  cash_minor_units: 0,
});
const limits = () => ({
  ...usage(10),
  cash_minor_units: null,
  cash_currency: null,
  wall_seconds: 900,
  adoption_ref: "fixture-budget-decision:ledger-a:0",
  expires_at: "2036-01-01T00:00:00+00:00",
});
const ledger = () => ({
  ledger_id: "ledger-a",
  root_job_id: "job-a",
  approved_limits: limits(),
  spent: usage(1),
  reserved: usage(0),
  unknown_reservations: [],
  last_updated_at: "2026-01-01T00:00:00Z",
  effect_certainty: "known",
  authority_to_increase: false,
});
const head = {
  schema_uri: G4,
  kind: "G4.JobSpec",
  id: "job-a",
  version: "succeeded.f0.a1.g0",
  digest: SHA,
};
const job = () => ({
  spec: {
    job_id: "job-a",
    kind: "acquire",
    scope_id: "s1",
    tenant_id: "t1",
    effect_key: "effect-job-a",
    payload_ref: "payload-job-a",
    payload_digest: SHA,
    contract_refs: ["urn:enargeia:schema:G4:1.0.0#/$defs/JobSpec"],
    dependencies: [],
    authority_ref: "authority:fixture",
    budget_ledger_id: "ledger-a",
    limits: limits(),
    created_at: "2026-01-01T00:00:00+00:00",
    not_before: "2026-01-01T00:00:00+00:00",
    deadline_at: "2034-01-01T00:00:00+00:00",
    lease_key: "lease-job-a",
    parent_job_id: null,
    state: "succeeded",
    cancellation_scope_id: "cancel-job-a",
  },
  lease: null,
  attempts: [
    {
      attempt_id: "attempt-1",
      job_id: "job-a",
      ordinal: 1,
      fence: 1,
      effect_key: "effect-job-a",
      request_digest: SHA,
      budget_reservation_ref: "attempt:" + SHA,
      started_at: "2026-01-01T00:00:00+00:00",
      finished_at: "2026-01-01T00:00:01+00:00",
      effect_state: "committed",
      failure_class: null,
      result_ref: "result-job-a",
      observed_clock_basis: "worker_interval",
    },
  ],
  budget: ledger(),
  effects: [
    {
      effect_key: "effect-job-a",
      fingerprint: SHA,
      state: "committed",
      receipt_refs: [],
    },
  ],
  operation: {
    operation_id: "arch_c11_2",
    command_id: "authority:fixture",
    target_ref: head,
    job_id: "job-a",
    state: "succeeded",
    producer_state: "succeeded",
    progress: { completed: 1, total: 5, unit: "attempt", basis_ref: null },
    budget_root_id: "ledger-a",
    result_refs: [],
    failure: null,
    next_actions: [],
    status_url: "/v1/engine/jobs/job-a",
    audit_ref: { schema_uri: G4, kind: "G4.JobSpec", id: "jobspec:job-a" },
    etag: SHA,
  },
});

test("a job inspection is accepted exactly", () => {
  assert.equal(isJobInspection(job()), true);
});

test("a widened or narrowed job inspection is refused", () => {
  assert.equal(isJobInspection({ ...job(), extra: 1 }), false);
  const missing: Record<string, unknown> = job();
  delete missing.lease;
  assert.equal(isJobInspection(missing), false);
  const badState = job();
  (badState.spec as Record<string, unknown>).state = "paused";
  assert.equal(isJobInspection(badState), false);
  const badEffect = job();
  (badEffect.effects[0] as Record<string, unknown>).state = "done";
  assert.equal(isJobInspection(badEffect), false);
});

test("a job's specification, lease and attempts keep their closed values", () => {
  const change = (edit: (j: ReturnType<typeof job>) => void) => {
    const changed = job();
    edit(changed);
    return isJobInspection(changed);
  };
  const dependency = {
    job_id: "job-b",
    required: true,
    predicate: "published",
    expected_result_digest: null,
  };
  const spec = (edit: object) => change((j) => Object.assign(j.spec, edit));
  assert.equal(spec({ dependencies: [dependency] }), true);
  assert.equal(
    spec({ dependencies: [{ ...dependency, predicate: "done" }] }),
    false,
  );
  assert.equal(spec({ dependencies: [{ ...dependency, extra: 1 }] }), false);
  assert.equal(spec({ kind: "other" }), false);
  assert.equal(spec({ contract_refs: [] }), false);
  assert.equal(spec({ deadline_at: "tomorrow" }), false);
  const attempt = (edit: object) =>
    change((j) => Object.assign(j.attempts[0]!, edit));
  assert.equal(attempt({ fence: 0 }), false);
  assert.equal(attempt({ effect_state: "done" }), false);
  assert.equal(attempt({ failure_class: "other" }), false);
  assert.equal(attempt({ observed_clock_basis: "guess" }), false);
});

test("a budget that claims authority to increase is refused", () => {
  assert.equal(isBudgetLedger(ledger()), true);
  assert.equal(
    isBudgetLedger({ ...ledger(), authority_to_increase: true }),
    false,
  );
  const negative = ledger();
  (negative.spent as Record<string, unknown>).attempts = -1;
  assert.equal(isBudgetLedger(negative), false);
  const unknownCash = ledger();
  (unknownCash.approved_limits as Record<string, unknown>).cash_currency =
    "usd";
  assert.equal(isBudgetLedger(unknownCash), false);
});

test("a frame without its producer is an empty page, and any departing row is refused", () => {
  const page = {
    items: [],
    next_cursor: null,
    snapshot_ref: { schema_uri: G4, kind: "Frame", id: "f" },
    completeness: "unknown",
    omission_codes: ["origin_rate_state_unavailable"],
    policy_epoch: "7",
  };
  for (const accepts of [isRatePage, isCostPage]) {
    assert.equal(accepts(page), true);
    assert.equal(accepts({ ...page, items: [{}] }), false);
  }
});

test("job routes escape their identifiers", () => {
  assert.equal(jobRoutes.job("a/b"), "/v1/engine/jobs/a%2Fb");
  assert.equal(jobRoutes.command("j", "cancel"), "/v1/engine/jobs/j/cancel");
});
