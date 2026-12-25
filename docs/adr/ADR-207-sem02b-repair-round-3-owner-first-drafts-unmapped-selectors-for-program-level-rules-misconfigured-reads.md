# ADR-207: SEM02B repair round 3: owner-first drafts, unmapped selectors for program-level rules, misconfigured reads

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM02B (138), repair round 3, branch `sem02b-fix3` from the PR #83 head c0930a44
- **Requirement ids:** unchanged from ADR-203
- **Spec:** the SEM02B contract; C202 `MappingProposal` (`unmapped_selectors`), `EmissionRule`; C202 §24;
  ADR-203; ADR-204; ADR-206
- **Amends:** ADR-206 §1 (adds the draft path), §2 (the `program_emission` signature and its unmapped
  check) and §7 (the read code of `misconfigured`). ADR-206 stays as written.
- **Inputs:** the narrow re-review 2 of repair round 2 (verdict READY WITH MINORS: MINOR 1-3, nits a-c)
  and its probes `test_p01` and `test_p02`

## Context

Re-review 2 found three gaps. The library `Compiler.draft_manifest` read the proposal through the
closure reader without asking SEM01C's `current_use`, so a draft over a withheld record returned its
full closure (probe `test_p01`). SEM01C `program_emission` discarded the selectors `_emission` returns,
so a program-level rule could read a field the reviewed proposal lists in `unmapped_selectors`, which
an edge's rule is refused for (`selector_mapped_and_unmapped`, probe `test_p02`). The read and seam
handling of the `misconfigured` kind (ADR-206 §7) had no test: removing it from `state` or `program()`
survived. Nits: SEM01C's own suite did not test `program_emission`; a read of a misconfigured program
said 503 `current_authority_unknown` while the compile said 503 `dependency_unavailable`; the
D-SEM01C-2 cost note left out that `program_emission` re-judges outside the compile's walk.

## Decision

1. **A draft asks the proposal's owner first.** `draft_manifest` looks up the proposal's record and,
   when it exists, runs SEM01C's `current_use` before the closure walk reads any version: a record the
   owner withholds is `forbidden` at `/proposal_ref` (unknown authority stays `unavailable`). A draft
   takes none of the compile's not-head or lifecycle refusals (it drafts what a compile would rest on);
   an absent record or another kind keeps the walk's own answer as before. ADR-206 §1's sentence now
   holds for every library path that reads proposal content.
2. **A program-level rule gets the unmapped-selector check.** `MappingProposals.program_emission` now
   takes the recorded proposal body, `program_emission(realm, tenant_id, ref, proposal, at)` (was
   `edges`), and compares every selector `_emission` returns for the rule's expressions with the
   proposal's `unmapped_selectors` by the same structural `selectors_overlap` that `_edge` applies to an
   edge's emission: an overlap is refused `invalid` `selector_mapped_and_unmapped` at `at`, which the
   compiler answers at `/dependency_manifest_ref`. The narrowing check runs over `proposal["edges"]` as
   before. The journey is unaffected (`emit-scoped-relation` reads only `$source_record` handles).
   SEM01C's suite now tests the method directly (`tests/engine/semantic_proposals/test_program_emission.py`:
   the journey's program-level relation and an abstention pass; narrowing, derived value and three
   unmapped forms are refused).
3. **`misconfigured` is answered with the compile's code on every read.** `ProgramState` gains
   `misconfigured` (the code; `unknown` stays true, the program cannot be judged now). The item and its
   history answer 503 `dependency_unavailable`, as the compile does (ADR-206 §7), and the list omits the
   program with the omission code `dependency_unavailable` (E201 `omission_codes` items are free
   strings); other unknown authority keeps `current_authority_unknown`. The runtime seam answers
   `RuntimeRefusal("unavailable", <code>)`, unchanged. A library test (state and seam) and a route test
   (item, history, list) kill both of the re-review's mutants and the new branches.
4. **The D-SEM01C-2 cost note gains one sentence:** each uncited rule's `program_emission` resolves
   its selectors and valid-extent rule through SEM01C's resolver, outside the compile's one
   `CurrentnessWalk`, so those cited rules are judged again per uncited rule (bounded by the manifest).

## Consequences

Each item has a test that fails when its fix is removed (fail-before on c0930a44 and removal mutants
in the run ledger). `program_emission`'s one caller (the compiler) passes the proposal body. No new
owner, validator, schema object, grant, route or panel.

## Alternatives considered

- **Reuse `Compiler._proposal` in the draft.** Rejected: it adds the not-head and lifecycle refusals,
  so a draft of a superseded proposal for diagnosis would be refused.
- **Record the unmapped gap as a D-SEM02B-7 reading.** Rejected: ADR-206 §2 promised the edge's checks,
  and the proposal's reviewed `unmapped_selectors` is the only statement of the fields it leaves out.
- **Keep `current_authority_unknown` on reads and explain the difference.** Rejected: the condition is
  the server's configuration, not an authority answer, and one code lets a client treat both the same.

## Revisit trigger

Revisit this decision if any of the following happens:
- SEM01C changes `_emission`, `_edge`'s selector comparison or the `program_emission` signature;
- the E201 page contract closes `omission_codes`;
- a route exposes `draft_manifest`.
