// The closed wire of the work read (E201 `WorkInspection` over the J1
// `WorkItem`, `OriginRef`, `WorkEntry`, `WaitOutcome` and `CashEntry`):
// coordination over work owed, whose actual origin and effects the server
// resolves again on every read. Active time, waiting, cash and the next
// readout are separate and each may be unknown on its own.
import { isRef, type Ref } from "../wire.generated.ts";
import {
  all,
  closed,
  count,
  flag,
  instant,
  isObject,
  isPage,
  nullable,
  oneOf,
  text,
} from "./resources.ts";

const name = (v: unknown): v is string => text(v);
const maybe = nullable(name);

// The record types an unversioned and a versioned origin may name.
const UNVERSIONED = [
  "F1.UseEvaluation",
  "F1.CorrectionDirective",
  "F2.EvidenceObject",
  "F2.NativeObservation",
  "F2.AcceptedBatch",
  "F2.CoverageRecord",
  "F3.SourceRecordHandle",
  "F3.EntityAnchor",
  "F3.TenantReference",
  "F3.IdentityChangeSet",
  "F5.EventChangeSet",
  "F5.ChangeOperation",
  "F5.DeliveryRecord",
  "F6.PropagationRun",
  "F2.PartitionPlan",
  "F2.FetchAttempt",
  "F2.ParseResult",
  "F2.CompletenessAssessment",
  "F2.AcceptanceDecision",
  "F2.ReplayPlan",
] as const;
const VERSIONED = [
  "F1.SourceResource",
  "F1.AdmissionDecision",
  "F1.FieldPolicy",
  "F2.RunPlan",
  "F2.FetchManifest",
  "F3.AssertionVersion",
  "F3.ResolutionDecision",
  "F3.PublicBindingVersion",
  "F3.PublicationRecord",
  "F4.MappingProfile",
  "F4.AdjudicationLabel",
  "F4.EvaluationResult",
  "F4.CalibrationArtifact",
  "F5.CaseVersion",
  "F5.EventVersion",
  "F5.OccurrenceIdentityDecision",
  "F5.MaterialityDecision",
  "F5.TenantCasePreference",
  "F6.LineageManifest",
  "F6.ServingBarrier",
  "F6.RetentionDisposition",
  "F2.AcquisitionContract",
  "F4.MappingRule",
  "F5.EventRule",
] as const;
export type OriginRef =
  | { kind: "job"; job_id: string; scope_id: string }
  | {
      kind: "outbox";
      outbox_id: string;
      scope_id: string;
      tenant_id: string | null;
    }
  | { kind: "provider_command"; tenant_id: string; command_id: string }
  | { kind: "service_notice"; tenant_id: string; notice_id: string }
  | {
      kind: "unversioned_record";
      record_type: string;
      scope_id: string;
      tenant_id: string | null;
      id: string;
    }
  | {
      kind: "versioned_record";
      record_type: string;
      scope_id: string;
      tenant_id: string | null;
      id: string;
      version: string;
    };
const recorded = {
  scope_id: name,
  tenant_id: maybe,
  id: name,
};
const ORIGINS: Record<string, (v: unknown) => boolean> = {
  job: closed({ kind: name, job_id: name, scope_id: name }),
  outbox: closed({
    kind: name,
    outbox_id: name,
    scope_id: name,
    tenant_id: maybe,
  }),
  provider_command: closed({ kind: name, tenant_id: name, command_id: name }),
  service_notice: closed({ kind: name, tenant_id: name, notice_id: name }),
  unversioned_record: closed({
    kind: name,
    record_type: oneOf(UNVERSIONED),
    ...recorded,
  }),
  versioned_record: closed({
    kind: name,
    record_type: oneOf(VERSIONED),
    ...recorded,
    version: name,
  }),
};
export function isOriginRef(v: unknown): v is OriginRef {
  return (
    isObject(v) &&
    typeof v.kind === "string" &&
    Object.hasOwn(ORIGINS, v.kind) &&
    ORIGINS[v.kind]!(v)
  );
}

export type WorkItem = {
  work_id: string;
  manual_duty_id: string;
  trigger_ref: OriginRef;
  action: string;
  first_detected_at: string;
  scope_ref: string;
  incident_ref: string | null;
  parent_ref: string | null;
  required: boolean;
  owner_id: string | null;
  owner_missing_reason: string | null;
  delegation_ref: string | null;
  effect_refs: OriginRef[];
  status: string;
  reason_code: string;
  next_action: string;
  next_readout_at: string | null;
  retention_ref: string;
  observation_revision: number;
};
const isWorkItem = closed<WorkItem>({
  work_id: name,
  manual_duty_id: name,
  trigger_ref: isOriginRef,
  action: name,
  first_detected_at: instant,
  scope_ref: name,
  incident_ref: maybe,
  parent_ref: maybe,
  required: flag,
  owner_id: maybe,
  owner_missing_reason: maybe,
  delegation_ref: maybe,
  effect_refs: (v) => all(v, isOriginRef),
  status: oneOf([
    "open",
    "triaged",
    "waiting",
    "in_progress",
    "resolved",
    "reopened",
    "deferred",
  ]),
  reason_code: name,
  next_action: name,
  next_readout_at: nullable(instant),
  retention_ref: name,
  observation_revision: count,
});

export type Allocation = { view: string; target: string; weight: number };
const isAllocation = closed<Allocation>({
  view: name,
  target: name,
  weight: (v) => typeof v === "number" && v >= 0 && v <= 1,
});
const allocations = (v: unknown) => all(v, isAllocation);

export type WorkEntry = {
  work_id: string;
  actor_id: string;
  role: string;
  task_class: string;
  start: string | null;
  end: string | null;
  active_seconds: number | null;
  missing_reason: string | null;
  phase: string;
  source_ref: string | null;
  product_ref: string | null;
  budget_ref: string | null;
  incident_ref: string | null;
  paid: boolean;
  assisted: boolean;
  failed: boolean;
  rework: boolean;
  allocation: Allocation[];
};
const isWorkEntry = closed<WorkEntry>({
  work_id: name,
  actor_id: name,
  role: name,
  task_class: name,
  start: nullable(instant),
  end: nullable(instant),
  active_seconds: nullable(count),
  missing_reason: maybe,
  phase: oneOf([
    "research",
    "build",
    "setup",
    "delivery",
    "acquisition",
    "admin",
    "OSS",
  ]),
  source_ref: maybe,
  product_ref: maybe,
  budget_ref: maybe,
  incident_ref: maybe,
  paid: flag,
  assisted: flag,
  failed: flag,
  rework: flag,
  allocation: allocations,
});

export type WaitInterval = {
  start: string;
  end: string | null;
  reason: string;
  evidence_ref: string;
};
export type WaitOutcome = {
  work_id: string;
  first_detection: string;
  acknowledged_at: string | null;
  containment_at: string | null;
  commit_ref: string | null;
  publication_ref: { id: string; version: string } | null;
  transport_ref: string | null;
  recovery_ref: string | null;
  closed_at: string | null;
  outcome: string;
  usefulness: string;
  wait_intervals: WaitInterval[];
};
const isInterval = closed<WaitInterval>({
  start: instant,
  end: nullable(instant),
  reason: name,
  evidence_ref: name,
});
const isWaitOutcome = closed<WaitOutcome>({
  work_id: name,
  first_detection: instant,
  acknowledged_at: nullable(instant),
  containment_at: nullable(instant),
  commit_ref: maybe,
  publication_ref: nullable(
    closed<{ id: string; version: string }>({ id: name, version: name }),
  ),
  transport_ref: maybe,
  recovery_ref: maybe,
  closed_at: nullable(instant),
  outcome: oneOf(["open", "censored", "resolved", "failed", "unknown"]),
  usefulness: oneOf(["unknown", "reported", "observed"]),
  wait_intervals: (v) => all(v, isInterval),
});

export type CashEntry = {
  entry_id: string;
  realm_id: string | null;
  invoice_key: string | null;
  line_id: string;
  payment_event_id: string;
  direction: string;
  category: string;
  amount_minor: number | null;
  currency: string;
  tax_status: string;
  service_start: string;
  service_end: string;
  paid_at: string | null;
  status: string;
  source_ref: string | null;
  product_ref: string | null;
  budget_ref: string | null;
  allocation: Allocation[];
  evidence_ref: string;
  refund_of: string | null;
};
const isCashEntry = closed<CashEntry>({
  entry_id: name,
  realm_id: maybe,
  invoice_key: maybe,
  line_id: name,
  payment_event_id: name,
  direction: oneOf(["outflow", "inflow", "refund"]),
  category: name,
  amount_minor: nullable(count),
  currency: oneOf(["USD", "CAD", "GBP"]),
  tax_status: name,
  service_start: instant,
  service_end: instant,
  paid_at: nullable(instant),
  status: oneOf([
    "estimated",
    "committed",
    "paid",
    "reconciled",
    "unknown",
    "disputed",
  ]),
  source_ref: maybe,
  product_ref: maybe,
  budget_ref: maybe,
  allocation: allocations,
  evidence_ref: name,
  refund_of: maybe,
});

export type WorkInspection = {
  work: WorkItem;
  origin_current_state: "available" | "restricted" | "unavailable" | "unknown";
  origin_checked_at: string;
  current_effect_refs: OriginRef[];
  handler_operation_id: string;
  work_entries: WorkEntry[];
  wait_outcome: WaitOutcome;
  cash_entries: CashEntry[];
  evidence_refs: Ref[];
  close_allowed: boolean;
  unresolved_required_effects: OriginRef[];
};
export const isWorkInspection = closed<WorkInspection>({
  work: isWorkItem,
  origin_current_state: oneOf([
    "available",
    "restricted",
    "unavailable",
    "unknown",
  ]),
  origin_checked_at: instant,
  current_effect_refs: (v) => all(v, isOriginRef),
  handler_operation_id: name,
  work_entries: (v) => all(v, isWorkEntry),
  wait_outcome: isWaitOutcome,
  cash_entries: (v) => all(v, isCashEntry),
  evidence_refs: (v) => all(v, isRef),
  close_allowed: flag,
  unresolved_required_effects: (v) => all(v, isOriginRef),
});
export const isWorkPage = isPage(isWorkInspection);
