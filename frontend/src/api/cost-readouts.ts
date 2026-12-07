// The closed wire of the cost readouts (E201 `CostReadout`): what one original
// root has cost, line by line. Cash is in its currency's major unit; an unknown
// amount, time or count is null and never counted as zero.
import { isRef, type Ref } from "../wire.generated.ts";
import {
  all,
  closed,
  count,
  flag,
  instant,
  isPage,
  nullable,
  oneOf,
  text,
  texts,
} from "./resources.ts";

const amount = (v: unknown): v is number =>
  typeof v === "number" && Number.isFinite(v);
const duration = (v: unknown): v is number => amount(v) && v >= 0;
const name = (v: unknown): v is string => text(v);

export type CostLine = {
  line_id: string;
  effect_key: string | null;
  attempt_id: string | null;
  scenario_ref: Ref | null;
  stage: string;
  cash: number | null;
  currency: string | null;
  active_seconds: number | null;
  wait_seconds: number | null;
  basis: "actual" | "scenario" | "unknown";
  receipt_ref: Ref | null;
};
const isLine = closed<CostLine>({
  line_id: name,
  effect_key: nullable(name),
  attempt_id: nullable(name),
  scenario_ref: nullable(isRef),
  stage: name,
  cash: nullable(amount),
  currency: nullable(name),
  active_seconds: nullable(duration),
  wait_seconds: nullable(duration),
  basis: oneOf(["actual", "scenario", "unknown"]),
  receipt_ref: nullable(isRef),
});
export type CostReadout = {
  basis: "actual" | "scenario" | "mixed_explicit";
  period_start: string;
  period_end: string;
  root_refs: Ref[];
  lines: CostLine[];
  known_subtotals: { currency: string; amount: number }[];
  unpriced_categories: string[];
  whole_cost_known: boolean;
  correct_useful_count: number | null;
  cost_per_correct_useful: number | null;
  allocation_policy_ref: Ref;
};
export const isCostReadout = closed<CostReadout>({
  basis: oneOf(["actual", "scenario", "mixed_explicit"]),
  period_start: instant,
  period_end: instant,
  root_refs: (v) => all(v, isRef, Infinity),
  lines: (v) => all(v, isLine, Infinity),
  known_subtotals: (v) =>
    all(
      v,
      closed<CostReadout["known_subtotals"][number]>({
        currency: name,
        amount,
      }),
      Infinity,
    ),
  unpriced_categories: texts,
  whole_cost_known: flag,
  correct_useful_count: nullable(count),
  cost_per_correct_useful: nullable(duration),
  allocation_policy_ref: isRef,
});
export const isCostPage = isPage(isCostReadout);
