PR-Identity: RES01B

# RES01B: one kernel that admits native records and executes the activated program

Adds `engine.normalization`. `Normalization.run` takes a D202 `NormalizeRequest` inside the caller's transaction,
checks everything the run rests on, executes the activated C202 program over the admitted native records, and returns
typed assertion proposals as a D202 `NormalizeResult`. It accepts and commits nothing. It adds no operation, worker or
grant, and nothing constructs it in the shipped runtime.

## What to review

- `kernel.py`: the order of one run, and what is judged a second time before the effect is recorded.
- `admission.py`: every link from an observation to its batch, handle, attachment, commit and registered binding.
- `joins.py`: no pair becomes a relation before `judge_pair` has judged every pair of its witnesses.
- `emission.py`: what is emitted, and what abstains with a reason.
- `ports.py`: the owners nobody has built yet. `UNCONNECTED` answers unknown, so everything is refused.
- ADR-270: a table of each request member with its rule or its owner, and the answers to the six review lessons.

## Points worth a second look

- **The result differs from the pinned example in two texts.** One is the wording of an abstention. The other is the
  field policy of the status cell, which we take from the accepted observation. `OWN_WORDS` in the oracle test names
  both. Assertion IDs compare by bijection, as the packet's oracle rules allow.
- **A fixture supplies the facts no record states**, among them the output grain, the scope of an observation and the
  evidence locators (D-RES01B-2). Execution-AB is therefore fixture evidence, not proof of a working runtime.
- **No assertion has a known valid time.** No rule says how to read an endpoint cell, so those abstain (D-RES01B-4).
- **A run's limits are enforced as stated.** Nobody can yet say who authorized them (D-RES01B-5).
- **A batch's `evidence_locator` is not judged.** The landed form and the pinned one differ (D-DATA00J2-3).
- **One defect of the pure runtime is fixed.** A program-level result carried a C202 reference where D202 needs a D201
  one, which made the `ValueResult` invalid against its schema.
- **Two earlier guard tests changed.** One said that no production code imports the interpreter. The other lists who
  imports the execution kernel. Both now name this package, and the second pins the names it takes.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met; examples 8 and 9 are schema-only, 32 and 33 are executed.
- AC3 staging: this ticket has no operation. met-engineered(D-RES01B-6).
- AC4 staging: each listed negative refuses or replays at the library layer. met-engineered(D-RES01B-6).
- AC5: met.
- Requirements stamped at the engineered and fixture layers only: REQ-P2-RES-0001, REQ-P2-RES-0002. Their staging,
  source, human and gate layers stay owed.

## Evidence

- **PostgreSQL tests: not run.** The host had too little memory for every try. The 14 tests in
  `test_normalization_pg.py` cover the installed schema, the landed job and handle reads, and two callers. CI is their
  first run.
- Offline: 930 passed (own suite, interpreter, architecture) and 1209 passed (six neighbour suites).
- `make lint`: the Python half and the review checker pass. The frontend half did not run, because the worktree has no
  `node_modules`; no frontend file changes.
- Removal mutants: 167. 143 were killed at once; 23 showed a missing test, now added, and are killed; one showed
  redundant code, now removed. Five more need PostgreSQL and have not run.
- The interpreter's reference defect has a test that fails on the old line.
- Validator: no violation in tree or range mode.

- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-RES01B-1 to -7. Closed D-SEM01B-6. D-SEM01C-4 and D-RES01A-3 are now PARTIAL. D-SEM01C-3 needs an owner from
the coordinator: its trigger has fired, and this ticket does not deliver it.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
