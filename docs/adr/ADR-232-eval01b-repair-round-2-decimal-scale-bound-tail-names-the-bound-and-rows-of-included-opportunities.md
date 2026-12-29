# ADR-232: EVAL01B repair round 2: decimal scale bound, tail names the bound, rows of included opportunities

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01B (143), branch `eval01b-fix2` from 57617184 (repair round 1 merged)
- **Requirement ids:** none (contributor only)
- **Spec:** the EVAL01B packet; E201 `StudyProtocolV1`, `x-study-protocol` (guard_order); prose.md
  (11_evaluation_proof §3); the focused re-review of PR #88 at 57617184 (READY WITH MINORS, MINOR-1..4)
- **Amends:** ADR-231 §3 (the tail rule), §4 (kept numbers) and §6 (the work bound). ADR-231 stays as
  written; where they differ, this ADR wins.

## Context

The re-review found that exponent-form decimals dodge the exact-power work bound, that the meaning of an
exact-binomial interval's `tail` was unstated (and, under the code's meaning, the packet's headline case
had to be written the other way round), that reading (f) did not name the packet sentence it departs from,
and that two promised behaviours were unpinned (its mutants C and F survived).

## Decision

1. **The decimal scale bound (MINOR-1).**
   - The decoder refuses a decimal whose last written digit lies below 10^-1074
     (`study_documents.DECIMAL_FINEST_PLACE`) or whose first digit lies above 10^308
     (`DECIMAL_LARGEST_PLACE`): 422 `number_exponent_out_of_range` at its pointer. Only the written
     exponent and digit count are read (`as_tuple`, `adjusted`), so the check builds no fraction. It is
     judged in `_number`, right after the codec's token bound, for every decimal field: the rates, `pi`,
     the weights, every alpha, the confidence level, the target and achieved power, the type I error and
     the meaningful difference. Integers are unchanged: their cost is linear in their token, which the
     codec already bounds.
   - Why these bounds: every decimal the packet admits is a probability (at most 1), a weight (an inverse
     probability) or a difference of two rates. The one transport carries each as a binary64
     (D-SEM03A-5). The exact expansion of every finite binary64 has its last digit at 10^-1074 or coarser
     and its first at 10^308 or finer, so every value the packet's ranges need and the transport can carry
     is admitted. Pinned: the smallest subnormal and the largest finite binary64 are kept exactly;
     `1E-1075`, `0E-1075` and `1E+309` are refused.
   - Pinned under `tests.support.deadlines.time_limit(0.1)`: `1E-10000000`, `1E+10000000`, `1E-999999999`
     and `-7E-999999999`, for a rate (`/power/0/null_rate`) and for `pi`. Every decimal field refuses
     `1E-999999999` within the same limit. Before the bound, `1E-10000000` took 8.6 s, and `1E-999999999`
     was still running after 30 s (the re-reviewer estimates hours).
   - **Correction to ADR-231 §6.** "It is judged first in `method_problems`, so before any other rule, any
     recomputation …" did not hold: the measure itself built a `Fraction` of every rate, and that cost
     grew with the decimal's exponent before the total could be judged. With the scale bound, each such
     fraction has a denominator of at most 10^1074 (about 3,600 bits), so the total is now judged before
     any costly work. The pointer names the plan that crosses the total; this is now pinned too.
   - **Correction to ADR-231 §4.** "An integer always has a short canonical form" is inaccurate. The
     decoder's integer fields accept a Python `int` beyond 4,300 digits, which the one validator refuses
     as non-JSON. This predates the repair, is library-only and is not changed here (re-review nit).
2. **`tail` names the bound reported (MINOR-2).**
   - An exact-binomial interval's `tail` names the one-sided confidence bound it reports: `upper` is an
     upper bound, `lower` a lower bound. This is the meaning the packet's prose uses: "use one-sided exact
     binomial bounds. With zero errors, upper bound is 1−alpha^(1/n)", and "error upper bound≤1% and
     useful-yield lower bound≥80%" (prose 11 §3).
   - So the interval of a power plan's estimand has the tail opposite the plan's rejection region. A lower
     region (few events reject a high null, as for an error rate) is decided by an `upper` bound. An upper
     region (many events reject a low null, as for a useful yield) is decided by a `lower` bound. The
     refusal is still `binomial_tail_not_power_direction`.
   - The packet's headline case, an error-rate upper bound over a lower region, is now written
     `tail: upper` and pinned as `proposed`, with `tail: lower` refused.
   - This reverses ADR-231 §3's pairing ("`upper` for an upper region"). Existing assertions changed,
     with the same intent (the tail that does not decide the power plan's test is refused):
     - `tests/support/evaluation_design.binomial_protocol`: the interval's `tail` is now `lower`. Its
       power plan is an upper region (reject on 2 of 2). No number, digest or other value changed.
     - `test_a_binomial_interval_is_one_sided_and_reports_its_regions_bound` (renamed): the refused
       mismatch is now `upper`.
     - `test_an_error_rate_upper_bound_decides_a_lower_region` replaces
       `test_a_lower_power_region_takes_a_lower_interval`, with the pairing reversed.
   - EVAL02A computes the reported bound on the named side (D-EVAL01B-3 note (n)).
3. **Reading (f) and the guard_order sentence (MINOR-3).**
   - Reading (f) departs from this guard_order text: "every frame opportunity has exactly one
     role/sampling/exposure row; no duplicate or unaccounted IDs". A protocol's rows are exactly its frozen
     frame's included opportunities. An opportunity the frozen eligibility excluded is refused as a row
     (`opportunity_excluded_by_frame`), and it is accounted for by the frozen frame the protocol binds
     exactly: its disposition, its reasons and the denominator's excluded count.
   - **The middle option is not adopted.** That option would list an excluded opportunity that has a split
     assignment and filter it out of every estimand. It is not the more faithful reading, for these
     reasons:
     - It does not restore the literal rule. A row must carry a `stratum_id` and a `physical_partition`
       equal to its split assignment. So an excluded opportunity that is unassigned, or outside every
       strata cell, still could not have a row. The rule would split excluded opportunities into three
       classes, decided by incidental facts about units that are not in the population.
     - Its row would carry an authored role, `pi`, weight and exposure for a unit outside the target
       population. Nothing could validate those values or read them.
     - It creates a second row set. Every estimand, power `n`, weight check, group count, carried-group
       check, untouched-exposure blocker, and EVAL02A's run and readout would each have to filter it. Any
       one filter that was forgotten would reopen the n = 3 attack. Refusing in one place fails closed.
   - The n = 3 attack stays refused, and the operator may replace the reading (D-EVAL01B-3 note (f)).
4. **Pinned promises (MINOR-4).**
   - A frame with an excluded opportunity outside every strata cell stays joinable, and the protocol is
     runnable. This kills mutant C, which extended the unstratified check to excluded opportunities.
   - For a draft whose first blocker is an undecided bootstrap seed, `runnable_protocol` gives
     `protocol_expired` at its expiry, and the blocker just before it. A superseded draft gives
     `protocol_superseded`. This kills mutant F, which ran the blockers first.

## Consequences

- The decoder is stricter than the one validator in one more place: a decimal outside the scale bound
  (the schema has no exponent bound). A positional decimal with more than 1,074 places, which the
  4,096-character token bound used to admit, is now refused too.
- `binomial_protocol` bodies now carry `tail: lower`. The route tests that use them are unchanged.
- The re-reviewer's mutant D (the tail check across every estimand: over-strict) still survives. It is a
  nit, and is recorded, not pinned.

## Alternatives considered

- **Sizing the denominators from `as_tuple()` inside the work bound only.** Refused. It would guard the
  power rates, but `pi` and the weights reach `weight_not_inverse_probability` by another path, with the
  same cost. Only a decoder bound covers every field before any rule runs.
- **A bound equal to the codec's 4,096-character token.** Refused. It is not drawn from the packet's
  value ranges, and it admits places no binary64 has.
- **Reading `tail` as the alternative's side (ADR-231 §3).** Refused. It has the packet's own headline
  case written as `tail: lower` beside the prose's "upper bound".
- **Listing assigned excluded opportunities, filtered out of every estimand.** Refused (§3).

## Revisit trigger

The operator rules on a D-EVAL01B-3 reading; EVAL02A lands SP-RUN and computes the reported bound; the
shared transport carries exact decimals (D-SEM03A-5).
