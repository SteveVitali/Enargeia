# DATA03B — Atomic generation publication and serving-head administration

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-02T02:15:45Z (dispatch to this worker)
Closed: 2027-01-02T02:48:58Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/162_DATA03B__atomic-generation-publication-and-serving-head-administration.md with its dispatch note, plus briefs/data03b.md and briefs/worker-common.md.
Base: f32d6499. Branch: data03b-work in /Users/stevenvitali/Enargeia-wt/data03b (one worker, its context compacted several times).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data03a`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

The ticket and dispatch note; the DATA03B packet (companion by its selectors, owning sections, schema.sql, requirements, the A3 clarification and binding); canonical §8, §11.1, §11.3, §11.4; 08 §4, §4.5, §5, §6, §7; 10; the D201 and E201 shapes of the eleven operations; D201 `x-semantic-rules`, `schema_examples/13`, `digest_vectors/5` and `/6`, `current_use_bindings/serve`; the O208 phase cases; the DDL of every table that is read or written; the packages that the code consumes. DEFERRALS.md was read whole in four parts by four read-only helpers; the worker read their reports and the rows named in the dispatch note.

**Not read in full**: LEDGER.md beyond its head and end, the manifest, AGENTS.md lines about landed packages that are not used here, SETUP.md, `architecture.md`, `conventions.md`.

## Requirements

- **REQ-P2-EPI-0003** (canonical version with its change and audit publication atomically, idempotent recovery): TX-P, its effect key, `recorded`.
- **REQ-P2-ELE-0008** (a release bound to an immutable basis, current withdrawal effective over it): the manifest, `require_rows`, the judgement at each telling.
- **REQ-P2-ARCH-0001** (one writer, exact binding, commit vector for each scope, current control; proof by crash, race, wrong component and stale policy): the package as a whole.

Each is engineered with written tests. None of those tests has run, and the runtime, staging, source and human layers of each are unperformed.

## Acceptance criteria

- **AC1 (engineered): met.** One writer of releases; digests, schemas, jobs, commits, components and lineage come from their landed owners.
- **AC2 (fixture-verified): met-engineered(D-DATA03B-6).** The oracle table is in ADR-324 §5, the A3 table in ADR-327; each has a case for each way in which it becomes false. None has run.
- **AC3 (staging-verified): met-engineered(D-DATA03B-3, D-DATA03B-6).** Eleven routes and two views, with the empty collection, the exact precondition, current refusals and a lost answer. Nothing is connected in the shipped runtime.
- **AC4 (staging-verified): met-engineered(D-DATA03B-3, D-DATA03B-6).** Changed digest, stale head, stale fence, changed epoch, barrier, ended use, open repair, cancellation before and after, lost COMMIT, the same effect again, unusable root.
- **AC5: met.** Gap table below. Synthetic fixtures only; no actual J01.

| oracle | layer |
|---|---|
| `schema_examples/13`, `digest_vectors/5` and `/6`, `current_use_bindings/serve` | behaviour (`test_manifests.py`, `test_gates.py`) |
| the component digests, locators and references of the example | schema only: placeholders |
| the A3 binding with its four current fields; the negatives of D-DATA00F1-4 | behaviour (`test_fixed_generation.py`); the order A0 to A6 is not run |
| O208 `phase_cases`: the two about a claim | behaviour (`test_release_commands.py`); the other nine are of phases that a publication does not have |

## Plan

1. Library: manifest, references, validation, TX-P, operations, telling, comparison, fixed generation. 2. Owner, routes. 3. Views. 4. Mutants, self-review. 5. ADRs, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Manifest, references, gates, attempts, fixed generation | `tests/engine/generation_releases/` (offline) | **no** |
| TX-P on PostgreSQL | `test_publication_pg.py` | **no** |
| A rebuild under a published head | `tests/engine/canonical_projections/`, `tests/engine/workbench/indexes/` (changed) | **no** |
| Eleven routes against the wires | `tests/engine/workbench/generation_releases/` | **no** |
| The mounted owner on PostgreSQL (3) | `test_stored_releases_pg.py` | **no** |
| Dependency table, seals, disabled kernel, synthetic import | `tests/architecture`, `test_producer_seals.py`, `test_disabled_kernel.py`, `test_generation_inputs.py` (changed) | **no** |
| The record configuration (5) | `frontend/tests/unit/operations/release-records.test.ts` | yes |
| The views by keyboard, axe, reflow (4) | `frontend/tests/browser/releases.spec.ts` | **no** |

## Deviations and incidents

- **Nothing can be published outside tests**: no landed owner states the resolution view, the coverage, the exact compiler or the serve uses (ADR-324 §3, D-DATA03B-1).
- **A scope before its first commit is not in a release**, and a vector of several commit groups cannot be published (ADR-324 §4). The dispatch note asked for an explicit zero with its proof; nobody gives the proof.
- **The `text` component is not built**: no text configuration is registered (ADR-324 §4, D-DATA03A-1).
- **Landed code changed**: a rebuild asks for the published heads (`engine.canonical_projections`, `arch_c10_4` accepts one release in `basis_refs`); the corpus turns an unreadable binding into its own error (ADR-327); the shared record view opens an entry by its own name.
- **Found in self-review**: a reader's snapshot is READ ONLY, so locking a scope to share would have failed in it. Readers lock nothing now, with an offline and a database case.
- **Found while the ADRs were written**: a sentence that was not in the design stood in a draft as a quotation. It was removed, and the quotations were checked against their places.
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint` whole: exit 0 on the final code (ruff, format, mypy over 785 files, the wire, TypeScript, ESLint, prettier, the review checker's inventory, map and live).
- Frontend unit tests: 262 passed, 0 failed. One sentence of the index view's introduction changed after that run; lint passed after it.
- Direct calls of the library, which are no tests and are not kept: the seven reads over records in memory for a generation without a candidate; digests of the example.
- Every statement and insert was read against the DDL with its CHECKs, foreign keys and triggers.
- Transfer, gzip: `workbench.js` 150,090 bytes (150,054 before), the page 9 bytes more; `record-views.js` 5,589 of 8,192. The mounted total was not measured: about 45 bytes more than before, of a margin of about 500.
- **No Python test, database case, browser spec or mutant of this ticket has run.** Each try of the shared runner was refused with 75 (14 to 16% of memory free, 22 needed). So every expectation in the new and changed Python tests and in the spec is unproven.
- Owed, offline: `tests/engine/generation_releases`, `tests/engine/workbench/generation_releases`, `tests/engine/canonical_projections`, `tests/engine/workbench/indexes`, `tests/engine/canonical_commits`, `tests/engine/native_acceptance`, `tests/engine/synthetic`, `tests/engine/execution`, the other suites of `tests/engine/workbench`, `tests/architecture`, the egress and interpreter boundaries.
- Owed, with a database: `test_publication_pg.py`, `test_stored_releases_pg.py`, and the landed cases of `canonical_projections` and `workbench/indexes`.
- Owed, in Chromium: `releases.spec.ts` (4), `indexes.spec.ts`, `layout-accessibility`, and every spec that uses `RecordPanel`.
- Owed, mutants: all 84 offline and all 31 `pg` in `docs/build/reports/DATA03B-proof/mutants.py`. Each anchor was checked to occur exactly once, and each mutant to be valid Python.
- Time added, estimated and not measured: about 10 s offline, 40 to 60 s with a database (about 24 cases, one copy each), 20 s in Chromium.
- Validator (CI-pinned) against f32d6499: 0 violations in tree mode (19 warnings) and in range mode.

## Gap table

| gap | disposition |
|---|---|
| Who states the resolution, coverage, compiler and serve uses; empty scopes | D-DATA03B-1 |
| The digest of several commit groups | D-DATA02A-6 (REC.2) |
| A reader of rows that asks `require_rows` | D-DATA03B-2 (174) |
| Connection of the owner, the worker, the scopes, the consumer domain; grants | D-DATA03B-3, F-018 |
| Readings for the operator | D-DATA03B-4 |
| Large manifests over HTTP | D-DATA03B-5, D-SEM01B-8 |
| Everything that has not run | D-DATA03B-6 |
| Who reads the publication outbox | D-DATA03B-7 |
| The text component | D-DATA03A-1 |
| Complete readiness | D-PROOF03A-3 (PROOF03B) |
| Segments, query compiler, sessions, repairs over HTTP, closures | 163, 174, 175, 165, 166 |
| Composed stateful acceptance, A0 to A6 | DATA08 (198), PROOF04 |
| Code map and conventions (B45) | followed: architecture.md has the packages; names by responsibility |
| Operating clauses | dates from `date -u`; harness in the header and trailers; append-only records; layers stated; hosted CI is the coordinator's |
