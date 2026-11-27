# CODEORG13A — Frontend client modules and test layout

Spec: docs/tickets/115q_CODEORG13A__frontend-client-modules-and-test-layout.md (incl. the 2026-11-26T06:27:26Z admission)
Base: dcf9bce3 (local tip of stevenvitali/enargeia-v09-codeorg13a at dispatch; CODEORG12B's code, CI run 45973905917 success at c84b4777; #54 ready, unmerged)
Branch: codeorg13a-work in /Users/stevenvitali/Enargeia-wt/codeorg13a (coordinator pushes stevenvitali/enargeia-v09-codeorg13a; PR base stevenvitali/enargeia-v09-codeorg12b while #54 is open, else main; PR #pending)
Config: implement-spec full preset; committed build memory; offline-only. PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T09:42:41Z (git reflog: branch codeorg13a-work created)
Closed: 2026-11-27T10:05:21Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read first (rules, OPEN/PARTIAL rows, dated notes since CODEORG02). No row
is unblocked by this ticket. Rows that name moved frontend paths get locator notes:
D-REPAIR01D-F039 (client code, ADMIN01B), D-REPAIR01D-2 (helpers, CODEORG14), D-FUND03-1
(`shell.spec.ts`). No row opened or closed.

## Requirements

1. `frontend/src/api/` (`json`, `registration` with `Evidence`, `client` `WorkbenchClient`, `errors`),
   `frontend/src/polling/` (`schedule` `RetrySchedule`, `visibility`, `pool`, `poll`), `frontend/src/shell/`
   components; entry points and esbuild output names unchanged; exported API unchanged, re-exported from
   one public module; `capabilities()` documented as pending FUND05.
2. The four copy strings replaced by the exact contract strings, asserting tests changed in the same commit.
3. `tests/unit/` (client.test.ts whole; two small tests in `unit/api/`), `tests/browser/`,
   `tests/browser/support/`; recursive node --test glob, Playwright `testDir: "tests/browser"`; non-zero
   discovery guard per runner; tsconfig/eslint/prettier paths; type-aware `no-floating-promises` for tests.

## Acceptance criteria

- AC1 client.ts gone; modules exist; no user-visible ticket string; `landed` PASS.
- AC2 both runners recursive with removal-sensitive non-zero guards; suites pass, no lost test.
- AC3 verification green; controls; B45 + ACs stamped; deferrals; ADRs; guides and AGENTS note; records.

## Plan

Baseline → scripted split of client.ts by original line ranges (split script in scratch) → public module →
shell components and copy → test moves and import fixes → runner, Playwright config, ESLint → controls,
differential, copy scan → docs → closeout.

## Test matrix

| AC | planned evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG13A --rev HEAD`, `map`; copy scan (TS AST strings × shared ticket token) before/after |
| AC2 | unit and browser test-name lists equal; controls on isolated copies (empty, nested, misplaced, failure) |
| AC3 | bundled differential of the client; fail-before of the changed copy assertion; ESLint seeded controls; lint, unit, Chromium, offline Python |

## Progress

- 2026-11-27T09:46Z (approx.; lint-before log) baseline: lint 0; unit 108; Chromium 31; pytest collected 3469; map PASS; landed FAIL 34.
- Split, public module, shell, copy, tests moved, runner, configs, ESLint; code commit fcd6fc97; landed PASS.
- Controls 8/8 decisive; differential; copy scan; fail-before; docs; closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 `api/{json,registration,client,errors}.ts` | engineered | engineered | met | files at fcd6fc97; `landed` PASS (FAIL 34 at base) |
| D1 `polling/{schedule,visibility,pool,poll}.ts` | engineered | engineered | met | same; `RetrySchedule` in `schedule.ts` |
| D1 `shell/` components from index.tsx | engineered | engineered | met | `shell.tsx`, `status.ts`, `modules.ts`, `operation-results.tsx`, `command-palette.tsx`, `unavailable-panels.tsx` |
| D1 type `Evidence` like the server (APP-18 part) | engineered | engineered | met | `api/registration.ts`; ADR-098 §4 |
| D1 entry points and esbuild output names unchanged | engineered | engineered | met | `package.json` build script unchanged; bundle served by the 31 Chromium tests |
| D1 exported API unchanged, one public module | engineered | engineered | met | `src/workbench-client.ts`; tests and shell import only it; differential (below) |
| D1 `capabilities()` pending FUND05 (APP-28) | engineered | engineered | met | `api/client.ts` module head and method doc |
| D2 four copy strings, exact words (APP-19) | engineered | engineered | met | `shell/status.ts`, `shell/unavailable-panels.tsx`; copy-scan.txt: 4 → 0 strings with a ticket id |
| D2 asserting tests changed in the same commit | fixture-verified | fixture-verified | met | fcd6fc97: 4 spec assertions + 1 helper; fail-before copy-failbefore (journey fails with old copy) |
| D3 `tests/unit/` (client.test.ts whole, two in `unit/api/`) | engineered | engineered | met | moved-files.txt: only import lines (and one relative path) changed |
| D3 `tests/browser/`, `browser/support/` (same names) | engineered | engineered | met | 4 helpers byte-identical; `registration-presentation.ts` one copy line; specs import lines |
| D3 recursive node --test glob + non-zero guard | fixture-verified | fixture-verified | met | `tests/run-unit-tests.ts`; controls 1–4 decisive |
| D3 Playwright `testDir: "tests/browser"`, recursive, non-zero | fixture-verified | fixture-verified | met | `playwright.config.ts`; controls 5–6 decisive |
| D3 tsconfig/eslint/prettier paths | engineered | engineered | met | all name `src`/`tests` recursively (unchanged); Makefile unchanged; `make lint` 0 |
| D3 type-aware `no-floating-promises` for tests, `void` explicit (APP-TESTS-16) | engineered | engineered | met | `eslint.config.js`; controls 7–8 decisive; 0 violations in the tree |
| AC2 no lost test | fixture-verified | fixture-verified | met | unit 108 = 108 names; Chromium 31 = 31 names (unit-/browser-tests-before/after.txt); pytest 3469 = 3469 |
| Behaviour preserved (lifetime, F-039 close, coalescing, decoding, limits, Retry-After, visibility, cadence) | fixture-verified | fixture-verified | met | differential.txt: bundled client identical but `latestRefresh()`, two private renames, one doc comment; 108 unit + 31 Chromium pass |
| Bundle within gzip budget 153600 | fixture-verified | fixture-verified | met | 290151 B raw / 89644 B gzip (base 289760 / 89512); shell.spec budget test passes |
| Moved resources byte-identical | fixture-verified | fixture-verified | met | no resource moved; moved test files listed in moved-files.txt |
| Guards touched fail on a seeded violation | engineered | engineered | met | controls.json 8/8 decisive on isolated copies |
| `make test` with PostgreSQL; `make test-pg-teardown` | fixture-verified | not run locally | met-engineered (F-045) | Docker Desktop hung (coordinator instruction); no Python test or harness changed beyond two docstring paths and one path constant; hosted CI runs pg |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
| CI at the pushed head (`ci-boundary.sh --stack`) | engineered | pending | coordinator | coordinator pushes and reads CI |
| Out of scope: client.test.ts split, browser restructure, timing/ownership/transport change | — | unchanged | met | differential; specs changed only imports and copy |
| Cross-cutting invariants; single owners; no alias | engineered | engineered | met | one public module; `invocations` and the visibility counter exist once (ADR-098 §2); no module cycle (§3) |
| B45 layout preflight (conventions 28–31, 10) | engineered | engineered | met | api/polling/shell per rule 29; kebab-case files; rule 28 now [checked]; copy rule 31 by scan; ADR-098 deviation notes |
| Operating rules (clock, history, deferrals, harness, reporting) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |

## Evidence log

- `make lint`: exit 0 before and after (`inventory`, `map`, `live` PASS; tsc, ESLint incl. the new
  type-aware block, Prettier, wire check).
- Frontend unit: 108 passed before (`node --test tests/*.test.ts`) and after (`node tests/run-unit-tests.ts`);
  names equal.
- `make test-browser` (Chromium): 31 passed before and after; names equal (line numbers aside).
- `uv run pytest -m "not pg"`: 2936 passed, 533 deselected; collection 3469 before and after, identical.
- `check_review.py landed --ticket CODEORG13A --rev HEAD`: FAIL (34) at dcf9bce3, PASS (0) at fcd6fc97;
  `map` PASS.
- Proof (docs/build/reports/CODEORG13A-proof/): `differential.py` → differential.txt; `copy_scan.py` +
  `copy_strings.mjs` → copy-scan.txt (base 4 ticket strings, head 0); `controls.py` → controls.json,
  controls.log (8/8 decisive; isolated copies under /Users/stevenvitali/Enargeia-wt/codeorg13a-scratch/controls);
  moved-files.txt; unit-/browser-tests-before/after.txt.
- Fail-before of the changed copy assertion (in place, restored): old copy → "holder changes browser"
  fails (`Expected substring: "the current-control service is not connected"`); new copy → passes.
- Import identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset →
  /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run: PostgreSQL tests and `make test-pg-teardown` (F-045; hosted CI), a fresh in-ticket independent
  reviewer (usage limits; the coordinator's review follows).

## Evidence report

See docs/build/pr/CODEORG13A.md (the PR body): AC table, verification, deviations (ADR-098).
