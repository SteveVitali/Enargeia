# ADR-250: All-in accounting, scenario branches and lifecycle/reuse decisions: one arithmetic owner

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL03 (148), branch `eval03-work` from aa225a6e
- **Requirement ids:** REQ-GROWTH-0002, REQ-GROWTH-0003, REQ-P2-ALE-0003, REQ-P2-ONT-0009,
  REQ-P2-EVAL-0003, REQ-P2-REFINE-0003 (engineered and fixture parts only; see the run ledger)
- **Spec:** the EVAL03 packet: prose §19 (economics), §18.7, 11_evaluation_proof §5/§8, the
  grouped corrections F201-R3, 17_adoption_refinement §6; E201 `EconomicScenario`,
  `CostReadout`, `Wire_e201_economicscenario_inspect`, `Wire_e201_cost_inspect`; the F201
  `E201_binding` (six static profiles v2, expected readouts, unit and retry counterexamples), the
  accounting cases EC01–EC05 and `growth_error_sensitivity`; G6 `P01_contract.json /expansion`
- **Extends:** ADR-106/125/126 (the kernel stays the only spend record), ADR-104 (the shared
  command protocol), ADR-246 (evaluation readouts are not cost readouts)

## Context

The packet asks for one owner of whole-cost arithmetic: attempts, effects and payments kept
apart; unknowns kept null; scenario prices as separate branches that never add; growth decisions
under adopted caps only; shared-versus-specialized and reuse decisions over complete lifecycle
cost. Splitting a cost category or a growth leg risks double charges and inconsistent unknown
denominators. Three operations are this owner's: `e201_economicscenario_propose`,
`e201_economicscenario_inspect` and `e201_cost_inspect`. No price, rate, conversion, hours,
valuation, budget, cap or scenario value may be invented or defaulted.

## Decision

1. **One library, `engine.economics`** (layer `economics -> codec`; Django-free, in process, no
   writer, no grant). Modules: `vocabulary`, `documents` (closed E201 decoders and owner rules),
   `scenarios` (branch readouts, `ScenarioBook`), `accounting`, `growth`, `lifecycle`. It never
   reserves, charges or authorizes spending: `engine.execution` stays the only spend record, and
   nothing here writes to it. Arithmetic is exact (`Decimal`/`Fraction`); a binary float is read
   at its exact value, never through `repr`, and never rounded.
2. **Scenario branches.** One `EconomicScenario` version is one branch. Two rates for one
   `(stage, denominator_dimension)` in one body are 422 `alternative_rates_in_one_scenario`
   (alternatives are separate versions or names, F201-R3). With an `attempted_task` volume the
   `retry_multiplier` must be 1 (`retries_counted_twice`), and `storage` is never multiplied.
   A rate with basis `unknown` carries no value, a `quoted`/`observed` price needs its
   `price_observed_at`, an `assumed` one has none. The scenario readout's lines are all
   `scenario`/`unknown` with the scenario's exact ref, its `period_start` is the admission
   instant and `period_end` start + `period_days`. Its `unpriced_categories` list every packet
   category the scenario does not price (the eleven of the F201 oracle, in its order;
   `all_other_stages` drops only when all 13 stages are priced), so `whole_cost_known` is false
   for every F201 branch. `branch_table` sets branches side by side with no total.
3. **Readout rules** (`readout_problems`, applied to every readout this owner serves):
   scenario lines never sit in an actual readout or the reverse; a receipt is only on an actual
   line; lines of two scenario refs in one readout are `alternatives_not_additive`; known
   subtotals are per currency and must equal the lines; `whole_cost_known` needs no unknown line
   and no unpriced category; `cost_per_correct_useful` is set only with a known whole, one
   currency and a positive count, and must equal the exact ratio.
4. **Actual accounting.** `attempt_totals` keeps attempts and logical effects apart (EC01: 2
   attempts, 1 effect); an unsettled or outcome-unknown attempt keeps its reserved exposure
   (unknown when its bound is). `cash_report` counts a payment event once (a different body
   under the same event id is 409 `payment_conflict`) and serves source/product/company
   allocations as views that never add to the whole. `convert_subtotals` needs a dated
   caller-supplied conversion per currency (none is defaulted). `work_hours` counts each physical
   person once over the union of their intervals (open intervals: unknown); paid labour cash is
   separate from measured hours; `noncash_valuation` (founder value) is never added to cash.
   `cost_per_correct_useful` is null with its reason unless the denominator is an independent,
   readout-cited count (a self-reported count is `denominator_unverified`), non-zero (EC05
   `zero_denominator`) and the whole is known (EC03 `whole_cost_unknown`).
5. **Growth.** `wrong_assertion_sensitivity` reproduces 1825000/18250/1825 as sensitivities, never
   measured rates or tolerances; `illustrative_peak_week` keeps `measured_p95` null (EC02).
   `growth_readiness` is never ready without adopted caps (`caps_unadopted`), a measured figure
   for every burden (`propagation_exposure`, `recovery_work`, `deletion_work`, `backfill_peak`,
   `peak_human_hours`; dependence/fan-out enters through `expected_dependency_exposure`) and an
   adopted cap of the same unit for each.
6. **Lifecycle and reuse.** A `Figure` with basis `actual` needs evidence refs. `method_decision`
   compares shared and specialized alternatives on runtime and complete lifecycle dimensions in
   the same units; a lower-lifecycle-cost claim is `supported` only on actual figures for every
   dimension, else `inconclusive`/`not_supported`, and reused shared machinery is recorded apart
   from the empirical policy choice. `reuse_orders` keeps first/second/third results by platform
   family and by semantic domain; `reuse_claim` is `demonstrated_reuse` only against adopted
   conditions, actual evidence and first-product non-degradation, else `portability_only` or
   `unclaimed`. `expansion_increment` (REQ-GROWTH-0002's nine fields) turns a requested promote
   without actual evidence into `revisit` with the owed field named.
7. **Owner** `engine.workbench.economics` (purpose `cost accounting`): the propose handler via
   `with_handler` (collection `If-Match`; the owner's head check is the body's
   `expected_previous`: 412 stale, 404 absent, 409 renamed or name taken); scenario names are
   unique per tenant and realm and a version never renames; ids are opaque (`scenario-…`,
   `cost-readout-…`). Reads are tenant-scoped; a tenantless grant is 403
   `platform_scope_required`. An actual readout comes only through the `ActualCostReadouts`
   seam and is served only if it decodes as an `actual` readout under every rule of §3, else 503
   (never repaired). The allocation policy ref is supplied at construction (no producer,
   D-OPS02-13). `Runtime.economics` is `None` in the shipped runtime: every route is a typed 503.
8. **No panel, no grant, in process.** The shell bundle has no headroom (F-054): the HTTP leg is
   proven directly and the mounted leg is deferred. No runtime grant (F-018). The store is in
   process (D-EVAL03-1).

## Consequences

- Readings for operator ratification (D-EVAL03-6): the always-listed unpriced categories, the
  storage exception to the retry multiplier, the admission instant as a scenario readout's
  period start, name uniqueness with rename refusal.
- Actual root readouts (`engine.workbench.jobs.cost_readouts`, `c201_ui16_4`) stay the job
  owner's; connecting them to `e201_cost_inspect` is D-EVAL03-2.
- Real buyer, founder-burden, expansion and reuse evidence stays at G-GENERALIZE/G-COMMERCIAL
  (D-EVAL03-4); every outcome here is fixture-verified only.

## Alternatives considered

- One readout totalling the low/mid/high branches, or a branch row inside one scenario: refused,
  F201-R3 (alternatives never add).
- Extending the job owner's `cost_readouts` with scenario lines: refused; actual and scenario lines
  never share a readout, and the job owner keeps its root readouts.
- A mounted panel: refused for now; the shell bundle has no headroom (F-054).
- Defaulting a missing rate, conversion, cap or denominator to zero or one: refused; every unknown
  stays null with its reason.

## Revisit trigger

An installed durable home (D-EVAL03-1), a `MetricReadout` or allocation-policy producer
(D-EVAL03-2, D-OPS02-13), an F-054 bundle decision (D-EVAL03-3), adopted growth caps or reuse
conditions (D-EVAL03-4, -5), or the operator's ruling on the readings (D-EVAL03-6).
