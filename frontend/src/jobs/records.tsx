// The records the job and budget views share: a root budget, its approved
// limits, a history and the resources a record names.
import {
  BUDGET_DIMENSIONS,
  isJobHistoryPage,
  type BudgetLedger,
  type CommandClient,
  type HistoryEntry,
  type Limits,
  type Link,
} from "../workbench-client.ts";
import type { Column } from "../workbench-inspection.ts";
import { overspendWords, pastLimit } from "./budget-words.ts";
import { Facts, refList, refWords, words } from "./facts.tsx";
import { RecordList } from "./record-list.tsx";

/** The members of a G4 ``Limits`` beyond its counted dimensions. */
export function LimitFacts({ limits }: { limits: Limits }) {
  return (
    <Facts
      rows={[
        ["Wall seconds", limits.wall_seconds],
        [
          "Cash limit",
          limits.cash_minor_units === null
            ? "no paid use authorized"
            : `${limits.cash_minor_units} minor units ${limits.cash_currency ?? ""}`,
        ],
        ["Adoption evidence", limits.adoption_ref],
        ["Limits expire", limits.expires_at, "limits-expire"],
      ]}
    />
  );
}

export function BudgetTable({ ledger }: { ledger: BudgetLedger }) {
  const limits = ledger.approved_limits;
  const over = new Map(pastLimit(ledger));
  const overspent = overspendWords(ledger);
  return (
    <div className="scroll" role="region" aria-label="Root budget" tabIndex={0}>
      <table>
        <caption>
          Original root {ledger.ledger_id} (root job {ledger.root_job_id}):
          spent and reserved never reset; increases are not available here
        </caption>
        <thead>
          <tr>
            <th scope="col">Dimension</th>
            <th scope="col">Approved</th>
            <th scope="col">Spent</th>
            <th scope="col">Reserved</th>
            <th scope="col">Past the limit</th>
          </tr>
        </thead>
        <tbody>
          {BUDGET_DIMENSIONS.map((d) => (
            <tr key={d} data-dimension={d}>
              <th scope="row">{words(d)}</th>
              <td>{limits[d]}</td>
              <td data-field="spent">{ledger.spent[d]}</td>
              <td data-field="reserved">{ledger.reserved[d]}</td>
              <td data-field="past-limit">{over.get(d) ?? "none"}</td>
            </tr>
          ))}
          <tr data-dimension="cash_minor_units">
            <th scope="row">cash (minor units)</th>
            <td>
              {limits.cash_minor_units === null
                ? "no paid use authorized"
                : `${limits.cash_minor_units} ${limits.cash_currency ?? ""}`}
            </td>
            <td>{ledger.spent.cash_minor_units ?? "unknown"}</td>
            <td>{ledger.reserved.cash_minor_units ?? "unknown"}</td>
            <td>never passed</td>
          </tr>
        </tbody>
      </table>
      {overspent ? <p data-field="overspent">{overspent}</p> : null}
      <p data-field="certainty">
        Effect certainty: {ledger.effect_certainty}
        {ledger.unknown_reservations.length
          ? ` — unresolved reservations kept whole: ${ledger.unknown_reservations.join(", ")}`
          : ""}
      </p>
      <LimitFacts limits={limits} />
      <p>
        Last updated{" "}
        <time dateTime={ledger.last_updated_at}>{ledger.last_updated_at}</time>;
        authority to increase: {String(ledger.authority_to_increase)}
      </p>
    </div>
  );
}

const historyColumns: readonly Column<HistoryEntry>[] = [
  { key: "sequence", header: "Sequence", cell: (h) => h.sequence },
  {
    key: "at",
    header: "At",
    cell: (h) => <time dateTime={h.at}>{h.at}</time>,
  },
  { key: "actor", header: "Actor", cell: (h) => h.actor_display },
  { key: "action", header: "Action", cell: (h) => h.action },
  { key: "operation", header: "Operation", cell: (h) => h.operation_id },
  { key: "before", header: "Before", cell: (h) => refWords(h.before_ref) },
  { key: "after", header: "After", cell: (h) => refWords(h.after_ref) },
  {
    key: "evidence",
    header: "Evidence",
    cell: (h) => refList(h.evidence_refs),
  },
  {
    key: "owed",
    header: "Outstanding obligations",
    cell: (h) => refList(h.outstanding_obligation_refs),
  },
];

export function HistoryList({
  client,
  path,
  of,
  generation,
}: {
  client: CommandClient;
  path: string;
  of: string;
  generation: number;
}) {
  return (
    <RecordList
      client={client}
      path={path}
      accepts={isJobHistoryPage}
      generation={generation}
      title={"History of " + of}
      frame={"the history of " + of}
      columns={() => historyColumns}
      rowKey={(h) => String(h.sequence)}
      filterLabel="evidence or document ID"
    />
  );
}

/** What a record depends on or belongs to; a job or root opens in its view. */
export function Dependencies({
  links,
  onJob,
  onBudget,
}: {
  links: readonly Link[];
  onJob: (id: string) => void;
  onBudget: (id: string) => void;
}) {
  return (
    <ul aria-label="Dependencies">
      {links.map((link) => {
        const open =
          link.operation_id === "arch_c11_2"
            ? onJob
            : link.operation_id === "arch_c12_2"
              ? onBudget
              : undefined;
        const name = `${words(link.rel)}: ${link.resource_id}`;
        return (
          <li key={link.rel} data-rel={link.rel}>
            {open ? (
              <button type="button" onClick={() => open(link.resource_id)}>
                Open {name}
              </button>
            ) : (
              `${name} (shown here, ${link.operation_id})`
            )}
          </li>
        );
      })}
    </ul>
  );
}
