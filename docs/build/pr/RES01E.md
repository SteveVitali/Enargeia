PR-Identity: RES01E

# RES01E: list, inspect, preview and execute a normalization

Mounts the kernel of RES01B behind five operations and two record views: `GET /v1/engine/normalizations`, its `{id}` and
`{id}/history`, `POST …/preview` and `POST /v1/engine/semantic/executions`. The result is always the kernel's own D202
`NormalizeResult`: proposals, nothing accepted. `Runtime.normalization` is `None` in the shipped runtime, so every route is
a typed 503. No grant, worker or migration.

## What to review

- `engine/workbench/normalization/store.py`: one transaction per command, and which commit failures are definite.
- `engine/normalization/kept.py`: who may be told of a run, in one rule at its head (ADR-281 §1). Each record is judged by
  itself, by every use it was served under, in every scope it read, and once more in a second transaction at release.
- `engine/normalization/current_use.py`: the one statement of a current use, for the kernel and for a reader.
- `engine/semantic_eligibility/controls.py`: the landed reader of a scope's control, now also without a lock.
- `engine/normalization/jobs.py` and the new check in `kernel.py`: a job runs only the request it was admitted for.
- `engine/workbench/normalization/owner.py`: the receipt's own state, what is refused before a run, and the two passes of a read.
- `frontend/src/shell/shell.tsx`: the repeated panel conditions are now one table, in the same order.
- ADR-280: what each command leaves behind, and an answer to each review lesson. ADR-281 corrects it after the review, and
  ADR-282 after the re-review: an exact result by its digest, one order of locks at release, and what a moved epoch ends.
  ADR-283 corrects ADR-282: a moved control generation ends replays and no read, and uses are judged after the last wait.

## Points worth a second look

- **Ten readings for the operator** stand in D-RES01E-3 (the note of repair round 3 alone), in plain words, with the
  design on both sides, a recommendation and what changes if the answer is no.
- **After a policy epoch moves in any scope of its base, a run is absent for good.** The same facts need a new run with a new
  effect key (ADR-282 §7 corrects ADR-281). **A moved control generation ends replays only; reads go on** (ADR-283 §1). It is
  no way to stop reads: the barrier, the control or the use is.
- **A preview is found by its result's digest** also when the execution beside it may no longer be told. Every page of
  a result found so says that it may be a preview and says nothing of its run. ADR-283 §4 states what can still be inferred.
- **A read locks the scopes' control rows for share,** once each and ascending, while it judges. It waits at most 5 s for each;
  the reading role needs UPDATE on a column of that table (F-018); overlapping reads can keep a writer waiting.
- **A read is judged by the caller's read grant and the run's own derive use.** It is no serve permit, and none is claimed.
- **First dynamic import in the frontend.** All record views of the shell are in `record-views.js` (2,207 bytes as gzip); the
  shell is at 149,696 of 153,600. `sideEffects` in `frontend/package.json` is new. No test bounds the asset's size.
- **Every record panel changed a little:** a page that calls itself partial or unknown is no longer called empty.
- **One earlier assertion changed:** the pinned names this package takes from the execution kernel (`JobPlan`, `Limits`).
- **None of the five operations admits, claims or finishes a job** (D-RES01E-1).
- **The join diagnostics job is not here** (D-SEM01C-3). Its owner is RES01D (160), as is the HTTP producer of a contract.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met; examples 8 and 9 are schema-only.
- AC3 and AC4 staging: met-engineered(D-RES01E-2). AC5: met.
- Contributor only: no requirement is stamped.

## Evidence

- Repair round 3 (ADR-283) answers the second re-review (1 major in the records, 6 minor); its evidence is in the run ledger.
- Repair round 2 (ADR-282) answers the re-review (2 major, 7 minor). Fail-before on 5cc16cd4: 27 of the round's offline tests.
  30 removal mutants, all killed. Offline 1862 passed; `make lint` whole; 246 frontend unit tests; `normalization.spec.ts` 10.
- Repair round 1 (ADR-281) answers the review (2 major, 11 minor) and the audit (1 high, 4 medium, 9 low); the table is in the
  run ledger. Fail-before on the first head: 49 of the new route tests fail there.
- `make lint` passed whole. Offline, on the final engine code: 1658 passed over the affected suites. Workbench and harness: 1953
  passed, 1 skipped (Linux only), before a last change to one engine file.
- 246 frontend unit tests; 86 Chromium tests of the specs that need no database.
- 78 removal mutants, all killed.
- **CI 52919304103 on 5cc16cd4 (repair round 1): success.** Python 16,047 passed, 3 skipped; checker 356; Chromium 175; validator
  clean in both modes. `test_normalization_store_pg.py` ran there for the first time and passed, as did
  `test_normalization_pg.py` (17). On the first head only that file's fixture setup had failed.
- **Not run yet on PostgreSQL:** the two real-lock tests that repair round 2 added to that file (a page over several bases against a
  writer, and a read that waits behind a writer), and the engine changes of rounds 2 and 3. This host refused every try for
  memory. The next CI run is their first.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES01E-1 to -5. Closed D-RES01B-8. D-RES01B-6 and D-ADMIN01A2-2 are PARTIAL.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
