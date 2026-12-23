// A complete synthetic work inspection, as the server answers one.
import type { WorkInspection } from "../../src/api/work-items.ts";

export function workInspection(): WorkInspection {
  const trigger = { kind: "job" as const, job_id: "job-a", scope_id: "s1" };
  return {
    work: {
      work_id: "work-a",
      manual_duty_id: "M01",
      trigger_ref: { ...trigger },
      action: "inspect current native effect",
      first_detected_at: "2026-11-12T12:01:00Z",
      scope_ref: "s1",
      incident_ref: null,
      parent_ref: null,
      required: true,
      owner_id: null,
      owner_missing_reason: "unassigned",
      delegation_ref: null,
      effect_refs: [{ ...trigger }],
      status: "open",
      reason_code: "EFFECT_UNRESOLVED",
      next_action: "inspect original job effect receipt",
      next_readout_at: "2026-11-12T13:00:00Z",
      retention_ref: "retention",
      observation_revision: 0,
    },
    origin_current_state: "available",
    origin_checked_at: "2026-11-13T14:06:30.5+00:00",
    current_effect_refs: [{ ...trigger }],
    handler_operation_id: "arch_c11_10",
    work_entries: [
      {
        work_id: "work-a",
        actor_id: "operator",
        role: "operations",
        task_class: "native-check",
        start: "2026-11-12T12:19:00Z",
        end: "2026-11-12T12:19:20Z",
        active_seconds: 20,
        missing_reason: null,
        phase: "admin",
        source_ref: null,
        product_ref: null,
        budget_ref: null,
        incident_ref: null,
        paid: false,
        assisted: false,
        failed: false,
        rework: false,
        allocation: [{ view: "v", target: "t", weight: 0.5 }],
      },
    ],
    wait_outcome: {
      work_id: "work-a",
      first_detection: "2026-11-12T12:01:00Z",
      acknowledged_at: null,
      containment_at: null,
      commit_ref: null,
      publication_ref: null,
      transport_ref: null,
      recovery_ref: null,
      closed_at: null,
      outcome: "open",
      usefulness: "unknown",
      wait_intervals: [
        {
          start: "2026-11-12T12:01:00Z",
          end: "2026-11-12T12:19:00Z",
          reason: "awaiting owner",
          evidence_ref: "job-a",
        },
      ],
    },
    cash_entries: [
      {
        entry_id: "cash-a",
        realm_id: null,
        invoice_key: null,
        line_id: "line",
        payment_event_id: "payment",
        direction: "outflow",
        category: "source_fees",
        amount_minor: 1234,
        currency: "USD",
        tax_status: "unknown",
        service_start: "2026-11-01T00:00:00Z",
        service_end: "2026-12-01T00:00:00Z",
        paid_at: null,
        status: "paid",
        source_ref: null,
        product_ref: null,
        budget_ref: "ledger-a",
        allocation: [],
        evidence_ref: "invoice",
        refund_of: null,
      },
    ],
    evidence_refs: [
      {
        schema_uri: "urn:enargeia:schema:J1:1.0.0",
        kind: "J1.WorkItem",
        id: "work-a",
        version: "0",
        digest: "a".repeat(64),
      },
    ],
    close_allowed: false,
    unresolved_required_effects: [{ ...trigger }],
  };
}

/** The page around `items`, complete in its frame unless codes are given. */
export function workPage(items: unknown[], omission_codes: string[] = []) {
  return {
    items,
    next_cursor: null,
    snapshot_ref: { schema_uri: "u", kind: "WorkPage", id: "p" },
    completeness: omission_codes.length ? "partial" : "complete_in_frame",
    omission_codes,
    policy_epoch: "7",
  };
}
