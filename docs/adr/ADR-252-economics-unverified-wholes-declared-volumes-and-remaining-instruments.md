# ADR-252: Economics repair round 2: unverified wholes, declared volumes, unresolved references and the remaining instruments

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL03 (148), repair round 2, branch `eval03-fix2` from 3aab6082
- **Requirement ids:** REQ-P2-ALE-0003, REQ-P2-EVAL-0003, REQ-P2-REFINE-0003, REQ-GROWTH-0002,
  REQ-GROWTH-0003, REQ-P2-ONT-0009 (engineered and fixture parts only)
- **Spec:** the EVAL03 packet (F201 `models` 0 to 12 and `scenario_unit_mapping`; G6
  `operational_contract/records/CashEntry` and `/control_demand`; O208 §6; §19.1), and the focused
  re-review of 3aab6082 (CHANGES REQUIRED: 2 MAJOR, 7 MINOR)
- **Amends:** ADR-251 §2, §3, §5, §6 and its last-but-one Consequence where they differ (ADR-250 and
  ADR-251 stay as written)

## Context

ADR-251 §5 said that "a self-reported actual readout is never served as complete". That was wrong. A
seam readout of one line whose receipt named nothing, or of no lines at all, was served complete when
it claimed `whole_cost_known`, and `whole_cost` took its exclusions from the caller. The volume
guard read names and units by substring: it refused disjoint charges of one stage (input, cached and
output tokens), it multiplied the packet's own legacy all-attempt volume `semantic_tasks_month`, and
it claimed a structural check it could not make.

## Decision

1. **An unknown whole is never served or computed as known.** On the `ActualCostReadouts` seam a
   readout with `whole_cost_known: true` is withheld 503 `whole_cost_unverified` until a producer
   verifies wholes (D-EVAL03-2). This corrects ADR-251 §5: from this ADR on, no actual readout is
   served as complete. A known whole with no lines breaks a rule outright (`whole_cost_unlined`).
   `whole_cost(entries)` and `cost_per_correct_useful(entries, useful)` take the cash entries and
   derive their exclusions from `cash_report` (`missing_categories` and the new
   `unknown_categories`). A category is covered by paid or reconciled outflow only. A commitment
   above zero, an inflow, or refunds beyond what was paid do not cover it. **Reading:** a true zero is
   a committed outflow of exactly zero with nothing else committed, paid or refunded in that
   category, or a paid event of zero.
2. **The volume guards know the packet's names and nothing more.** The all-attempt volume is
   `attempted_task` or legacy `semantic_tasks_month` (F201 `scenario_unit_mapping`), and no
   multiplier other than 1 is accepted beside either. Two prices of one stage are alternatives only when
   both are per attempt (a named volume, or the unit `attempt`) or on the same dimension. Disjoint
   charges (tokens by kind, storage by kind, review hours) are accepted side by side. **What any
   other volume counts is the caller's declaration.** No structural check can verify it: an
   all-attempt volume under another name with a multiplier still gives 12 x 0.2 x 1.2 = 2.88, and
   two alternatives on differently named volumes still add. A test pins that this is not detected.
   ADR-251 §6's claim of a structural guard is withdrawn.
3. **A decoded reference is not a resolved one.** `require_ref` checks an E201 `Ref`'s shape. It
   does not look the reference up, so it may name nothing. Every outcome that rests on one carries
   `qualification` = `evidence_references_decoded_not_resolved` in its result:
   `within_caps`/`exceeds_caps`, `supported`/`not_supported`, `demonstrated_reuse`/
   `portability_only`, `promote`, a cost per correct useful result, a yield and a recall. The
   resolver is owed (D-EVAL03-4, D-EVAL03-5).
4. **What the seam and the cash book accept.**
   - One payment may settle several invoice lines and one line may take several payments: the key is
     line plus payment event. The same line under the same event is `entry_repeated`, and so is a line
     listed both with and without an event. One event whose lines disagree on direction, currency or
     paid instant is 409 `payment_conflict`.
   - A finished attempt of unknown cost keeps its receipt on its `unknown` line, which is what
     `engine.workbench.jobs.cost_readouts` emits. A line that names a scenario never has a receipt.
   - Seam floats are read as the decimals their shortest form states (`stated_decimals`), the job
     owner's own convention, and served as they were written: 0.1 + 0.2 is exactly 0.3 with no rounding.
   - One receipt is its schema, kind and id, so a versioned and an unversioned spelling, or two
     versions, are the same receipt (`receipt_repeated`).
   - `reuse_delta` returns `ReuseDelta` naming its unknown terms. `ModelCost.reasons` says why each
     null attempt is null, and a cost with no finite decimal is null with `non_terminating_decimal`
     while it still joins the exact subtotal.
5. **The remaining instruments**, each the packet's equation over the caller's inputs.
   - `correction_work`, `deletion_work` and `backfill_work` (with `B_peak`) are in
     `repair_burden`; `opportunity_yield`, `discovery_recall`, `latency_total`,
     `latency_quantile`, `query_work` and `storage_byte_months` are in `workload`;
     `control_demand` is the G6 fixture; `expected_recovery_work` completes
     `false_positive_propagation` in `growth`.
   - They return a `Quantity`: the exact value, or null with its reason and the unknown inputs named.
     They are not measurements, prices or caps.
   - No latency quantile is derived from anything but outcomes. **Reading:** the quantile is nearest
     rank over every assigned attempt. It is null when there are no observations
     (`no_observations`), when its rank falls among failures (`quantile_never_delivered`), or when an
     unfinished or unknown attempt could change it (`quantile_unidentified`).
   - The G6 fixture gives 1,582 transitions, 45,000 gates, 4,174 class A and 93,344 class B requests.
     Its retained storage is exactly 28 + 0.000022 + 7/300000 GB-month, which no decimal equals: the
     value is null, the fraction is kept, and the packet's `28.00004533333333333333333333` is that
     fraction rounded to 28 digits. The test compares it there.

Existing assertions changed (flagged to the coordinator):

- `test_a_self_reported_count_is_never_served` (now `…_count_or_whole_…`) pinned that a claimed whole
  was served 200 "available"; it is now 503. This reverses the old expectation, as the re-review
  required.
- `test_the_retry_guard_reads_what_a_volume_counts_not_its_name` and
  `test_two_prices_of_one_stage_on_volumes_of_one_role_are_alternatives` are removed: they pinned the
  substring guard. `test_volume_declarations.py` replaces them. The dimension `attempted_tasks`, the
  units `attempts` and `run`, and other spellings with a multiplier are now accepted as declared.
- EC04's conflict is now two paid instants of one event; a second line of one payment is valid.
- EC03, EC05, the denominator and the currency tests go through cash entries. The "negative
  `whole_cost` input" assertion is gone with that input. `reuse_delta` assertions read `.value`.

## Consequences

- D-EVAL03-8 is closed: every instrument it names exists. The actual inputs stay D-EVAL03-4/-5.
- F201 `utility`'s `net_useful` has no instrument, because its loss weights must be adopted and none
  are. It is named in the D-EVAL03-4 note.
- An attempt billed in two currencies, or by two providers, cannot be expressed on one line. It is an
  operator reading in D-EVAL03-6, with the readings of §1, §2, §4 and §5.
- No production caller uses the new instruments yet (D-EVAL03-5).

## Alternatives considered

- Refuse every volume name the packet does not list: refused; F201 leaves dimensions open and
  disjoint charges need their own.
- Let the seam declare its wholes verified: refused; that is again the producer's own word.
- Round the G6 total to the literal's 28 digits: refused; the result would look exact.

## Revisit trigger

A producer that verifies wholes and counts (D-EVAL03-2), a reference resolver (D-EVAL03-4, -5), or the
operator's ruling on the readings (D-EVAL03-6).
