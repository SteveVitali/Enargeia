// Original-root budgets through one of their two operation families: the
// budgets (ARCH-C12, with its ledger and decision) or the budget roots
// (C201-UI16, with its revision). Both read the same immutable original roots.
// A decision only restates the approved limits, cash included, at the exact
// head and decision revision the read serves; nothing here raises or resets.
import { useState } from "react";
import {
  BUDGET_DIMENSIONS,
  isBudget,
  isBudgetPage,
  jobRoutes,
  type BudgetLedger,
  type CommandJson,
  type ResourceState,
} from "../workbench-client.ts";
import type { Column } from "../workbench-inspection.ts";
import {
  CommandForm,
  Field,
  parseRefs,
  type CommandSession,
} from "./command-form.tsx";
import {
  Actions,
  Facts,
  HeldRecord,
  actionOf,
  refWords,
  stateFacts,
  useHeld,
  words,
} from "./facts.tsx";
import { pastLimit } from "./budget-words.ts";
import { BudgetTable, Dependencies, HistoryList } from "./records.tsx";
import { RecordList } from "./record-list.tsx";

type FamilyRoutes = {
  readonly list: string;
  readonly record: (id: string) => string;
  readonly history: (id: string) => string;
  readonly operation: string;
  readonly decisions: string;
  readonly label: string;
  readonly review: string;
  readonly title: string;
  readonly open: string;
};
const BUDGETS: FamilyRoutes = {
  list: jobRoutes.budgets,
  record: jobRoutes.budget,
  history: jobRoutes.budgetHistory,
  operation: "arch_c12_5",
  decisions: jobRoutes.budgetDecisions,
  label: "Record a budget decision",
  review: "Review the budget decision",
  title: "Root budgets",
  open: "root budget",
};
const ROOTS: FamilyRoutes = {
  list: jobRoutes.budgetRoots,
  record: jobRoutes.budgetRoot,
  history: jobRoutes.budgetRootHistory,
  operation: "c201_ui16_6",
  decisions: jobRoutes.budgetRevisions,
  label: "Record a budget revision",
  review: "Review the budget revision",
  title: "Budget roots",
  open: "budget root",
};
export const families = { budgets: BUDGETS, roots: ROOTS };
export type Family = keyof typeof families;

/** The exact restatement of `limits`: every counted dimension and the cash cap. */
export function restated(limits: BudgetLedger["approved_limits"]): CommandJson {
  const counts = BUDGET_DIMENSIONS.map((dimension) => ({
    dimension,
    new_limit: limits[dimension],
    unit: "count",
    currency: null,
  }));
  return limits.cash_minor_units === null
    ? counts
    : [
        ...counts,
        {
          dimension: "cash_minor_units",
          new_limit: limits.cash_minor_units,
          unit: "minor_currency",
          currency: limits.cash_currency,
        },
      ];
}

/** The latest decision the read serves, if any. */
function latestDecision(state: ResourceState, operation: string) {
  return actionOf(state, operation)?.prerequisite_refs[0];
}

/** The decision revision the read serves; `none` before the first decision. */
export function servedRevision(
  state: ResourceState,
  operation: string,
): string {
  const latest = latestDecision(state, operation);
  return latest && "version" in latest ? latest.version : "none";
}

function Decision({
  session,
  family,
  state,
  ledger,
  fresh,
}: {
  session: CommandSession;
  family: Family;
  state: ResourceState;
  ledger: BudgetLedger;
  fresh: boolean;
}) {
  const { operation, decisions, label, review } = families[family];
  const limits = ledger.approved_limits;
  const [expires, setExpires] = useState(limits.expires_at);
  const [reviews, setReviews] = useState("[]");
  const revision = servedRevision(state, operation);
  const latest = latestDecision(state, operation);
  return (
    <CommandForm
      session={session}
      operation={operation}
      path={decisions}
      identifier={null}
      label={label}
      reviewLabel={review}
      explain="It restates the approved limits exactly; no increase or reset exists. It is recorded only by an appointed budget owner under a current source gate."
      action={actionOf(state, operation)}
      base={state.ref}
      // The ledger's head does not move with a decision: its revision does.
      bound={latest ? refWords(latest) : "no decision"}
      root={ledger.ledger_id}
      fresh={fresh}
      dirty={expires !== limits.expires_at || reviews !== "[]"}
      problems={() =>
        parseRefs(reviews)
          ? []
          : [
              {
                id: operation + "-reviews",
                label: "Review references",
                text: "not a JSON array of exact references",
              },
            ]
      }
      input={() => ({
        root_ref: state.ref,
        expected_revision: revision,
        limits: restated(limits),
        expires_at: expires,
        review_refs: parseRefs(reviews) ?? [],
        preserve_spent_and_reserved: true,
      })}
      onAdmitted={() => {
        setExpires(limits.expires_at);
        setReviews("[]");
      }}
    >
      <p data-field="revision">Expected decision revision: {revision}</p>
      <p>
        Cash restated:{" "}
        {limits.cash_minor_units === null
          ? "none is approved, so no decision can be recorded"
          : `${limits.cash_minor_units} minor units ${limits.cash_currency ?? ""}`}
      </p>
      <Field label="Decision expires" value={expires} onChange={setExpires} />
      <Field
        id={operation + "-reviews"}
        label="Review references (JSON array)"
        type="json"
        value={reviews}
        onChange={setReviews}
      />
    </CommandForm>
  );
}

const rootColumns: readonly Column<BudgetLedger>[] = [
  { key: "root", header: "Original root", cell: (b) => b.ledger_id },
  { key: "job", header: "Root job", cell: (b) => b.root_job_id },
  {
    key: "attempts",
    header: "Attempts spent",
    cell: (b) => `${b.spent.attempts} of ${b.approved_limits.attempts}`,
  },
  {
    key: "reserved",
    header: "Attempts reserved",
    cell: (b) => b.reserved.attempts,
  },
  {
    key: "review",
    header: "Review seconds spent",
    cell: (b) =>
      `${b.spent.review_seconds} of ${b.approved_limits.review_seconds}`,
  },
  {
    key: "overspent",
    header: "Past the limit",
    cell: (b) =>
      pastLimit(b)
        .map(([d, n]) => `${n} ${words(d)} overspent`)
        .join(", ") || "none",
  },
  {
    key: "unknown",
    header: "Unknown reservations",
    cell: (b) => b.unknown_reservations.join(", ") || "none",
  },
  {
    key: "certainty",
    header: "Effect certainty",
    cell: (b) => b.effect_certainty,
  },
];

const ledgerColumns: readonly Column<BudgetLedger>[] = [
  ...rootColumns,
  { key: "updated", header: "Updated", cell: (b) => b.last_updated_at },
];

export function BudgetSection({
  session,
  family,
  generation,
  selected,
  onSelect,
  onRead,
  onJob,
  onBudget,
}: {
  session: CommandSession;
  family: Family;
  generation: number;
  selected: string | undefined;
  onSelect: (id: string) => void;
  onRead: () => void;
  onJob: (id: string) => void;
  onBudget: (id: string) => void;
}) {
  const { list, title, open } = families[family];
  return (
    <>
      <RecordList
        client={session.client}
        path={list}
        accepts={isBudgetPage}
        generation={generation}
        title={title}
        frame={`the ${title.toLowerCase()} you can inspect`}
        columns={() => rootColumns}
        rowKey={(b) => b.ledger_id}
        actionText={"Inspect " + open}
        selected={selected}
        onSelect={onSelect}
        filterLabel={open + " ID"}
        openLabel={open + " by ID"}
      />
      {selected && (
        <BudgetDetail
          key={selected}
          session={session}
          family={family}
          id={selected}
          generation={generation}
          onRead={onRead}
          onJob={onJob}
          onBudget={onBudget}
        />
      )}
    </>
  );
}

function BudgetDetail({
  session,
  family,
  id,
  generation,
  onRead,
  onJob,
  onBudget,
}: {
  session: CommandSession;
  family: Family;
  id: string;
  generation: number;
  onRead: () => void;
  onJob: (id: string) => void;
  onBudget: (id: string) => void;
}) {
  const { client } = session;
  const { record, history } = families[family];
  const { read, held } = useHeld(client, record(id), isBudget, generation);
  const of = family === "roots" ? "budget root " + id : "root budget " + id;
  return (
    <HeldRecord
      heading={of[0]!.toUpperCase() + of.slice(1)}
      read={read}
      held={held}
      base={({ state }) => refWords(state.ref)}
      onRead={onRead}
    >
      {({ state, document }, fresh) => (
        <>
          <Facts rows={stateFacts(state)} />
          <Actions state={state} />
          <BudgetTable ledger={document} />
          <Dependencies links={state.links} onJob={onJob} onBudget={onBudget} />
          <Decision
            session={session}
            family={family}
            state={state}
            ledger={document}
            fresh={fresh}
          />
          {family === "budgets" && (
            <RecordList
              client={client}
              path={jobRoutes.ledger(id)}
              accepts={isBudgetPage}
              generation={generation}
              title={"Ledger of " + of}
              frame={"the ledger of " + of}
              columns={() => ledgerColumns}
              rowKey={(b) => b.ledger_id}
            />
          )}
          <HistoryList
            client={client}
            path={history(id)}
            of={of}
            generation={generation}
          />
        </>
      )}
    </HeldRecord>
  );
}
