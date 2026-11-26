# ADR-072 — Final fixes: retargeted guards, the fifth exception symbol row and a landing control for every change row

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG01 (115c), fixes after the focused review of CODEORG10A/10B and the checker changes; amends ADR-071 §2 and §3
- **Requirement ids:** B45; CODEORG01 AC3, AC4 (no canonical REQ id changes owner)
- **Spec:** docs/build/planning/v09/code-organization/directive.md §5, §7; ADR-069; ADR-070; ADR-071
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The focused review admitted CODEORG10A and CODEORG10B and accepted the checker changes with minor
fixes. ADR-071 is pushed, so these need a new record:

1. CODEORG10A rewrites consumers that its contract did not name. These are the data00f1 tests
   `conftest.py`, `test_ownership.py` and `test_review.py`, and the schemas tests
   `test_consumers.py`, `test_e1_repairs.py`, `test_companion.py` and `test_validator.py` as they
   stand after CODEORG09. Two of them hold guards. The ideal landing turned the ownership guard's
   `"engine.semantics"` entry into the stand-in `"engine.REMOVED"`. It also left
   `sem00f_import_violations` with stale quoted markers and a stale package target. A real landing
   could make the same vacuous retarget and still pass `landed`.
2. `resolve_historical_scope_vector`, one of the five names ADR-071 §1 allows, had no symbol row.
3. ADR-071 §2 says the simulation shows that `landed` fails "with any one change row left
   unlanded". The self-test left only the first and the last change row of each ticket unlanded.
   An all-rows probe caught 282 of 283 rows. The miss was CODEORG12A's `read_registration` symbol
   row: the module move carries the unchanged name along. So the statement went further than the
   evidence.
4. Three new checker checks had no removal-sensitive control: the retained-reference check in
   `simulate_plan`, the ancestor-package check in `apply_ticket` and the earlier-names scope of
   `absent_matches`.
5. CODEORG10A listed APP-23 and APP-11, but neither has a CODEORG10A part. The only `Any` is in
   `data00f1/factory.py`, and the only inventory-diff copy is there too, so both belong to
   CODEORG10B. Both contracts under-counted their ADR reading: the Decision sections measure
   ≈ 24 KB for CODEORG10A and ≈ 20 KB for CODEORG10B, not ≈ 14 KB and ≈ 15 KB.

## Decision

1. **New `present` row kind.** A `present` row names a guard that its ticket must retarget, not
   drop. Its fields:
   - `new`: a pattern that must match under `scope` after the ticket. Like every change row, it
     must not match before the ticket.
   - `old`: the pattern where the guard stands when the ticket starts.
   - `ideal`: the text the simulation writes over each match of `old`. `map` refuses an `ideal`
     that `old` still matches.

   CODEORG10A gets three rows:
   - a `present` row for the ownership guard's `FORBIDDEN_IMPORTS` in
     `tests/engine/data/data00f1/test_ownership.py`;
   - a `present` row for the no-fixture guard in `tests/engine/schemas/test_consumers.py`;
   - an `absent` row for the stale quoted markers and package target in
     `tests/engine/schemas/test_e1_repairs.py`. A `present` row would not work there, because the
     mechanical rename of the module constant alone already satisfies it.

   The guard may use `engine.synthetic.review_journey` written out or derived from
   `review_journey.__name__`. The contract names the removal-sensitive controls.
2. **A symbol row for the fifth exception name.** CODEORG10B maps
   `engine.data.data00f1.a3.resolve_historical_scope_vector` to
   `engine.synthetic.corpus.resolve_historical_scope_vector`. The self-test asserts that each of
   the five names is a CODEORG10B symbol row.
3. **Every change row has a landing control.** The simulation models an unlanded symbol row by
   leaving its target name unbound, even where a module move carries the name along.
   `test_one_unlanded_row_fails` runs over every change row of every ticket: 287 rows at this
   change, each named. This makes ADR-071 §2's sentence true. When ADR-071 was written, the
   sentence held only for the first and last row of each ticket.
4. **Controls for the new checks.** The self-test adds controls for the retained-reference check,
   the ancestor-package check, the earlier-names scope, the `present` check and its `map`
   validation. With its check removed in a scratch copy, each of these controls fails.
5. **Landings and sizes.** APP-23 now lands in CODEORG10B and CODEORG12A. APP-11 lands in
   CODEORG09 and CODEORG10B, where the corpus inventory diff uses the one schemas helper. The
   corrected estimates replace ADR-071 §3's: CODEORG10A ≈ 229k tokens (it also reads its named
   consumers and this ADR) and CODEORG10B ≈ 199k.

## Consequences

- A guard that CODEORG10A retargets to nothing, or deletes, fails `landed`.
- The documents state exactly what the self-test covers. The full self-test runs longer, because
  it now skips 287 rows instead of 38.
- The findings-to-contract conservation check still passes exactly, with no landing lost.

## Alternatives considered

- **Drop the redundant `read_registration` row.** Rejected. Modelling the unbound name makes every
  symbol row observable, and the row keeps pinning the public name.
- **Require the literal module string in every guard.** Rejected. The contracts ask for names
  derived from module objects, so the pattern also accepts `review_journey.__name__`.
- **Keep the first-and-last sampling and reword the claim.** Rejected, because covering every row
  is affordable.

## Revisit trigger

A guard needs a form that the `present` pattern does not accept. A change row is found that a
skipped landing cannot observe. The all-rows self-test grows too slow to run in CI.
