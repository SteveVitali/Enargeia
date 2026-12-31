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
