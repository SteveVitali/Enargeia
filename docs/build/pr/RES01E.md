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
- ADR-280: what each command leaves behind, and an answer to each review lesson. ADR-281 corrects it after the review.

## Points worth a second look

- **Seven readings for the operator** stand in D-RES01E-3 (the note of repair round 1), each with the design on both sides.
- **After a policy epoch moves in any scope of its base, a run is absent** until its effect is served again under a new use.
  That needs a held claim, so a run whose job has ended cannot be opened again.
- **A read is judged by the caller's read grant and the run's own derive use.** It is no serve permit, and none is claimed.
- **First dynamic import in the frontend.** All record views of the shell are in `record-views.js` (2,193 bytes as gzip); the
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

- Repair round 1 (ADR-281) answers the review (2 major, 11 minor) and the audit (1 high, 4 medium, 9 low); the table is in the
  run ledger. Fail-before on the first head: 49 of the new route tests fail there.
- `make lint` passed whole. Offline, on the final engine code: 1658 passed over the affected suites. Workbench and harness: 1953
  passed, 1 skipped (Linux only), before a last change to one engine file.
- 246 frontend unit tests; 86 Chromium tests of the specs that need no database.
- 78 removal mutants, all killed.
- **PostgreSQL:** on the first head CI passed `test_normalization_pg.py` (17) and failed the setup of
  `test_normalization_store_pg.py`, a fixture fault that is fixed. The bodies of that file (13 cases) have not yet run on
  PostgreSQL: the host refused three tries for memory. Hosted CI is their first run.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES01E-1 to -5. Closed D-RES01B-8. D-RES01B-6 and D-ADMIN01A2-2 are PARTIAL.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
