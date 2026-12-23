// The closed wire of the job and original-root budget reads (E201
// `Wire_arch_c11_*`, `Wire_arch_c12_*`, `Wire_c201_ui16_1`…`_3`) and the routes
// of every operation of the job owner: the
// `JobInspection` with its G4 `JobSpec`, `Lease`, `Attempt` documents,
// `BudgetLedger`, effects and `Operation`. Each predicate accepts exactly the
// members the definition requires, so a changed response is refused (a
// transport refusal), never half-shown. Budgets are shown as the server
// answers them: `authority_to_increase` is always false.
import {
  isOperation,
  isRef,
  type Operation,
  type Ref,
} from "../wire.generated.ts";
import {
  all,
  closed,
  count,
  exact,
  flag,
  instant,
  isHistoryEntry,
  isInspected,
  isObject,
  isPage,
  nullable,
  oneOf,
  positive,
  sha256,
  text,
  texts,
} from "./resources.ts";

export const BUDGET_DIMENSIONS = [
  "attempts",
  "requests",
  "input_bytes",
  "decoded_bytes",
  "output_bytes",
  "records",
  "tool_calls",
  "model_calls",
  "input_tokens",
  "output_tokens",
  "child_jobs",
  "effect_units",
  "review_seconds",
] as const;
export type Dimension = (typeof BUDGET_DIMENSIONS)[number];
export type Usage = Record<Dimension, number> & {
  cash_minor_units: number | null;
};
const nullableCount = nullable(count);
const nullableText = nullable((v: unknown): v is string => text(v));

function isUsage(v: unknown): v is Usage {
  return (
    exact(v, [...BUDGET_DIMENSIONS, "cash_minor_units"]) &&
    BUDGET_DIMENSIONS.every((d) => count(v[d])) &&
    nullableCount(v.cash_minor_units)
  );
}

export type Limits = Usage & {
  cash_currency: string | null;
  wall_seconds: number;
  adoption_ref: string;
  expires_at: string;
};
function isLimits(v: unknown): v is Limits {
  if (!isObject(v)) return false;
  const { cash_currency, wall_seconds, adoption_ref, expires_at, ...usage } = v;
  return (
    Object.keys(v).length === BUDGET_DIMENSIONS.length + 5 &&
    isUsage(usage) &&
    (cash_currency === null ||
      (typeof cash_currency === "string" &&
        /^[A-Z]{3}$/.test(cash_currency))) &&
    positive(wall_seconds) &&
    text(adoption_ref) &&
    instant(expires_at)
  );
}

export type BudgetLedger = {
  ledger_id: string;
  root_job_id: string;
  approved_limits: Limits;
  spent: Usage;
  reserved: Usage;
  unknown_reservations: string[];
  last_updated_at: string;
  effect_certainty: "known" | "unresolved";
  authority_to_increase: false;
};
export function isBudgetLedger(v: unknown): v is BudgetLedger {
  return (
    exact(v, [
      "ledger_id",
      "root_job_id",
      "approved_limits",
      "spent",
      "reserved",
      "unknown_reservations",
      "last_updated_at",
      "effect_certainty",
      "authority_to_increase",
    ]) &&
    text(v.ledger_id) &&
    text(v.root_job_id) &&
    isLimits(v.approved_limits) &&
    isUsage(v.spent) &&
    isUsage(v.reserved) &&
    texts(v.unknown_reservations) &&
    (v.unknown_reservations as string[]).length <= 100 &&
    instant(v.last_updated_at) &&
    (v.effect_certainty === "known" || v.effect_certainty === "unresolved") &&
    v.authority_to_increase === false
  );
}

const JOB_STATES = [
  "waiting",
  "ready",
  "running",
  "retry_wait",
  "cancel_requested",
  "cancelled",
  "succeeded",
  "blocked_dependency",
  "dead_letter",
  "quarantined",
  "suspended",
  "reconciliation_hold",
] as const;
export type JobState = (typeof JOB_STATES)[number];
export type JobDependency = {
  job_id: string;
  required: boolean;
  predicate: string;
  expected_result_digest: string | null;
};
const isDependency = closed<JobDependency>({
  job_id: text,
  required: flag,
  predicate: oneOf([
    "captured",
    "accepted_observation",
    "accepted_comparable",
    "published",
    "reconciled",
  ]),
  expected_result_digest: nullable(sha256),
});
export type JobSpec = {
  job_id: string;
  kind: string;
  scope_id: string;
  tenant_id: string | null;
  effect_key: string;
  payload_ref: string;
  payload_digest: string;
  contract_refs: string[];
  dependencies: JobDependency[];
  authority_ref: string;
  budget_ledger_id: string;
  limits: Limits;
  created_at: string;
  not_before: string;
  deadline_at: string;
  lease_key: string;
  parent_job_id: string | null;
  state: JobState;
  cancellation_scope_id: string;
};
const isJobSpec = closed<JobSpec>({
  job_id: text,
  kind: oneOf([
    "acquire",
    "parse",
    "normalize",
    "accept",
    "publish",
    "export",
    "provider_reconcile",
    "notice",
    "policy_propagate",
    "repair_replay",
  ]),
  scope_id: text,
  tenant_id: nullableText,
  effect_key: text,
  payload_ref: text,
  payload_digest: sha256,
  contract_refs: (v) => texts(v) && v.length >= 1 && v.length <= 16,
  dependencies: (v) => all(v, isDependency, 100),
  authority_ref: text,
  budget_ledger_id: text,
  limits: isLimits,
  created_at: instant,
  not_before: instant,
  deadline_at: instant,
  lease_key: text,
  parent_job_id: nullableText,
  state: oneOf(JOB_STATES),
  cancellation_scope_id: text,
});

export type Lease = {
  lease_key: string;
  job_id: string;
  holder_id: string;
  fence: number;
  claimed_at: string;
  expires_at: string;
  cancel_generation: number;
  status: "active" | "expired" | "revoked";
};
const isLease = closed<Lease>({
  lease_key: text,
  job_id: text,
  holder_id: text,
  fence: positive,
  claimed_at: instant,
  expires_at: instant,
  cancel_generation: count,
  status: oneOf(["active", "expired", "revoked"]),
});

export type Attempt = {
  attempt_id: string;
  job_id: string;
  ordinal: number;
  fence: number;
  effect_key: string;
  request_digest: string;
  budget_reservation_ref: string;
  started_at: string;
  finished_at: string | null;
  effect_state: string;
  failure_class: string | null;
  result_ref: string | null;
  observed_clock_basis: string;
};
export const isAttempt = closed<Attempt>({
  attempt_id: text,
  job_id: text,
  ordinal: positive,
  fence: positive,
  effect_key: text,
  request_digest: sha256,
  budget_reservation_ref: text,
  started_at: instant,
  finished_at: nullable(instant),
  effect_state: oneOf([
    "not_started",
    "known_no_effect",
    "committed",
    "handoff_unknown",
    "observed_complete",
  ]),
  failure_class: nullable(
    oneOf([
      "transient",
      "access",
      "payload",
      "representation_drift",
      "semantic_drift",
      "incomplete",
      "policy",
      "stale_fence",
      "stale_head",
      "budget",
      "deadline",
      "cancelled",
      "unknown_effect",
    ]),
  ),
  result_ref: nullableText,
  observed_clock_basis: oneOf([
    "worker_interval",
    "db_ack",
    "fresh_read",
    "provider_receipt",
    "unknown",
  ]),
});

export type Effect = {
  effect_key: string;
  fingerprint: string;
  state: "absent" | "reserved" | "committed" | "failed" | "unknown";
  receipt_refs: Ref[];
};
const isEffect = closed<Effect>({
  effect_key: text,
  fingerprint: sha256,
  state: oneOf(["absent", "reserved", "committed", "failed", "unknown"]),
  receipt_refs: (v) => all(v, isRef),
});

export type JobInspection = {
  spec: JobSpec;
  lease: Lease | null;
  attempts: Attempt[];
  budget: BudgetLedger;
  effects: Effect[];
  operation: Operation;
};
export const isJobInspection = closed<JobInspection>({
  spec: isJobSpec,
  lease: nullable(isLease),
  attempts: (v) => all(v, isAttempt),
  budget: isBudgetLedger,
  effects: (v) => all(v, isEffect),
  operation: isOperation,
});

export const isJobPage = isPage(isJobInspection);
export const isJob = isInspected(isJobInspection);
export const isAttemptPage = isPage(isAttempt);
export const isBudgetPage = isPage(isBudgetLedger);
export const isBudget = isInspected(isBudgetLedger);
export const isJobHistoryPage = isPage(isHistoryEntry);

const segment = encodeURIComponent;
/** The fixed E201 routes of the job, budget, capacity, cost and work operations. */
export const jobRoutes = {
  jobs: "/v1/engine/jobs",
  job: (id: string) => "/v1/engine/jobs/" + segment(id),
  history: (id: string) => "/v1/engine/jobs/" + segment(id) + "/history",
  attempts: (id: string) => "/v1/engine/jobs/" + segment(id) + "/attempts",
  effects: (id: string) => "/v1/engine/jobs/" + segment(id) + "/effects",
  command: (id: string, verb: string) =>
    "/v1/engine/jobs/" + segment(id) + "/" + verb,
  budgets: "/v1/engine/budgets",
  budget: (id: string) => "/v1/engine/budgets/" + segment(id),
  budgetHistory: (id: string) =>
    "/v1/engine/budgets/" + segment(id) + "/history",
  ledger: (id: string) => "/v1/engine/budgets/" + segment(id) + "/ledger",
  budgetDecisions: "/v1/engine/budget-decisions",
  budgetRoots: "/v1/engine/budget-roots",
  budgetRoot: (id: string) => "/v1/engine/budget-roots/" + segment(id),
  budgetRootHistory: (id: string) =>
    "/v1/engine/budget-roots/" + segment(id) + "/history",
  budgetRevisions: "/v1/engine/budget-revisions",
  capacity: "/v1/engine/stage-capacity",
  rateState: (id: string) =>
    "/v1/engine/origins/" + segment(id) + "/rate-state",
  rateProposals: "/v1/engine/rate-policy-proposals",
  circuitActions: "/v1/engine/circuit-actions",
  costs: "/v1/engine/cost-readouts",
  work: "/v1/engine/work-items",
  workAssignments: "/v1/engine/work-assignments",
} as const;
