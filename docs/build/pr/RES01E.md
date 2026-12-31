PR-Identity: RES01E

# RES01E: list, inspect, preview and execute a normalization

Mounts the kernel of RES01B behind five operations and two record views: `GET /v1/engine/normalizations`, its `{id}` and
`{id}/history`, `POST …/preview` and `POST /v1/engine/semantic/executions`. The result is always the kernel's own D202
`NormalizeResult`: proposals, nothing accepted. `Runtime.normalization` is `None` in the shipped runtime, so every route is
a typed 503. No grant, worker or migration.

## What to review

- `engine/workbench/normalization/store.py`: one transaction per command, and which commit failures are definite.
- `engine/normalization/kept.py`: who may be told of a run. Withheld is absent, unknown is unknown.
- `engine/normalization/jobs.py` and the new check in `kernel.py`: a job runs only the request it was admitted for.
- `engine/workbench/normalization/owner.py`: the grant judged again at release, and what a refusal may name.
- `frontend/src/shell/shell.tsx`: the repeated panel conditions are now one table, in the same order.
- ADR-280: what each command leaves behind, and an answer to each review lesson.

## Points worth a second look

- **A preview is kept, needs a claimed job, and never spends the effect.** The packet does not say so in words
  (D-RES01E-3).
- **A run whose use has ended by its own clock can no longer be read**, also by whoever ran it.
- **First dynamic import in the frontend.** `record-views.js` holds the views of normalization and of the semantic
  packets. The shell is at 153,507 of 153,600 compressed bytes. No test bounds the
  new asset's size (628 bytes as gzip).
- **Every record panel changed a little:** a page that calls itself partial or unknown is no longer called empty.
- **One earlier assertion changed:** the pinned names this package takes from the execution kernel (`JobPlan`, `Limits`).
- **None of the five operations admits, claims or finishes a job** (D-RES01E-1).
- **The join diagnostics job is not here** (D-SEM01C-3). RES01D (160) is proposed as its owner.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met; examples 8 and 9 are schema-only.
- AC3 and AC4 staging: met-engineered(D-RES01E-2). AC5: met.
- Contributor only: no requirement is stamped.

## Evidence

- `make lint` passed whole. Offline suites: workbench and harness 1906 passed; normalization, execution,
  eligibility and architecture 1774 passed, then one pinned list changed and its file passed.
- 246 frontend unit tests; the Chromium specs that need no database passed.
- 36 removal mutants, all killed (5 needed a new test).
- **PostgreSQL tests have not run** (too little memory on the host): 5 new ones in `test_normalization_store_pg.py`, and 2
  changed or new ones in `test_normalization_pg.py`. Hosted CI is their first run.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES01E-1 to -4. Closed D-RES01B-8. D-RES01B-6 and D-ADMIN01A2-2 are PARTIAL.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
