// The words of a root's recorded overspend and of an attempt's reported result.
// A reconciliation lookup on a used-up root is charged past the limit and
// recorded, never refused (operator decision B70, ADR-128 §2): the served
// ledger's spent and reserved then pass its approved counts, and this states
// by how much. An attempt's result is a result only once the job's operation
// lists it; a held attempt's report is a stopped holder's word (B57).
import {
  BUDGET_DIMENSIONS,
  type Attempt,
  type BudgetLedger,
  type Dimension,
} from "../workbench-client.ts";

/** Each counted dimension whose spent and reserved pass its approved count, and by how much. */
export function pastLimit(ledger: BudgetLedger): [Dimension, number][] {
  const limits = ledger.approved_limits;
  return BUDGET_DIMENSIONS.flatMap((d): [Dimension, number][] => {
    const over = ledger.spent[d] + ledger.reserved[d] - limits[d];
    return over > 0 ? [[d, over]] : [];
  });
}

/** The overspend in words; ``null`` when the root is within every approved limit. */
export function overspendWords(ledger: BudgetLedger): string | null {
  const over = pastLimit(ledger);
  if (!over.length) return null;
  const amounts = over.map(([d, n]) => `${n} ${d.replaceAll("_", " ")}`);
  return `Overspent: past its approved limits by ${amounts.join(", ")} (reconciliation lookups charged past the limit; recorded, never refused).`;
}

/** An attempt's result: its own reference only when the job's operation lists it. */
export function attemptResult(
  attempt: Attempt,
  confirmed: ReadonlySet<string>,
): string {
  const reported = attempt.result_ref;
  if (reported === null) return "none";
  if (confirmed.has(reported)) return reported;
  return `not a result: reported ${reported}, unconfirmed`;
}
