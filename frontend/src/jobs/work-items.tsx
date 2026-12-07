// Work owed: each work item with its original age, actual origin, owner,
// action, effects, active time, waiting, cash, next readout, handler and close
// control in separate columns, and one item's whole record with its assignment.
// Coordination only: nothing here settles, closes or retries an effect.
import { useState } from "react";
import {
  isWorkPage,
  jobRoutes,
  listPath,
  type Page,
  type WorkInspection,
} from "../workbench-client.ts";
import {
  PagedTable,
  StateNotice,
  type Column,
} from "../workbench-inspection.ts";
import type { CommandSession } from "./command-form.tsx";
import {
  Facts,
  HeldRecord,
  originWords,
  refList,
  refWords,
  useHeld,
} from "./facts.tsx";
import { FrameNotice, RecordList } from "./record-list.tsx";
import { WorkAssignment } from "./work-assignment.tsx";
import {
  activeTime,
  age,
  cash,
  closeControl,
  nextReadout,
  owner,
  waiting,
} from "./work-words.ts";

/** The current observation an assignment names: the item's first evidence. */
export const observation = (item: WorkInspection) => item.evidence_refs[0]!;

const origin = (item: WorkInspection) =>
  `${originWords(item.work.trigger_ref)}: ${item.origin_current_state}`;
const effects = (item: WorkInspection) =>
  item.current_effect_refs
    .map(
      (ref) =>
        originWords(ref) +
        (item.unresolved_required_effects.some(
          (owed) => JSON.stringify(owed) === JSON.stringify(ref),
        )
          ? " (required, unresolved)"
          : ""),
    )
    .join("; ") || "none recorded";

export function workColumns(
  page: Page<WorkInspection>,
): readonly Column<WorkInspection>[] {
  return [
    { key: "work", header: "Work item", cell: (w) => w.work.work_id },
    { key: "age", header: "Original age", cell: age },
    { key: "origin", header: "Actual origin", cell: origin },
    { key: "owner", header: "Accountable owner", cell: owner },
    { key: "action", header: "Action", cell: (w) => w.work.action },
    { key: "effects", header: "Effects", cell: effects },
    { key: "active", header: "Active time", cell: activeTime },
    { key: "waiting", header: "Waiting", cell: waiting },
    { key: "cash", header: "Cash", cell: (w) => cash(w, page.omission_codes) },
    { key: "readout", header: "Next readout", cell: nextReadout },
    { key: "handler", header: "Handler", cell: (w) => w.handler_operation_id },
    { key: "close", header: "Close control", cell: closeControl },
  ];
}

type Entry = WorkInspection["work_entries"][number];
const yes = (value: boolean) => (value ? "yes" : "no");
const weights = (entry: { allocation: Entry["allocation"] }) =>
  entry.allocation.map((a) => `${a.view} ${a.target} ${a.weight}`).join("; ") ||
  "none";
const entryColumns: readonly Column<Entry>[] = [
  { key: "actor", header: "Actor", cell: (e) => `${e.actor_id} (${e.role})` },
  { key: "work", header: "Work item", cell: (e) => e.work_id },
  { key: "task", header: "Task", cell: (e) => `${e.task_class}, ${e.phase}` },
  { key: "start", header: "Start", cell: (e) => e.start ?? "unknown" },
  { key: "end", header: "End", cell: (e) => e.end ?? "unknown" },
  {
    key: "active",
    header: "Active seconds",
    cell: (e) =>
      e.active_seconds ?? `unknown (${e.missing_reason ?? "no reason"})`,
  },
  {
    key: "marks",
    header: "Paid, assisted, failed, rework",
    cell: (e) =>
      `${yes(e.paid)}, ${yes(e.assisted)}, ${yes(e.failed)}, ${yes(e.rework)}`,
  },
  {
    key: "refs",
    header: "Source, product, budget, incident",
    cell: (e) =>
      [e.source_ref, e.product_ref, e.budget_ref, e.incident_ref]
        .map((r) => r ?? "none")
        .join(", "),
  },
  { key: "allocation", header: "Allocation", cell: weights },
];

type Interval = WorkInspection["wait_outcome"]["wait_intervals"][number];
const intervalColumns: readonly Column<Interval>[] = [
  { key: "start", header: "Start", cell: (i) => i.start },
  { key: "end", header: "End", cell: (i) => i.end ?? "still open" },
  { key: "reason", header: "Reason", cell: (i) => i.reason },
  { key: "evidence", header: "Evidence", cell: (i) => i.evidence_ref },
];

type Cash = WorkInspection["cash_entries"][number];
const cashColumns: readonly Column<Cash>[] = [
  { key: "entry", header: "Entry", cell: (c) => `${c.entry_id} ${c.line_id}` },
  {
    key: "amount",
    header: "Amount",
    cell: (c) =>
      `${c.direction} ${c.amount_minor ?? "unknown"} ${c.currency} minor units`,
  },
  {
    key: "status",
    header: "Status",
    cell: (c) => `${c.status}, ${c.category}`,
  },
  { key: "paid", header: "Paid", cell: (c) => c.paid_at ?? "unknown" },
  {
    key: "service",
    header: "Service",
    cell: (c) => `${c.service_start} to ${c.service_end}`,
  },
  {
    key: "refs",
    header: "Realm, invoice, payment, tax, evidence, refund of",
    cell: (c) =>
      [
        c.realm_id,
        c.invoice_key,
        c.payment_event_id,
        c.tax_status,
        c.evidence_ref,
        c.refund_of,
      ]
        .map((r) => r ?? "none")
        .join(", "),
  },
  {
    key: "owners",
    header: "Source, product, budget",
    cell: (c) =>
      [c.source_ref, c.product_ref, c.budget_ref]
        .map((r) => r ?? "none")
        .join(", "),
  },
  { key: "allocation", header: "Allocation", cell: weights },
];

function WorkRecord({
  item,
  omitted,
}: {
  item: WorkInspection;
  omitted: readonly string[];
}) {
  const { work, wait_outcome: wait } = item;
  const of = work.work_id;
  return (
    <>
      <Facts
        rows={[
          ["Current observation", refWords(observation(item)), "observation"],
          ["Status", `${work.status} (${work.reason_code})`, "work-status"],
          ["Duty", work.manual_duty_id],
          ["Action", work.action],
          ["Next action", work.next_action],
          ["Original age", age(item)],
          ["Actual origin", origin(item), "origin"],
          ["Origin checked", item.origin_checked_at],
          ["Accountable owner", owner(item), "owner"],
          ["Delegation", work.delegation_ref ?? "none"],
          ["Scope", work.scope_ref],
          ["Incident", work.incident_ref ?? "none"],
          ["Parent work", work.parent_ref ?? "none"],
          ["Required", yes(work.required)],
          [
            "Effects of this observation",
            work.effect_refs.map(originWords).join("; ") || "none",
          ],
          ["Current effects", effects(item)],
          ["Active time", activeTime(item)],
          ["Waiting", waiting(item)],
          ["Cash", cash(item, omitted)],
          ["Next readout", nextReadout(item), "next-readout"],
          ["Handler", item.handler_operation_id],
          ["Close control", closeControl(item)],
          ["Retention", work.retention_ref],
          ["Evidence", refList(item.evidence_refs)],
          ["First detection", wait.first_detection],
          ["Acknowledged", wait.acknowledged_at ?? "unknown"],
          ["Contained", wait.containment_at ?? "unknown"],
          ["Closed", wait.closed_at ?? "not closed"],
          [
            "Outcome",
            `${wait.outcome}; usefulness ${wait.usefulness}`,
            "outcome",
          ],
          [
            "Commit, publication, transport, recovery",
            [
              wait.commit_ref,
              wait.publication_ref &&
                `${wait.publication_ref.id} ${wait.publication_ref.version}`,
              wait.transport_ref,
              wait.recovery_ref,
            ]
              .map((r) => r ?? "none")
              .join(", "),
          ],
        ]}
      />
      {item.origin_current_state !== "available" && (
        <StateNotice
          state={{
            kind: "unknown",
            missing: `the current state of the actual origin (${item.origin_current_state}).`,
          }}
        />
      )}
      <PagedTable
        caption={"Activity of " + of}
        rows={item.work_entries}
        columns={entryColumns}
        rowKey={(e) => JSON.stringify(e)}
        rowLabel={(e) => e.actor_id}
      />
      <PagedTable
        caption={"Waits of " + of}
        rows={wait.wait_intervals}
        columns={intervalColumns}
        rowKey={(i) => JSON.stringify(i)}
        rowLabel={(i) => i.start}
      />
      <PagedTable
        caption={"Cash entries of " + of}
        rows={item.cash_entries}
        columns={cashColumns}
        rowKey={(c) => c.entry_id}
        rowLabel={(c) => c.entry_id}
      />
    </>
  );
}

function WorkDetail({
  session,
  id,
  generation,
  onRead,
  onJob,
}: {
  session: CommandSession;
  id: string;
  generation: number;
  onRead: () => void;
  onJob: (id: string) => void;
}) {
  const { read, held } = useHeld(
    session.client,
    listPath(jobRoutes.work, { filter: id }),
    isWorkPage,
    generation,
  );
  return (
    <HeldRecord
      heading={"Work item " + id}
      read={read}
      held={held}
      base={(page) =>
        page.items[0] ? refWords(observation(page.items[0])) : "no work item"
      }
      onRead={onRead}
    >
      {(page, fresh) => (
        <>
          <FrameNotice page={page} frame={"the work items named " + id} />
          {page.items.map((item) => (
            <div key={item.work.work_id}>
              <WorkRecord item={item} omitted={page.omission_codes} />
              <WorkAssignment
                session={session}
                item={item}
                head={observation(item)}
                generation={generation}
                fresh={fresh}
                onJob={onJob}
              />
            </div>
          ))}
        </>
      )}
    </HeldRecord>
  );
}

export function WorkSection({
  session,
  generation,
  onRead,
  onJob,
}: {
  session: CommandSession;
  generation: number;
  onRead: () => void;
  onJob: (id: string) => void;
}) {
  const [work, setWork] = useState<string>();
  return (
    <>
      <RecordList
        client={session.client}
        path={jobRoutes.work}
        accepts={isWorkPage}
        generation={generation}
        title="Work items"
        frame="the work items you can inspect"
        columns={workColumns}
        rowKey={(w) => w.work.work_id}
        actionText="Inspect work item"
        selected={work}
        onSelect={setWork}
        filterLabel="work item ID"
        openLabel="work item by ID"
      />
      {work && (
        <WorkDetail
          key={work}
          session={session}
          id={work}
          generation={generation}
          onRead={onRead}
          onJob={onJob}
        />
      )}
    </>
  );
}
