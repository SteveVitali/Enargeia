// The closed wire of the ARCH-C15 recovery and ARCH-C16 barrier reads (E201
// `Wire_arch_c15_1`…`_3`, `Wire_arch_c16_1`…`_3`). Each predicate accepts
// exactly the members the definition requires and nothing else, so a changed
// response is refused (a transport refusal), never half-shown. The view never
// claims a restore manifest, restore readiness or repair obligation: those
// members accept only `null` / `[]` until their owners exist (D-OPS01-3,
// RES04A), and anything else fails closed (ADR-112).
import {
  isActionAvailability,
  isOperation,
  isRef,
  type ActionAvailability,
  type Operation,
  type Ref,
} from "../wire.generated.ts";

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}
function exact(
  v: unknown,
  keys: readonly string[],
): v is Record<string, unknown> {
  return (
    isObject(v) &&
    Object.keys(v).length === keys.length &&
    keys.every((k) => k in v)
  );
}
const text = (v: unknown, max = 256): v is string =>
  typeof v === "string" && [...v].length >= 1 && [...v].length <= max;
const count = (v: unknown): v is number =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const all = <T>(v: unknown, is: (x: unknown) => x is T, max = 1000): v is T[] =>
  Array.isArray(v) && v.length <= max && v.every(is);
const texts = (v: unknown): v is string[] =>
  all(v, (x): x is string => text(x));

export type Link = { rel: string; operation_id: string; resource_id: string };
export type ResourceState = {
  ref: Ref;
  etag: string;
  lifecycle: string;
  observed_at: string;
  policy_epoch: string;
  availability: "available" | "partial" | "unavailable" | "restricted";
  omissions: string[];
  actions: ActionAvailability[];
  links: Link[];
};
function isLink(v: unknown): v is Link {
  return (
    exact(v, ["rel", "operation_id", "resource_id"]) &&
    text(v.rel) &&
    text(v.operation_id) &&
    text(v.resource_id)
  );
}
function isResourceState(v: unknown): v is ResourceState {
  return (
    exact(v, [
      "ref",
      "etag",
      "lifecycle",
      "observed_at",
      "policy_epoch",
      "availability",
      "omissions",
      "actions",
      "links",
    ]) &&
    isRef(v.ref) &&
    text(v.etag) &&
    text(v.lifecycle) &&
    text(v.observed_at) &&
    text(v.policy_epoch) &&
    ["available", "partial", "unavailable", "restricted"].includes(
      v.availability as string,
    ) &&
    texts(v.omissions) &&
    all(v.actions, isActionAvailability) &&
    all(v.links, isLink)
  );
}

export type Barrier = {
  id: string;
  scope_refs: Ref[];
  reason: string;
  installed_at: string;
  current_generation: number;
  required_obligations: [];
  repair_refs: Ref[];
  reopen_eligible: boolean;
  evidence_refs: Ref[];
};
function isBarrier(v: unknown): v is Barrier {
  return (
    exact(v, [
      "id",
      "scope_refs",
      "reason",
      "installed_at",
      "current_generation",
      "required_obligations",
      "repair_refs",
      "reopen_eligible",
      "evidence_refs",
    ]) &&
    text(v.id) &&
    all(v.scope_refs, isRef) &&
    text(v.reason, 4096) &&
    text(v.installed_at) &&
    count(v.current_generation) &&
    Array.isArray(v.required_obligations) &&
    v.required_obligations.length === 0 &&
    all(v.repair_refs, isRef) &&
    typeof v.reopen_eligible === "boolean" &&
    all(v.evidence_refs, isRef)
  );
}

export type HistoryEntry = {
  sequence: number;
  at: string;
  actor_display: string;
  action: string;
  before_ref: Ref | null;
  after_ref: Ref | null;
  operation_id: string;
  evidence_refs: Ref[];
  outstanding_obligation_refs: Ref[];
};
function isHistoryEntry(v: unknown): v is HistoryEntry {
  return (
    exact(v, [
      "sequence",
      "at",
      "actor_display",
      "action",
      "before_ref",
      "after_ref",
      "operation_id",
      "evidence_refs",
      "outstanding_obligation_refs",
    ]) &&
    count(v.sequence) &&
    text(v.at) &&
    text(v.actor_display) &&
    text(v.action) &&
    (v.before_ref === null || isRef(v.before_ref)) &&
    (v.after_ref === null || isRef(v.after_ref)) &&
    text(v.operation_id) &&
    all(v.evidence_refs, isRef, Infinity) &&
    all(v.outstanding_obligation_refs, isRef, Infinity)
  );
}

export type RecoveryPlan = Record<string, unknown> & {
  name: string;
  version: string;
  deployment_id: string;
  old_incarnation: string;
  new_incarnation: string;
};
export type Recovery = {
  plan: RecoveryPlan;
  manifest: null;
  readiness: null;
  operation: Operation;
  negative_canary_readouts: Ref[];
  positive_canary_readouts: Ref[];
  missing_prerequisites: string[];
};
function isRecovery(v: unknown): v is Recovery {
  const plan = isObject(v) ? v.plan : undefined;
  return (
    exact(v, [
      "plan",
      "manifest",
      "readiness",
      "operation",
      "negative_canary_readouts",
      "positive_canary_readouts",
      "missing_prerequisites",
    ]) &&
    isObject(plan) &&
    Object.keys(plan).length === 20 &&
    text(plan.name) &&
    text(plan.version) &&
    text(plan.deployment_id) &&
    text(plan.old_incarnation) &&
    text(plan.new_incarnation) &&
    v.manifest === null &&
    v.readiness === null &&
    isOperation(v.operation) &&
    all(v.negative_canary_readouts, isRef) &&
    all(v.positive_canary_readouts, isRef) &&
    all(v.missing_prerequisites, (x): x is string => text(x))
  );
}

export type Page<T> = {
  items: T[];
  next_cursor: string | null;
  snapshot_ref: Ref;
  completeness: "complete_in_frame" | "partial" | "unknown";
  omission_codes: string[];
  policy_epoch: string;
};
function isPage<T>(is: (x: unknown) => x is T) {
  return (v: unknown): v is Page<T> =>
    exact(v, [
      "items",
      "next_cursor",
      "snapshot_ref",
      "completeness",
      "omission_codes",
      "policy_epoch",
    ]) &&
    all(v.items, is, 200) &&
    (v.next_cursor === null || text(v.next_cursor)) &&
    isRef(v.snapshot_ref) &&
    ["complete_in_frame", "partial", "unknown"].includes(
      v.completeness as string,
    ) &&
    texts(v.omission_codes) &&
    text(v.policy_epoch);
}
export type Inspected<T> = { state: ResourceState; document: T };
function isInspected<T>(is: (x: unknown) => x is T) {
  return (v: unknown): v is Inspected<T> =>
    exact(v, ["state", "document"]) &&
    isResourceState(v.state) &&
    is(v.document);
}

export const isBarrierPage = isPage(isBarrier);
export const isBarrierInspection = isInspected(isBarrier);
export const isHistoryPage = isPage(isHistoryEntry);
export const isRecoveryPage = isPage(isRecovery);
export const isRecoveryInspection = isInspected(isRecovery);

const segment = encodeURIComponent;
/** The fixed E201 routes of the six reads and four commands. */
export const operationsRoutes = {
  barriers: "/v1/engine/barriers",
  barrier: (id: string) => "/v1/engine/barriers/" + segment(id),
  barrierHistory: (id: string) =>
    "/v1/engine/barriers/" + segment(id) + "/history",
  control: "/v1/engine/barrier-actions",
  recoveries: "/v1/engine/recovery",
  recovery: (id: string) => "/v1/engine/recovery/" + segment(id),
  recoveryHistory: (id: string) =>
    "/v1/engine/recovery/" + segment(id) + "/history",
  plan: "/v1/engine/recovery/rehearsals",
  validate: (id: string) => "/v1/engine/recovery/" + segment(id) + "/validate",
  cutover: (id: string) => "/v1/engine/recovery/" + segment(id) + "/cutover",
} as const;
