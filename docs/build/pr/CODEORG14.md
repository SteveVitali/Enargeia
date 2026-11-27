# CODEORG14 — Browser test architecture

PR-Identity: CODEORG14 · PR #57 → main (operator merged #56)

## Summary

The ~905-line first test of `frontend/tests/browser/shell.spec.ts` ran four journeys through two
booleans and about thirty behaviours. It is now seven feature specs over one signed-in-owner
fixture. The scenario helpers are tests, and each browser support concern has one owner. The
test-server protocol is typed on both sides, and the five D-REPAIR01D-2 gaps are closed with
removal-sensitive controls. This is the last corrective ticket before ADMIN01A2. Test and
test-server only: no product code, expected value or timing changes. Requirement ids: B45;
CODEORG14 AC1–AC4 (no canonical REQ id changes owner). Findings: APP-TESTS-08 (typed protocol),
-09, -10, -13, -18, -21, INT-02.

## What changed

- Specs (`frontend/tests/browser/`): `account-lifecycle` (the same-browser and
  supplementary-character journeys, password counting, acknowledgement IDs, line-break refusal,
  six escaped entries), `holder-journeys` (the two cross-browser journeys), `registration-status`
  (reloaded shell, the presentation cases, version/epoch changes, no-referrer/restricted, expiry,
  connection loss), `poll-refresh-races` (held read, stalled refusal, pagehide, previous-document
  race), `session-end` (reset from another context, step-up stale token and sibling sign-in under
  both credentials; the F-039 pair), `layout-accessibility` (palette/320 px/axe, transfer budget,
  200 % reflow, delayed stylesheet), `no-js-fallback`. `shell.spec.ts` deleted.
- Support (`frontend/tests/browser/support/`): `fixtures.ts` (`server`, `accountFlows`,
  `credential`, `originGuard`, `owner`); `registration.ts` (predicate, tracker over
  `PendingReads`, `DocumentVisibility` state machine, `withReloadedRegistration`); `cdp.ts`
  (session, frame, drain, `recordFrameRequests`, `bindReloadedRead`); `response-body/`
  (`observe.ts`, `streamed.ts` `withStreamedBody`, `paused.ts` `withPausedBody`);
  `account-flows.ts`, `routes.ts`, `workbench-server.ts` (launcher, `ServerCommand`/`ServerReply`),
  `sign-in-layout.ts` (byte-identical move). Removed: `registration-presentation.ts`,
  `registration-quiescence.ts`, `registration-reload-race.ts`, `reload-registration.ts`,
  `response-body.ts`. `response-body.spec.ts` moved beside its helper; `cdp.spec.ts` and
  `registration.spec.ts` added beside theirs.
- Test server (`tests/support/workbench_server.py`): `Op` StrEnum dispatch; `DeclaredLength`
  declares `Content-Length` on buffered responses. `test_workbench_server.py`: union ↔ enum check
  with control, and a running-server length check.
- `frontend/eslint.config.js`: the subtest rule applies to `tests/unit/**` only and refuses `void`.
  Seven unit files take `capabilityRead.problem`/`.response`/`.csrf` instead of literals.
- Docs: ADR-100 (amends ADR-068, corrects ADR-099 §8); architecture.md update note and rows;
  conventions rule 28; AGENTS.md dated note; DEFERRALS D-REPAIR01D-2 → DONE, locator note
  D-FUND03-1.
- Proof: `docs/build/reports/CODEORG14-proof/` (`test-id-map.json`, `assertion-inventory.json` with
  `inventory.py`, `controls.log` with `mutate.sh`).

## Design decisions

- The four journey names stay as tests with their account sequence. The shell checks the old
  journey ran in all four journeys (shell capture and headers, palette/320 px/axe, budget, 200 %
  reflow, script-free navigation) run once per journey owner (`JOURNEY_OWNERS`, ADR-101 §3); the
  other same-browser-only middle runs once in the feature specs. The supplementary credential's later entries run in
  `session-end` under both credentials (ADR-100 §1).
- Cancellation acceptance needs the caller's explicit single-value JSON contract. Page EOF is not
  observed (ADR-100 §4.1).
- Playwright exposes no DevTools request ID (probe). DevTools records are joined by request ID,
  and the Playwright request by ADR-063 uniqueness. An ambiguous window fails and never falls back
  to position. So the shell capture reload now quiesces first, the ADR-067 precondition
  (ADR-100 §1, §4.4).
- Decisions are pure functions so each condition has a removal-sensitive control. The three
  call sites that wire them (the streamed strategy's settle, the tracker's commit, the reload
  binding) have controls too (ADR-101 §1).

## Repair round (2026-11-27, ADR-101)

An independent review of 7df787ca found the oracles sound and three gaps; all fixed:

1. Wiring controls. `streamedStrategy(contract)` is exported and its `settle` is tested with fake
   captures. `registration.spec.ts` adds a held read of a replaced document, which only the
   tracker's commit releases, and a superseded reload navigation, which only `bindReloadedRead`
   refuses. Seeded removals S1 (skip `finishedStreamBody`), S5 (no `bindReloadedRead` call) and
   S6 (no `reads.commit()`) each fail their new control on an isolated copy
   (`CODEORG14-proof/controls-repair.log`).
2. DEFERRALS D-REPAIR01D-2 has seven cells again. Its status cell leads with DONE (`as-of #57`)
   and keeps `OPEN 2026-11-26` as history. A dated correction note was appended.
3. The shell checks of `shell.spec.ts:283-443` at 2eb54a40 run again for all four journey owners
   (new fixture option `startBrowser`). The five first-round titles gain the journey prefix, and
   15 variants were added. `test-id-map.json` carries a dated correction.

Nits: the test server and `ServerCommand` agree on each command's request fields, and the server
refuses other fields. `DeclaredLength` sets no length on 1xx/204/304. Both have seeded controls.

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 split, one owner each, `landed` PASS | engineered | met | `check_review.py landed --ticket CODEORG14 --rev HEAD` PASS (FAIL 19 at 320bcbba); map PASS |
| AC2 every assertion survives; suite green locally, hosted, ≥ 20 constrained repeats | fixture-verified | met locally; hosted pending; constrained = host repeats (F-045) | 31 → 59 tests, 0 lost (test-id-map.json); 237/237 old `expect` statements located (assertion-inventory.json); 3 full runs 59/59 on b3620d52; 360/360 in 20 repeats of the registration, race and session-end specs (macOS host) |
| AC3 five gaps, controls, ADR-068 amendment, row DONE | engineered | met | ADR-100 §4–§5; 18 decision + 3 end-to-end + 3 server seeded removals each fail their control (controls.log); DEFERRALS D-REPAIR01D-2 DONE |
| AC4 universal phase-gate | engineered | met (CI pending) | lint 0; unit 138/138; browser 59/59 ×3; Python offline 2939 passed / 533 deselected; collection 3469 → 3472 (+3, 0 lost) |

## Verification

- `make lint`: exit 0 before (320bcbba) and after (b3620d52): ruff, mypy, Prettier, tsc, ESLint, review checker `inventory`/`map`/`live` PASS.
- `check_review.py landed --ticket CODEORG14 --rev HEAD`: PASS at b3620d52; FAIL (19 problems) at 320bcbba. `map`: PASS.
- Frontend unit (`npm run test:unit`): 138/138 before and after.
- `make test-browser` (Chromium): before 31/31; after 59/59 in six full runs (three during development, three on b3620d52: 1.5, 1.5, 1.8 min).
- Repeats: `registration-status`, `poll-refresh-races`, `session-end` with `--repeat-each 20`: 360/360 passed (14.4 min) on the loaded macOS host (other sessions, plus this run's Python suite and controls in parallel). The 4-CPU Linux container (ADR-068) needs Docker (F-045): not run.
- Python offline (`pytest -m "not pg"`): before 2936 passed / 533 deselected; after 2939 / 533. Collection 3469 → 3472: +3 `test_workbench_server.py` tests, none lost.
- Test map: 31 old Chromium tests → 31 homes (4 journeys keep their names), +20 split from the journeys, +8 controls = 59 (test-id-map.json). Assertion inventory: 237 old `expect` statements (shell.spec.ts, the two scenario helpers, response-body.spec.ts) located in the new tree (232 by normalised text, 5 by hand with notes; assertion-inventory.json, inventory.py).
- Moved resource: `support/sign-in-layout.ts` byte-identical to `signin-reflow.ts` (sha256 0788e75e8e74786abd49963400e544306f18fdca74519aa8364e9a37035fc68a). `git diff 320bcbba -- frontend/src engine`: empty.
- Controls (controls.log, mutate.sh; scratch copies with their own frontend/ and Python root, import identity recorded): 18 decision removals, 3 end-to-end and 3 server removals each fail their control. The intact copies pass. Fail-before: the new server tests fail 3/5 against the base server. ESLint: a browser `test.describe`/`test.use` passes now and failed at 320bcbba. An un-awaited or `void`ed unit subtest fails. Node 26.13 probe: the parent waits for the subtest, but its later code runs first.
- Probe: Playwright `request.timing().startTime` matched no value computed from the shared DevTools fields (0/3 requests), so no read-only request-ID join is available.
- Import identity from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- build-memory validator (tree): no violations (18 warnings); history mode on the staged closeout below.
- Not run locally: PostgreSQL tests and `make test-pg-teardown` (F-045). There was no fresh in-ticket reviewer (usage limits).
- Repair round (ADR-101): lint 0; `landed` PASS; unit 138/138; browser 77/77 ×3; touched specs
  ×5 249/250 (one `server` fixture start timeout under load, rerun 45/45); Python offline subset
  947 passed; seeded S1/S5/S6/p1/p2 each fail their control (`controls-repair.log`); validator
  tree clean, hosted-range history clean (run ledger, repair round).
- CI: pending (the coordinator reads it at the pushed head).

## Not run / deviations

- PostgreSQL tests and `make test-pg-teardown` not run locally (Docker hung, F-045); the harness is
  untouched; hosted CI decides.
- The 4-CPU Linux container reproduction (ADR-068) needs Docker. The ≥ 20 repeats ran on the
  loaded macOS host instead; hosted CI's runner is the constrained leg.
- No fresh in-ticket reviewer (usage limits); the coordinator's independent review follows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
