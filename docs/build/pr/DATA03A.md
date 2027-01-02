PR-Identity: DATA03A

# DATA03A: what the indexes hold of each accepted assertion, and the components of one generation

Mounts six operations over a new library, `engine.canonical_projections`, with one view that is loaded on demand:

- `GET /v1/engine/indexes`, `/{id}` and `/{id}/history`: all six kinds of index, always, and why three of them cannot be built.
- `POST /v1/engine/indexes/{id}/rebuild` and `/validate`: record one operation, which one job of the kernel runs.
- `GET /v1/engine/generations/{id}/components`: the components of a generation.

**No Python test, database case or browser spec of this PR had run when it was written**: the host refused each try for lack of memory. Hosted CI is their first run.

**Nothing is connected in the shipped runtime**, so each route is a typed 503. There is no worker, grant or migration. Nothing here publishes a generation or moves a head; that is DATA03B's.

## What to review

- `engine/semantic_acceptance/projection.py` and `index_rows.py`: what a row may say of a body, and the receipt that is computed from both.
- `engine/canonical_projections/stored.py`: the SQL that finds every accepted assertion at a cut.
- `generations.py`: a build, its repeat, and the comparison.
- `operations.py`: one operation as one kernel job; a refused build; a COMMIT that does not answer.
- `engine/workbench/indexes/`: what is told, and the target of a command.
- ADR-316 (rows and receipt), ADR-317 (coverage), ADR-318 (components, states), ADR-319 (jobs), ADR-320 (the operations).

## Points worth a second look

Written with the first version. Where the section on repair round 1 says something else, that section holds.

- **Landed tests changed their expectations**: source links, identifiers and unknown temporal literals are held now, under `assertion-index/2` (ADR-316 §5).
- **`valid` is not published.** It says that the newest generation holds the last commits. Every answer repeats what it does not say.
- **No count of assertions is told.** The vector and the component digests are, because the contracts require them (D-DATA03A-3).
- **Rows are written again in place.** That is safe under one projection version. A later one needs DATA03B's rule first (D-DATA03A-2).
- **Index work runs as a job of the kind `publish`**, since G4 has no other (D-DATA03A-3).
- **A rebuild is one transaction** of at most 5,000 assertions, 1,000 groups and 64 MiB. Beyond that it is refused whole.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met-engineered(D-DATA03A-5). AC3 and AC4 staging: met-engineered(D-DATA03A-4, D-DATA03A-5). AC5: met.
- Contributor only; no requirement is claimed.

## Evidence of the first version

The numbers of round 1 are in its own section.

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
- Validator (CI-pinned) against 594f2b56: 0 violations in tree mode (only warnings about older tickets) and in range mode.

## Deferrals

Opened D-DATA03A-1 to -5. Closed none. PARTIAL: D-DATA02D-4, D-DATA02D-8, D-RES04A-1. Notes on D-DATA02D-3, D-RES01C-3, -5, D-RES01B-4, D-RES04A-4, D-DATA02E-1 to -7 and D-RES01D-1 to -6.

## Repair round 1 (ADR-321)

After the independent review (3 major, 12 minor) and the audit (5 medium, 11 low) of the first head. What changed in behaviour:

- **A recorded vector is read by its own cut.** The first commit in a new scope no longer spoils the earlier generations. Whoever chooses a vector names every scope.
- **A generation pins what the registry had.** After a registration a rebuild is another revision, and `restore` writes damaged rows again as the named generation had them.
- **No digest that is told covers a count**, and a failure that depends on the assertions is told as `refused`.
- **A link keeps what its source said**: another stated target type is not held, and the receipt names the relation scope as not held. A cell that states nothing is accepted.
- **The tenant's lock comes first and is not waited for**: a second command is 409 also while a job runs.
- **Names have no colon.** Before, no route took the name of a real generation or operation.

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

Found by this worker, in neither report:

- **The names of real generations and operations had a colon, and no route takes one.** The components of a real generation and the job of a real operation were 404. Fixed; `test_every_name_that_is_given_can_be_asked_for`. Landed jobs of other owners have the same fault: D-DATA03A-7.
- `test_producer_seals.py` had no writer for this package's seal, so one of its cases would probably fail on 0ac97f40 too.
- A landed statement in `test_acceptance_pg.py` repointed a link without its type, which the fixture's new link types would have refused. Its statement sets both now.

Evidence of the round:

- `make lint` whole: exit 0 on the last code of this round (ruff, format, mypy over 765 files, the wire, TypeScript, ESLint, prettier, the review checker's inventory, map and live).
- Frontend unit tests: 257 passed, 0 failed. `frontend/src` did not change, so the sizes did not either: shell about 153,080 of 153,600 bytes, `record-views.js` 4,793 of 8,192.
- **No Python test, database case, browser spec, mutant or probe of this round has run.** Each of five tries of the shared runner was refused with 75 (14 to 16% of memory free, 22 needed; 13.4 to 13.7 GiB of swap, 10.5 allowed). So every expectation in the new and changed tests is unproven, and no finding was confirmed by a failing test: all were confirmed by reading.
- Direct calls of the library from scripts, which are no tests: no told digest gives a number away, while the same search finds the counts in the records that are not told; a history of 200 and of 201; a cursor across new operations; an account and a manifest that are sealed rightly and name something else.
- Owed beside the suites of the first round: `tests/engine/execution/test_disabled_kernel.py`, `tests/engine/canonical_commits/test_producer_seals.py`, `tests/engine/causal_lineage/test_lineage_pg.py` (a helper moved), and every mutant: 119 offline and 31 `pg` (new: offline 76 to 118, `pg` 23 to 30; changed: offline 14, 15, 44, 55, `pg` 10, 11, 12, 16, 21). Each anchor occurs exactly once and each mutant is valid Python.
- Time that the round's tests add, estimated and not measured: about 5 s offline and 10 to 20 s with a database (one more copy for a module, three for single cases, about 20 cases, two waits of 0.1 s).

Opened D-DATA03A-6 and -7. Notes and corrections on D-DATA03A-1 to -5, D-DATA02D-4, D-RES01C-3 and D-RES04A-1.

## CI in three parallel parts (ADR-322, operator decision B78)

This PR also changes `.github/workflows/ci.yml`: Python, browser and records (lint, frontend unit tests, checker, validator) run side by side, and `check` passes only if all three did. `make test` runs the same commands as before. The 90-minute limit had stopped two runs of this PR in which nothing had failed (F-061).

## Hosted CI (replaces what the evidence above calls not run)

- **Hosted CI 53225334417 passed on d43b79b1 (repair round 1, the answers to the re-review, and CI in parallel parts): 18,506 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 209, validator clean in both modes.**
- Before it: 53177721375 on 0ac97f40 failed on 11 tests (18,361 passed); 53184922155 on 851371ca was replaced by a later push; 53186440090 on 01e4ae22 failed on one wrong expectation (18,503 passed); 53193858909 on 56780c68 failed on one browser test, which found a fault of the page (18,504 passed in Python and PostgreSQL, Chromium 208 of 209); attempts 1 and 2 of 53201840580 on 3a32f647 were stopped by the 90-minute limit with nothing failed (F-061).
- Not run anywhere, because the host refuses local runs for lack of memory: the 121 offline and 31 `pg` removal mutants, and the probes of the reviewer and the auditor.
- CI on the closing head is a condition of leaving draft.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
