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
