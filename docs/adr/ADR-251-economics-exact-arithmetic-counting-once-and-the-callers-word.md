# ADR-251: Economics repair round 1: exact arithmetic, counting once, unknown wholes and the caller's word

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL03 (148), repair round 1, branch `eval03-fix1` from d698bfca
- **Requirement ids:** REQ-P2-ALE-0003, REQ-P2-EVAL-0003, REQ-P2-REFINE-0003, REQ-GROWTH-0002,
  REQ-GROWTH-0003, REQ-P2-ONT-0009 (engineered and fixture parts only)
- **Spec:** the EVAL03 packet (F201 `models` `attempts`/`cash`/`model`/`human`/`utility`/`reuse`,
  `money_rules`, `E201_binding/branch_rules`; G6 `operational_contract/records/CashEntry` and
  `WorkEntry`; O208 §6; §19.1), the review report (CHANGES REQUIRED: 5 MAJOR, 10 MINOR) and the
  audit report (3 HIGH, 5 MEDIUM, 5 LOW)
- **Amends:** ADR-250 §1, §3, §4, §6 and §7 where they differ (ADR-250 stays as written)

## Context

ADR-250 said the arithmetic was exact and never rounded, but `exact_decimal` rebuilt each result
with `Decimal.scaleb` and `readout_problems` summed in the 28-digit `Decimal` context, so large or
fine values were rounded and served (audit H1). A payment without a payment event was counted twice
and a readout could repeat one attempt or receipt (MAJOR-1, H3, MINOR-8). A whole cost was "known"
while required categories had no entry (MAJOR-2). `method_decision` read no runtime figure
(MAJOR-3, M1). An empty mapping counted as evidence, adoption or a verified readout, an actual
burden needed no evidence, and the seam served a self-reported count (MAJOR-4, H2, M2). Values had
no sign, type or timezone rule and two guards keyed on exact field names (M3–M5, MINOR-1, -2). Eight
of the reviewer's sixteen mutants survived (MAJOR-5).

## Decision

1. **Exact numbers.** Every sum, product and ratio is a `Fraction`; no arithmetic runs in a
   `Decimal` context. `documents.exact_decimal` builds the finite decimal digit by digit (a
   `Decimal` from its sign/digit/exponent tuple), or returns `None` when none exists. A number is
   admitted only inside the codec's bound (`engine.codec.MAX_NUMERIC_TOKEN`: last digit's place at
   least `10^-4096`, first below `10^4096`, at most 4096 digits), checked on the written exponent
   before any fraction is built (`1E-200000` is refused at once, `number_out_of_range`); a result
   outside it is refused too. `documents.exact_value` is the one reader of a library input: an
   `int` (never `bool`) or a finite `Decimal`, never a float (`<what>_not_exact`). The decoders keep
   a transport float at its exact value, because the shared transport carries no other number
   (D-SEM03A-5). **Reading (recorded):** an exact result with no finite decimal is reported null
   with its reason, never the codec's exact form: `non_terminating_decimal` for the scenario
   founder value (`ScenarioFigures.founder_value_reason`, which also names
   `founder_value_unstated` and `human_seconds_unknown`), `noncash_valuation` (now a `Valuation`
   with `value_unstated`, `hours_unknown`) and `illustrative_peak_week` (`PeakWeek.reason`);
   `cost_per_correct_useful` keeps `inexact_ratio`. A proposal whose scenario readout holds an
   exact decimal no JSON float equals is refused 422 `exact_number_unservable` at propose time,
   before anything is recorded (`ScenarioBook.propose(admit=...)`, the owner's `servable` check).
2. **Counting once.** `cash_report` refuses a repeated `entry_id` (`entry_repeated`: one invoice
   line once); paid or reconciled cash must name its payment event (`payment_event_required`); one
   payment event is one entry (a second is 409 `payment_conflict`). **Reading:** a readout line
   repeating an `attempt_id` (`attempt_repeated`) or a `receipt_ref` (`receipt_repeated`) is
   refused, not judged: F201 counts every attempt once and `C_paid` sums unique invoice lines and
   payment events, and the packet names no case of one attempt or receipt on two lines.
   `attempt_totals` refuses a parent cycle (`parent_cycle`).
3. **Unknown wholes.** A cash entry's category is one of F201 `C_all` (`cash_category`).
   `CashReport.missing_categories` lists every `C_all` category no entry covers, and `whole_known`
   is false while any is missing or an entry is estimated, unknown or disputed (a category with no
   spend is stated by a zero entry). A readout's `whole_cost_known` needs every line to be an
   actual one with its receipt (`whole_cost_unreceipted`), and an `unknown` line never carries an
   amount (`unknown_line_valued`).
4. **Runtime in method decisions.** `method_decision` requires every O208 §6 runtime dimension
   (precision, recall, useful coverage, retrieval/group behaviour, inference/index/compute/storage
   cost, uncertainty, scale) and every lifecycle dimension to be `actual`, else `inconclusive`
   naming each. The compared total is the seven lifecycle figures plus the runtime compute cost, in
   one unit and currency; the other runtime figures are reported beside it. A tie is
   `not_supported`; a negative figure is refused (`negative_figure`).
5. **The caller's word.** Every evidence, adoption and readout reference (`Figure.evidence_refs`,
   `BurdenFigure.evidence_refs`, `GrowthCaps.adoption_ref`, `reuse_claim(adopted_conditions_ref)`,
   `UsefulDenominator.readout_ref`) is decoded as a full E201 `Ref` (`require_ref`;
   `<what>_ref_invalid`; an empty mapping is refused). An actual `BurdenFigure` needs evidence.
   `ReuseStep.source_id` names the onboarded source or slice and steps are distinct
   (`step_source_repeated`). On the `ActualCostReadouts` seam, a readout naming a correct-useful
   count or a cost per correct useful result is withheld 503 `denominator_unverified` until a
   verified-count producer exists (D-EVAL03-2); with §3, a self-reported actual readout is never
   served as complete.
6. **Values.** Costs, exposures, outflows, prices, fees, weights, caps and denominators are
   non-negative (`negative_<what>`, `useful_count`); `ModelPrice.token_unit` is an `int` of at
   least 1; every instant carries a timezone (`instant_naive`) and paid months are UTC months.
   `ModelCost.subtotals` are per price basis, then per currency (`per_attempt_basis`), so a
   scenario price never adds to an actual one. `ConversionPolicy` needs a positive rate and an
   aware `as_of`; `convert_subtotals(..., at=)` uses, per pair, the latest policy effective at
   `at` (history allowed; two at one instant are `conversion_ambiguous`). An unresolved attempt
   reserves its maximum admitted exposure until reconciled even with a known partial cost (spent
   includes the partial cost, `spent_complete` is false while any attempt is unresolved, and the
   maximum may not be below the partial cost, `exposure_below_cost`). **Reading:** the retry and
   alternative guards read what a volume counts (`documents.volume_role`): a unit or dimension
   naming attempts is an all-attempt volume, so any retry multiplier other than 1 is
   `retries_counted_twice`; two prices of one stage over volumes of one role are
   `alternative_rates_in_one_scenario`. A scenario name whose readout `line_id` would exceed the
   E201 short text is `line_id_too_long`.
7. **The 503s say what happened.** A seam that raises is 503 `cost_readout_unavailable`; each owner
   503 (`cost_readout_inconsistent`, `denominator_unverified`, `cost_readout_unavailable`,
   `exact_number_unservable`) carries its own fixed detail through the shared Problem path
   (`CommandRefusal(detail=...)`), never the "not connected" copy of an unconnected owner.
8. **Tested guards.** The audit's probes and the review's mutants M06–M12 and M16 are regression
   tests; a refusal-code table reaches each previously unnamed code.

Existing assertions changed in shape, intent kept (flagged to the coordinator):
`test_model_cost_counts_cached_input_once_at_its_own_price` (subtotals per basis);
`test_ec04_one_payment_once_with_views_that_never_add` (the repeated copy is now refused
`entry_repeated` instead of silently counted once; the single payment still gives 100/40/60/100);
`test_currencies_add_only_through_an_explicit_dated_policy` (`at=`);
`test_people_are_counted_once_and_agents_apart` (`Valuation.value`); the growth and reuse helpers
pass evidence and a source id.

## Consequences

- Readings for operator ratification are appended to D-EVAL03-6: §1 (null with a reason, not the
  codec's exact form), §2 (refuse a repeated attempt or receipt), §3 (the whole `C_all` set is
  required), §4 (which runtime figure joins the total), §6 (the volume role).
- New owned rows: D-EVAL03-7 (per-view hour allocation), D-EVAL03-8 (the F201 instruments with no
  arithmetic and the G6 `/control_demand` fixture), D-EVAL03-9 (REQ-P2-ALE-0003's readiness leg).
- The packet's 0.02 and 0.2 branches still cannot be proposed over HTTP (F-056, D-SEM03A-5).

## Alternatives considered

- Keep deduplicating an identical repeated cash entry: refused; an identical copy is
  indistinguishable from a real second payment of the same amount, so it is refused, not guessed.
- Return a `Fraction` or the codec's exact form for a non-terminating result: refused for now; no
  E201 field carries it and the reason keeps the value from looking like "not stated".
- Default every unknown runtime figure to the lifecycle comparison alone: refused (O208 §6).

## Revisit trigger

A codec-backed exact response encoder (F-056), a verified-count producer (D-EVAL03-2), a producer
of per-view work allocation (D-EVAL03-7), or the operator's ruling on the readings (D-EVAL03-6).
