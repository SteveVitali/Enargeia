# CODEORG02 — Test support, dependency guardrails and tooling foundation

Spec: docs/tickets/115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md
Base: 667683d1 (local tip of stevenvitali/enargeia-v09-codeorg02 at dispatch: CODEORG01 close + dispatch record)
Branch: codeorg02-work in /Users/stevenvitali/Enargeia-wt/codeorg02 (coordinator pushes stevenvitali/enargeia-v09-codeorg02)
Config: implement-spec full preset; committed build memory; offline-only (no runtime surface: test, tooling and documentation change); Phase 5.3 is the scratch-copy control run and the subset/full-suite runs.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T07:22:37Z (first clock read of the run; the worktree was created minutes earlier)
Closed: 2026-11-26T07:53:29Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read at start. No OPEN row is unblocked by this ticket: D-CODEORG01-2 (regex dialect, trigger a new schema registration), D-CODEORG01-3 (ADMIN02), D-REPAIR01D-2 (CODEORG14), D-DATA00F1-4 (DATA03B adds the synthetic exception row; this ticket builds the empty table it fills). None opened.

## Requirements

Deliverables 1–10 of the contract: (1) `tests/support/` package (paths, postgres, django, codec_guard), harness consumers rewired; (2) dependency-rules test (layer table, known edges with tickets, internal-module rule, ticket-ID names, empty fail-closed synthetic exception table with the five pinned names); (3) codec guard in support + `test_codec_sole_owner.py`, one path-keyed allowlist, fund02 importers switched; (4) one parametrized library-entry-point test; (5) harness tests in `tests/harness/`, probe renamed, one root idiom; (6) pg-marker collection hook, `_offline` suffixes dropped; (7) no `parents[N]` repository roots; (8) Prettier check, mypy on `tools/` and `tests/support/`; (9) review checker in `make lint`/`make test`/CI (`fetch-depth: 0`); (10) `engine/__init__.py` overview, `docs/README.md` start-here section.

## Acceptance criteria

AC1 support package, no test/conftest imports of moved support; AC2 the three architecture tests pass and fail on seeds; AC3 Django configured once, subset and full runs pass; AC4 no `parents[N]` roots, pg hook, `landed` PASS; AC5 lint coverage, CI at pushed head, inherited suites and teardown pass, no lost test; AC6 universal phase gate.

## Plan

Create the support modules from the exact moved code (codec guard lines 25–648 of `fund02/test_ownership.py` with public names; harness classes and the `pg_dsn` body from `tests/conftest.py`); derive the layer table and today's departures by scanning the tree; write each rule as a pure function over an in-memory tree so seeded controls live in the suite; rewire consumers mechanically (ROOT → `REPO_ROOT`, packet constants → `packet()`); then gates, a fresh-context review, fixes, scratch-copy controls and the final gates.

## Test matrix

AC1 → `tests/architecture/test_support_imports.py` (+7 seeded forms, 1 negative). AC2 → `test_dependency_rules.py` live rules + 36 seeded controls + positive control + empty-tree control; `test_codec_sole_owner.py` (+ seeded digest site per allowlisted module); `test_library_entry_points.py`. AC3 → `tests/harness/test_django_config.py`, `pytest tests/engine/admin`, `pytest tests/engine/foundation/fund03`, full suite. AC4 → grep, `tests/harness/test_pg_marker.py`, `check_review.py landed`. AC5 → `make lint`, `make test`, `make test-pg-teardown`, collected-id map. Removal controls → `docs/build/reports/CODEORG02-proof/controls.py`.

## Progress

- Baseline at 667683d1: `make lint` 0; `check_review.py map` PASS; `make test` 0 (2556 pytest incl. PG18 passed, 108 node, 31 Chromium); `make test-pg-teardown` 0; collected 2556 ids; digests of the moved files in `reports/CODEORG02-proof/before-sha256.txt`.
- 6b552a37 implementation; gates green (2611 pytest, 347 review self-test, 108 node, 31 Chromium, teardown, lint incl. inventory/map/Prettier/mypy 87 files); `landed --ticket CODEORG02` PASS; subsets admin 555 passed, fund03 353 passed.
- Fresh-context review (no edits) found 1 major, 6 minor, 4 nits; fixed in 8b6a97d8 (below).
- Scratch-copy controls run at 8b6a97d8; final gates at 8b6a97d8 (Evidence log).

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 support package | engineered | engineered | met | `tests/support/{__init__,paths,postgres,django,codec_guard}.py`; conftest declares fixtures/hooks only; teardown tests patch `tests.support.postgres` and run `conftest.pg_dsn.__wrapped__` |
| D2 dependency rules | engineered | engineered | met | `tests/architecture/test_dependency_rules.py`: `LAYERS`, `ALLOWED`, `KNOWN_EDGES` (8), `KNOWN_INTERNAL_IMPORTS` (53), `KNOWN_TICKET_NAMES` (12), `SYNTHETIC_IMPORT_EXCEPTIONS = ()`, `SYNTHETIC_EXCEPTION_NAMES` (five, cross-checked with module-map) |
| D3 codec guard | engineered | engineered | met | `tests/support/codec_guard.py` `ALLOWLIST` (+ read-only views), `tests/architecture/test_codec_sole_owner.py`; fund02 importers changed only in import lines and public names; tables proven equal to the originals |
| D4 library entry points | engineered | engineered | met | `tests/architecture/test_library_entry_points.py`; every assertion of the six removed checks kept (review item 5) |
| D5 harness layout | engineered | engineered | met | `tests/harness/test_{harness_config,pg_teardown}.py`; probe `test_pg_session_probe.py`; `REPO_ROOT == request.config.rootpath` test; probe asserts this checkout's support |
| D6 pg hook, suffixes | engineered | engineered | met | `pytest_collection_modifyitems` + `postgres.unmarked_server_tests`; `test_install.py`, `test_preflight.py` (R100) |
| D7 no parents[N] roots | engineered | engineered | met | `grep 'parents\['` in tests: only `sem00f/test_closure.py:83` `PACKAGE.parents[1]` (the engine package dir from the module object, not a repository root; CODEORG10A/11B own that guard) |
| D8 Prettier, mypy | engineered | engineered | met | Makefile lint; pyproject `files = ["engine", "tools", "tests/support"]`; `tools/generate_workbench_wire.py` annotated (no behaviour change; `--check` passes) |
| D9 review checker in gates | engineered | engineered | met | Makefile lint `inventory`, `map`, ruff/format/`mypy --strict` on review dir; test runs `test_check_review.py` (347 passed); CI already `fetch-depth: 0` (comment updated) |
| D10 docs entry | engineered | engineered | met | `engine/__init__.py` overview (paths marked as moving); `docs/README.md` "Start here" above the index marked history; README lint line |
| Before/after records, id map | engineered | engineered | met | `reports/CODEORG02-proof/test-id-map.json`: 2556 before, 0 lost, 58 renamed/moved, new tests listed |
| Seeded + removal controls | engineered | engineered | met | `reports/CODEORG02-proof/controls.json` (all 9 contract seeds and 18 removals fail; intact passes; identity = scratch copy); map seed below |
| Patch targets intercept | engineered | engineered | met | teardown tests assert the exact `docker rm` command recorded by the patched `subprocess.run` and the fake `_docker` side effects, which fail if the target does not intercept |
| Editable import identity | engineered | engineered | met | Evidence log |
| CI at pushed head | engineered | — | pending (coordinator) | coordinator pushes and reads `ci-boundary.sh --pr <n> --stack` |
| Out of scope respected | — | — | met | no production package moved; round-named tests not regrouped; no contract-row builders/`role_conn` |
| Invariants (no behaviour/identity change; no alias) | engineered | engineered | met | engine change is the `engine/__init__.py` docstring only; full suite unchanged in intent; no shim modules |
| B45 layout preflight | engineered | engineered | met | new code follows architecture.md/conventions; deviations and owned decisions in ADR-073 |
| Clock, history, deferrals, harness | — | — | met | dates from `date -u`; protected records appended only; no deferral needed |

## Evidence log

- Review fixes (8b6a97d8): known edges can no longer cover synthetic imports (only the three pinned schema re-exports, a subset of module-map `removed_edges`); "production" = every `engine` module (closes the `fund01_1.apply` gap); exception rows must equal the names their importer takes and cite ADR-070 and ADR-071 (module-map equality includes `adr`); importers under `engine/synthetic` refused; ticket-ID scan covers every file under `engine/`; root containers match only themselves (a new unmapped package is reported); `import_module`/`__import__` with a constant are imports; the probe refuses a foreign `tests.support`. New `test_support_imports.py`. Not adopted: a `pytester` control for the marker hook (the live `session.items` check covers real closures), versioned-name false positives (they fail loudly).
- `check_review.py map --data <copy without the engine.foundation.fund04.rules row>` → `current module has no map row: engine.foundation.fund04.rules`, `map: FAIL (8 problems)`, exit 1; unmodified data → PASS.
- Final gates at 8b6a97d8: `make lint` exit 0 (ruff, format, mypy 87 files, wire check, tsc+eslint, Prettier `--check`, review ruff/format/`mypy --strict`, `inventory` PASS, `map` PASS); `make test` exit 0: 2631 pytest passed incl. PostgreSQL 18 (Docker, no skips), review self-test 347 passed, node 108 pass / 0 fail, Chromium 31 passed; `make test-pg-teardown` exit 0 (container and volume confirmed absent); `check_review.py landed --ticket CODEORG02 --rev HEAD` PASS.
- Collected ids: before 2556, after 2631, lost 0, renamed/moved 58, new 69 (`reports/CODEORG02-proof/test-id-map.json`, script `test_id_map.py`).
- Moved files byte-identical: `fund01_2/test_install.py` 19ca8498…, `fund02_1/test_preflight.py` a594d135… equal their `_offline` digests (`before-sha256.txt`); no packaged resource moved.
- Scratch-copy controls at 8b6a97d8 (`reports/CODEORG02-proof/controls.json`, script `controls.py`; each copy first on `sys.path`, `engine.__file__` and `tests.support.postgres.__file__` recorded inside the copy): intact exit 0 (82 passed); the 9 contract seeds and 4 extra seeds fail the intended live test (unmarked PG test: collection `UsageError`, exit 4); 18 single-check removals each fail their in-suite control.
- Original checkout, `UV_PROJECT_ENVIRONMENT` unset: `uv run --frozen python -c "import engine; print(engine.__file__)"` → `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Known host noise: none observed (the 5 s timing test passed in every run).
- ci: pending (coordinator records at push).

## Evidence report

See docs/build/pr/CODEORG02.md (the PR body is this report).

## 2026-11-26T08:42:15Z — Repair round after independent review (ADR-074)

Harness: claude-code/claude-opus-5-5/subagent. Base: c949bd53 (pushed head of PR #39, CI green). Work branch `codeorg02-fix` in /Users/stevenvitali/Enargeia-wt/codeorg02-fix. An independent review found no major issue. Items fixed:

| item | outcome | evidence |
|---|---|---|
| 1 unmapped-module control could not fire (`map` reads df428f29) | fixed: `check_review.py live` (working-tree engine modules vs module-map: map row, planned file or inside a target package) runs in `make lint` | seeded `engine/foundation/fund04/unmapped_new.py` in the worktree: `map` PASS, `live` FAIL, `make lint` exit 2; removed → `live` PASS. Self-test +9 (`test_check_review.py -k live`); removal `remove-live-map-check` fails |
| 2 stale-internal-entry check not removal-sensitive | fixed: seeded control `stale-known-internal-import` | removal `remove-stale-known-internal-import-check` fails exactly that control |
| 3 departures keyed per pair | fixed: `KnownEdge.names` pins what each importer takes (names; module import = `(module)` + attributes read); new name and stale name both fail. `SYNTHETIC_REEXPORTED_NAMES` (12, equal to the pinned re-export edges) bars taking the case-harness re-exports from `engine.data.data00f0` outside it | the three probes (isolation `install`, urls `Delivery`, workbench `run_c202_adapter`) plus an attribute probe pass at c949bd53 and fail after; 13 new seeded controls; removals of the added/stale-name checks, attribute reads and the re-export rule each fail |
| 4 AC1 overclaim | corrected: dated AGENTS.md correction (old note untouched), PR body AC1 "partly met", DEFERRALS D-CODEORG02-1 (area conftest helpers and test-to-test imports → CODEORG05B, 07, 08, 11A, 11B, 12B; general scan with CODEORG12B) | ADR-074 §7 |
| nit: pg hook wiring / `getfixturevalue` | fixed: run-time rule `postgres.unmarked_server_use` in root autouse `_pg_marker_at_run_time`; subprocess sessions load this checkout's root conftest with stand-in server fixtures | new wiring test fails on the c949bd53 conftest (2 `getfixturevalue` cases); removing the run-time check or the collection-hook wiring each fails it. The teardown probe was caught as unmarked and now carries `pg` |
| nit: aliased `import_module` | fixed (`dynamic_importers`) | seed passes before, fails after; removal fails its control |
| nit: ALLOWED vs module-map `allowed` | fixed: equality test | drift seed passes before, fails after |
| nit: AGENTS.md:158 digest location | dated note: `PG_IMAGE` in `tests/support/postgres.py` | AGENTS.md |
| nit: REPO_ROOT vs rootpath under a symlink | fixed: resolved comparison; conftest found under either root | `pytest --rootdir <symlink>`: before `AssertionError /tmp/cg2-link != …`, after pass |

Controls: `docs/build/reports/CODEORG02-proof/controls-repair.json` (script `controls_repair.py`, every clone first on `sys.path`, identity recorded inside the clone): intact after/before exit 0; 6 seeds exit 0 on c949bd53 and 1 after; new wiring test on the old conftest exit 1; 9 removals exit 1.

Gates at the repair head (before commit, same tree): `make lint` exit 0 (incl. Prettier, mypy 87 files, review ruff/format/`mypy --strict`, `inventory`/`map`/`live` PASS); `make test` exit 0: 2650 pytest passed incl. PostgreSQL 18 via Docker, 0 skipped; review self-test 356 passed; node 108/0; Chromium 31 passed; `make test-pg-teardown` exit 0 (container and volume confirmed absent). Collected ids: 2631 at c949bd53 → 2650, 0 lost, 19 added. `landed`, history check and import identity: see the PR body (recorded after commit). Known host noise: none.
