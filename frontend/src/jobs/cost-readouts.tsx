// Cost readouts: what one original root has cost, every line shown whole and
// once, subtotals per currency and never mixed. An unknown amount, time or
// count is shown as unknown, never as zero.
import { useState } from "react";
import {
  isCostPage,
  jobRoutes,
  listPath,
  type CommandClient,
  type CostReadout,
} from "../workbench-client.ts";
import {
  PagedTable,
  StateNotice,
  type Column,
} from "../workbench-inspection.ts";
import {
  Facts,
  HeldRecord,
  refList,
  refWords,
  useHeld,
  words,
} from "./facts.tsx";
import { FrameNotice, RecordList } from "./record-list.tsx";

type Line = CostReadout["lines"][number];
const shown = (value: number | null) => value ?? "unknown";
export const subtotals = (readout: CostReadout) =>
  readout.known_subtotals.map((s) => `${s.amount} ${s.currency}`).join("; ") ||
  "none known";
const unpriced = (readout: CostReadout) =>
  readout.unpriced_categories.map(words).join(", ") || "none";
const rootOf = (readout: CostReadout) =>
  readout.root_refs.map((r) => r.id).join(", ");

const readoutColumns: readonly Column<CostReadout>[] = [
  { key: "root", header: "Original root", cell: rootOf },
  {
    key: "period",
    header: "Period",
    cell: (r) => `${r.period_start} to ${r.period_end}`,
  },
  { key: "basis", header: "Basis", cell: (r) => words(r.basis) },
  { key: "subtotals", header: "Known subtotals", cell: subtotals },
  { key: "unpriced", header: "Unpriced categories", cell: unpriced },
  {
    key: "whole",
    header: "Whole cost",
    cell: (r) => (r.whole_cost_known ? "known" : "not known"),
  },
  {
    key: "useful",
    header: "Correct useful results",
    cell: (r) => shown(r.correct_useful_count),
  },
  {
    key: "per",
    header: "Cost per correct useful result",
    cell: (r) => shown(r.cost_per_correct_useful),
  },
];

const lineColumns: readonly Column<Line>[] = [
  { key: "line", header: "Line", cell: (l) => l.line_id },
  { key: "stage", header: "Stage", cell: (l) => l.stage },
  { key: "basis", header: "Basis", cell: (l) => l.basis },
  {
    key: "cash",
    header: "Cash",
    cell: (l) =>
      l.cash === null ? "unknown" : `${l.cash} ${l.currency ?? ""}`,
  },
  {
    key: "active",
    header: "Active seconds",
    cell: (l) => shown(l.active_seconds),
  },
  {
    key: "wait",
    header: "Waiting seconds",
    cell: (l) => shown(l.wait_seconds),
  },
  { key: "effect", header: "Effect key", cell: (l) => l.effect_key ?? "none" },
  { key: "attempt", header: "Attempt", cell: (l) => l.attempt_id ?? "none" },
  {
    key: "scenario",
    header: "Scenario",
    cell: (l) => refWords(l.scenario_ref),
  },
  { key: "receipt", header: "Receipt", cell: (l) => refWords(l.receipt_ref) },
];

function CostDetail({
  client,
  root,
  generation,
  onRead,
}: {
  client: CommandClient;
  root: string;
  generation: number;
  onRead: () => void;
}) {
  const { read, held } = useHeld(
    client,
    listPath(jobRoutes.costs, { filter: root }),
    isCostPage,
    generation,
  );
  return (
    <HeldRecord
      heading={"Cost readout of " + root}
      read={read}
      held={held}
      base={(page) => refWords(page.snapshot_ref)}
      onRead={onRead}
    >
      {(page) => (
        <>
          <FrameNotice page={page} frame={"the cost readouts of " + root} />
          {page.items.map((readout) => (
            <div key={rootOf(readout)}>
              {!readout.whole_cost_known && (
                <StateNotice
                  state={{
                    kind: "unknown",
                    missing: `the cost of ${unpriced(readout)}; the whole cost is not known.`,
                  }}
                />
              )}
              <Facts
                rows={[
                  ["Original roots", refList(readout.root_refs), "cost-root"],
                  ["Basis", words(readout.basis)],
                  [
                    "Period",
                    `${readout.period_start} to ${readout.period_end}`,
                  ],
                  ["Known subtotals", subtotals(readout), "subtotals"],
                  ["Unpriced categories", unpriced(readout)],
                  [
                    "Correct useful results",
                    shown(readout.correct_useful_count),
                  ],
                  [
                    "Cost per correct useful result",
                    shown(readout.cost_per_correct_useful),
                  ],
                  [
                    "Allocation policy",
                    refWords(readout.allocation_policy_ref),
                  ],
                ]}
              />
              <PagedTable
                caption={"Cost lines of " + root}
                rows={readout.lines}
                columns={lineColumns}
                rowKey={(l) => l.line_id}
                rowLabel={(l) => l.line_id}
              />
            </div>
          ))}
        </>
      )}
    </HeldRecord>
  );
}

export function CostSection({
  client,
  generation,
  onRead,
}: {
  client: CommandClient;
  generation: number;
  onRead: () => void;
}) {
  const [root, setRoot] = useState<string>();
  return (
    <>
      <RecordList
        client={client}
        path={jobRoutes.costs}
        accepts={isCostPage}
        generation={generation}
        title="Cost readouts"
        frame="the cost readouts you can inspect"
        columns={() => readoutColumns}
        rowKey={rootOf}
        actionText="Inspect the cost of"
        selected={root}
        onSelect={setRoot}
        filterLabel="cost root ID"
        openLabel="cost readout by root ID"
      />
      {root && (
        <CostDetail
          key={root}
          client={client}
          root={root}
          generation={generation}
          onRead={onRead}
        />
      )}
    </>
  );
}
