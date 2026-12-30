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
- ADR-271 (repair round 1): edge scopes, whole frames, epochs per scope, corrections, join traces, exact answers, and
  the members ADR-270 left out.
- ADR-272 (repair round 2): when an edge's value stands, when a pair counts as stated, what is over a limit, corrected
  captures, unreadable clocks, and the list of eight questions for the operator.
- ADR-273 (repair round 3): one relation per witness group, what a corrected capture still does in the whole frame, the
  order of the admission's refusals, which cells a trace names, and a ninth question.

## Points worth a second look

- **The result differs from the pinned example in two texts.** One is the wording of an abstention. The other is the
  field policy of the status cell, which we take from the accepted observation. `OWN_WORDS` in the oracle test names
  both. Assertion IDs compare by bijection, as the packet's oracle rules allow.
- **Part of the oracle is circular.** No record states some facts (D-RES01B-2), so the fixture reads them out of example
  33: output grain, uncertainty reason, relation scope, evidence locators with their digests, and the lineage manifest
  reference. Their agreement proves only that the kernel copies them. Execution-AB is fixture evidence, not proof of a
  working runtime.
- **One use, one epoch.** A run whose base scopes are at different policy epochs is refused. The operator is asked to
  confirm this (ADR-271 §3).
- **Several edges behind one relation.** One that stands is enough, and any abstaining edge that applies refuses. The
  packet gives this only through its three-valued logic (ADR-272 §1).
- **Nothing is said of a correction outside the request**, neither its ID nor how many there are. The abstention
  `observation_superseded` still shows that some correction exists (ADR-272 §7).
- **An unreadable clock bound does not refuse the run.** It makes that clock unknown, so it supports no relation (ADR-272 §9),
  and it stops a pair even beside a good capture of the same record (ADR-273 §6).
- **A corrected capture that states a matching key still counts as a match**, so it can break a cardinality (ADR-273 §2).
- **An edge's condition over both records is always unknown**, so its relation is never stated (D-RES01B-12).
- **Grain texts are not compared.** The packet's own texts differ, so equality cannot be the rule (D-RES01B-9).
- **A job's payload is not bound to the request**, because nobody defines it yet (D-RES01B-8).
- **No assertion has a known valid time.** No rule says how to read an endpoint cell, so those abstain (D-RES01B-4).
- **A run's limits are enforced as stated**, except the two review limits (D-RES01B-9). Nobody can yet say who authorized them (D-RES01B-5).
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

- **Hosted CI run 52841592152 on 3269ff3e, the final engine code: success.** 14,990 Python tests passed and 3 were
  skipped, with the PostgreSQL file; 356 review checker and 165 browser tests passed; the validator is clean in both
  modes. Since then one test and records only. The PostgreSQL tests never ran on the author's machine (too little memory).
- Offline: 668 passed (own suite); it passed again with the last test added. Before the last engine change (ADR-273 §9): 1798 passed (seven neighbour suites and
  architecture) and 356 passed (review checker); hosted CI ran those on the final code.
- Fail-before: 173 of 547 tests failed on 47e28aac (round 1), 57 of 621 on 3597a2ab (round 2), 9 of 638 on 5ae4ade7
  and 25 of 668 on 51dad064 (round 3). All but 6 of round 1 failed for wrong behaviour.
- `make lint`: the Python half and the review checker pass. The frontend half did not run, because the worktree has no
  `node_modules`; no frontend file changes.
- Removal mutants: 167 in the first run and 77 in round 1, all answered. Rounds 2 and 3: 65 of the worker and 14 of the
  reviewer; 76 were killed at once and the other 3 gave two tests. ADR-273 §9 adds 25: 24 were
  killed at once and the other gave one test, which kills it. 8 more need PostgreSQL and have not run.
- The interpreter's reference defect has a test that fails on the old line.

- ci: pending on the head with the ready records. The PR leaves draft only after it passes and the 8 PostgreSQL mutants
  have run.

## Deferrals

Opened D-RES01B-1 to -12. Closed D-SEM01B-6. D-SEM01C-4 and D-RES01A-3 are now PARTIAL. D-SEM01C-3 is assigned to RES01E
(154) with the job owner.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
