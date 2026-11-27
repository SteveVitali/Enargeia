# CODEORG11A — Schema test readability

Spec: docs/tickets/115o_CODEORG11A__schema-test-readability.md (incl. the 2026-11-26T06:27:26Z admission, the CODEORG10A review note 2026-11-27T04:27:18Z and the CODEORG10B review note 2026-11-27T05:20:26Z)
Base: 89081e3b (local tip of stevenvitali/enargeia-v09-codeorg11a at dispatch; code equal to CODEORG10B's c8986703, CI run 45944010718 success; #50 ready, unmerged)
Branch: codeorg11a-work in /Users/stevenvitali/Enargeia-wt/codeorg11a (coordinator pushes stevenvitali/enargeia-v09-codeorg11a; PR base stevenvitali/enargeia-v09-codeorg10b while #50 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only and test-only (no engine/ change). PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045).
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T05:20:49Z (git reflog: branch codeorg11a-work created)
Closed: 2026-11-27T05:47:59Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read first (the rules, the rows naming this ticket's area and every
dated note since CODEORG02). No OPEN row is unblocked to DONE by this ticket. D-CODEORG02-1 stays
OPEN (CODEORG12B closes it with the general scan); its schemas part is done here. Locator notes
appended for D-DATA00J0-1 (`test_adverse.py` → `test_decisive_checks.py`), D-DATA00J0-2 (the
meta-schema decisiveness test → `test_construction_refusals.py`) and D-CODEORG02-1. No row opened
or closed.

## Requirements

1. Behaviour-named files under `tests/engine/schemas/` (at least `test_plain_json_instances.py`,
   `test_ref_memo_equivalence.py`, `test_numeric_limits.py`, `test_decisive_checks.py`); the three
   round-named schema files dissolved; the validator tests of the contract-case round files moved
   here (adapter tests stay for CODEORG11B).
2. Shared fakes in `tests/engine/schemas/support.py`; decoders shared unless deliberately
   independent (stated); no test imports another test module.
3. SIGALRM `time_limit` replaced by a portable timeout (no `signal.SIGALRM` under `tests/`);
   `set_int_max_str_digits` and class patches scoped; parametrize ids; qualified fixture names.
4. Provenance narration in docstrings replaced by invariants with ids last.
5. Notes: the §9 guard on `tests/support/imports.py` with a seeded parenthesized relative import;
   a seeded `import_module(..., __name__)` control that fails when the scan's `__name__` branch is
   removed, with its removal receipt.

## Acceptance criteria

- AC1 no round-named schema test file, no schema test module imports another; `landed` PASS.
- AC2 every assertion survives (inventory map); every file passes alone and in the full suite.
- AC3 verification green; removal-sensitive controls; B45 and ACs stamped; deferrals; ADRs;
  architecture.md and AGENTS.md; run ledger, PR body, BUILD_INDEX, LEDGER.

## Plan

1. Baseline: lint, offline suite, collection (3271), `landed` FAIL (10), `map` PASS.
2. Classify the round-file tests (validator vs adapter); support module; fixtures-only conftest.
3. Build the new files from the base sources by node extraction (bodies copied, renames applied
   by AST), new docstrings and ids; prune the moved tests from the contract-case round files.
4. Guard on the shared scan; portable `time_limit`; fixtures-only area; controls on an isolated
   copy; id map; assertion inventory; docs; ADR-091; closeout.

## Test matrix

| AC | Tests / evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG11A --rev HEAD` (FAIL 10 at base → PASS); `test_support_imports.py` (schemas fixtures-only + seeded controls) |
| AC2 | assertion-inventory.json (622 → 633; 618 verbatim + 4 manual; distinct 501 → 511); test-id-map.json (3271 → 3283; 129 renamed, 12 new, 0 lost); files-alone.txt; offline suite |
| AC3 | `make lint`; offline, review self-test, frontend unit, Chromium; controls.json 14/14; ADR-091; records |

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 four module-map `create` files exist | engineered | fixture-verified | met | tests/engine/schemas/test_{plain_json_instances,ref_memo_equivalence,numeric_limits,decisive_checks}.py; `landed` PASS |
| D1 other files named by behaviour; each invariant in one place | engineered | engineered | met | 9 more files (ADR-091 §1); test_e1_repairs/test_second_audit/test_adverse deleted (`landed` delete rows) |
| D1 contract-case validator tests moved; adapter tests left for CODEORG11B | engineered | fixture-verified | met | 40 validator test functions moved, plus the 2 child-output tests to tests/harness (test-id-map.json); remaining contract-case tests all use the adapter, fakes or member_order (ADR-091 §1) |
| D2 `support.py`; decoders independence stated; no test-to-test import | engineered | engineered | met | tests/engine/schemas/support.py docstring; schemas in `FIXTURES_ONLY_AREAS` (controls `fixtures-only-*`) |
| D3 no `signal.SIGALRM` under tests/; portable timeout | engineered | fixture-verified | met | tests/support/deadlines.py; `landed` absent row; tests/harness/test_deadlines.py; controls `time-limit-*` (4) |
| D3 `set_int_max_str_digits` and class patches scoped | engineered | engineered | met | `lowered_int_digit_limit` fixture; no class-wide patch in moved tests (ADR-091 §6) |
| D3 parametrize ids; qualified fixture names | engineered | engineered | met | 7 case tables with ids; 8 fixtures renamed (AGENTS.md note) |
| D4 invariant docstrings, ids last | engineered | engineered | met | grep for "On <sha>", "Pre-repair", "Finding", "Survivor" in the new files: none |
| Note (10A review): §9 guard on the shared scan + parenthesized relative seed | engineered | fixture-verified | met | test_review_journey_import_guard.py; controls `guard-*` (4) |
| Note (10B review): `__name__` seed + removal receipt | engineered | fixture-verified | met | `test_a_relative_import_module_against_dunder_name_is_resolved`; control `imports-dunder-name-unresolved` (1 passed → 1 failed) |
| Patch targets still intercept (APP-TESTS-04) | fixture-verified | fixture-verified | met | controls `patch-*` (3): shape_problems, _dialect_problems, _date_time |
| AC1 | engineered | engineered | met | `landed --ticket CODEORG11A --rev HEAD` PASS at b069fa6b |
| AC2 | fixture-verified | fixture-verified (offline) | met-pending-CI | inventory + id map above; every schemas file alone (files-alone.txt; test_catalog_pg.py is pg-only: hosted CI) |
| AC3 | engineered | engineered | met | lint 0; records; ADR-091 |
| Layout preflight (B45): dependency rules, naming, test conventions | engineered | engineered | met | `tests/architecture/` green; rules 21-27 (names by behaviour, ids last, support not collected, scoped state, removal controls, declared seams, oracles unchanged) |
| Out of scope respected (no engine/ change, no expected value/pin/count changed, synthetic adapter tests) | — | — | met | `git diff 89081e3b --stat -- engine` empty; inventory shows every old condition; contract-case adapter tests only pruned of moved tests |
| Operating rules (clock, CI at pushed head, layers, history, deferrals, reporting, context) | — | — | met | dates from `date -u`; `ci: pending`; layers above; append-only edits |

## Evidence log

- Baseline at 89081e3b (2026-11-27T05:26Z): `make lint` 0; offline 2738 passed / 533 deselected;
  collection 3271; `landed --ticket CODEORG11A` FAIL (10: 3 deletes, 5 creates, 2 SIGALRM
  matches); `map` PASS.
- Implementation commit b069fa6b: `landed --ticket CODEORG11A --rev HEAD` PASS (0 problems).
- Head: `make lint` 0 (`inventory`/`map`/`live` PASS); offline 2750 passed / 533 deselected;
  review self-test 356 passed; frontend unit 108/108; Chromium 31/31. Each file under
  tests/engine/schemas alone passes (files-alone.txt; the pg file is deselected offline).
- Collection: collect-before/after.txt; test-id-map.json: 3271 → 3283, 129 renamed, 12 new
  (2 seeded guard forms, 2 scan controls, 5 time-limit controls, 3 fixtures-only controls),
  0 lost. The 2 child-output tests moved with their module to tests/harness/test_deadlines.py.
- Assertions: assertion-inventory.json: 622 old conditions, 618 verbatim (after the recorded
  renames), 4 manual (the probe's anchor count now in the shared builder; the three guard calls
  that now take a module context), 0 unmapped; distinct conditions 501 → 511.
- Controls (controls.py/.json): 14/14 decisive on an isolated copy (`engine.__file__` =
  /Users/stevenvitali/Enargeia-wt/scratch-11a/tree/engine/__init__.py; copy removed after):
  4 guard (scan removed, module context dropped, seeded parenthesized relative import in
  engine/schemas/registry.py, seeded `__name__` import_module in engine/schemas/shape.py),
  1 `__name__` branch of tests/support/imports.py (receipt: `1 passed` → `1 failed`), 2
  fixtures-only, 4 time limit (no interrupt: fails by the child's 60 s timeout; watchdog not
  stopped; real interrupt converted; other thread allowed), 3 patch-target interception.
- Moved resource: `tests/engine/synthetic/contract_cases/child_output.py` (its one function's
  body is unchanged in tests/support/deadlines.py; a docstring was added). No packaged or
  checkout resource moved.
- From /Users/stevenvitali/Enargeia (UV_PROJECT_ENVIRONMENT unset): `uv run --frozen python -c
  "import engine; print(engine.__file__)"` → /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run locally: PostgreSQL tests (Docker hung, F-045; `test_catalog_pg.py` is unchanged and
  pg-marked, exercised only by hosted CI); `make test-pg-teardown` (no harness or path change).

## Deviations

ADR-091: the two decoders kept (deliberately independent); the §9 guard keeps its two text checks
next to the shared scan (no lost form); the `__name__` seed climbs to the root (the note's
literal `"...review_journey"` would name `engine.review_journey`); `output_after_ready` moved to
`tests/support/deadlines.py` with its tests to tests/harness; the race at the limit is a sanity
test, not a removal control. Routed to CODEORG11B: the contract-case conftest's now-unused
`companion`/`registry` fixtures and decoder copy; the adapter-side `_entry`/`_row`/`_assignment`
helpers.

## Self-review

No fresh in-ticket reviewer was spawned (usage limits; the coordinator's independent review
follows). Self-review: every moved body was copied from the base by AST node (no hand retyping),
renames are AST-scoped (Name/arg nodes of test functions), ruff/mypy strict clean, and the
inventory/id map are generated from the base commit and the tree.

## Repair round — 2026-11-27T06:22:13Z

Harness: claude-code/claude-opus-5-5/subagent. Base a6de50d2 (pushed head of PR #51); work
branch codeorg11a-fix in /Users/stevenvitali/Enargeia-wt/codeorg11a-fix. Test-only: no engine/
change. Docker hung (F-045): offline suite only; PostgreSQL legs from hosted CI.

Independent review findings and outcomes:

- MAJOR (time_limit fired in a C call that ends the body; the interrupt escaped `__exit__` as
  `KeyboardInterrupt` and aborted the session): fixed. While armed, `time_limit` installs one
  `SIGINT` handler; the watchdog sends `SIGINT` with `signal.pthread_kill`; a signal arriving
  while the handler sees `__enter__`/`__exit__` in the frame chain is recorded and raised only
  after the bookkeeping (stop, wait for its own sent signal, release, restore the previous
  handler). Fail-before on a6de50d2's deadlines.py: both C-call controls (`sum(range(10**8))`,
  backtracking regex) fail; after: pass (ADR-092 §1–§3).
- MINOR (a) (`interrupt_main` does not wake a blocking sleep): fixed by `pthread_kill`; the
  5 s sleep under a 0.2 s limit control fails on a6de50d2 and on the `interrupt-main-delivery`
  mutant, passes after. ADR-091's "interrupted as SIGALRM was" is corrected in ADR-092.
- MINOR (b) (exit swallowed a real Ctrl-C or an outer limit's interrupt): fixed; a real
  `SIGINT` during the exit propagates as `KeyboardInterrupt` (fails on a6de50d2: swallowed), an
  outer limit firing during an inner exit surfaces as the outer `TimeoutError`.
- NIT (the `__name__` seed is also caught by the guard's text and string-constant checks): a
  comment at the seed says so and names the direct scan control as the decisive one.

New controls (tests/harness/test_deadlines.py, 9 test ids, each its own child pytest session, so
an escaping `KeyboardInterrupt` aborts the child and fails the control): C call ending the body
×2; blocking sleep woken; real `SIGINT` in the body; real `SIGINT` during the exit; nested
limits (0.05 s then 0.4 s); outer limit firing during an inner exit; 300 boundary bodies ×2
(sleep, C call), each finished or its own `TimeoutError`, nothing armed, no later interrupt.
Collection 3283 → 3292 (9 new, none renamed or lost; collect-after.txt and test-id-map.json are
the b069fa6b records and are left as they are).

Removal receipts (docs/build/reports/CODEORG11A-proof/time_limit_controls.py →
time-limit-controls.json; each mutant an isolated copy under
/Users/stevenvitali/Enargeia-wt/scratch-11a-fix/<mutant>/, import identity recorded as
<copy>/tests/support/deadlines.py, the whole test_deadlines.py run from inside the copy):

| mutant | result | failing controls |
|---|---|---|
| identity (this head) | 17 passed | — |
| interrupt-main-version (a6de50d2) | 6 failed | C call ×2, sleep woken, real SIGINT in exit, boundary C call, nested (its `assert not disarmed()` inside the outer body: the old version installs no handler) |
| no-enter-exit-deferral | 5 failed | C call ×2, real SIGINT in exit, outer during inner exit, boundary C call |
| interrupt-main-delivery | 1 failed | sleep woken |
| real-sigint-as-timeout | 1 failed | real SIGINT in body |
| exit-drops-real-sigint | 1 failed | real SIGINT in exit |
| no-wait-for-own-signal | 17 passed (survivor) | — |

The survivor is the defensive wait for an already-sent signal: under the GIL the watchdog's
`pthread_kill` reaches the main thread before the main thread runs again, so the signal is
always already recorded when the exit drains; no deterministic control exists (ADR-092 §3).

Verification at the repair head: `make lint` 0 (ruff, format, mypy strict incl. tests/support,
wire check, ESLint/Prettier, review checker; `inventory`/`map`/`live` PASS); offline
`pytest -m "not pg"` 2759 passed / 533 deselected; tests/harness/test_deadlines.py 17 passed on
five consecutive runs of the boundary sessions. ADR-092 written; ADR index regenerated.
