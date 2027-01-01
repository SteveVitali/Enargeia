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

- **Landed tests changed their expectations**: source links, identifiers and unknown temporal literals are held now, under `assertion-index/2` (ADR-316 §5).
- **`valid` is not published.** It says that the newest generation holds the last commits. Every answer repeats what it does not say.
- **No count of assertions is told.** The vector and the component digests are, because the contracts require them (D-DATA03A-3).
- **Rows are written again in place.** That is safe under one projection version. A later one needs DATA03B's rule first (D-DATA03A-2).
- **Index work runs as a job of the kind `publish`**, since G4 has no other (D-DATA03A-3).
- **A rebuild is one transaction** of at most 5,000 assertions, 1,000 groups and 64 MiB. Beyond that it is refused whole.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met-engineered(D-DATA03A-5). AC3 and AC4 staging: met-engineered(D-DATA03A-4, D-DATA03A-5). AC5: met.
- Contributor only; no requirement is claimed.

## Evidence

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

🤖 Generated with [Claude Code](https://claude.com/claude-code)
