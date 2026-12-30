# ADR-253: Economics repair round 3: one semantic rate, omitted inputs and disclosed exclusions

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL03 (148), repair round 3, branch `eval03-fix3` from 67473670
- **Requirement ids:** REQ-P2-ALE-0003, REQ-P2-EVAL-0003, REQ-P2-REFINE-0003, REQ-GROWTH-0002,
  REQ-GROWTH-0003, REQ-P2-ONT-0009 (engineered and fixture parts only)
- **Spec:** the EVAL03 packet (F201 `scenario_unit_mapping`, `models` 2, 5, 6, 11 and 12; §19.1), and
  the second focused re-review of 67473670 (READY WITH MINORS: 6 MINOR)
- **Amends:** ADR-252 §2, §4 and §5 where they differ (ADR-250 to ADR-252 stay as written)

## Context

The re-review found no path that turns a stated unknown into a known total. It found one clause of the
unit mapping not enforced, inputs whose omission nothing asked about, exclusions the readout seam
did not check or carry, one null without its reason, and three mutants no test killed.

## Decision

1. **One semantic rate beside the packet's all-attempt volume.** When `attempted_task` or
   `semantic_tasks_month` carries a rate of the stage `semantic`, a second `semantic` rate on any
   volume is 422 `alternative_rates_in_one_scenario`, in either order and priced or not. F201 says
   "One matching volume joins exactly one semantic rate per scenario". The sums 808 and 880 that were
   accepted are now refused. Nothing else changes: token charges without a semantic rate on that
   volume, storage kinds, review kinds and other stages on that volume are accepted. **Reading:** F201
   `model` also prices tokens, tool calls and browser seconds per task. A body states either a price
   per attempt on the packet's volume or those charges on their own volumes, never both, so a fee per
   attempt on top of token prices cannot be stated with the packet's names (D-EVAL03-6).
2. **An omitted input is not none.**
   - `latency_quantile(outcomes, q, assigned=...)` takes the number of assigned attempts. It is null
     with `assigned_unknown` when the count is `None` and with `assigned_outcomes_missing` when fewer
     outcomes are given. More outcomes than assigned attempts are refused
     (`outcomes_exceed_assigned`).
   - `correction_work` with no steps leaves the critical propagation unknown and names `steps`.
     **Reading:** the caller states that there is no work by giving all four work counts as empty;
     only then is it 0 s.
3. **The seam's exclusions are checked and carried** (§19.1: "a numerical subtotal must disclose
   exclusions").
   - A line of unknown cost, whatever its basis, must have its stage in `unpriced_categories`
     (`unpriced_category_unlisted`).
   - An `actual` amount without a receipt is not a known cost. It stays on its line, it is in no
     subtotal (`subtotal_disagrees` otherwise) and its stage must be listed. The job owner always
     gives a paid amount its receipt.
   - `ActualCostReadouts.readout` returns a document and the omissions beside it, the shape the job
     owner's `cost_readouts.readout` already has. `cost_lines_restricted` is served in the readout's
     `state.omissions`. Any other omission beside a document is 503 `cost_readout_inconsistent`, never
     dropped. No document with an omission means the producer withheld the root: 503
     `cost_readout_withheld`, not 404.
   - The rules on a claimed whole are judged before the subtotals, so their refusal codes stay.
4. **`expected_recovery_work(items, unit=...)`** returns a `Quantity` in the caller's unit. Unknown
   factors are named by position (`1:repair_cost`), and an unknown probability is now admitted as
   unknown. An empty sequence is the caller's statement that there is no assertion.
5. **Tests for the surviving mutants:** a yield of exactly 1, one copy ID under two deletion layers,
   and PostgreSQL head copies that differ from the object-store copies. The per-attempt unit rule of
   ADR-252 §2 has its own test, because §1 now refuses its former case first.

Existing assertions changed (flagged to the coordinator); no expected value changed:

- The latency tests state the assigned count through a helper that gives it as the number of outcomes.
- `test_expected_recovery_work_…` reads `.value`; the bare `None` is now a null with its named input.
- `test_a_receipt_stays_on_an_actual_or_unscoped_unknown_line` lists the unknown line's category.
- The seam fixture returns its document with a set of omissions.

## Consequences

- `net_useful` has its own row, D-EVAL03-10, owned by REC.1: no open ticket's packet contains it.
- Connecting the job owner's readouts (D-EVAL03-2) needs a lookup by readout id, and no longer
  loses its omissions.
- What a list leaves out is still the caller's word wherever no count is asked for: dependency edges,
  causal steps, assertions, cash entries, the sources of a frame.

## Alternatives considered

- Count the missing attempts as `unknown` outcomes: refused; that would name outcomes nobody gave, and a
  null that says how many are missing is plainer.
- Refuse a readout holding an unreceipted amount: refused; the line is informative once it is outside the
  subtotal and disclosed.
- Refuse any two semantic rates: refused; it would refuse F201's own token prices.

## Revisit trigger

The operator's ruling on the readings (D-EVAL03-6), adopted loss weights (D-EVAL03-10), or a
connected producer of actual readouts (D-EVAL03-2).
