PR-Identity: DATA02E

# DATA02E: what a commit accepted, one whole partition of it, and the exact bytes, for who may be told all of it

Mounts three reads over content that is already stored, with one view that is loaded on demand:

- `GET /v1/engine/commits/{id}/content`: the manifest that a commit accepted, its partitions 200 at a time, and how many are missing.
- `GET /v1/engine/content-partitions/{id}`: one whole partition, exactly as stored.
- `GET /v1/engine/artifacts/{id}/content-pages`: the bytes of a manifest, a partition or a support attachment, at most 65,536 in a page.

`engine.content_inspection` is the one reader behind them. It writes nothing, accepts nothing and judges no meaning: decoding and comparing stay with `engine.canonical_content`. Nothing is connected in the shipped runtime, so each
route is a typed 503. There is no worker, grant or migration.

**The rule that decides the design: a commit's content is told whole or not at all.** One manifest holds many assertions, each accepted under a use of its own. Its counts, first and last keys, sizes and digests speak of every one
of them. So every record is asked about: the use of the change, the use of each assertion, and whether an open repair holds it. A repair that names the manifest, a partition or the receipt holds it too. If one may not be told, all three
answers are the 404 of a commit that never was.

## What to review

- `engine/content_inspection/reads.py`: who may be told, the second judgement before release, and how a body is compared with the rows that were judged.
- `engine/content_inspection/stored.py`: the SQL. It has worked on PostgreSQL in hosted CI only; each guarded local run was refused for lack of memory.
- `engine/repair_runs/{containment,holds}.py` and `engine/normalization/current_use.py`: the second question to an open repair, `names`, beside `blocks`.
- `engine/canonical_content/union.py`: `verify_partition` and `kept_partitions`, which share the checks of `assemble`.
- `engine/workbench/content_inspection/`: names, cursors, omissions and refusals.
- ADR-308 (who may be told; a table of what each member would say) and ADR-309 (names, pages, and what E201 has no member for). **ADR-310 corrects both by section**: read it beside them.

## Points worth a second look

- **One ended use takes a whole commit's content away.** E201 foresees a partial projection of an artifact's bytes, which this does not use. The operator decides (D-DATA02E-2 (1)).
- **Two answers together still show that something is withheld**: the commit receipt route names a group whose content is 404 here. That route does not ask open repairs yet either (D-RES04B-1, RES04E).
- **An artifact's bytes are asked for by ID, `kind` and `version`**, as E201 says ("exact registered native kind/id/version"). Without `version` it is 422. Only the partition route, which has `{id}` alone, takes a packed name of ours
  (D-DATA02E-1). The route table's `{id}` allows letters, digits, `_` and `-` only: an artifact with another character in its ID has no route to its bytes, and the answer says that it has no link.
- **The view's Part list offers version 1** of each kind of artifact. Another version is reached by a link.
- **What the answers do not show**: the current restrictions, the schema and retention of the stored row, the budget root and other obligations. No member and no owner exists for them (D-DATA02E-7).
- **A page costs the whole body again**, because each page asks everything again. Listing the assertions of one commit has no index (D-DATA02E-6).
- **Damaged content is refused, and nothing contains it** (D-DATA02E-4).
- **The mounted shell has about 160 compressed bytes left** of its 153,600, by the largest of the measured pages. The on-demand asset is 4,070 bytes, with a tested budget of 8,192.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: D202 schema examples 10, 11, 15 and 16 are served through the routes and compared member by member; that their meaning is right is schema only here.
- AC3 staging: met-engineered(D-DATA02E-5, D-DATA02E-6). AC4 staging: met-engineered(D-DATA02E-5). AC5: met for what is served; the current restrictions and the stored row's metadata are not (D-DATA02E-7).
- Contributor only. Consumed: REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010.

## Evidence

First run (f830aa3f):

- Hosted CI 53088197112: 17,771 passed, 3 skipped, 2 failed. Nine of the ten database cases of this ticket passed. Both failures were faults of tests and are corrected: one used a change whose own use had ended, the other (a landed SEM03 test) met `0010` in a
  random identifier. CI stopped before the review checker, Chromium and the validator.

Repair round 1:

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

Repair round 2 (after the focused re-review):

- `make lint` whole: exit 0. Offline, by the shared runner: content inspection, the release holds and the content routes 200 passed; `tests/architecture` 363 passed. The other suites of round 1 were not run again.
- Mutants: 7 new ones at the end of the list (128 to 134) and number 3, whose line changed: 8 of 8 killed. Numbers 45 to 127 are run by the coordinator on eae82f49; this worker has no result of them.
- PostgreSQL not run. No SQL changed in this round; `test_stored_content_pg.py` changed in one line, for the fixture's new argument. No browser run: nothing of the frontend changed.
- **Hosted CI 53108895815 on eae82f49 (repair round 1): 17,851 passed, 3 skipped**; review checker, Chromium and validator passed. It was the first run of this round's SQL on a database. Of the offline mutants 45 to 127, those to 57 have run on eae82f49: 12 killed and one survivor, number 49 (an inspection that lists more partitions than the manifest pins). The code refused that already and no test showed it; the closing head has the case, which passes on the code and fails without the guard (called directly, without pytest). 58 to 127 are owed for lack of memory (D-DATA02E-5).
- CI on the closing head is a condition of leaving draft.

## Deferrals

Opened D-DATA02E-1 to -7. Closed D-DATA02C-3. D-DATA02A-5 is PARTIAL. Notes on other rows, with corrections to D-DATA02E-1 and -2.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
