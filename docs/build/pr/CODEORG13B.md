# CODEORG13B — Frontend client unit tests by behaviour

PR-Identity: CODEORG13B · PR #pending → stevenvitali/enargeia-v09-codeorg13a (#55) or main once #55 is merged

## Summary

The 4,301-line `frontend/tests/unit/client.test.ts` (89 test sites, no grouping, helpers defined
mid-file) is split by behaviour into files that mirror `src/api` and `src/polling`, over shared fakes
in `frontend/tests/unit/client-fakes.ts`. Test-only: no production code, expected value or timing
changes. Every test statement moved verbatim and every assertion survives (108 → 108 tests, 0 lost,
2 renamed; 410 → 410 assertions, equal text after the listed renames). The CODEORG13A review minors
are closed here: the unit runner refuses a `*.test.ts` outside `tests/unit/` (correcting ADR-098's
claim), architecture.md's two stale rows are current, and ESLint rejects an un-awaited subtest.
Requirement ids: B45; CODEORG13B AC1–AC3 (no canonical REQ id changes owner). Findings:
APP-TESTS-01, -05, -11, -14, -15, -19, -21 (frontend parts).

## What changed

- `frontend/tests/unit/client-fakes.ts` (new): fakes and flushes named by what they do
  (`emptyCapabilityPage`, `jsonResponse`, `flushMicrotasks`, `nextMacrotask`, `flushMacrotasks`,
  `visibleDocument`, `dispatchVisibilityChange`, `deferred`, `racingRegistrationPoll`,
  `staleTokenRefusal`, `registrationResponse`, `terminalObservation`, `responseWithRetryAfter`,
  `observeFailure`, `failureDetails`, the Problem fixtures); module-level fixtures deep-frozen;
  `REGISTRATION_PATH`.
- `frontend/tests/unit/api/`: `json`, `registration`, `client`, `client-authority`, `body-disposal`
  tests; `polling/`: `schedule`, `poll`, `poll-requests`, `retry-after`, `pool`, `visible-refresh`
  tests. `tests/unit/client.test.ts` deleted.
- Wire literals: `capabilityRead.operation`/`.path` from `src/wire.generated.ts`; the registration
  route is `REGISTRATION_PATH`; poll cadence literals stay as an independent oracle (no exported
  constant; exporting one is a production change).
- The four unlabelled case loops (APP-TESTS-19) run as 30 awaited, named subtests; three poll tests
  stop their poll in `finally`; two titles lose their ticket ids (ids moved to comments).
- `frontend/tests/run-unit-tests.ts`: refuses any `*.test.ts` under `tests/` outside `tests/unit/`.
- `frontend/eslint.config.js`: `no-restricted-syntax` rejects a bare `t.test(...)` statement (the
  known-safe node:test exemption matches the method by name).
- Docs: ADR-099; architecture.md (update note, layout row, Playwright-server and polling rows);
  conventions rule 28; AGENTS.md dated note; DEFERRALS locator note for D-REPAIR01D-F039.
- Proof: `docs/build/reports/CODEORG13B-proof/` (`split.mjs`, `assign.json`, `inventory.mjs`,
  `test-id-map.json`, `assertion-inventory.json`, `controls.py`, `controls.json`, `controls.log`).

## Design decisions

ADR-099: file assignment by the CODEORG01 behaviour map; symbol-scoped helper renames; frozen shared
fixtures; wire identities imported, cadence kept literal; named subtests only for the cited loops;
`finally` teardown; misplaced-test refusal (corrects ADR-098 Consequences); subtest lint rule.

## Verification

- `make lint`: exit 0 before (d3f80cc2) and after (d47ca8cf): ruff, mypy, Prettier, tsc, ESLint (incl. the new subtest rule), review checker `inventory`/`map`/`live` PASS.
- `check_review.py landed --ticket CODEORG13B --rev HEAD`: PASS at d47ca8cf; FAIL (6 problems: the five created files missing, the old file present) at d3f80cc2. `map`: PASS.
- Frontend unit (`npm run test:unit`): before 108 tests (105 in client.test.ts + 3) pass; after 138 pass (108 top-level + 30 named subtests), 0 fail.
- Each unit file alone (`node --test <file>`, 13 files): all exit 0; top-level names 108 = before except the 2 renames (test-id-map.json).
- Assertion inventory (inventory.mjs): 92 sites, 410 → 410 `assert.*` calls, every site equal as a multiset after split.mjs's symbol renames and literal replacements; 15 distinct texts rewritten only by those renames; none merged (assertion-inventory.json).
- `make test-browser`: 31 passed (Chromium).
- Python offline (`pytest -m "not pg"`): 2936 passed, 533 deselected (no Python file changed; collection equals CODEORG13A's 3469).
- Controls (controls.py on isolated copies): 7/7 decisive — misplaced top-level and nested `*.test.ts` refused (skipped with the guard removed), intact tree 138 passes, un-awaited subtest rejected (accepted without the rule), registrations/awaited/voided subtests allowed and other floating promises reported, frozen fixtures refuse mutation (accepted without the freeze), a seeded byte-bound defect fails the named subtest `capability list of 1048577 bytes, …`.
- Import identity from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Not run locally: PostgreSQL tests and `make test-pg-teardown` (F-045); no fresh in-ticket reviewer (usage limits).


## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 split over `client-fakes.ts`; `landed` passes | engineered → engineered | met | `landed --ticket CODEORG13B --rev HEAD` PASS (FAIL 6 at base d3f80cc2) |
| AC2 every assertion survives; no lost test | fixture-verified → fixture-verified | met | test-id-map.json 108 → 108, 0 lost, 2 renamed (+30 subtests); assertion-inventory.json 410 → 410, all equal after renames; each file passes alone |
| AC3 verification, controls, ADR, docs, records | engineered → engineered | met (CI at the pushed head: coordinator) | lint 0; unit 138 pass; Chromium 31; offline Python; controls 7/7 decisive; ADR-099; architecture/AGENTS notes; run ledger, BUILD_INDEX, LEDGER |

Not run locally: PostgreSQL tests and `make test-pg-teardown` (Docker Desktop hung, F-045; no Python
or harness file changed; hosted CI decides). No fresh in-ticket reviewer (usage limits).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
