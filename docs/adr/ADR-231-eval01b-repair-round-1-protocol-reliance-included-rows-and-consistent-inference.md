# ADR-231: EVAL01B repair round 1: protocol reliance, included rows and consistent inference

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01B (143), branch `eval01b-fix1` from da166e88 (the EVAL01B tip with EVAL01A merged forward)
- **Requirement ids:** none (contributor only)
- **Spec:** the EVAL01B packet; E201 `StudyProtocolV1`, `x-study-protocol` (guard_order) and SP-AUTHOR /
  SP-RUN; prose.md (11_evaluation_proof §3); the review of PR #88 (READY WITH MINORS, MINOR-1..7) and the
  adversarial audit (M1–M6, L1–L5)
- **Amends:** ADR-230 §2 (body rules), §3 (frame join), §4 (blockers and `runnable_protocol`), §5
  (evidence) and §6 (readings). ADR-230 stays as written; where they differ, this ADR wins.

## Context

The review and the audit found protocols that `runnable_protocol` accepted although the packet makes
them invalid or stale, frames EVAL01A freezes that no protocol could join, and decisive guards that no
test pinned. Each fix below has a regression that fails on da166e88 and a removal mutant that it kills.

## Decision

1. **Reliance and included rows.**
   - `EvaluationDesigns.runnable_protocol(realm, ref, *, tenant_id, now)` now takes the run's `now`. A
     version that is no longer its record's head is 409 `protocol_superseded`. A protocol whose
     `expires_at` is not after `now` is 409 `protocol_expired` (guard_order: "current rights, expiry …
     invalidate current reliance"). Instants are compared at full precision. Then come the blockers, as
     before.
   - A protocol's rows are exactly its frozen frame's **included** opportunities. An opportunity the
     frozen eligibility excluded is kept by the frozen frame that the protocol binds exactly (its
     disposition, its reasons, and the denominator's excluded count). It is refused as a row of any role:
     422 `opportunity_excluded_by_frame`. So it never enters an estimand, a power `n` or the
     equal-weights check (the n = 3 attack is pinned), and it needs no split assignment. A frame with
     an excluded, unassigned opportunity is therefore joinable.
   - An included opportunity that lies outside every strata cell (the frame's `unstratified` count) has
     no stratum a row could name. Such a frame is refused 422 `frame_opportunity_unstratified` at
     `/frame_ref`, whether or not the row is listed. The refusal names its reason.
   - A cited draft version of a frame that has since been frozen stays `frame_not_frozen`; this is now
     pinned. `freezing.cell_matches` is the one cell rule, shared by the freeze and the join.
2. **Evidence and design evidence.**
   - `study_methods.REF_FIELDS` classifies every exact reference location of the schema once:
     `compare_and_set`, `frozen_frame`, `cited_for_run` or `evidence`. A test walks the schema and
     compares the sets.
   - The six evidence locations are all in `cited_evidence`. The new one is
     `/sampling_designs/*/joint_inclusion_manifest_ref`. Each location is tested: unreadable on save is
     422 at its pointer, an unknown answer is 503, and on read the item is named per reader.
   - New draft blockers:
     - a probability sample with a null `random_seed` (`undefined:/sampling_designs/i/random_seed`);
     - a stratified cluster design read by an inferential plan without a joint-inclusion manifest
       (`design_variance_evidence_missing:…/joint_inclusion_manifest_ref`; guard_order: "Missing
       required joint-inclusion/design variance evidence yields descriptive_inconclusive").
3. **Consistent inference.**
   - A `descriptive_only` claim scope refuses every inferential element with one code on every branch:
     422 `inference_on_descriptive_scope` for a bootstrap, an exact-binomial interval or an exact power
     plan.
   - An exact-binomial interval is one-sided (`binomial_tail_not_one_sided`), as prose 11 §3 says ("use
     one-sided exact binomial bounds").
   - Each exact-binomial interval of a power plan's estimand has the tail of the plan's rejection
     region: `upper` for an upper region, `lower` for a lower one (`binomial_tail_not_power_direction`).
   - In a fixed-n study, no final-inference look comes before the plan's `planned_independent_n`
     (`final_look_before_power_n`). Harm-only looks are not limited.
   - A look carries only its mode's basis (`look_basis_not_mode`).
   - A grouped bootstrap resamples only dimensions that every row of its estimand carries
     (`grouping_dimension_not_carried`). `source_cycle` is carried by no `StudyOpportunity` member, so
     it never names exact groups.
   - `_retrospective` no longer has its unreachable power loop: every power claim already needs a fixed
     Bonferroni family.
4. **Time, cutoffs and kept numbers.**
   - `parse_instant` returns exact POSIX seconds (a `Fraction`) read from the text, so
     `…00.0000009Z` is after `…00Z`. `instant_of` converts a `datetime`. Every comparison of study
     instants uses them. Candidate selection after the freeze stays refused (review MINOR-4 (i)), now at
     full precision.
   - A protocol may not be frozen before its frame was: 422 `frozen_before_frame`, against the frame's
     recorded `frozen_at`.
   - Cutoffs (owner readings, D-EVAL01B-3):
     - `evidence_cutoff` and `feature_cutoff` are not after `frozen_at`;
     - a prospective protocol's `label_cutoff` is not before `frozen_at` (a retrospective one is free);
     - a recorded `first_exposed_at` is not after its row's `exposure_cutoff` (`exposure_after_cutoff`);
     - an untouched row whose exposure is established only up to a cutoff before the freeze is a
       blocker, `untouched_exposure_not_established`.
   - A decimal whose canonical token the codec cannot keep (more than 4096 characters) is refused 422
     `number_not_kept`, never a 500 at the digest. An integer always has a short canonical form.
5. **Declared precision (reading (d), stated exactly).** A declared `achieved_power` or
   `achieved_type_i_error` written as a decimal literal agrees when it is within half a unit in its last
   written place of the exact recomputation, trailing zeros included. So `1.000000` is held to 5e-7, and
   `0.50` and `0.30` to 0.005. A value equal digit for digit to a binary float's own exact expansion
   (which is what the decoder makes of a JSON float) is held to its shortest round-trip form. So the
   float 0.8 gets ±0.05, the float 1.0 ±0.05 and a JSON integer 0. Type I error and the power target are
   judged on the recomputed sums, never on the declared ones. This is pinned: a declared 0.8 agrees with
   0.765625, but a 0.78 target is refused `power_below_target`.
6. **Work bound per body.** `EXACT_POWER_BITS` is now a total of 2^17 bits per body: the sum over its
   exact-binomial plans of `n × log2(the larger rate denominator)`. It is judged first in
   `method_problems`, so before any other rule, any recomputation, the lock and the frame lookup. Over
   the total, the body is refused 422 `power_recomputation_unbounded` at the plan that crosses it. The
   measured cost grows with the square of a plan's size: on this host 2^17 bits took at most 0.09 s,
   and 2^20 bits took 3–15 s.

## Consequences

- EVAL02A passes the run's admission time as `now` (D-EVAL01B-4 note).
- Fixture times are kept exact in the library tests: the library world freezes the study frame at
  2026-01-01T00:00:00Z, before the fixture's freeze. Route worlds freeze at the server's now, so
  `tests.support.evaluation_design.retime` moves every instant of a protocol body by one shift; the order
  and the gaps stay the same. No fixture, digest or expected value changed.
- Existing tests changed only in the call: the five `runnable_protocol` calls in
  `test_study_protocol_authoring.py` and `test_study_protocol_routes.py` now pass `now=` (the clock of
  their world). Their assertions are unchanged.
- The decoder is now stricter than the one validator in one more place: a decimal longer than the
  codec's token bound is refused (`number_not_kept`), because the schema has no length bound on numbers.
- The audit's `family_sum` mutant is equivalent: each share is at most family/count, so the sum is at
  most the family alpha. It is kept as a defensive check.

## Alternatives considered

- **Listing excluded opportunities as rows with any partition.** Refused: a row must carry a physical
  partition, and an excluded opportunity may have no assignment. That would need an invented placement,
  and it would put excluded units into estimands.
- **Accepting an unstratified opportunity's row under any stratum ID.** Refused: it would weaken the
  stratum join for every row.
- **A per-plan bit bound.** Refused: 1000 plans each under the bound cost hours of CPU in one body.

## Revisit trigger

The operator rules on a D-EVAL01B-3 reading; EVAL02A lands SP-RUN; the shared transport carries exact
decimals (D-SEM03A-5).
