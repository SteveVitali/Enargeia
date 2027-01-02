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

## Repair round 1 (2027-01-02T04:09:51Z)

Order: briefs/data03b-fix1.md. Base 21522df4. Inputs: the independent review (R: 4 major, 12 minor), the adversarial audit (A: F1 to F17) and the failures of hosted CI 53241271977. Each finding was confirmed in the code first, and none was found wrong. The decisions are in ADR-330.

**Nothing of this round has run.** The host was reserved, so the order was to start no pytest, lint, type check or frontend test. Every new and changed test was read to its end against the code, the fixtures and the DDL.

| finding | answer | test |
|---|---|---|
| F1, R-M3: a head goes back | refused `generation_superseded` at the validation and under the head lock (ADR-330 §1) | `test_an_older_generation_never_takes_the_head` and `test_a_generation_without_a_scope_of_the_head_never_follows_it` (PostgreSQL); `test_publication.py` |
| F2, R-M2: one epoch for all scopes | the landed rule; readers are judged by the uses of now (§2) | `test_gates.py`; `test_scopes_at_different_epochs_publish_and_are_told_by_the_uses_of_now` (PostgreSQL) |
| R-M4: `release-record/1` | the exact body under its profile (§3) | `test_a_validated_generation_is_published_as_one_release`, `test_producer_seals.py` |
| R-M1, R-m11: corpus errors | both reads typed (§8) | `test_checkout.py` |
| R-m1: no receipt of the effect | one row, `accepted` (§4) | the same PostgreSQL case |
| F3: `arch_c04_6` tells of a withheld head | compares as no head (§5) | `test_stored_releases_pg.py`, `test_release_commands.py` |
| F4: `arch_c10_4` confirms a withheld head | the whole reference, one refusal (§5) | `test_index_disclosure.py`, `test_operations.py` of the projections |
| F9: 404 against 503 | everybody is asked, whatever was asked for (§5) | `test_gates.py`, `test_release_reads.py` |
| F5, R-m2: channels that stay | listed (§6) and asked (D-DATA03B-4) | none: a declaration |
| F6: a repair against TX-P | declared (D-RES04A-3); no cheap order closes it | none |
| F7, R-m4: comparisons | newest first, by key, seal checked | `test_a_comparison_is_kept_with_its_bound` (PostgreSQL), `test_the_newest_comparisons_are_told_and_whether_there_are_more` |
| F8, F16: completeness and cost | what is withheld does not decide the word below 1,000; one page is read whole. The scan of `body->>'tenant_id'` without an index stays: an index is a migration | `test_a_list_reads_one_page_and_says_truly_whether_it_is_whole` |
| F10, R-m7: epoch at the build | the build keeps it (§7) | `test_generations.py`, the PostgreSQL case over two epochs |
| F11: a failed last validation | said, and not offered (§7) | `test_a_generation_whose_last_validation_failed_says_so_and_is_not_offered` |
| F12: a dead job | told as ended | `test_an_operation_whose_job_ended_without_an_outcome_has_ended` |
| F13, R-m5, R-m6: locks and clock | read, lock, write; the clock after each lock (§9) | `test_gates.py`, `test_publication.py` |
| F14: a root that cannot work | refused at the admission | `test_a_publication_is_paid_by_the_root_that_its_candidate_names` |
| F15: the form names a wrong head | its version is left blank | `release-records.test.ts` |
| F17: all-zero digests | refused in every reference | `test_release_commands.py` |
| R-m3: a first build | D-DATA03B-8 | none |
| R-m8: `restore` and another head | note on D-DATA03A-2 | none |
| R-m9: a docstring that claims more | the refusal is a PostgreSQL case now | `test_a_build_keeps_the_rows_that_a_published_head_rests_on` |
| R-m10: D-FUND05-3 | DATA08, provisional | none |
| R-m12, R-13: guards without a test | cases added, and a mutant for each new guard. Three rows were dropped: two guards moved to the admission, and the third gives the same code as the judgement after it | `mutants.py` |

**Hosted CI 53241271977 on 21522df4**: 90 failed and 5,754 passed in `python-1`, 21 failed and 12,856 passed in `python-2`, 3 failed and 210 passed in Chromium. Lint, the checker and the validator passed.

| cases | cause | answer |
|---|---|---|
| most of the route cases | the tests' own E201 oracle could not follow a relative reference to C201 | the oracle names the C201 definitions that it reaches |
| 19 PostgreSQL cases, `candidate_malformed` | **product fault**: an attempt named the same uses in two places as one container, which the validator refuses | two copies, and an offline case |
| about 20 route cases, and the 3 in Chromium | **product fault in the forms**, and the same in the tests: `version` and `digest` were sent as null, and E201 wants both or neither | the members are left out |
| `test_checkout.py` (2) | R-M1 | above |
| `test_dependency_rules.py` (1) | the control replaces the whole exception table, so the live importer, which exists since this ticket, had no row | the control gives the live importer a text without imports |
| `test_manifests.py` (1) | a storage mode that D201 does not have | `canonical_segments` |

Since these failures ended the cases early, their later assertions had never run. They were read to their end; five expected the state `disabled` where the landed helper says `blocked`, and were corrected.

Checks of this round: `ast.parse` of every changed Python file; mutants `check`: 107 offline, 37 `pg`, 0 without their guard; `check_review.py live`; the bundle was built once into a scratch folder to measure it: `record-views.js` 5,633 of 8,192 bytes compressed, and no source of `workbench.js` changed; the validator in both modes (below).

Time added, estimated and not measured: 10 to 15 s with a database (two more cases, three more operations in others), 2 s offline, none in Chromium.

Owed beside the list above: everything in this section.

## Repair round 2 (2027-01-02T04:25:20Z)

Order: briefs/data03b-fix2.md, after the focused re-review (one major finding in a test, five minor, one nit). Base 7ae81da9. Decisions: ADR-331.

| finding | answer |
|---|---|
| M1: `test_a_release_that_is_named_gives_way_and_no_other` does not raise in its second turn | each turn starts from the rows that PostgreSQL would have given back. The other loops of the new and changed tests were read for the same mistake: none has it, since they reset what they change, change nothing, or run on PostgreSQL |
| m1: an unstated build epoch | a build does not find such a generation again, and gives another revision (`accounts.rests_on`); `test_the_epoch_of_each_scope_is_kept_as_the_build_found_it` shows it; two mutants |
| m2: a channel that was not named | ADR-331 §2, D-DATA03B-4 |
| m3, m4: two docstrings | corrected |
| m5: the scan by tenant | D-DATA03B-9 |
| n1: the order of judging | ADR-331 §3 |

**What has run since repair round 1**: `ruff format` changed five files (7ae81da9, the coordinator). `make lint` whole: exit 0 on the code of this round (2027-01-02T04:25:20Z): ruff, format (1,707 files), mypy (786 files), the wire, tsc, ESLint, Prettier, and the checker's inventory, map and live. So the sentence of round 1 that no lint or type check had run holds only for that round.

**Not run**: pytest, database cases, frontend unit tests, browser specs and mutants (109 offline, 37 `pg`; `check`: 0 lost). Hosted CI on a3986991 had not reported to this worker when this was written.

## Hosted CI (2027-01-02T05:18:51Z)

- ci: 53241271977 on 21522df4, the first run ever, failed (18,610 passed and 111 failed in Python and PostgreSQL, Chromium 210 passed and 3 failed): no candidate could be recorded, and the browser forms sent null versions; 53246634541 on a3986991 failed on six tests, all faults of the tests, and on the formatting of five files (18,753 passed in Python and PostgreSQL, Chromium 213); 53249639902 on b2eab1ed passed (18,759 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 213, validator clean in both modes).
- Not run anywhere, because the host refuses local runs for lack of memory: the 109 offline and 37 `pg` removal mutants, and the probes of the reviewer and the auditor.
