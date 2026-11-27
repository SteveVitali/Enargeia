# CODEORG13B — Frontend client unit tests by behaviour

Spec: docs/tickets/115q_CODEORG13B__frontend-client-unit-tests-by-behaviour.md (incl. the 2026-11-26T06:27:26Z admission and the 2026-11-27T10:23:42Z CODEORG13A-review routing note)
Base: d3f80cc2 (local tip of stevenvitali/enargeia-v09-codeorg13b at dispatch; CODEORG13A's code, CI run 45979604179 success at ad799c97; #55 ready, unmerged)
Branch: codeorg13b-work in /Users/stevenvitali/Enargeia-wt/codeorg13b (coordinator pushes stevenvitali/enargeia-v09-codeorg13b; PR base stevenvitali/enargeia-v09-codeorg13a while #55 is open, else main; PR #pending)
Config: implement-spec full preset; committed build memory; offline-only. PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T10:24:08Z (git reflog: branch codeorg13b-work created)
Closed: 2026-11-27T10:42:45Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read in full first. No row is unblocked by this ticket. D-REPAIR01D-F039
names the client unit tests as its proxy location, so it gets a locator note (no status change).
D-REPAIR01D-2 (browser helpers) stays CODEORG14's. No row opened or closed.

## Requirements

- D1: `frontend/tests/unit/client-fakes.ts` first (fakes and flush helpers named by what they do), then
  `tests/unit/api/client.test.ts`, `api/registration.test.ts`, `polling/schedule.test.ts`,
  `polling/poll.test.ts`, and further files by behaviour as the map requires; `tests/unit/client.test.ts` gone.
- D2: wire literals imported from `wire.generated.ts` or exported constants; TS subtests or table cases
  with names for repeated cases; scoped global patches.
- Routing note: (1) the runner refuses any `*.test.ts` under `frontend/tests/` outside `tests/unit/`,
  seeded control, ADR-098 claim corrected; (2) the two stale architecture.md rows; (3) narrow the
  node:test floating-promise exemption so an un-awaited subtest fails, with a control.
- Findings APP-TESTS-01/-05/-11/-14/-15/-19/-21 (frontend parts).
- Out of scope: production code, expected values or timing, other CODEORG tickets' work.

## Acceptance criteria

- AC1 split into behaviour files over `client-fakes.ts`; `check_review.py landed --ticket CODEORG13B` passes (engineered).
- AC2 every unit assertion survives (name map); suite passes with no lost test (fixture-verified).
- AC3 universal phase-gate AC (engineered).

## Plan

Move each top-level test statement verbatim into its behaviour file with a scripted AST split
(`docs/build/reports/CODEORG13B-proof/split.mjs`, assignment `assign.json` from the CODEORG01 behaviour
map); rename the shared helpers by symbol; replace wire literals; hand-write `client-fakes.ts`; then
the small manual edits (named subtests for the four cited loops, `stop()` in `finally`, two titles,
the local microtask flush). Then the runner guard, the ESLint rule, docs, controls and inventory.

## Test matrix

| AC | check |
|---|---|
| AC1 | `landed` PASS at head, FAIL at base; files exist; old file gone |
| AC2 | per-file runs (each alone) collect 108 top-level names = before except 2 renames; assertion inventory 410 = 410, texts equal after renames |
| AC3 | `make lint`; frontend unit; `make test-browser`; offline Python; seeded controls; import identity |

## Progress

- 2026-11-27T10:24Z worktree, setup, recovery reads, baseline (lint 0; unit 108 pass).
- Split, fakes, manual edits, runner guard, ESLint rule; committed d47ca8cf.
- Verification and closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 `client-fakes.ts` with named fakes and flushes | engineered | engineered | met | `frontend/tests/unit/client-fakes.ts`; ADR-099 §2 (`flushMicrotasks`, `nextMacrotask`, `flushMacrotasks`, `deferred`, …) |
| D1 the four named files + further behaviour files | engineered | engineered | met | `api/{client,registration,json,client-authority,body-disposal}`, `polling/{schedule,poll,poll-requests,retry-after,pool,visible-refresh}`; ADR-099 §1 |
| D1 `tests/unit/client.test.ts` gone | engineered | engineered | met | deleted in d47ca8cf; `landed` PASS at d47ca8cf, FAIL (6) at d3f80cc2 |
| D2 wire literals from `wire.generated.ts` / one constant | engineered | engineered | met | `capabilityRead.operation`/`.path`; `REGISTRATION_PATH`; cadence literals kept as independent oracle (ADR-099 §3) |
| D2 names for repeated cases | fixture-verified | fixture-verified | met | 4 cited loops → 30 named subtests; control `a-named-subtest-reports-the-failing-case` |
| D2 scoped global patches; one teardown idiom | engineered | engineered | met | `t.mock` only; three `stop()` calls moved into `finally` (ADR-099 §5); fixtures deep-frozen (control `shared-fixtures-are-frozen`) |
| Routing (1) misplaced `*.test.ts` refused; ADR-098 corrected | fixture-verified | fixture-verified | met | `tests/run-unit-tests.ts` `misplacedUnitTests`; controls 1–3 decisive; ADR-099 §7 |
| Routing (2) architecture.md rows | engineered | engineered | met | Playwright-server and polling rows updated (dependency direction per ADR-098 §3); layout row and update note |
| Routing (3) un-awaited subtest rejected | fixture-verified | fixture-verified | met | `eslint.config.js` `no-restricted-syntax`; controls 4–5 decisive; ADR-099 §8 |
| APP-TESTS-14 ids last in titles | engineered | engineered | met | two titles renamed; ids in comments; test-id-map.json `renamed` |
| AC2 no lost test, every assertion | fixture-verified | fixture-verified | met | test-id-map.json (108 → 108, 0 lost, 2 renamed, +30 subtests); assertion-inventory.json (410 → 410, all equal after renames, none merged) |
| Each new file passes alone | fixture-verified | fixture-verified | met | per-file runs (collect): 13 files rc 0 |
| No production code, expected value or timing change | engineered | engineered | met | `git diff --stat d3f80cc2 -- frontend/src` empty; inventory equality |
| Moved resources byte-identical | fixture-verified | n-a | met | no resource moved (`E201-journeys.json` read in place, path depth adjusted) |
| Patch targets still intercept | fixture-verified | fixture-verified | met | the two `t.mock.method(globalThis, "setTimeout")` sites (visible-refresh) patch the same global; their tests pass |
| `make test` with PostgreSQL; `test-pg-teardown` | fixture-verified | not run locally | met-engineered (F-045) | Docker hung (coordinator instruction); no Python or harness file changed; hosted CI decides |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
| CI at the pushed head | engineered | pending | coordinator | coordinator pushes and reads CI |
| B45 layout preflight (conventions 21, 22, 25, 27–30) | engineered | engineered | met | unit tests mirror `src/api`, `src/polling`; kebab-case; support is not `*.test.ts`; rule 28 text extended [checked] |
| Cross-cutting invariants; single owners; no alias | engineered | engineered | met | tests only; no second fake set (one `client-fakes.ts`); no compatibility file left |
| Operating rules (clock, history, deferrals, harness, reporting) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |

## ADR translation notes (ADR-037, ADR-040, ADR-065)

2026-11-27 — these ADRs cite client unit tests by description or position in the former
`frontend/tests/client.test.ts`; names and assertions are unchanged, only the location moved:
- ADR-037 "two pre-existing client tests": `registration requires the exact associated maturity fields
  and records actual wait` and `registration rejects historical stages and nonstring versions even on
  empty pages`, in `frontend/tests/unit/api/registration.test.ts`.
- ADR-040 "the missing-declaration test": `a missing server declaration never starts a registration
  read` (`api/registration.test.ts`); "the stream matrix": `list and bootstrap enforce their own
  streamed UTF-8 byte bounds and cancel excess bodies` (`api/json.test.ts`, now 12 named subtests).
- ADR-065 the F-039 unit tests: `a retired read's 401 ends the session once before its replacement
  refusal` and neighbours (`a retired read's 403 or 200 …`, `a visibility-retired 401 handled after a
  reset …`, `a read retired by a reset …`) in `api/client-authority.test.ts`, over
  `racingRegistrationPoll` (was `racing`) in `client-fakes.ts`; "visible cadence supersession … client
  unit tests" are in `polling/visible-refresh.test.ts`.

## Evidence log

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
- ci: pending (coordinator records at push).

## Evidence report

See docs/build/pr/CODEORG13B.md (the PR body) and the gap table above.
