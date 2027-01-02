# ADR-198: RES01A repair round 2: a charged, ordered re-judge, exact contexts, hostile structures and bounded children

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), repair round 2, branch `res01a-fix2` from the PR #82 head e2424a4e (which includes
  the DATA02C merge 6a3573b9)
- **Requirement ids:** unchanged from ADR-195 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the RES01A contract; 09 §4.1, §4.2, §4.4, §4.5; D202 `ExecutionLimits`, `ConditionParameters`;
  ADR-185/186/187 (the rule owner's bounds and currentness); ADR-195; ADR-196
- **Inputs:** the re-review of repair round 1 at e2424a4e (READY WITH MINORS: MINOR-1..8, NIT-1..7, the proposed
  mutants R01-R41 with R04, R09, R10, R26, R29, R32, R40 and R41 predicted to survive).

## Context

Round 1 (ADR-196) sealed and bounded bindings. The re-review found that the re-judge at each evaluation was
uncharged and not linear (each judged record walked its whole dependency closure again), ran in a different order
from bind (so it could give another refusal), and that four guards had no test that failed on their removal. It
also found that the rounding diagnostic followed the thread's decimal context, that cyclic or very deep caller
structures escaped as `RecursionError`, that a valid local time at year 1 in a zone ahead of UTC overflowed, that
join fan-out was counted per key group, and that the bounded-process harness could not prove its own memory poll,
did not fail closed and left children behind. ADR-195 and ADR-196 stay; this ADR amends the parts named below.

## Decision

1. **A charged, linear, ordered re-judge (MINOR-1, MINOR-6).** A binding keeps every judgment it rested on as an
   ordered tuple of `Authority` acts (public in `engine.interpreter`): the registry version, the expression's
   citations, then each transform and condition rule in the order bind first read it (each distinct record once).
   `evaluate`/`holds` replay that tuple through the new `RuleSource.rejudge(acts, charge)`. `RecordedRules`
   replays it through one `CurrentnessWalk` per call (new in `engine.semantic_rules`:
   `SemanticRules.currentness_walk(realm, tenant_id=)`), so a record that several judged records reach is judged
   once per call. The replay is charged to the run's step budget: one step per record the walk newly judged and
   one per citation. The run's own registry version, judged at every call, is the call's fixed cost and is not
   charged, so ADR-196's step counts move only where a binding cites a rule or transform (two tests, listed
   below). A replay past the budget is `exhausted
   step_budget_exhausted`. Because the order is bind's, an evaluation gives the refusal a fresh bind gives.
2. **An exact rounding diagnostic (MINOR-2).** `parse_decimal` does all its arithmetic under one explicit,
   fully specified `decimal.Context`: precision 2 × limit + 4 (exact for every operand it forms), half-even,
   the widest exponent range, no flags, traps only `InvalidOperation`, `DivisionByZero` and `Overflow`. The
   error is `context.abs(context.subtract(rounded, value))`. The thread's ambient context, with any precision
   or traps (`Inexact` included), never changes a value or a diagnostic and never makes a parse raise.
3. **Removal-sensitive guards (MINOR-3).**
   - (a) A transform that alone went stale stops its binding at evaluation (a new test pins it).
   - (b) A shared rule reused deeper than it was first bound is bounded by its composed depth and by its citation
     hops. New tests reuse a rule after its first binding, one composed past 128 nodes and one past 32 citations.
   - (c) `conditions._native_state`'s operand-kind guard is **deleted**, because no input can reach it. Its
     docstring now gives the proof: a literal operand is refused at decode unless its payload kind is a program
     kind, and `_operand` yields a native cell only for a selector operand, so a literal never arrives as a
     native state. The `values.native_cell` present-state guard is **kept**: a direct caller of the public
     `Present` can reach it, and a new test pins it.
   - R29, the representability check after a pipeline, gets a test with a pipeline whose output passes the
     number bound.
4. **Hostile structures are typed (MINOR-8).** `engine.interpreter.frame.require_tree(value, code, pointer)` is
   an iterative walk. It refuses `invalid <code>` for a container that reaches itself on its own path, and for
   nesting deeper than the validator's `MAX_NESTING_DEPTH` (128) containers. It never raises `RecursionError`.
   It runs before any recursive copy or validation of:
   - an expression (`expression_not_json`);
   - a `bind_condition` rule ref (`expression_not_json`);
   - the interpreter's registry ref (`reference_not_json`);
   - condition parameters (`condition_parameters_invalid`);
   - an admitted record's input ref, schema ref and each cell (`input_ref_invalid`, `schema_ref_invalid`,
     `native_cell_invalid`);
   - a frame's subject binding (`subject_binding_invalid`);
   - a program ref and the compiled program (`program_not_json`).

   A shared but acyclic subtree is left alone, because a copy unshares it.
5. **Calendar edges in any zone (NIT-6).** `TzifZoneRules.offsets` reads the offset at both folds. When the two
   agree, it returns that offset without converting through UTC, so a representable wall time at year 1 or 9999
   has its offset in every zone. Its instant can still fall outside the calendar, and that case stays `invalid
   date_out_of_range`.
6. **Join fan-out across key groups (MINOR-5).** A subject's partners are counted over the whole frame: every key
   group it joins in. A key group with any pair that breaks the declared cardinality follows `multiple_matches`
   (`retain_candidates`, or abstain). So a subject named under two keys under `one_one` is no longer refused for
   the whole join (`join_subject_repeated` is removed). It now follows the policy like any other fan-out. A
   record repeated on one side stays `join_record_repeated`, a refusal of the whole join, and is routed to
   D-RES01A-2 (MINOR-5's second half). The packet does not decide it.
7. **Bounded children (MINOR-4).** `tests.support.bounded_process` now bounds a child test three ways.
   - **The parent polls** the resident set of the child and all its descendants. A resident set `ps` cannot
     measure is a breach (fail closed). On a breach the parent kills every descendant it found and the child's
     process group.
   - **The child guards itself.** A plugin, `tests.support.bounded_child`, runs a watchdog thread. It stops the
     child's group when the parent-death pipe reaches end of file, when its own peak resident set passes the
     bound, or past its deadline. `faulthandler` also ends the child at the deadline.
   - **On Linux the kernel limits** the child's address space (`RLIMIT_AS`) and sends `SIGKILL` on parent death
     (`PR_SET_PDEATHSIG`).

   One reader thread drains the child's output into a capped tail, so a talkative child never blocks on its
   pipe. A child passes only if it reports exactly one passed test, so a skipped child fails. `Guards` is the
   harness seam. Harness tests prove each bound alone, on macOS and Linux: the poll, the child watchdog,
   fail-closed `ps`, a grandchild in and out of the group, the parent's death, a skip, a loud child.
8. **NITs.**
   - NIT-1: the rule owner's digit counter is public as `engine.semantic_rules.number_digits`, the one counter.
     The runtime's `plain_digits` is removed, so a value below one counts its fraction digits only.
   - NIT-2: `literal_value`'s docstring is corrected. A host value of any other type (a `Decimal` included) is
     `literal_type_unsupported`.
   - NIT-3: a zero mantissa is zero under any exponent, never `decimal_overflow`.
   - NIT-4: `Interpreter` refuses attribute assignment and deletion. The sealing docstring now says "through the
     public API".
   - NIT-5: a `SubjectHandle` never sets `emits_target`.
   - NIT-6: see §5.
   - NIT-7: the deepest admitted composition is also run as a `preserve_native`/`case` value chain, within
     4 × 128 spare frames.

**Existing assertions changed (flagged to the coordinator):**
- `test_geometry_and_join_edges.py::test_a_repeated_subject_is_refused_one_to_one` is replaced by
  `test_a_repeated_subject_one_to_one_follows_the_multiple_matches_policy`. Before, the subject was refused
  `join_subject_repeated`. Now it abstains (2 groups) under `abstain` and gives both pairs as candidates under
  `retain_candidates`. `many_many` and a single matching key are unchanged. Intent kept: a one-to-one join never
  supports a subject with two partners.
- `test_sealed_bindings.py::test_one_budget_spans_every_call_of_a_run`: the condition half's budget is 5, not 4.
  Binding takes 2 steps, the first `holds` takes 2 plus 1 for re-judging the condition rule, and the second
  `holds` exhausts. Intent kept: one budget spans every call of a run.
- `test_program_emission.py::test_one_step_budget_spans_the_whole_run`: the exact budget adds one step per
  condition rule re-judged at each `holds` (`5 * 4 + 8 * 5 * (4 + 1)`). Intent kept: the exact budget passes,
  and one step less exhausts.

**Owner change:** `engine.semantic_rules` gains `number_digits` (was the private `_digits`, unchanged behaviour)
and `CurrentnessWalk`/`SemanticRules.currentness_walk` (the existing transitive currentness walk, its memo shared
across calls). No rule, bound or currentness answer changes.

## Consequences

- An evaluation's cost now includes the authority it re-judges. A budget sized exactly to one evaluation's
  nodes may now exhaust. Only the two budget tests named above move; the rest of ADR-196's counts are unchanged,
  because the registry is uncharged.
- `RuleSource` implementations must provide `rejudge`.
- Routed to D-RES01A-2 (the packet does not decide them):
  - the whole-join refusal of a repeated record;
  - `MAX_COMPOSED_DEPTH` = 128 (4 × `MAX_EXPRESSION_DEPTH`) as the composed-depth bound;
  - the fixture's `local_datetime` emitted as the D201 `local` domain (a wall time, not an instant), together
    with §5's reading that its offset needs no instant inside the calendar.

## Alternatives considered

- Charging the registry act too. Rejected: every call judges it once, a fixed cost. Charging it would move
  every step count without bounding anything new.
- Refusing shared subtrees in `require_tree`. Rejected: callers legitimately share dicts (the program tests share
  edges), and a copy unshares them.
- Keeping `join_subject_repeated` and adding the cross-group count beside it. Rejected: two rules for one
  fan-out, and the refusal ignored the caller's declared `multiple_matches`.
- A `setrlimit` on macOS. Rejected: macOS does not enforce `RLIMIT_AS`. The poll and the child watchdog are the
  bound there.

## Revisit trigger

An operator ruling on D-RES01A-2; a `RuleSource` other than `RecordedRules` (SEM02B, RES01B) needing a replay
other than through `CurrentnessWalk`; a rule-owner change to its currentness walk or `number_digits`; a CI runner
without `ps`, on which the bounded tests fail closed.
