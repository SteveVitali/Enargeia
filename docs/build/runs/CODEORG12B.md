# CODEORG12B — Workbench tests by behaviour

Spec: docs/tickets/115p_CODEORG12B__workbench-tests-by-behaviour.md (incl. the 2026-11-26T06:27:26Z admission); coordinator brief: also land the general scan of D-CODEORG02-1 (no test module anywhere imports another test module or a conftest, conventions rule 23) and close the row
Base: 83b6fe88 (local tip of stevenvitali/enargeia-v09-codeorg12b at dispatch; CODEORG12A's code incl. the ADR-095 rule fix, CI run 45965356904 success at 8769cb83; #53 ready, unmerged)
Branch: codeorg12b-work in /Users/stevenvitali/Enargeia-wt/codeorg12b (coordinator pushes stevenvitali/enargeia-v09-codeorg12b; PR base stevenvitali/enargeia-v09-codeorg12a while #53 is open, else main; PR #pending)
Config: implement-spec full preset; committed build memory; offline-only, test-only (no engine/ change). PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T08:36:51Z (git reflog: branch codeorg12b-work created)
Closed: 2026-11-27T08:56:57Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read first (the rules, every OPEN/PARTIAL row and the dated notes since
CODEORG02). D-CODEORG02-1 is unblocked by this ticket (its last area part and the general scan):
verified and flipped to DONE 2026-11-27 (retained date 2026-11-26, < 48 h, so no `as-of`).
D-ADMIN01A1-1/-2 keep their staging and human legs; locator note appended. No row opened.

## Requirements

1. Tests regrouped by behaviour: at least `test_account_forms.py`, `test_session_lifecycle.py`,
   `test_registration_read_refusals.py`; `test_mount.py` and `test_reader.py` dissolved; review-round
   narration replaced by stated invariants with IDs last.
2. Helpers in `tests/engine/workbench/support.py`; no test imports another test module; scoped
   monkeypatching; fixture names qualified.
3. (D-CODEORG02-1) the general scan in `tests/architecture/test_support_imports.py` over every
   module under `tests/`, every import form, seeded removal controls; close the row.

## Acceptance criteria

- AC1 named by behaviour, helpers in `support.py`, `test_mount.py`/`test_reader.py` gone, no
  workbench module imports another (`absent` row); `landed` PASS.
- AC2 every assertion survives (inventory map); full suites pass with no lost test.
- AC3 verification green; removal-sensitive controls; B45 + ACs stamped; deferrals; ADRs; guides
  and AGENTS note; run ledger, PR body, BUILD_INDEX, LEDGER.

## Plan

Baseline → support.py and the fixtures-only conftest → scripted move of each test body (fixture
and helper renames by a scoped token renamer) → import pruning and format → narration and scoped
patches → keyword construction → general scan + controls → test-id map, assertion inventory,
isolated-copy controls → docs → closeout.

## Test matrix

| AC | planned evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG12B --rev HEAD`, `map`, `live`; general scan (0 violations) |
| AC2 | assertion-inventory.json; test-id-map.json; each workbench file alone; offline suite, review self-test, frontend unit, Chromium |
| AC3 | general-scan seeded/negative controls; controls.json on an isolated copy (scan removals, seeded tree imports, patch redirects) |

## Progress

- 2026-11-27T08:38:57Z baseline recorded (lint 0, offline 2823 passed / 533 deselected, frontend unit 108, Chromium 31, 3356 collected, map PASS, landed FAIL 58).
- Regroup, support, conftest, narration, scoped patches, keyword construction, general scan; checkpoint a784783a; landed PASS; lint 0.
- Map, inventory, controls (36/44 decisive; 8 guard patches explained), docs, closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 files by behaviour (three named + others) | engineered | engineered | met | `test_account_forms`, `test_session_lifecycle`, `test_registration_read_refusals` + `test_signup_terms_reference`, `test_registration_{snapshot_loss,read_disclosure,operation_guards,release_boundaries}`; ADR-096 §1 |
| D1 `test_mount.py`/`test_reader.py` dissolved (map `delete` rows) | engineered | engineered | met | `landed` PASS (0) at a784783a (FAIL 58 at base); also `test_snapshot_and_terms.py`, `test_error_precedence.py` (APP-TESTS-01 round files) |
| D1 narration → invariants, IDs last (APP-TESTS-14) | engineered | engineered | met | module docstrings; release-grant docstring; three FUND03 comments; ticket id out of one test name |
| D2 helpers in `support.py`; conftest fixtures only | engineered | engineered | met | `support.py` (13 names); conftest has 3 fixtures and no exported helper |
| D2 no test imports another test module | engineered | engineered | met | `absent` row; general scan 0 violations |
| D2 scoped monkeypatching (APP-TESTS-15) | engineered | engineered | met | class-wide `__setattr__` patches inside `monkeypatch.context()`; `T0` kept by decision (ADR-096 §5) |
| D2 fixture names qualified (APP-TESTS-20) | engineered | engineered | met | `workbench_mount`, `workbench_client`, `registration_reader` |
| APP-TESTS-05 keyword construction | engineered | engineered | met | `GrantScope`/`Evidence` by field in conftest, support, `workbench_server.py`, `test_registration_release.py` |
| D-CODEORG02-1 general scan, every form, seeded controls | engineered | engineered | met | `imports_of_test_modules`; 60 seeded + 8 negative + 1 general; controls 11/11 decisive; row DONE |
| AC2 assertion inventory | fixture-verified | fixture-verified | met | 460 old → 465 new, 460 verbatim, 0 manual, 0 unmapped; distinct 383 → 387 |
| AC2 no lost test | fixture-verified | fixture-verified | met | 3356 → 3425: 417 renamed, 69 new, 0 lost |
| Each workbench file alone and in the suite | fixture-verified | fixture-verified | met | files-alone.txt (20 files, 649 tests) and the offline suite |
| Patch targets still intercept | engineered | engineered | met (qualified) | 25/33 redirects decisive; 8 reach-guards: text-identical targets, empty engine diff, `raising=True` (ADR-096) |
| Moved resources byte-identical | fixture-verified | n/a | met | tests only; no resource file moved |
| `make test` with PostgreSQL; `make test-pg-teardown` | fixture-verified | not run locally | met-engineered (F-045) | Docker Desktop hung (coordinator instruction); no pg-marked test moved or renamed (533 deselected before and after); hosted CI runs pg |
| frontend unit, Chromium (server support touched) | fixture-verified | fixture-verified | met | 108 and 31 passed after the `workbench_server.py` keyword change |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
| CI at the pushed head (`ci-boundary.sh --stack`) | engineered | pending | coordinator | coordinator pushes and reads CI |
| Out of scope: production code, expected values, pins, counts | — | unchanged | met | `git diff 83b6fe88 -- engine` empty; inventory verbatim |
| Cross-cutting invariants; single owners; no alias | engineered | engineered | met | no second import path for any helper; the scan reuses `tests.support.imports` |
| B45 layout preflight (conventions 21–27) | engineered | engineered | met | names by behaviour; support.py; fixtures-only conftest; scoped patches; guard derives from the tree and asserts non-empty; rule 23 [checked] |
| Operating rules (clock, history, deferrals, harness, reporting) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |

## Evidence log

- `make lint`: exit 0 before and after (`inventory`, `map`, `live` PASS).
- `uv run pytest -m "not pg"`: before 2823 passed / 533 deselected; after 2892 passed / 533 deselected (103.6 s). One earlier after-run inside a shell `&` job failed 27 `time_limit`/cycle tests because that job ignores SIGINT; rerun in the foreground and as a plain background task: all pass.
- `uv run pytest docs/engineering/review/test_check_review.py`: 356 passed.
- `npm --prefix frontend run test:unit`: 108 passed before and after. `make test-browser` (Chromium): 31 passed before and after.
- `check_review.py landed --ticket CODEORG12B --rev HEAD`: FAIL (58) at 83b6fe88, PASS (0) at a784783a; `map` PASS.
- Proof (docs/build/reports/CODEORG12B-proof/): collect-before.txt (3356), collect-after.txt (3425); `test_id_map.py` → test-id-map.json (417 renamed, 69 new, 0 lost, 0 problems); `assertion_inventory.py 83b6fe88 .` → assertion-inventory.json; `controls.py` → controls.json, controls.log (isolated copy /Users/stevenvitali/Enargeia-wt/codeorg12b-scratch/tree, engine.__file__ = <copy>/engine/__init__.py): 36/44 decisive, the 8 non-decisive are reach-guard patches (ADR-096); files-alone.txt.
- Import identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset, `uv run --frozen python -c "import engine;print(engine.__file__)"` → /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run: PostgreSQL tests and `make test-pg-teardown` (F-045; hosted CI; no harness change), a fresh in-ticket independent reviewer (usage limits; the coordinator's review follows).

## Evidence report

See docs/build/pr/CODEORG12B.md (the PR body): AC table, verification, deviations (ADR-096).
