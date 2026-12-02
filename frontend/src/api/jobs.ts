// The closed wire of the job and original-root budget reads (E201
// `Wire_arch_c11_*`, `Wire_arch_c12_*`, `Wire_c201_ui16_1`…`_3`): the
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
  count,
  exact,
  isHistoryEntry,
  isInspected,
  isObject,
  isPage,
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
const nullableCount = (v: unknown): v is number | null =>
  v === null || count(v);
const nullableText = (v: unknown): v is string | null => v === null || text(v);
const SHA256 = /^[a-f0-9]{64}$/;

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
    count(wall_seconds) &&
    text(adoption_ref) &&
    text(expires_at)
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
    text(v.last_updated_at) &&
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
export type JobSpec = {
  job_id: string;
  kind: string;
  scope_id: string;
  tenant_id: string | null;
  effect_key: string;
  budget_ledger_id: string;
  parent_job_id: string | null;
  state: JobState;
  deadline_at: string;
  not_before: string;
  cancellation_scope_id: string;
  [k: string]: unknown;
};
const SPEC_KEYS = [
  "job_id",
  "kind",
  "scope_id",
  "tenant_id",
  "effect_key",
  "payload_ref",
  "payload_digest",
  "contract_refs",
  "dependencies",
  "authority_ref",
  "budget_ledger_id",
  "limits",
  "created_at",
  "not_before",
  "deadline_at",
  "lease_key",
  "parent_job_id",
  "state",
  "cancellation_scope_id",
];
function isJobSpec(v: unknown): v is JobSpec {
  return (
    exact(v, SPEC_KEYS) &&
    [
      "job_id",
      "kind",
      "scope_id",
      "effect_key",
      "payload_ref",
      "authority_ref",
      "budget_ledger_id",
      "created_at",
      "not_before",
      "deadline_at",
      "lease_key",
      "cancellation_scope_id",
    ].every((k) => text(v[k])) && // prettier-ignore
    nullableText(v.tenant_id) &&
    nullableText(v.parent_job_id) &&
    typeof v.payload_digest === "string" &&
    SHA256.test(v.payload_digest) &&
    texts(v.contract_refs) &&
    Array.isArray(v.dependencies) &&
    isLimits(v.limits) &&
    JOB_STATES.includes(v.state as JobState)
  );
}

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
function isLease(v: unknown): v is Lease {
  return (
    exact(v, [
      "lease_key",
      "job_id",
      "holder_id",
      "fence",
      "claimed_at",
      "expires_at",
      "cancel_generation",
      "status",
    ]) &&
    text(v.lease_key) &&
    text(v.job_id) &&
    text(v.holder_id) &&
    count(v.fence) &&
    text(v.claimed_at) &&
    text(v.expires_at) &&
    count(v.cancel_generation) &&
    ["active", "expired", "revoked"].includes(v.status as string)
  );
}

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
export function isAttempt(v: unknown): v is Attempt {
  return (
    exact(v, [
      "attempt_id",
      "job_id",
      "ordinal",
      "fence",
      "effect_key",
      "request_digest",
      "budget_reservation_ref",
      "started_at",
      "finished_at",
      "effect_state",
      "failure_class",
      "result_ref",
      "observed_clock_basis",
    ]) &&
    text(v.attempt_id) &&
    text(v.job_id) &&
    count(v.ordinal) &&
    count(v.fence) &&
    text(v.effect_key) &&
    typeof v.request_digest === "string" &&
    SHA256.test(v.request_digest) &&
    text(v.budget_reservation_ref) &&
    text(v.started_at) &&
    nullableText(v.finished_at) &&
    text(v.effect_state) &&
    nullableText(v.failure_class) &&
    nullableText(v.result_ref) &&
    text(v.observed_clock_basis)
  );
}

export type Effect = {
  effect_key: string;
  fingerprint: string;
  state: "absent" | "reserved" | "committed" | "failed" | "unknown";
  receipt_refs: Ref[];
};
function isEffect(v: unknown): v is Effect {
  return (
    exact(v, ["effect_key", "fingerprint", "state", "receipt_refs"]) &&
    text(v.effect_key) &&
    typeof v.fingerprint === "string" &&
    SHA256.test(v.fingerprint) &&
    ["absent", "reserved", "committed", "failed", "unknown"].includes(
      v.state as string,
    ) &&
    all(v.receipt_refs, isRef)
  );
}

export type JobInspection = {
  spec: JobSpec;
  lease: Lease | null;
  attempts: Attempt[];
  budget: BudgetLedger;
  effects: Effect[];
  operation: Operation;
};
export function isJobInspection(v: unknown): v is JobInspection {
  return (
    exact(v, ["spec", "lease", "attempts", "budget", "effects", "operation"]) &&
    isJobSpec(v.spec) &&
    (v.lease === null || isLease(v.lease)) &&
    all(v.attempts, isAttempt) &&
    isBudgetLedger(v.budget) &&
    all(v.effects, isEffect) &&
    isOperation(v.operation)
  );
}

export const isJobPage = isPage(isJobInspection);
export const isJob = isInspected(isJobInspection);
export const isAttemptPage = isPage(isAttempt);
export const isBudgetPage = isPage(isBudgetLedger);
export const isBudget = isInspected(isBudgetLedger);
export const isJobHistoryPage = isPage(isHistoryEntry);

const segment = encodeURIComponent;
/** The fixed E201 routes of the job and budget reads and commands. */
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
  budgetDecisions: "/v1/engine/budget-decisions",
  capacity: "/v1/engine/stage-capacity",
  costs: "/v1/engine/cost-readouts",
  work: "/v1/engine/work-items",
} as const;

/** A frame whose producer is not connected: the server answers no rows (an unknown frame),
 * so any row is refused until its owner exists. */
function isNoRow(row: unknown): row is never {
  return row === undefined && false;
}
export const isUnavailableFrame = isPage(isNoRow);
