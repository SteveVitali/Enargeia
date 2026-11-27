# CODEORG13A — Frontend client modules and test layout

PR-Identity: CODEORG13A · PR #pending → stevenvitali/enargeia-v09-codeorg12b (#54 open; main once it merges)

## Summary

`frontend/src/client.ts` (1459 lines) is split by responsibility: `api/` (`errors`, `json`,
`registration`, `client`) and `polling/` (`schedule`, `visibility`, `pool`, `poll`), behind one
public module, `src/workbench-client.ts`, which the shell and the unit tests import. `index.tsx`
keeps the bootstrap; the `Shell` and its copy move to `src/shell/` components. The four shell
strings that named build tickets use the contract's exact words, and the browser assertions on
them change in the same commit. Frontend tests are `tests/unit/` (node:test over
`tests/unit/**/*.test.ts`; an empty discovery fails), `tests/browser/` (Playwright, recursive) and
`tests/browser/support/`; tests lint with type-aware `no-floating-promises`. No client behaviour
changes. Requirement ids: B45; CODEORG13A AC1–AC3 (no canonical REQ id changes owner). Findings:
APP-07, APP-18 (Evidence), APP-19, APP-28, APP-TESTS-12, APP-TESTS-16.

## What changed

- `frontend/src/api/{errors,json,registration,client}.ts`, `frontend/src/polling/{schedule,visibility,pool,poll}.ts`:
  the client code moved by original line range. Only edits: `Maturity` → `Evidence`, private
  `object` → `isObject`, the visibility counter read through `latestRefresh()`, `ReadDelivery.client`
  typed `object` (identity only), the `capabilities()` pending-FUND05 note, module header comments.
- `frontend/src/workbench-client.ts` (new): the one public module (same exports; `Evidence` for `Maturity`).
- `frontend/src/shell/`: `shell.tsx` (`Shell`), `status.ts`, `modules.ts`, `operation-results.tsx`,
  `command-palette.tsx`, `unavailable-panels.tsx`; `index.tsx` bootstrap only.
- Copy: "Current authority could not be verified: the current-control service is not connected.";
  "Common inspection panels are not available yet."; "Ontology registration, retention and lineage
  inspection are not available yet."; "Command receipts, status, jobs and budgets are not available yet."
- Tests: `tests/unit/client.test.ts` (moved whole), `tests/unit/api/{response-lifetime,transport-refusal}.test.ts`,
  `tests/browser/{shell,response-body}.spec.ts`, `tests/browser/support/` (six helpers, same names);
  `tests/run-unit-tests.ts` (runner with the non-zero guard); `package.json` `test:unit`;
  `playwright.config.ts` (`testDir: "tests/browser"`, `testMatch: "**/*.spec.ts"`); `eslint.config.js`
  (type-aware `no-floating-promises` for `tests/**`, node:test registrations known-safe).
- `tests/engine/workbench/test_workbench_server.py`, `tests/support/workbench_server.py`: the spec path.
- Docs: architecture.md update note and current-layout row; conventions.md rule 28 [checked];
  AGENTS.md dated note; DEFERRALS locator notes; ADR-098 and the index.

## Acceptance criteria

| AC | verdict | evidence |
|---|---|---|
| AC1 client.ts gone; api/polling/shell exist; no user-visible ticket string; `landed` PASS | PASS | `check_review.py landed --ticket CODEORG13A --rev HEAD` PASS (FAIL 34 at base); copy-scan.txt: 4 ticket strings at base, 0 at head (every string literal, template chunk and JSX text in `src/`, shared ticket token) |
| AC2 recursive discovery with removal-sensitive non-zero guards; suites pass, no lost test | PASS | controls.json 8/8 decisive (empty discovery fails / passes with the guard removed, for both runners; nested files found; misplaced files fail the guard; failure propagated); unit 108 = 108 names; Chromium 31 = 31 names |
| AC3 verification, controls, records | PASS (CI pending at push) | lint 0; offline 2936 passed / 533 deselected; review self-test 356; differential.txt; fail-before of the changed copy assertion; ADR-098; DEFERRALS; guides; run ledger, BUILD_INDEX, LEDGER |
| B45 | PASS | layout preflight row in the run-ledger gap table |

## Design decisions (ADR-098)

- One public module re-exports the API; `api/` and `polling/` import one another directly, with no
  module cycle: the polling primitives import nothing from the client, `poll.ts` imports only
  `api/errors.ts` and the primitives, and the client imports the primitives.
- `refusal` stays in `api/client.ts` (in `errors.ts` it would cycle with `json.ts`).
- The invocation registry is owned by `pool.ts`, the visibility counter by `visibility.ts`.
- Playwright's own "No tests found" failure is the browser guard; node:test needs the runner.
- `test()`/`describe()` from node:test are known-safe floating calls; no test needed a `void`.

## Verification

- `make lint` 0; frontend unit 108; `make test-browser` 31 (Chromium; gzip budget passes, 89644 B);
  `uv run pytest -m "not pg"` 2936 passed, 533 deselected; collection 3469 before and after, identical;
  review self-test 356.
- Differential: the base `client.ts` and the new public module bundled by esbuild agree on every
  top-level declaration except the new `latestRefresh` accessor and the `capabilities()` doc comment
  (after the two private renames).
- Fail-before: with the old copy, the "holder changes browser" journey fails at the changed assertion.
- Import identity from the original checkout: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Not run locally: PostgreSQL tests and `make test-pg-teardown` (Docker Desktop hung, F-045; hosted
  CI runs them); a fresh in-ticket independent reviewer (usage limits; the coordinator's review follows).

## Deviations

- ADR-098 §3 refines architecture.md's "api ← polling": the client depends on the polling primitives
  (schedule, pool, visibility) and the poll loop on the read API's errors.
- Changed assertions (intent kept): five browser expectations of the unavailable-status copy (four in `shell.spec.ts`, one in `registration-presentation.ts`).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
