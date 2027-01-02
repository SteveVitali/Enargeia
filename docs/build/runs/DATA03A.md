# DATA03A — Typed canonical projections and component construction

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-01T17:19:45Z (dispatch)
Closed: 2027-01-01T18:01:46Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/161_DATA03A__typed-canonical-projections-and-component-construction.md with its dispatch note, plus briefs/data03a.md and briefs/worker-common.md.
Base: 594f2b56. Branch: data03a-work in /Users/stevenvitali/Enargeia-wt/data03a (one worker, its context compacted once or more).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res01d`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

The ticket and dispatch note; the DATA03A packet (the companion by its selectors, through a script); canonical §8, §10.2, §11.1, §11.3; 08 §4, §4.3, §5, §7.2; 09 §7.1; 10; the D201, C202 and E201 shapes of the six operations; D201 `x-semantic-rules` 5, 12, 13, 20, 29,
`native-payload-loss` and `schema_examples/13`; the storage SQL of the assertion, index, generation, maintenance and artifact tables; the packages that the code consumes.

**Not read in full**: DEFERRALS.md (the rules, the headings and every line about a row of the dispatch note were read), LEDGER.md beyond its head and end, the manifest, AGENTS.md lines about landed packages that are not used here, SETUP.md, the implement-spec skill,
parts of owning-sections.md, `architecture.md`, `conventions.md`.

## Requirements

Contributor only.

## Acceptance criteria

- **AC1 (engineered): met.** One place decides what an index holds; one builder; schemas, digests, jobs, commits and lineage come from their landed owners.
- **AC2 (fixture-verified): met-engineered(D-DATA03A-5).** The oracle table below has a case for each way it becomes false. None has run.
- **AC3 (staging-verified): met-engineered(D-DATA03A-4, D-DATA03A-5).** Six routes and one view. Nothing is connected in the shipped runtime.
- **AC4 (staging-verified): met-engineered(D-DATA03A-4, D-DATA03A-5).** Stale target, changed epoch, exhausted, absent and unknown root, a repeated key with a changed member, a lost answer, a lost COMMIT, a cancelled job, a stale fence, a failed build that is undone.
- **AC5: met.** Gap table below. Synthetic fixtures only; no actual J01.

| oracle | result here | layer |
|---|---|---|
| `native-payload-loss`: a guessed scalar beside an unchanged receipt | `not_projected`; the reading refuses; no operator is covered | behaviour (`test_index_rows.py`, `test_coverage.py`, `test_generations_pg.py`) |
| the same: a guessed missing state; a guess with its own receipt | the same | behaviour |
| the same: an enum code | one more native value; its shape is the contract's | schema only |
| `schema_examples/13`: four components, all required | `row-query/1` needs exactly these; a generation has them | behaviour (`test_kinds.py`, `test_generations_pg.py`) |
| a missing, altered or optional component; another compiler; an altered manifest | `generation_records_differ` | behaviour (`test_generations_pg.py`) |
| a component of another snapshot, schema or vector | cannot be built: all come from one reading; a record that says so differs from its rows | behaviour |
| its example digests and locators | placeholders of the example | schema only |

## Plan

1. Index rows, receipt, version 2. 2. Kinds, coverage, components, generations. 3. Operations as kernel jobs. 4. Owner, routes, view. 5. Database cases. 6. Mutants, self-review, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| What a row holds, the receipt, the operators, the oracle | `tests/engine/semantic_acceptance/test_index_rows.py`, `test_rows.py`, `test_reading.py` | **no** |
| The same on PostgreSQL | `test_rows_pg.py`, `test_acceptance_pg.py` | **no** |
| Kinds, coverage, components, generations, states, one attempt | `tests/engine/canonical_projections/` | **no** |
| Generations and operations on PostgreSQL | `test_generations_pg.py`, `test_operations_pg.py` | **no** |
| Six routes against the wires | `tests/engine/workbench/indexes/` | **no** |
| The mounted owner on PostgreSQL (2) | `test_stored_indexes_pg.py` | **no** |
| The record configuration | `frontend/tests/unit/operations/index-records.test.ts` | yes |
| The view by keyboard, axe, reflow (5) | `frontend/tests/browser/indexes.spec.ts` | **no** |

## Deviations and incidents

- **Landed expectations changed** (ADR-316 §5): identifiers and unknown temporal literals are held now, and the version and the receipt are new. No pinned fixture, digest or SQL changed.
- **Found while the mutants were written**: an extent whose end is stated under the state `unknown` was held without that end, in the landed code too. Fixed here; D201 rule 5 forbids such an extent and nobody refuses it (note on D-RES01B-4).
- **Found in self-review**: one comment and one ADR quoted a sentence that the packet does not have. The quotations were then checked against their places.
- No ticket builds the text, spatial and vector components (D-DATA03A-1).
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint` whole: exit 0 on the final code (ruff, format, mypy over 762 files, the wire, TypeScript, ESLint, prettier, the review checker's inventory, map and live).
- Frontend unit tests: 257 passed, 0 failed.
- Direct calls of the library from scripts, which are no tests and are not kept: projection, receipt, coverage and component digests over built rows; every read over records in memory, each answer valid against its E201 wire, in the states stale, staging and valid.
- Every new statement and insert was read against the DDL with its CHECKs, foreign keys and the trigger `check_assertion_semantics`.
- Transfer, gzip: `workbench.js` 149,718 bytes, its styles 1,956, the account script 489, the page about 1,415: about 153,080 of 153,600. `record-views.js` 4,793 of 8,192.
- **No Python test of this ticket has run.** Each try of the shared runner was refused with 75 (14 to 15% of memory free, 22 needed; 12.5 to 13 GiB of swap, 10.5 allowed). So every expectation in the new and changed tests is unproven.
- Owed, offline: `tests/engine/canonical_projections`, `tests/engine/workbench/indexes`, `tests/engine/semantic_acceptance`, `tests/engine/canonical_commits`, `tests/engine/reconciliation`, `tests/engine/content_inspection`, `tests/engine/causal_lineage`, `tests/engine/relation_planning`, the other suites of `tests/engine/workbench` (`test_workbench_server.py` among them), `tests/architecture`, `tests/engine/egress/test_library_boundary.py`, `tests/engine/execution/test_disabled_kernel.py`, `tests/engine/interpreter/test_library_boundary.py`.
- Owed, with a database: `test_generations_pg.py`, `test_operations_pg.py` (`tests/engine/canonical_projections/`), `tests/engine/workbench/indexes/test_stored_indexes_pg.py`, the changed `test_rows_pg.py` and `test_acceptance_pg.py` of `tests/engine/semantic_acceptance/`, and every landed case over the act's index rows.
- Owed, in Chromium: `indexes.spec.ts` (5), `layout-accessibility`, `common-inspection`.
- Owed, mutants: all 76 offline and all 23 marked `pg` in `docs/build/reports/DATA03A-proof/mutants.py`. Each anchor was checked to occur exactly once, and each mutant to be valid Python.
- Time added, estimated and not measured: about 10 s offline, 30 to 40 s with a database (about 45 cases over four copies of a state that other suites share), 20 s in Chromium.
- Validator (CI-pinned) against 594f2b56: 0 violations in tree mode (only warnings about older tickets) and in range mode.

## Gap table

| gap | disposition |
|---|---|
| Text, spatial and vector components | D-DATA03A-1 |
| A later projection version under a served generation | D-DATA03A-2 (162) |
| Readings for the operator | D-DATA03A-3 |
| Connection of the owner, the worker and the coverage | D-DATA03A-4 |
| Everything that has not run | D-DATA03A-5 |
| An index by subject and predicate | D-RES01C-3 |
| Publication and release heads; segments; the query compiler | DATA03B (162), DATA06A (163), RES02A (164) |
| Closures, and a correction that is accepted | RES04C (166) |
| Composed stateful acceptance | DATA07 (184), DATA08 (198) |
| Code map and conventions (B45) | followed: architecture.md has the package; names by responsibility, one import path for each symbol |
| Operating clauses | dates from `date -u`; harness in the header and trailers; append-only records; layers stated; hosted CI is the coordinator's |

## Repair round 1 (2027-01-01T18:59:53Z)

After the independent review (3 major, 12 minor) and the audit (5 medium, 11 low) of 0ac97f40. Base 0ac97f40. Decision: ADR-321. Requirements and the verdicts of the acceptance criteria are unchanged, and for this round's code they wait for the first test run. Each finding was confirmed by reading the code.

| finding | answer (ADR-321) | the test that shows it |
|---|---|---|
| R-M1 | fixed (§4): the index owner is on the kernel's list with its five names. Of the other whole-tree scans, one more missed the package: the list of seal writers | `test_disabled_kernel.py`, `test_producer_seals.py` |
| R-M2, A's 2nd expected failure | fixed (§10): each case that registers a job has its own root | `test_stored_indexes_pg.py`, `test_operations_pg.py` |
| R-M3, A1 | fixed (§1): a recorded vector is read by its own cut | `test_generations_pg.py` (a later commit in the scope, the first in another, a closure after the cut, a second tenant), `test_stored.py`, `test_inspection.py` |
| R-1 | fixed (§9): what is closed by the cut is not counted; the digests keep it | `test_coverage.py`, `test_generations_pg.py` |
| R-2 | fixed (§8): receipts compared by digest | `test_generations.py`, `test_generations_pg.py` (altered, gone) |
| R-3 | fixed for what is read (§2); mapping and resolution are D-DATA03A-6 | `test_generations.py` (another definition) |
| R-4 | corrected (ADR-321, "Who builds what is missing"; DEFERRALS) | `test_kinds.py` |
| R-5 | corrected (§8): the DDL's four states | `test_generations.py` (failed, abandoned) |
| R-6, A2 | fixed (§2): the registry is pinned; revisions; `restore` | `test_generations.py`, `test_index_rows.py`, `test_generations_pg.py`, `test_rows_pg.py` |
| R-7, A5 | fixed (§5): another stated type is `native_only`; `relation_scope` is named as not held; `traverse` stays | `test_index_rows.py` |
| R-8, A6 | fixed (§7): the tenant's lock first, without waiting; 409 also while a job runs | `test_operations.py`, `test_operations_pg.py` |
| R-9, A15 | corrected (§8): the cost is stated, the statements are not faster | none |
| R-10 | fixed (§8): judged by the generation at the last commits | `test_generations.py`, `test_generations_pg.py` |
| R-11 | fixed: a second tenant and a later commit in one database | `test_generations_pg.py` |
| R-12 | done: the whole of DEFERRALS.md was read (below) | none |
| R's note on `complete_for` | said (§9) | `test_coverage.py` |
| A3 | fixed (§3): no number under a told digest | `test_index_disclosure.py` |
| A4 | fixed (§5): a cell that states nothing is accepted; a `/1` body stops no rebuild | `test_index_rows.py` |
| A7 | fixed (§6): one general code; the exact one in `arch_c11_2` | `test_index_disclosure.py`, `test_operations.py` |
| A8 | fixed (§7): nothing unwritten stays unknown; `recorded` never raises | `test_operations.py` |
| A9 | fixed (§5): `lineage_ref` compared | `test_stored.py`, `test_generations_pg.py` |
| A10 | fixed (§7): an open operation is found wherever it stands | `test_inspection.py`, `test_operations.py` |
| A11 | fixed (§8): the size is judged before the write | `test_generations.py` |
| A12 | fixed (§7): the lease is renewed while rows are read | `test_stored.py` |
| A13 | fixed (§7): an ended job ends in the history | `test_index_reads.py`, `test_operations.py`, `test_operations_pg.py` |
| A14 | fixed (§7): `vector_too_wide` with its own words | `test_index_commands.py`, `test_stored.py` |
| A16 | fixed (§7): 200 of 200 is whole; a cursor breaks once in 100 operations | `test_index_reads.py`, `test_inspection.py` |
| A's 1st expected failure (`explicit_null`) | fixed: the kind is `text`, and every case that damages rows asserts how many it changed | `test_generations_pg.py` |

No finding was wrong. The mutants that the review expected to survive: each of the worker's three and the reviewer's ten is in the list and has a case. They have not run.

Found by this worker, in neither report:

- **The names of real generations and operations had a colon, and no route takes one.** The components of a real generation and the job of a real operation were 404. Fixed; `test_every_name_that_is_given_can_be_asked_for`. Landed jobs of other owners have the same fault: D-DATA03A-7.
- `test_producer_seals.py` had no writer for this package's seal, so one of its cases would probably fail on 0ac97f40 too.
- A landed statement in `test_acceptance_pg.py` repointed a link without its type, which the fixture's new link types would have refused. Its statement sets both now.

DEFERRALS.md was read whole for this round (2,868 lines), in four parts by four read-only helpers that each reported its part as read in full. The worker read their reports, and every line of D-RES04B-8 with its notes.

What changed outside the package: one reserved kind in `engine/canonical_commits/artifacts.py`; what a link and an empty cell give in `engine/semantic_acceptance`.

Evidence:

- `make lint` whole: exit 0 on the last code of this round (ruff, format, mypy over 765 files, the wire, TypeScript, ESLint, prettier, the review checker's inventory, map and live).
- Frontend unit tests: 257 passed, 0 failed. `frontend/src` did not change, so the sizes did not either: shell about 153,080 of 153,600 bytes, `record-views.js` 4,793 of 8,192.
- **No Python test, database case, browser spec, mutant or probe of this round has run.** Each of five tries of the shared runner was refused with 75 (14 to 16% of memory free, 22 needed; 13.4 to 13.7 GiB of swap, 10.5 allowed). So every expectation in the new and changed tests is unproven, and no finding was confirmed by a failing test: all were confirmed by reading.
- Direct calls of the library from scripts, which are no tests: no told digest gives a number away, while the same search finds the counts in the records that are not told; a history of 200 and of 201; a cursor across new operations; an account and a manifest that are sealed rightly and name something else.
- Owed beside the suites of the first round: `tests/engine/execution/test_disabled_kernel.py`, `tests/engine/canonical_commits/test_producer_seals.py`, `tests/engine/causal_lineage/test_lineage_pg.py` (a helper moved), and every mutant: 119 offline and 31 `pg` (new: offline 76 to 118, `pg` 23 to 30; changed: offline 14, 15, 44, 55, `pg` 10, 11, 12, 16, 21). Each anchor occurs exactly once and each mutant is valid Python.
- Time that the round's tests add, estimated and not measured: about 5 s offline and 10 to 20 s with a database (one more copy for a module, three for single cases, about 20 cases, two waits of 0.1 s).

Gaps: D-DATA03A-6, D-DATA03A-7.

## Hosted CI (2027-01-02T02:07:31Z)

- ci: 53177721375 on 0ac97f40 failed on 11 tests (18,361 passed); 53184922155 on 851371ca was replaced by a later push; 53186440090 on 01e4ae22 failed on one wrong expectation (18,503 passed); 53193858909 on 56780c68 failed on one browser test, which found a fault of the page (18,504 passed in Python and PostgreSQL, Chromium 208 of 209); attempts 1 and 2 of 53201840580 on 3a32f647 were stopped by the 90-minute limit with nothing failed (F-061); 53225334417 on d43b79b1 passed (18,506 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 209, validator clean in both modes).
- Not run anywhere, because the host refuses local runs for lack of memory: the 121 offline and 31 `pg` removal mutants, and the probes of the reviewer and the auditor.
