# ADR-146: The 128-level chain timing test measures CPU time, not wall-clock time

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC02 (coordinator-directed test change; operator decision B72, finding F-046)
- **Requirement ids:** none (test reliability; no product behaviour changes)
- **Spec:** ADR-028 (per-call `$ref` memo); ADR-091 (schema tests by invariant, portable `time_limit`)

## Context
`tests/engine/schemas/test_ref_memo_equivalence.py::test_a_valid_128_level_ir_chain_stays_fast`
checks that a valid 128-level IR chain validates quickly. Its purpose is to catch exponential
`$ref` evaluation. It asserted a 1 s wall-clock budget (`time.monotonic`) inside a 5 s
`time_limit`.

Three CI runs in a row on the DISC02 branch failed only this test:
- 51198942413 on a0e57973, at 1.27 s;
- 51211607801 on ac20dd86, attempt 1, at 1.54 s;
- the same run's attempt 2, at 1.34 s.

A control re-run of 51161122993 on the earlier f7824964 passed. The failing runs were slower across
the board: about 13% in total, and 36% on the first file
(`tests/architecture/test_dependency_rules.py`), which runs before any DISC02 test. So the runner,
not the change, decided the outcome. Locally the test takes 0.03–0.25 s, run alone or after every
earlier non-PostgreSQL test. DISC02 changed no schema, codec or support code it uses.

## Decision
The test measures process CPU time (`time.process_time`) against a 3 s budget. It stays inside its
unchanged 5 s wall-clock `time_limit`.

Nothing else changes: the instance, the entry, the validator, the `valid` assertion and every other
test stay as they were. The operator chose this in B72 ("Fix the budget").

## Consequences
- **CI:** runner contention and scheduling no longer count. A slower CPU still counts, with about
  two times headroom over the slowest observed CI time.
- **What it still catches:** exponential evaluation of a 128-level chain takes far beyond either
  bound, so the test still catches what it exists to catch.
- **What it no longer catches:** a regression that makes linear validation between three and
  twenty times slower, which the 1 s wall budget might have caught on a fast runner. That class
  was never the test's purpose, and the 1 s budget could not tell it apart from runner variance.
- **F-046** resolves when CI is green on this change.

## Alternatives considered
- **Re-run CI until it lands on a fast runner.** Every later ticket would hit the same random
  failure.
- **Mark #68 ready with a red CI.** The PR would carry a known failure, and the fix would be
  deferred to another ticket.
- **A relative scaling check, comparing time at 128 levels against a smaller chain.** It is more
  robust, but it is a larger change to a check than the operator approved.

## Revisit trigger
Reopen this decision if either of these happens:
- CI fails this test again under the 3 s CPU budget;
- the memo or `$ref` evaluation changes so that a valid chain is no longer linear.
