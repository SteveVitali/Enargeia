// The work read's predicate accepts exactly the closed E201 `WorkInspection`
// and its J1 records: any widened, narrowed or departing member is refused.
import assert from "node:assert/strict";
import { test } from "node:test";
import { isOriginRef, isWorkPage } from "../../../src/api/work-items.ts";
import { workInspection, workPage } from "../work-fixtures.ts";

const departs = (change: (item: ReturnType<typeof workInspection>) => void) => {
  const item = workInspection();
  change(item);
  return !isWorkPage(workPage([item]));
};

test("a complete work inspection is accepted exactly", () => {
  assert.equal(isWorkPage(workPage([workInspection()])), true);
  assert.equal(isWorkPage(workPage([])), true);
});

test("an extra or missing member of any record is refused", () => {
  const records: ((i: ReturnType<typeof workInspection>) => object)[] = [
    (i) => i,
    (i) => i.work,
    (i) => i.work.trigger_ref,
    (i) => i.work_entries[0]!,
    (i) => i.work_entries[0]!.allocation[0]!,
    (i) => i.wait_outcome,
    (i) => i.wait_outcome.wait_intervals[0]!,
    (i) => i.cash_entries[0]!,
  ];
  for (const record of records) {
    assert.ok(departs((i) => Object.assign(record(i), { extra: 1 })));
    for (const name of Object.keys(record(workInspection())))
      assert.ok(
        departs((i) => delete (record(i) as Record<string, unknown>)[name]),
        `without ${name}`,
      );
  }
});

test("a value outside its closed set or kind is refused", () => {
  const wrong: [string, (i: ReturnType<typeof workInspection>) => void][] = [
    ["status", (i) => (i.work.status = "done")],
    ["revision", (i) => (i.work.observation_revision = -1)],
    ["detected", (i) => (i.work.first_detected_at = "2026-11-12 12:01")],
    ["zoneless", (i) => (i.work.next_readout_at = "2026-11-12T13:00:00")],
    ["origin state", (i) => (i.origin_current_state = "resolved" as never)],
    ["phase", (i) => (i.work_entries[0]!.phase = "other")],
    ["active", (i) => (i.work_entries[0]!.active_seconds = 1.5)],
    ["weight", (i) => (i.work_entries[0]!.allocation[0]!.weight = 2)],
    ["outcome", (i) => (i.wait_outcome.outcome = "fine")],
    ["usefulness", (i) => (i.wait_outcome.usefulness = "high")],
    ["currency", (i) => (i.cash_entries[0]!.currency = "EUR")],
    ["direction", (i) => (i.cash_entries[0]!.direction = "gift")],
    ["amount", (i) => (i.cash_entries[0]!.amount_minor = -1)],
    ["cash status", (i) => (i.cash_entries[0]!.status = "sent")],
    ["close", (i) => (i.close_allowed = "yes" as never)],
  ];
  for (const [name, change] of wrong) assert.ok(departs(change), name);
});

test("each origin kind names exactly its own identifiers", () => {
  const scoped = { scope_id: "s", tenant_id: null, id: "x" };
  const kinds = [
    { kind: "job", job_id: "j", scope_id: "s" },
    { kind: "outbox", outbox_id: "o", scope_id: "s", tenant_id: null },
    { kind: "provider_command", tenant_id: "t", command_id: "c" },
    { kind: "service_notice", tenant_id: "t", notice_id: "n" },
    {
      kind: "unversioned_record",
      record_type: "F2.NativeObservation",
      ...scoped,
    },
    {
      kind: "versioned_record",
      record_type: "F1.SourceResource",
      ...scoped,
      version: "1",
    },
  ];
  for (const ref of kinds) {
    assert.equal(isOriginRef(ref), true, ref.kind);
    assert.equal(isOriginRef({ ...ref, extra: 1 }), false, ref.kind);
  }
  assert.equal(isOriginRef({ kind: "constructor" }), false);
  assert.equal(isOriginRef({ ...kinds[0], kind: "outbox" }), false);
  // A versioned record type is not an unversioned one, nor the reverse.
  assert.equal(
    isOriginRef({ ...kinds[4], record_type: "F1.SourceResource" }),
    false,
  );
  assert.equal(
    isOriginRef({ ...kinds[5], record_type: "F2.NativeObservation" }),
    false,
  );
});
