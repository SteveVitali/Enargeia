// The closed wire of the ARCH-C15 recovery and ARCH-C16 barrier reads (E201
// `Wire_arch_c15_1`…`_3`, `Wire_arch_c16_1`…`_3`). Each predicate accepts
// exactly the members the definition requires and nothing else, so a changed
// response is refused (a transport refusal), never half-shown. The view never
// claims a restore manifest or restore readiness: those members accept only
// `null` until their owner exists (D-OPS01-3), and anything else fails closed
// (ADR-112).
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
} from "./resources.ts";

// What a layer owes before a barrier may go (D202 `RepairObligation`).
type Obligation = { layer: string; owner: string; state: string };
const isObligation = (v: unknown): v is Obligation =>
  exact(v, [
    "layer",
    "action_id",
    "target_refs",
    "scope_ref",
    "basis_ref",
    "state",
    "evidence_refs",
    "owner",
    "next_action",
    "completed_at",
  ]) &&
  text(v.layer) &&
  text(v.owner) &&
  text(v.state);

export type Barrier = {
  id: string;
  scope_refs: Ref[];
  reason: string;
  installed_at: string;
  current_generation: number;
  required_obligations: Obligation[];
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
    all(v.required_obligations, isObligation) &&
    all(v.repair_refs, isRef) &&
    typeof v.reopen_eligible === "boolean" &&
    all(v.evidence_refs, isRef)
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

export const isBarrierPage = isPage(isBarrier);
export const isBarrierInspection = isInspected(isBarrier);
export const isHistoryPage = isPage(isHistoryEntry);
export type {
  HistoryEntry,
  Inspected,
  Link,
  Page,
  ResourceState,
} from "./resources.ts";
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
