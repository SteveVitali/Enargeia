# DATA02E — Typed content and partition inspection service

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-01T03:19Z (dispatch 2027-01-01T03:10:35Z)
Closed: 2027-01-01T04:21:37Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/159_DATA02E__typed-content-and-partition-inspection-service.md with its dispatch note, plus briefs/data02e.md and
briefs/worker-common.md.
Base: d0ff5a94. Branch: data02e-work in /Users/stevenvitali/Enargeia-wt/data02e (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res04b`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the DATA02E packet; canonical §8, §11.1, §11.3, §16.2; 10_admin_api.md; the D202 fixtures named by the ticket; the E201 shapes of the three routes;
the storage SQL; `canonical_content`, `canonical_commits`, `semantic_acceptance`, `normalization`, `causal_lineage`, `repair_runs` and the newest read owners of the workbench.

## Deferrals read

**Not the whole file**: the rows the dispatch note names, with their later notes (deviation below). Opened D-DATA02E-1 to -6. Closed D-DATA02C-3. D-DATA02A-5 is PARTIAL. Notes on 9 others.

## Requirements

Contributor only. Consumed, not owned: REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010.

## Acceptance criteria

- **AC1 (engineered): met.** One reader over the landed decoders, inspection, group rule, use rule and release holds. No second decoder, validator, digest or writer.
- **AC2 (fixture-verified): met for what is this ticket's.** Cases below.
- **AC3 (staging-verified): met-engineered(D-DATA02E-5, D-DATA02E-6).** Three routes, checked against the E201 and D202 shapes, and one view driven by keyboard in Chromium: nothing connected, a commit that is not there,
  both forms, 201 partitions, pages of bytes, missing and changed content, a use that ended. There is no command here, so there is no precondition to look up and no unknown effect.
- **AC4 (staging-verified): met-engineered(D-DATA02E-5).** Changed digest, changed policy epoch, use, control and repair, in the snapshot and after it; cursors of an old epoch. Fences, roots, cancellation, lost answers and
  idempotency do not apply: these are reads.
- **AC5: met.** Gap table below. Synthetic fixtures only.

| case | what it shows here |
|---|---|
| schema example 10 (inline manifest) | behaviour: served by the commit route and as bytes, equal member by member to the fixture |
| schema examples 15, 16 (partitions), and 11, which pins them | behaviour: each served whole, equal member by member; their pages put together are the exact bytes, and the digest is made again |
| oracle rules: exact sets; unknown is not false; a schema pass is no semantic pass | followed: bodies are compared whole; "nobody can say" is never an absence; `structural` only, no verdict on meaning |
| oracle rules on recomputation, generated IDs and execution clocks | do not apply: nothing is computed or generated |
| that the meaning of these bodies is right | schema only; the act judges it (ADR-285) |

## Plan

1. The library: who may be told, exact bodies. 2. Its SQL and database cases. 3. Three routes. 4. The view and browser specs. 5. Self-review, mutants, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Who may be told; withheld, held, unknown, other tenant, staged | `tests/engine/content_inspection/test_who_may_be_told.py` | yes |
| Exact bodies, damage, missing partitions, oracle cases | `test_exact_bodies.py` | yes |
| One partition against its manifest | `tests/engine/canonical_content/test_single_partitions.py` | yes |
| The same reader over PostgreSQL (10) | `test_stored_content_pg.py` | **no** |
| Three routes against the wires; pages, cursors, refusals | `tests/engine/workbench/content_inspection/` | yes |
| The view by keyboard, axe, 320 px, 200% text | `frontend/tests/browser/accepted-content.spec.ts` | yes |
| The record configuration | `frontend/tests/unit/knowledge/accepted-content.test.ts` | yes |

## Deviations and incidents

- **No PostgreSQL test has run.** Every guarded try was refused with 75 (six tries, 22 to 26% of memory free, 35 needed).
- **DEFERRALS.md and LEDGER.md were not read in full**, as the task asked: they are too large for one context. The named rows with their notes and the ledger's end were read.
- **The commit route takes a `cursor` that E201 does not list**, because its own answer gives one (ADR-309 §5, D-DATA02E-1).
- **Two landed tables of names changed**: the disabled-kernel test lets `engine.content_inspection` import the name `ASSERTION` from `engine.semantic_acceptance`; the dependency rules have the new layer.
- **`path_name` moved** out of the lineage projection into `engine/workbench/path_names.py`, so that both owners name an artifact in one way.
- **The schema validator cannot follow D202's relative references from E201**, so the route tests check a D202 body from D202's own base.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**: the dispatch forbids the first, and the row needs the PR number.
- **Self-review found and fixed**: a commit with missing partitions checked its whole manifest once for each partition; a refusal about a stored body was told without judging again who may be told; rows that disagree about who
  may be told gave a reason of their own, which says that there is a change; the first and last keys of a partition entry were not compared with what was judged.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make setup` exit 0. `make lint` on the final code: exit 0, the review checker's inventory, map and live among it.
- Offline, own suites (library, routes, single partitions) with the whole-tree scans (`tests/architecture`, the egress boundary, the disabled kernel), final code: 522 passed, 10 deselected (the database cases).
- Offline, neighbours (canonical content and commits, semantic acceptance, reconciliation, normalization, repair runs, own library, the scans, `tests/support`, `tests/harness`): 2,333 passed, 1 skipped (Linux only), 636 deselected.
  All workbench suites with causal lineage: 2,406 passed, 453 deselected. After these two runs only tests of this ticket were added.
- In an earlier run of the scans two codec ownership tests failed (a digest and a parser in one module). `path_names.py` and the codec's own digest fixed them.
- Frontend unit tests: 250 passed. Chromium: `accepted-content` and `layout-accessibility` 23 passed on the final frontend code; before it, `accepted-content` with layout, common inspection, reconciliation and lineage: 37 passed.
- Removal mutants without a database: 67 written, all killed (`docs/build/reports/DATA02E-proof/mutants.py`). In the first run 15 survived; each has a test now and was run again (one needed a second test). The other 52 were run before those tests
  were added, on the same engine code but for one unreachable line that was removed from the routes' owner.
- **PostgreSQL: not run.** All six guarded tries were refused with 75 (22 to 26% of memory free, 35 needed). Never run: the ten cases of `test_stored_content_pg.py`, the landed database cases over `union.py`, `UsesNow` and
  `support_attachments.py`, and the 12 mutants marked `pg`. Reading the cases against the DDL found two that would have failed: a wrong column name, and a setting that needs a superuser. Both are corrected. That proves no behaviour.
- Time added: about 17 s of offline tests and 37 s in Chromium. The database cases share one copy of the accepted state that other suites use, not measured.
- Validator (CI-pinned) against d0ff5a94: 0 violations in tree mode (19 warnings, none about this ticket) and in range mode.
- Transfer: the mounted shell is at most 153,384 of 153,600 compressed bytes, about 89 more than before; `record-views.js` is 3,934 of 8,192.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Members of the wire | D-DATA02E-1 |
| Readings for the operator | D-DATA02E-2 |
| Other kinds of artifacts, a view in the operations module | D-DATA02E-3 |
| Containment of damaged content | D-DATA02E-4 |
| PostgreSQL evidence | D-DATA02E-5 |
| Connection, staging, index, timing | D-DATA02E-6 |
| The commit receipt routes and open repairs | D-RES04B-1, RES04E (165) |
| The other ARCH-C03 views | D-DATA02A-5 |
| Composed stateful acceptance | DATA07 (184), DATA08 (198) |
| Code map and conventions (B45) | followed: `docs/engineering/architecture.md` has the new package; names by responsibility, one import path for each symbol |
| Operating clauses | dates from `date -u`; harness in the header and trailers; append-only records; layers stated; hosted CI is the coordinator's |

## Repair round 1 (2027-01-01T07:45:49Z; ADR-310)

Branch `data02e-work` from f830aa3f, same worker (compacted). Inputs: the independent review (2 major, 8 minor, 3 nits), the audit (4 medium, 7 low, 1 nit), the coordinator's decisions, and hosted CI 53088197112 on f830aa3f. All are answered in ADR-310, which corrects ADR-308 and ADR-309 by section.

Corrections of what stands above:

- "E201 does not say what `{id}` of an artifact is" was not so. The route takes its ID, `kind` and `version` as E201 has them.
- AC5 is met for what is served. The current restrictions, the stored row's metadata, the budget root and other obligations are not: D-DATA02E-7.
- "Each guard has a test" was not so: 9 of the reviewer's 15 mutants and 10 of the auditor's 18 survived. One was equivalent (a category without an owner in a partition: the manifest's counts refuse it first) and one guarded something that the shared check of a grant already refuses (the tenant of the second grant), so it is gone.
- The case "a registration has no content" ran over no row.

| finding | what was done | test |
|---|---|---|
| MAJOR-1, M2 | uses grouped and counted once; 1,000 uses, 100,000 records, 4,096 artifacts | `test_reading_of_rows.py`; `test_stored_content_pg.py` (each side of each bound) |
| MAJOR-2 | ID, `kind`, `version`; without `version` 422 before the store is asked; a partition name that is none is 400 | `test_content_reads.py` |
| M1, L3 | `HeldNow.names` beside `blocks`, for all that the group accepted and its receipt | `test_who_may_be_told.py`, `repair_runs/test_stored_holds.py`, `test_plans_and_actions.py` |
| L1 | a use that was read and does not stand wins; what remains is in ADR-310 §3 | `test_who_may_be_told.py`, `test_reading_of_rows.py` |
| L2, L6 | each partition among the accepted artifacts; the inspection compared with what was asked | `test_exact_bodies.py` |
| M3 | a name that no route carries has no link, the manifest's too; both sides of each length | `test_content_reads.py` |
| M4, MINOR-6 | another identifier drops the place; "Show from the start" | `accepted-content.spec.ts` |
| MINOR-1 | `current_authority_unknown` with its own words | `test_content_reads.py` |
| MINOR-2 | cases for a registration, a member without a use and two manifests | `test_stored_content_pg.py`, `test_reading_of_rows.py` |
| MINOR-3 | omission `accepted_commit_names_one_of_several_members` | `test_content_reads.py` |
| MINOR-4 | owed publications, links to receipts and history; the rest is D-DATA02E-7 | `test_content_reads.py` |
| MINOR-5 | quotes for and against in ADR-310 §6 and a note to D-DATA02E-2 | |
| MINOR-7, L7 | an assertion for each survivor | the mutant list |
| MINOR-8 | `complete`, `partition_count`, repetition, ranges and `total_counts` checked without a body | `test_single_partitions.py` |
| L4 | `named_by` never raises; the lineage routes answer 404 again | `causal_lineage/test_artifact_reads.py` |
| L5 | measured and stated (ADR-310 §8, D-DATA02E-6) | `read_times.py` |
| nits | one owner of the jsonpath; the cost of a commit page; the missing `ETag` header; "byte for byte"; U+FEFF | `accepted-content.test.ts` |

**Hosted CI 53088197112 on f830aa3f: 17,771 passed, 3 skipped, 2 failed.**

- *It showed*: nine of the ten database cases pass, over the statements of f830aa3f.
- *It did not show*: a `pg` mutant, the review checker, Chromium or the validator; it stopped before them. The statements have changed since, so the SQL of this round is unproven.
- `test_the_first_change_is_told_whole_with_every_record_of_both_scopes` was a fault of the test. The first change of the shared state was accepted under uses that ended on 2026-11-13; only its assertions' reach 2099. The reader was right, and is unchanged there.
  It is now `test_a_change_whose_own_use_ended_is_absent_though_every_assertions_stands`. The positive case of two scopes is a later change whose own uses stand, in a copy of its own. The shared state is as it was.
- **A landed test of SEM03 was changed**: `tests/engine/extraction/test_locator_resolution.py::test_an_ocr_literal_is_never_coerced`. It looked for `0010` in the text of whole records, and a random segment ID contained it. It compares whole values now. Its comparison finds a coerced `text`, number or added member, and not an ID that contains `0010`; that was checked directly, not by a mutant of the engine (memory). The same pattern was looked for in that
  file's and this ticket's tests: none is left.

Deviations:

- `HeldNow.names` also says yes where a repair holds the **whole scope**. The decision names roots, held nodes and everything. A change without records has nothing else by which such a repair could hold it (ADR-310 §2).
- `UsesNow.all_stand`, new in the first run, is gone: the reader asks about uses and records one by one.
- With E201's form, an artifact whose stored ID has a character that the route table does not take has no route to its bytes (D-DATA02E-1).

Evidence:

- `make lint` whole: exit 0 (ruff, format, mypy, prettier, TypeScript, ESLint, the review checker's inventory, map and live). After it only a part of the view, its tests and records changed; their own lint ran again.
- Offline, by the shared runner, on this round's engine code: content inspection, canonical content, repair runs, reconciliation and causal lineage 1,082 passed; normalization, the changed extraction file, `tests/architecture`, the egress boundary and the disabled
  kernel 1,187 passed; all workbench suites 2,126 passed; canonical commits, semantic acceptance, `tests/support` and `tests/harness` 449 passed, 1 skipped (Linux only).
- Frontend unit tests 252 passed. Chromium, on the final frontend code: `accepted-content` and `layout-accessibility` 27 passed. The reviewer's `stuck-cursor.spec.ts` is one of the cases.
- Budgets: the mounted shell is at most 153,437 of 153,600 compressed bytes, 163 left; `record-views.js` is 4,070 of 8,192.
- Removal mutants: the list has 128 without a database and 12 with one. **45 of the 128 have run on this round's code (numbers 0 to 44: who may be told, what open repairs name, exact bodies, records) and are killed.** Two more survived and showed a dead path (`all_stand`, removed), and one survived until it got a test and was run again.
  **Numbers 45 to 127 have not run**: the host had 18 to 21% of memory free for over an hour, 22 are needed (exit 75). 34 of them are mutants that were killed on f830aa3f; 49 are new (the checks without a body, the version parameter, names, notes, links, the bounds). The tests for them pass on the unchanged code.
- The probes of both reports, adapted to ADR-310 §1, **have not run again** (75, 900 refusals). Each defect that they showed has a landed test, named in the table above.
- **PostgreSQL: not run on this round's code.** Two guarded tries were refused (75: 22% and 18% of memory free, 35 needed). Not run: the 22 cases of `test_stored_content_pg.py`, the changed landed cases over `CHANGE_USES`, and the 12 `pg` mutants. Each changed statement was read against the DDL again.
- Validator against d0ff5a94: 0 violations in tree mode and in range mode.
- Time added offline: about 10 s; in Chromium about 15 s.
- ci: pending (coordinator records at push)

## Repair round 2 (2027-01-01T08:26:46Z)

Branch `data02e-work` from eae82f49, same worker. Input: the focused re-review (READY WITH MINORS: 1 minor about tests, 2 nits). No ADR: no decision changes.

| finding | what was done |
|---|---|
| R1 (a) | `FixtureHolds.named` gets the scope; a repair that holds a whole scope hides a change without records there, and the receipt is asked about in each member's scope (`test_who_may_be_told.py`) |
| R1 (b), (c), (d) | one use stated in two scopes; the content and the receipt of a change that could only be half read; an owed publication, both values (`test_reading_of_rows.py`) |
| R2 | `reads.told` asks the open repairs once about each record in a pass. Every use is still judged, and one answer counts for the whole. A test counts the questions |
| R3 | said in D-DATA02E-1 and the PR body; no code |

Evidence:

- `make lint` whole: exit 0. Offline, by the shared runner: content inspection, the release holds and the content routes 200 passed; `tests/architecture` 363 passed. The other suites of round 1 were not run again.
- Mutants: 7 new ones at the end of the list (128 to 134) and number 3, whose line changed: 8 of 8 killed. Numbers 45 to 127 are run by the coordinator on eae82f49; this worker has no result of them.
- PostgreSQL not run. No SQL changed in this round; `test_stored_content_pg.py` changed in one line, for the fixture's new argument. No browser run: nothing of the frontend changed.
- Validator against d0ff5a94: 0 violations in tree mode and in range mode.
- ci: pending (coordinator records at push)
