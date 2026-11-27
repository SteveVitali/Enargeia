# CODEORG14 — Browser test architecture

Spec: docs/tickets/115r_CODEORG14__browser-test-architecture.md (incl. the 2026-11-26T06:27:26Z admission and the 2026-11-27T10:55:45Z CODEORG13B-review routing note)
Base: 320bcbba (local tip of stevenvitali/enargeia-v09-codeorg14 at dispatch; CODEORG13B's code, CI run 45984715469 success at e95832ea; #56 ready, unmerged)
Branch: codeorg14-work in /Users/stevenvitali/Enargeia-wt/codeorg14 (coordinator pushes stevenvitali/enargeia-v09-codeorg14; PR base stevenvitali/enargeia-v09-codeorg13b while #56 is open, else main; PR #pending)
Config: implement-spec full preset; committed build memory; offline-only. PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T11:06:59Z
Closed: 2026-11-27T11:49:01Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md: the rules, every row and dated note that names CODEORG14, the browser
specs, `shell.spec.ts` or the moved helpers, and the latest notes (CODEORG12B–13B). Other rows
were scanned by id and status only. D-REPAIR01D-2 is this ticket's and is closed (DONE, all five
gaps). D-FUND03-1 names the browser journeys as proxy evidence and gets a locator note (no status
change); D-ADMIN01A1-1/-2 name no moved file. No row opened.

## Requirements

- D1 Specs by feature over one `test.extend` signed-in-owner fixture: account-lifecycle, registration-status (the seven presentation cases moved from the helper), poll-refresh-races (incl. the previous-document race), session-end, layout-accessibility, no-js-fallback, holder-journeys; `shell.spec.ts` gone; every assertion and ordering precondition kept.
- D2 `support/registration.ts` (predicate, tracker, hidden-document state machine, reload selection; absorbs two files), `support/cdp.ts`, `support/response-body/` (streamed, paused); helpers named after exports; `accountFlows` and route constants.
- D3 Typed TS union for the server protocol mirrored by a Python enum.
- D4 D-REPAIR01D-2 gaps 1–5 with removal-sensitive controls; gap 5 done; ADR amending ADR-068.
- Routing (2026-11-27): ESLint subtest rule scoped to tests/unit/** (seeded controls); rationale corrected vs ADR-099 §8 and AGENTS; optional wire literals.
- Findings APP-TESTS-08, -09, -10, -13, -18, -21, INT-02.

## Acceptance criteria

- AC1 split over one fixture; one owner each for registration, CDP, response body; `landed` PASS (engineered)
- AC2 every journey assertion survives (inventory); suite passes locally, in hosted CI and in ≥ 20 constrained repeats (fixture-verified)
- AC3 five gaps closed with controls and the ADR-068 amendment; row DONE (engineered)
- AC4 universal phase-gate AC (engineered)

## Plan

Pure decision functions for every acceptance condition (testable without a browser); an
observation core shared by two body strategies; a fixture that reproduces the journeys' setup
once; journeys kept by name with their account sequence; the same-browser middle moved to
feature specs; credential entries of the supplementary journey run under both credentials.

## Test matrix

| AC | test | layer |
|---|---|---|
| AC1 | `check_review.py landed --ticket CODEORG14 --rev HEAD`; architecture/conventions rows | engineered |
| AC2 | test-id-map.json (31 → 59, 0 lost); assertion-inventory.json (237/237 located); 3 full runs; 20 repeats | fixture-verified |
| AC3 | support/response-body/response-body.spec.ts, support/cdp.spec.ts, support/registration.spec.ts, test_workbench_server.py; 18 + 3 + 3 seeded removals | engineered |
| AC4 | lint, unit, browser, Python offline, validators, closeout records | engineered |

## Progress

- 11:06Z baseline: lint 0; unit 138/138; browser 31/31 (59.9 s); Python offline 2936 passed / 533 deselected; collection 3469.
- Probe: Playwright `request.timing().startTime` matches no value computed from the shared DevTools fields (0 of 3 requests), so no read-only Playwright↔DevTools request-ID join exists (ADR-100 §4.4).
- b3620d52 work commit (recommitted from ed434f9e with only ADR-100 text changed; the final runs ran on that code); closeout commit follows.
- Final: 3 × 59/59 browser runs on b3620d52; 360/360 repeats; offline 2939 passed.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 seven feature specs over one owner fixture | engineered | engineered | met | `frontend/tests/browser/*.spec.ts`; `support/fixtures.ts` (`owner`, `server`, `accountFlows`, `credential`, `originGuard`) |
| D1 presentation cases in the spec; previous-document race in poll-refresh-races | engineered | engineered | met | `registration-status.spec.ts` "registration presentation…"; `poll-refresh-races.spec.ts` "a previous document's refusal…" |
| D1 `shell.spec.ts` gone | engineered | engineered | met | deleted; `landed` PASS at b3620d52, FAIL (19) at 320bcbba |
| D1 ordering preconditions kept | fixture-verified | fixture-verified | met | each quiesce/reveal/hide window precedes the same assertions; one added quiesce (shell capture reload; ADR-100 §1) |
| D2 registration / cdp / response-body owners | engineered | engineered | met | `support/registration.ts`, `support/cdp.ts`, `support/response-body/{observe,streamed,paused}.ts`; no second predicate (one `isRegistrationRead`) |
| D2 helpers named after exports; accountFlows; routes | engineered | engineered | met | `account-flows.ts`, `routes.ts`, `sign-in-layout.ts` (byte-identical move, sha256 0788e75e…), `workbench-server.ts` |
| D3 typed protocol + Python enum | fixture-verified | fixture-verified | met | `ServerCommand`/`ServerReply`; `Op` StrEnum dispatch; `test_the_browser_protocol_union_names_exactly_the_server_commands` + control |
| D3 proper launcher | engineered | engineered | met | `startWorkbenchServer`: repository from `import.meta.dirname`, interpreter from `UV_PROJECT_ENVIRONMENT` or `.venv` |
| D4 gap 1 acceptance contract | engineered | engineered | met | `withStreamedBody(…, "single-json-value")`; pure case + loopback "…without the single-value JSON contract" |
| D4 gap 2 Content-Length | engineered | engineered | met | `DeclaredLength` in the test server; `test_the_server_declares_the_length_of_a_buffered_response` (P1, P3 removals fail) |
| D4 gap 3 controls per condition | engineered | engineered | met | 18 decision, 3 end-to-end and 3 server seeded removals all fail their control (controls.log) |
| D4 gap 4 pairing by request ID | engineered | engineered | met | `recordFrameRequests`/`bindReloadedRead`; positional and loader removals fail (M5, M5b–d, M11); Playwright side by ADR-063 uniqueness (ADR-100 §4.4) |
| D4 gap 5 byte count vs Content-Length | engineered | engineered | met | `finishedStreamBody`; seeded truncation case; chunked loopback; M7 removal fails |
| D4 ADR-068 amendment | engineered | engineered | met | ADR-100 §5 |
| Routing (1) lint scope + seeded controls | fixture-verified | fixture-verified | met | browser `test.describe`/`test.use` pass (failed at 320bcbba); un-awaited and `void` unit subtests fail; awaited passes |
| Routing (2) rationale wording | engineered | engineered | met | ADR-100 §6 with Node 26.13 probe; rule comment; AGENTS note (`void` refused too) |
| Routing (3) wire literals | engineered | engineered | met | 7 unit files converted; `api/client.test.ts`, `api/transport-refusal.test.ts` keep literals as independent oracle (ADR-100 §7) |
| AC2 no test lost | fixture-verified | fixture-verified | met | test-id-map.json: 31 old → homes, +20 split, +8 controls = 59; Python +3, 0 lost |
| AC2 assertion inventory | fixture-verified | fixture-verified | met | inventory.py: 237 old `expect` statements, 237 located (5 by hand, noted) |
| AC2 ≥ 20 constrained repeats | fixture-verified | partly | met-engineered (F-045) | 360/360: 20 repeats of registration-status, poll-refresh-races and session-end on this loaded macOS host; the 4-CPU Linux container needs Docker (hung) — hosted CI's runner is the constrained leg |
| AC2 hosted CI | fixture-verified | pending | coordinator | coordinator pushes and reads CI |
| No product code, expected value or timing change | engineered | engineered | met | `git diff 320bcbba -- frontend/src engine` empty; assertion texts unchanged apart from renames (inventory); relocations in the map |
| `make test` PostgreSQL; `test-pg-teardown` | fixture-verified | not run locally | met-engineered (F-045) | Docker hung; harness untouched; hosted CI decides |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` (UV_PROJECT_ENVIRONMENT unset) |
| B45 layout preflight (conventions 23, 25–28, 30) | engineered | engineered | met | specs in `tests/browser/`, helpers in `support/` named after exports, support self-tests beside helpers (APP-TESTS-18), wire constants imported |
| Cross-cutting invariants; single owners; no alias | engineered | engineered | met | tests and test server only; old helper files deleted, no re-export left |
| Operating rules (clock, history, deferrals, harness, reporting) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |

## Evidence log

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
- ci: pending (coordinator records at push).

## Evidence report

See docs/build/pr/CODEORG14.md (the PR body) and the gap table above.

## Repair round — 2026-11-27T17:00:27Z

Trigger: independent review of PR #57 at 7df787ca (oracles sound, conservation intact; three gaps).
Worktree /Users/stevenvitali/Enargeia-wt/codeorg14-fix, branch codeorg14-fix from origin/stevenvitali/enargeia-v09-codeorg14 (7df787ca). Harness: claude-code/claude-opus-5-5/subagent. Docker not called (F-045). Decisions: ADR-101 (ADR-100 unchanged).

| item | outcome | evidence |
|---|---|---|
| 1 S1 settle wiring | fixed | `streamedStrategy(contract)` exported; `response-body.spec.ts › the streamed strategy settles a capture through both decisions`; seed (settle returns concatenated chunks, no `finishedStreamBody`) fails it: Expected the Content-Length error, Received `origin_rejected"}`; 18 others pass |
| 1 S6 tracker commit | fixed | `registration.spec.ts › a reload releases the replaced document's unreported read` (route holds the first read; probe: a replaced document's held read reports neither finished nor failed, route- or server-held); seed (no `reads.commit()`) fails: "registration reads settle while the document is hidden" |
| 1 S5 reload binding | fixed (cheap control exists) | `registration.spec.ts › a reload binds its read to the one reloaded document` (plain reload accepted; superseded `/stall` navigation → two DevTools document requests, one commit, one read); seed (no `bindReloadedRead` call) fails the `rejects.toThrow` |
| 2 D-REPAIR01D-2 row | fixed in place | 7 cells; status cell `DONE 2026-11-27 — … (as-of #57) · history: OPEN 2026-11-26`; dated correction note appended. History check: hosted range 2eb54a40..HEAD no violations; incremental 7df787ca..HEAD reports `status-date` (2026-11-27 already in the malformed row's 8th cell; no truthful new date exists; ADR-101 §4) |
| 3 shell checks per journey | restored | `JOURNEY_OWNERS` + `startBrowser` option; 5 tests × 4 journey owners (5 renamed with the journey prefix, 15 added); test-id-map.json dated correction (`corrections[0]`, after = 77, lost = 0) |
| nit ServerCommand fields | done | `OP_FIELDS`; server refuses other fields; union ↔ fields test + control; seed p1 (dispatch check removed) fails `test_the_server_refuses_a_command_with_other_fields` |
| nit 204 length | done | `DeclaredLength` skips 1xx/204/304; seed p2 fails `test_a_bodiless_status_declares_no_length` |

Evidence:
- Receipts: docs/build/reports/CODEORG14-proof/controls-repair.log. Each seed is one edit on an isolated copy. Frontend seeds run Playwright from the copy's `frontend/`. Python seeds run from the copy root, with engine and server `__file__` inside the copy. The intact worktree passes every case.
- `make lint`: exit 0 (ruff, mypy, Prettier, tsc, ESLint, review `inventory`/`map`/`live` PASS). `check_review.py landed --ticket CODEORG14 --rev HEAD`: PASS.
- Frontend unit: 138/138. `make test-browser`: 77/77 ×3 (2.2, 2.0, 2.5 min).
- `--repeat-each 5` of registration-status, layout-accessibility, no-js-fallback, support/registration.spec.ts and support/response-body/response-body.spec.ts: 249/250. The one failure was a 30 s timeout while setting up the `server` fixture: the Python server's start was slow under host load 5.4, then BrokenPipe on kill. The failing test, `registration presentation …`, was unchanged in this round. A rerun of registration-status ×5 gave 45/45.
- Python offline (`-m "not pg"`) over tests/support, tests/harness, tests/architecture and tests/engine/workbench: 947 passed / 26 deselected. `test_workbench_server.py`: 9 passed (+4).
- build-memory validator: tree no violations (18 warnings); history as in item 2.
- Import identity from /Users/stevenvitali/Enargeia (UV_PROJECT_ENVIRONMENT unset): /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run: PostgreSQL legs and `make test-pg-teardown` (F-045; hosted CI decides).
