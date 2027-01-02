# RES01E — Admitted normalization and execution API workbench

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T04:48:26Z (dispatch)
Closed: 2026-12-31T05:39:40Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/154_RES01E__admitted-normalization-and-execution-api-workbench.md with its dispatch note, plus
briefs/res01e.md and briefs/worker-common.md.
Base: c96e5624. Branch: res01e-work in /Users/stevenvitali/Enargeia-wt/res01e (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data00j1` while #98 is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. `make setup` ran in full.

## Inputs read

AGENTS.md; the ticket and dispatch note; the RES01E packet; the manifest's rules and rows; the LEDGER head and its last
entries; architecture.md and conventions.md; `engine.normalization` with ADR-270 to ADR-273; the shared command protocol;
the owners of commits, jobs, native handles and method comparison; the record panels and the browser test server.

## Deferrals read

The rows that name this ticket or its subject, in full; the title and status of the others. Opened D-RES01E-1 to -4. Closed
D-RES01B-8. D-RES01B-6 and D-ADMIN01A2-2 are PARTIAL. Notes on 17 other rows.

## Requirements

Contributor only (REQ-P2-RES-0013, REQ-P2-RES-0016); none stamped.

## Acceptance criteria

- **AC1 (engineered): met.** Both commands decode the closed D202 request with its owner's decoder and call the one
  kernel; reads serve the kernel's own result. No second normalizer, admission, eligibility check, job kernel, ledger,
  receipt store, codec or validator.
- **AC2 (fixture-verified): met for the local oracle.** Examples 32 and 33 run through the mounted routes; the exact
  comparison with 33 is RES01B's `test_exact_execution.py`, with its two declared texts and its circular members.
  `native_successor_consumer` and `oracle_rules` are executed by that suite too. Examples 8 and 9 are schema-only: the
  route answers example 8 with 404 `job_absent`. Composed legs stay with DATA07, DATA08, RES05 and RES06.
- **AC3 (staging-verified): met-engineered(D-RES01E-2).** All five routes over HTTP with the signed-in session, each wire
  checked against its schema; by keyboard in Chromium: first use with an empty collection, exact precondition lookup, a
  refusal, withdrawn and unknown use, and a lost answer. Owner of the staging leg: DATA08, OPS04.
- **AC4 (staging-verified): met-engineered(D-RES01E-2).** Moved head, cancelled job, reclaimed fence, another payload,
  changed epoch and control generation, withdrawn use on a replay, lost acknowledgement kept and not kept, serialization
  failure, a commit the server refused, a repeated key and a fresh key. Timeouts are the kernel's own tests.
- **AC5 (engineered): met.** Gap table below. Synthetic fixtures only: no source, human, cost, public or commercial claim.

## Plan

1. Bind a job to its request and keep runs in two modes (`engine/normalization/{jobs,kept}.py`). 2. The owner, its store,
routes and runtime member. 3. The views and their asset. 4. Records.

## Test matrix

| Concern | Tests |
|---|---|
| Job payload | `tests/engine/normalization/test_job_payload.py` |
| Kept runs, who may be told | `tests/engine/normalization/test_kept_runs.py` |
| Commands, admission, replay, transaction, refusals | `tests/engine/workbench/normalization/test_normalization_commands.py` |
| Reads, tenancy, withheld, unknown, pages | `tests/engine/workbench/normalization/test_normalization_reads.py` |
| Two callers, server-refused commit, lost connection on PostgreSQL | `tests/engine/workbench/normalization/test_normalization_store_pg.py` |
| Browser journeys | `frontend/tests/browser/normalization.spec.ts` |

## Progress

- 4215f161: the payload of a job, previews and executions, who may be told of a run.
- 437f038e: the owner, its routes, the shell table, the record-views asset. Then the browser journeys, the PostgreSQL
  store test and the tests that surviving mutants asked for.

## Deviations and incidents

- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**, as for RES01B: the dispatch note forbids the
  first, and the row needs the PR number.
- **One earlier assertion changed** (ADR-280 §3): `test_disabled_kernel.py` now lists `JobPlan` and `Limits` among the
  names this package takes from the execution kernel. Its intent is kept.
- **One earlier test builds its world differently**: `test_normalization_pg.py` edits the request before the job is
  registered, because a job is now bound to its request. Its assertion is unchanged.
- **Self-review found and fixed**: a serialization failure at the COMMIT was reported as an unknown outcome. It is a
  definite refusal and is now run again.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint`: passed whole (ruff, format, mypy, wire projection, Prettier, ESLint, review checker).
- Offline: normalization, execution, semantic_eligibility, `tests/architecture` and the egress boundary: 1774 passed and 1
  failed; the failure was the pinned import list above. After the change that file and the review checker's tests: 366
  passed. `tests/engine/workbench` and `tests/harness`: 1906 passed, 1 skipped (Linux only).
- Frontend: 246 unit tests passed. Chromium: the normalization spec, layout and 13 other specs without a database passed.
  The specs that need PostgreSQL did not run (canonical-commits, source-records, native-acceptance, the job specs).
- Shell transfer: 153,507 of 153,600 compressed bytes.
- **PostgreSQL: not run.** Every try was refused with 75 (26 to 31% of memory free, 35 needed). The 5 tests of
  `test_normalization_store_pg.py` have never run, nor have the changed and the new test of
  `test_normalization_pg.py`. Nothing here shows two real callers at once. Hosted CI, or a guarded run, must.
- Removal mutants, offline, on `git archive` copies: 36 written. 31 were killed at once; 5 survived, each
  showed a missing test, which was added, and all 5 are killed now.
- **Mutants that need PostgreSQL: none written.** The order of the scope lock is RES01B's.
- Validator (CI-pinned) against c96e5624: 0 violations in tree mode and in range mode.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Durable run store | D-RES01B-1 |
| Who admits, claims and finishes a job | D-RES01E-1 |
| Staging and composed legs | D-RES01E-2 |
| Readings the packet does not state | D-RES01E-3 |
| A guided request form | D-RES01E-4 |
| Views loaded on demand: heavy modules, a budget per asset | D-ADMIN01A2-2 |
| Large requests over the 16,384-byte transport limit | D-SEM01B-8 |
| Who set a run's limits | D-RES01B-5 |
| Join diagnostics job, HTTP producer of a contract | D-SEM01C-3, D-SEM01C-4; RES01D (160) proposed |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |

## Evidence report

Both commands and all three reads run end to end over fixtures, in the API and in the browser. Nothing is connected in the
shipped runtime. The PostgreSQL behaviour is unproven until hosted CI or a guarded run.

## 2026-12-31T06:29:36Z — repair round 1 (ADR-281)

Harness: claude-code/claude-opus-5-6/subagent (the first run's worker, compacted). Branch `res01e-fix1` from 83748522.
Brief: briefs/res01e-fix1.md, with the independent review (R: 2 major, 11 minor) and the audit (A: 1 high, 4 medium, 9 low).

| finding | disposition |
|---|---|
| R M1, A H1, A M1, A L5 | fixed: each record judged by itself, by every use it was served under, in every scope's epoch, control and barrier (ADR-281 §1) |
| A L1, R minor 10 (release) | fixed: every run of the answer judged again in a second transaction, with the witness and a fresh clock |
| R M2 | fixed: state and counts from the batch; success, partial and blocked tested over the route, the fourth state by its mapping |
| R minor 1, A M2, A L7 | fixed: refused before anything runs; one owner of the grammar; a NUL anywhere in the request |
| A M3 | fixed: `filter_ref` gives one exact result; the panel has the field |
| A M4, A L8, R minor 10 (cost) | fixed: query and cursor before the store; the latest 1,000 runs, said always |
| A L2, L3, L4, L9 | fixed: request against fingerprint, the record's clock, an exact mode, the job's kind and prefix, an asset without the view |
| A L6 | recorded: ADR-281 §7, D-RES01E-5; B70 not widened |
| R minor 2 | recorded: ADR-281 §8, D-RES01E-1 |
| R minor 3 | recorded: ADR-281 §1 (6), D-RES01E-3 (6) |
| R minor 4, 5, 6, 7 | records corrected: ADR-281 §8; D-SEM01C-3, -4 to RES01D (160); D-RES01E-4 to DATA08 (198); D-RES01B-12 has a new trigger |
| R minor 8 | fixed: title, labelled region and `aria-busy` for a loading and a failed view |
| R minor 9 | fixed: the browser test goes on to the settled answer |
| R minor 11 | fixed: tests for the lock timeout, an execution before its preview, the activation reference |

**Where a report is to be qualified.** The C202 batch has no `failed` state; its fourth is `quarantined`. The review counts the
seven readings with the kept preview among them; the design settles that one.

**Earlier assertions that changed on purpose:** a list always carries `latest_1000_kept_runs`; `older_runs_not_listed` is gone; a
read has two transactions, not one; a run with a withheld preview is told by its standing execution; the panel of a view that
cannot be loaded now has its name.

**Fail-before on 83748522.** The two offline route test files of this round, on that engine code, with only the test support
and one missing constant carried over: 49 fail and 88 pass. Of the 49, one fails for a missing name, and four because the list
now always states what it covers. The other 44 fail by behaviour. The library faults (A L2, L3, L4, L9) were shown there by
the audit's own probes, which I read and did not run; the mutants below stand for their guards.

**Removal mutants, all killed:** 43 for this round's guards, 8 more for the shared use check and the control reader, and 27 of
the first run's 36 again; the other 9 had no such text left and their successors are among the 43 and 8.

**CI 52910684397 on 83748522** (reported by the coordinator, log read): 15954 passed, 3 skipped, 5 errors, all five in the setup
of `test_normalization_store_pg.py`. `test_normalization_pg.py` (17) passed. The checker, browser and validator did not run.
The fixture was wrong, not the engine: it set the tenant on the seed connection and left that transaction open, and
`NativeWorld.seed` makes only an idle connection SERIALIZABLE, which `accept_registration` requires. It now commits first and gives
the connection its default isolation back after the seed, as `test_normalization_pg.py` does. The store still runs at READ COMMITTED.
The rest of the file was compared with that one and no other setup fault was found. Eleven of its 13 cases then ran
over a stand-in for the server (the table's statements with a JSON round trip, uniqueness checked at COMMIT, a control snapshot
per transaction) and passed. That is no PostgreSQL evidence. The other two, two callers at once and the lock timeout,
need real locks and were only read.

**Ran on this host:**
- `make lint` whole, on the final code: exit 0.
- Offline: own suites, semantic eligibility, native acceptance, canonical commits, dependency rules and egress boundary, on the
  final engine code: 1658 passed. Before the last change to `controls.py`: normalization, execution, eligibility, security,
  architecture and egress boundary 2274 passed; workbench and harness 1953 passed, 1 skipped (Linux only); the review checker's
  tests with `tests/architecture` 719 passed.
- 246 frontend unit tests. Chromium: 86 passed in 15 spec selections, then the 10 of `normalization.spec.ts` again at the end.

**Not run:** PostgreSQL. Three guarded tries (the first before 06:27Z, then 06:33Z and 06:48Z) were refused with exit 75 for
memory (29, 31 and 30 % free; 35 needed). So the 13 cases of `test_normalization_store_pg.py` and this round's kernel changes on
PostgreSQL wait for hosted CI. The audit's `test_probe_res01e_pg.py` did not run either; its `test_pg2` asserts the behaviour that
ADR-281 replaces. The browser specs that need PostgreSQL were not run.

## 2026-12-31T07:37:03Z — repair round 2 (ADR-282)

Branch `res01e-fix2` from 5cc16cd4. Input: the re-review (2 major, 7 minor). Each finding was confirmed by reading or by a test
before it was fixed.

| finding | disposition |
|---|---|
| major 1 | fixed: an exact result is told by its own record, with a stated notice; three statements corrected (ADR-282 §1, §8; D-RES01E-3 (8)) |
| major 2 | fixed: every scope observed once, ascending, before any run is judged; the second judgement runs again on a deadlock or serialization failure, three times at most |
| minor 1 | fixed as decided: only later uses that have not ended count; the end that remains is stated (ADR-282 §4; D-RES01E-3 (9)) |
| minor 2 | fixed: the answer is built after both transactions and the connection have ended; waits, readers against a writer and the privilege stated (ADR-282 §3; D-RES01E-2) |
| minor 3 | fixed: D-RES01E-3 restated in one note with ten readings; every quotation checked by script against the file it names |
| minor 4 | fixed: both tests added; the length check that no real store could reach is gone |
| minor 5 | fixed: signed history cursors over the entries; 410 when they changed |
| minor 6 | fixed: the filter asks on submit |
| minor 7 | recorded: ADR-282 §3 |

**Found beside the report.** ADR-281, and the note that the re-review accepted, said that a run hidden by a moved policy epoch can be
served again under a new use. It cannot: the activation states the epoch and the control generation, and belongs to the effect.
`test_after_the_epoch_moved_no_renewed_use_serves_the_effect_again` shows it (ADR-282 §7). This changes D-RES01E-3 (5).

**Fail-before on 5cc16cd4.** The five offline test and support files of this round on that engine code, with only the new code's constant
carried over: 27 fail, 244 pass. Four of the 27 fail because `KeptRuns.read` had no fifth argument; the other 23 fail by behaviour.

**Removal mutants:** 30, one or more for each new guard, all killed.

**Ran on this host:** offline 1862 passed (normalization, semantic eligibility, workbench normalization and jobs, architecture, egress
boundary); `make lint` whole, exit 0; 246 frontend unit tests; Chromium: `normalization.spec.ts` 10 passed at the end,
`refresh-acquisition` and `document-extraction` passed with the same panel. Eleven single-connection bodies of the store tests passed
over a stand-in for the server, which is no PostgreSQL evidence.

**Not run:** PostgreSQL. Both guarded tries were refused with exit 75 for memory (28 and 27 % free; 35 needed). So the 15 cases of
`test_normalization_store_pg.py` have not run here. Two of them are new and need real locks: a page over several bases against a
writer of their scopes, and a read that waits behind a writer. That the first deadlocks on 5cc16cd4 was not shown by a run. The
result of CI on 5cc16cd4 had not reached this worker.

**Validator:** tree mode and `--range 9f442942..HEAD` both without violations.

## 2026-12-31T08:10:01Z — CI on 5cc16cd4 (repair round 1)

Reported by the coordinator: CI 52919304103 on 5cc16cd4 succeeded in 70 minutes. Python 16,047 passed and 3 skipped, checker 356, Chromium
175, validator clean in both modes. The bodies of `test_normalization_store_pg.py` as of that head ran there for the first time and all
passed, as did `test_normalization_pg.py` (17). The two real-lock tests that repair round 2 added have **not** run yet, nor have the
engine changes of rounds 2 and 3 on PostgreSQL.

## 2026-12-31T08:10:01Z — repair round 3 (ADR-283)

Branch `res01e-fix2` from 1e8443ad. Input: the second re-review (1 major in the records, 6 minor).

| finding | disposition |
|---|---|
| major 1 | corrected by text as decided; code unchanged; `test_a_moved_control_generation_ends_replays_and_no_read` pins it (ADR-283 §1, AGENTS, D-RES01E-3 (5)). No design text asks for the generation at a read; the nearest are named in the ADR |
| minor 1 | fixed: the clock is read again after the last scope was observed, and each witness is asked at its own moment |
| minor 2 | statement corrected (ADR-283 §3, `store.py`); that owner is unchanged |
| minor 3 | test added: each try ends the failed transaction before the next begins |
| minor 4 | fixed: every result found by its digest has one notice, whichever record has it |
| minors 5, 6 | D-RES01E-3 restated in one note with all ten readings; 5, 8 and 9 corrected; quotations checked by script |

**Found beside the report.** The one landed writer that raises a policy epoch also refuses a scope that holds data, so no landed code moves the
epoch under a run today. The note says so.

**Fail-before on 1e8443ad.** The two test files of this round on that engine code, with the new constant and the new form of
`released` carried over: 14 fail, 138 pass. Five are the use that ends during the wait, nine the notice. The test for minor 3 passes there, as
it should: the code was right and untested. Its mutant fails it. The test for major 1 passes there too, since it pins what the code does.

**Removal mutants:** 9, all killed; two of them were first refused for memory and run again.

**Ran on this host:** offline 1872 passed (the same suites as in round 2); `make lint` whole, exit 0; 246 frontend unit tests;
`normalization.spec.ts` 10 passed. Only that spec changed in the frontend.

**Not run:** PostgreSQL, as briefed. `test_normalization_store_pg.py` was adapted to the new form of `released` in two lines. Eleven of its
bodies that need one connection passed over the stand-in for the server, which is no PostgreSQL evidence.

**Validator:** tree mode and `--range 9f442942..HEAD` both without violations.

## 2026-12-31T08:12:08Z — coordinator check of repair round 3

The second re-review ended CHANGES REQUIRED, small, and asked for a check of its major against probe e1 instead of a third re-review. The coordinator read 1e8443ad..2850389f in full: `test_a_moved_control_generation_ends_replays_and_no_read` pins what e1 observed, and ADR-283 §1, the AGENTS note and D-RES01E-3 (5) say the same. The two changed offline files ran again: 152 passed. The two real-lock tests of round 2 run first in hosted CI on the ready head.

## 2026-12-31T09:06:01Z — coordinator: CI on the first ready head, and one test corrected

- ci: fail 52929435195 on b3b311be: 16090 passed, 3 skipped, 1 failed. Checker, browser and validator did not run.
- The failed test is `test_a_read_behind_a_writer_waits_only_so_long_and_is_then_unknown`, in its first run on PostgreSQL. It expected `current_use_unknown`; the store answered 503 `dependency_unavailable`. The engine does what ADR-283 (Consequences) says: the server ends the transaction in which the wait timed out, and the clock of round 3, which is read after the wait, asks the database. The answer is a 503 in both cases, and nothing is told.
- Changed: that test only. It expects the 503, that the run is told again once the writer has let go, and is renamed `…_and_is_then_unavailable`. No engine code changed.
- The other real-lock test, a page over several bases beside a writer of their scopes, passed in its first run.
