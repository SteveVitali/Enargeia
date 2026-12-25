PR-Identity: RES01A

# RES01A — Pure typed operator and interpreted-program runtime

Implements docs/tickets/137_RES01A__pure-typed-operator-and-interpreted-program-runtime.md (chain row 137),
including the coordinator dispatch note at d36a8809. Decision: ADR-195. It covers the pure runtime, its layer,
the readings of the operator contract and what it leaves to SEM02B and RES01B.

Requirements: contributor only. The original slice is RES01; REQ-P2-RES-0013 and REQ-P2-RES-0016 are
consumer-only.

Acceptance layers:

- AC1 and AC5 are engineered.
- AC2 and AC3 are fixture-verified. The runtime is internal only: nothing imports it in production, no route,
  panel, grant or schema object is added, and the compiler seam is unavailable.
- AC4 is staging-verified and is met only at the engineered layer. The mounted legs are D-RES01A-3.
- AC-AUTH is engineered. The closure test reaches all 93 selections, with 0 missing and 0 unresolved.

## What changes

- New library `engine.interpreter` (`-> semantic_rules, schemas, codec`). It is the one pure runtime of the
  D202 value algebra and of validated C202 IR:
  - five result states and seven native nonpresent states;
  - three-valued Kleene conditions, where unknown and error are never false;
  - exact decimals and rational unit conversion;
  - Gregorian dates under pinned TZif zones, where an unknown zone stays local and folds abstain;
  - pinned Unicode text normalization;
  - pinned CRS/pipeline geometry, where an unknown CRS abstains;
  - ordered native keys, codebooks and join frame semantics.
- `Interpreter` binds before it evaluates.
  - Binding uses the one schema validator, the rule owner's citation walk and judge, and an exact
    registry-version operator binding.
  - Transforms and condition rules are read current through `RecordedRules` over the one `SemanticRules`.
  - Evaluation is a bounded postorder walk with lineage, step budget and cancellation.
- `run_program` runs a compiled program through `CompiledPrograms`. That seam is unavailable until SEM02B.
  - Observations are visited in UTF-8 order and edges are gated by their condition rules.
  - Effect identities are deterministic, and an incremental run equals the full run.
- `decode_condition_parameters` and `evaluate_condition_parameters` own the D202 condition artifact.
- The layer is registered in the dependency rules, the module map, the Django-free list and the architecture
  guide. AGENTS.md has a dated note.

## Evidence

docs/build/runs/RES01A.md has the commands, the counts, the gap table and the mutant results.

- `make lint` passes, and `mypy --platform linux` reports 0 issues.
- `tests/engine/interpreter`: 131 passed.
- Owner suites (semantic_rules, codec, schemas) and architecture: 1609 passed.
- The mutant controls ran on an isolated copy: 32 of 32 were killed.
- The full `make test` was **not run locally (disk hold)**. CI runs the full suite.
- All evidence is synthetic contract-oracle fixtures. It is not source, runtime, human or production evidence.

## Deferrals

- Opened:
  - D-RES01A-1: the compiler and IR registry seam (SEM02B).
  - D-RES01A-2: the readings of the operator contract.
  - D-RES01A-3: the mounted and staging AC4 legs (RES01B, DATA08).
  - D-RES01A-4: the production zone, CRS, pipeline and Unicode tables.
- Notes, with status unchanged: D-SEM02A-4, D-SEM02A-2, D-SEM01C-4, D-SEM01B-6 (PARTIAL) and D-DATA00F1-1.

## Repair round 1 (ADR-196)

- A `BoundExpression` is sealed to the interpreter that bound it, and its authority is re-judged at every
  evaluation. One step budget covers each run, binding included.
- Binding is memoized, budgeted, cancellable and depth-bounded: 128 composed nodes, 32 citations.
- Calendar edges, long exponents and long coordinates are typed outcomes.
- Folds abstain at every time precision. Outputs and literals are bounded at 64 digits. A literal can never
  claim a native state. Underflow rounds under an explicit rounding mode.
- `run_program` honours the edge relation, mirroring SEM01C.
- Codebook, invalid-behaviour, model-closure, input-schema, date-precision, axis-order, join and dedup gaps
  are closed. `collapse` follows the packet's literal text.
- Tests that reproduce runaway faults run in a memory- and time-bounded child.
- Pending the host hold: the bounded fail-before of test_bounded_binding, the removal mutants, the
  bounded-process harness test and `make lint`. docs/build/runs/RES01A.md has the repair table and results.

## Repair round 2 (ADR-198)

- An evaluation re-judges its authority in bind's order, so it gives the same refusal as a fresh bind. It uses
  one shared currentness walk, judging each record once, and every record and citation it judges is charged to
  the run's budget.
- `parse_decimal` runs under an explicit exact context, so the thread's decimal context never matters.
- Caller structures that are cyclic or nested more than 128 deep get typed refusals, never a `RecursionError`.
- A wall time at year 1 or 9999 has its offset in any zone.
- Join fan-out is counted across key groups and follows `multiple_matches`.
- New tests catch the removal of: the transform re-judge, the memo-reuse depth and hops bounds, the
  `native_cell` guard and the post-pipeline check. The unreachable `_native_state` guard is deleted.
- The bounded-test harness fails closed, kills descendants, never leaves an orphan, drains its output and
  needs exactly one passed test. Harness tests prove each bound on macOS and Linux.
- NIT-1..7 are fixed. `number_digits` (the rule owner's) is now the one digit counter.
- Changed assertions: a one-to-one repeated subject follows `multiple_matches` (it was refused). Two budget tests
  now count the re-judge charge.
- Routed to D-RES01A-2: the repeated-record refusal, the 128-node depth and the `local_datetime` reading.
- Pending the host hold: the fail-before run, the 39 removal mutants (scripted), the suites, `make lint` and
  `make test`. Only ruff and mypy ran (both clean).

## Repair round 2 CI fix (ADR-201)

- On Linux the bounded child's watchdog read `ru_maxrss`, which starts at the forking session's resident set.
  In CI that was about 847 MiB, so every child with a smaller bound stopped itself at once. It now reads its own
  peak (`VmHWM`); macOS is unchanged. A peak it cannot read stops the child (fail closed).
- The stop reason was written to descriptor 2, which pytest's capture holds, and was lost with the kill. It now
  goes to the outcome file the parent reads.
- Every failure names the child's exit status (`exit code N` or `killed by signal N (NAME)`) and a diagnostic
  line.
- Two new harness tests; no existing assertion changed. A Linux container probe confirmed the inherited
  `ru_maxrss`. Pending the host hold: the harness run itself (hosted Linux CI is the first run), `make lint` and
  `make test`. Only ruff and mypy ran (both clean).

## Repair round 3 (ADR-202)

- `require_tree` walks each shared container once and bounds the copied size at 2^20 nodes. A structure that
  doubles at every level is now refused at once, before any copy.
- A join pair matched under several keys is supported once, and is never also a candidate.
- The bounded harness sweeps every descendant and the child's group before it reaps the child, however the child
  ends. On Linux the parent-death signal is catchable and runs the child's own stop, so the group dies first.
  The child's stop kills its own descendants. A failing watchdog is a stop, `prctl` is checked and `ps` is
  bounded. Each stop channel is tested alone.
- Pinned geometry pipelines compute under an explicit exact decimal context.
- A `CurrentnessWalk` is spent after a raise, the run's meter cannot be reset, and `AdmittedRecord` and
  `ExecutionFrame` check themselves when they are built.
- `local_datetime` with an offset: the packet does not decide it. The routed note now states the code's
  reading (an instant) and the alternative.
- No existing assertion changed. Pending the host hold: fail-before, the 22 scripted mutants, the suites,
  `make lint` and `make test`. Only ruff and mypy ran (both clean).

## Repair round 4 (ADR-205)

- The bounded harness's descendant guarantee is now exact. On Linux the child is a child subreaper. The child
  stops and kills its listed descendants when pytest ends in it and at every stop. The parent's sweep stops the
  child's group before it lists, then lists again until nothing new appears. Each step of the child's stop runs
  whatever the one before raised. The docstrings and ADR-205 §1 name what it can still miss (test-only).
- The calendar-edge zone overflow is reachable: a zone folded on 9999-12-31 is now tested (`date_out_of_range`).
- `require_tree` reads each container's members once (a visit-count test pins it). `deduplicate_witnesses`
  keeps apart a witness value that no copy may walk.
- The four survivors and nine STALE mutants of the coordinator's run are dispositioned in the run ledger.
- No existing assertion changed. Guarded local runs (factory-poller terms, no trip, peak 523 MiB): the interpreter,
  harness, architecture and semantic-rules suites pass (one Linux-only skip); the four pending fail-befores ran (rounds 1-4); this round's 15
  removal mutants were all killed (the subreaper mutant is Linux-only). The full local `make test` was stopped by the coordinator's disk watchdog (not a
  result); CI is the full-suite gate. Details in the run ledger.


## Repair round 5 (ADR-208)

- Nothing a harness sweep stopped is left stopped: an interrupted listing or sweep kills every process it stopped
  before the exception propagates (re-review 4 MINOR-1). ADR-208 corrects ADR-205's parent-death window.
- The child's exit sweep fails its test when `ps` does not answer or the sweep raises (never an INTERNALERROR). The
  exact claim now lists a failed listing and a process started after the exit sweep (MINOR-3).
- The harness tests where the parent stops a running child now trigger the stop by memory growth inside the test
  body, so slow start-up (a large `$TMPDIR`) never decides them. Every process they start carries a random marker,
  and the check finds each one whether or not its pid was written. Four existing assertions changed, intent kept
  (ADR-208 §4).
- Round 4's mutant records are corrected: `Z1-listed` and `Z1-fixed-point` had failed by start-up timeouts. Guarded
  reruns with a clean `TMPDIR`: `Z1-fixed-point` 6 of 6 killed (2 of 4 before the spawner starts back to back),
  `Z1-listed` 3 of 3; the round's 4 new mutants were killed in 7 of 7 runs. Fail-before at 90cd716f: the 5 new tests fail. Full
  suite: CI. Details are in the run ledger.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
