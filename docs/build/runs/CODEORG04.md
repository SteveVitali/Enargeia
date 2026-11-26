# CODEORG04 — engine.database: core contract, storage, isolation and row security

Spec: docs/tickets/115h_CODEORG04__engine-database-package-moves.md (incl. the 2026-11-26T06:27:26Z coordinator admission note)
Base: 5c57a6b0 (local tip of stevenvitali/enargeia-v09-codeorg04 at dispatch: CODEORG03B ready + CODEORG04 dispatch record)
Branch: codeorg04-work in /Users/stevenvitali/Enargeia-wt/codeorg04 (coordinator pushes stevenvitali/enargeia-v09-codeorg04)
Config: implement-spec full preset; committed build memory; offline-only (package moves, renames, tests, docs; no runtime surface). Phase 5.3 is the fresh-install PostgreSQL suite, the scratch-copy control run and the wheel probe outside the checkout.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T15:09:39Z
Closed: 2026-11-26T15:52:27Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read at start. No OPEN row is closed by this ticket. Locator notes (no status
change) for D-FUND01.1-1, D-FUND01.2-1, D-FUND02.1-1/-2, D-AMEND01-1/-3, D-AMEND01-2 (its verifier is now
`row_security.require_row_security`) and D-CODEORG02-1 (database conftests moved; the isolation tests import the
security conftest helpers by dotted path until CODEORG07). D-CODEORG03A-3's DONE flip is still owed at the next
boundary dated after 2026-11-26 (same-day flip refused, F-005); not touched here. None opened.

## Requirements

Deliverables 1–10 of the contract: moves per module-map.json into `engine/database/{core_contract,storage,isolation.py,
row_security}` + `sql_script`, `catalog_inventory`, `migration`; public seams from `migration` and `core_contract`;
ADR-069 §5 re-pin with `tests/engine/database/test_installation_evidence.py` and the pre-AM-01 same-path variant;
`completion_owner` and other ticket IDs to domain wording; the permanent lock-key test; symbol renames; the test-only
applier to `tests/support/database/base_fragment.py`; fixture renames; test moves and SQL paths through the production
loaders; the package docstring with the setup order. Findings FOUNDATION-SRC-01/-02/-04/-05/-10/-21/-22/-25,
FOUNDATION-TESTS-01/-11/-18, APP-TESTS-07 (database parts).

## Acceptance criteria

AC1 old packages gone; `landed --ticket CODEORG04` PASS; no security→database exception (engineered). AC2 SQL bytes,
digests, lock key, identities unchanged; re-pin + old evidence refused; lock key pinned by a permanent test
(fixture-verified). AC3 no cross-package import of a non-exported database internal; renamed fixtures everywhere;
AGENTS dated note (engineered). AC4 full suite, test-pg-teardown, lint, wheel probe, no lost test (fixture-verified).
AC5 universal phase gate (engineered).

## Plan

1. Record the baseline (lint, full test, collection, SQL SHA-256, map, identities). 2. `git mv` every module, SQL file
and test; merge the two core-contract package roots and conftests. 3. Rewrite imports to the package seams; rename the
mapped symbols and fixtures; domain wording for ticket IDs. 4. Re-pin `artifact_path` (literal paths; a separate
`resource` lookup); move `MIGRATION_LOCK_KEY`/`InstallationReport` to `migration.py`. 5. Update the guards that name
paths (dependency rules, codec allowlist, support imports, library entry points, threat coverage). 6. New tests
(installation evidence, lock key, artifact/resource agreement, lock-key module control). 7. Docs (architecture.md,
AGENTS note, DEFERRALS notes, probe), ADR-079. 8. Full verification, controls, wheel probe, closeout.

## Test matrix

| AC | test |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG04`; `tests/architecture/test_dependency_rules.py` (layer table, no known security→database edge, no CODEORG04 departure left) |
| AC2 | `tests/engine/database/test_installation_evidence.py`; `storage/test_install_pg.py::test_pre_am01_evidence_is_refused` (same-path variant); `tests/engine/database/test_migration.py`; every pinned digest checked by the existing fresh-install verifiers; `identities-before/after.json` |
| AC3 | dependency-rules internal-import rule; `tests/architecture/test_support_imports.py`; grep for old names |
| AC4 | `make lint`, `make test`, `make test-pg-teardown`, wheel probe, `test-id-map.json` |
| AC5 | controls.json, this ledger, PR body, BUILD_INDEX, LEDGER |

## Progress

- 15:09Z recovery reads; worktree from 5c57a6b0; `make setup`.
- 15:10Z baseline: lint 0; 2846 pytest passed (incl. PG), 356 self-test, 108 node, 31 Chromium; teardown pass; map PASS.
- 15:20–15:35Z moves, seams, renames, guards, new tests, docs.
- 15:36Z full verification (after). 15:44Z the shared Playwright browser cache had been deleted outside this run
  (all 31 Chromium cases failed at `browserType.launch: Executable doesn't exist`); reinstalled the pinned headless
  shell with the repository's setup step and reran `make test-browser`: 31 passed.
- 15:50Z scratch-copy controls; closeout.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 moves per module-map | engineered | engineered | met | `check_review.py landed --ticket CODEORG04 --rev <work head>` PASS; old dirs absent |
| D1 "schema" not used for SQL packages | engineered | engineered | met | `core_contract`, `storage` |
| D1 security imports no database | engineered | engineered | met | no allowed edge, no known edge; control "security imports database" |
| D1 `__all__`, one path per symbol | engineered | engineered | met | each `__init__` and shared module; internal-import rule; library-entry test |
| D2 public seams | engineered | engineered | met | storage/isolation/row_security import `core_contract`, `migration`, `catalog_inventory`, `sql_script`; control "isolation reaches a core-contract internal module" |
| D3 artifact_path re-pin, lookup not path-derived | fixture-verified | fixture-verified | met | base/manifest literals; `SqlArtifactIdentity.resource`; `test_the_artifact_path_names_the_packaged_resource` |
| D3 old evidence refused (both verifiers) | fixture-verified | fixture-verified | met | `test_installation_evidence.py` (5 cases); 4 re-pin-revert controls |
| D3 pre-AM-01 literal kept + same-path variant | fixture-verified | fixture-verified | met | `storage/test_install_pg.py:122-150`; control "storage evidence compares paths only" |
| D3 retained references exact | engineered | engineered | met | `landed` PASS (the 5 module-map pairs only) |
| D4 completion_owner + other ticket IDs | engineered | engineered | met | listed expected-value changes below; ADR-079 §6 |
| D5 lock-key test (preimage + value) | fixture-verified | fixture-verified | met | `test_migration.py`; controls "preimage renamed", "own lock key" |
| D6 symbol renames; `name` values stay | engineered | engineered | met | `landed` symbol rows; `identities-*.json` (`name` unchanged) |
| D7 applier to tests/support | engineered | engineered | met | `tests/support/database/base_fragment.py`; `removed_edges` row gone |
| D8 fixture renames + AGENTS | engineered | engineered | met | `tests/conftest.py`, `tests/support/postgres.py`; AGENTS 2026-11-26T15:46:05Z note; grep finds no old fixture |
| D9 test moves; SQL paths through loaders | engineered | engineered | met | `tests/engine/database/**`; fund04/data00j0 tests use `core_contract.assemble()` |
| D10 package docstring with PostGIS step | engineered | engineered | met | `engine/database/__init__.py` |
| Out of scope (no SQL/digest/policy/grant/behaviour change; no composed installer; no 05A/05B work) | engineered | engineered | met | SQL SHA-256 equal; identities equal except `artifact_path`, `completion_owner`, new `resource`; no new function |
| Cross-cutting invariants 1–9, directive §7, ADR-069 §7/§8 (no alias, single objects) | engineered | engineered | met | no shim module; one `MIGRATION_LOCK_KEY` definition; seals untouched |
| Conventions / B45 layout preflight | engineered | engineered | met | dependency rules, naming, tests mirror `engine/database/`; deviations in ADR-079 |
| Clock, CI at pushed head, status layers, history, deferrals, reporting, context | engineered | engineered | met-engineered | dates from `date -u`; CI is read by the coordinator at push (`ci: pending`) |

Listed expected-value changes (contract D4): `BASE.completion_owner` `"FUND01.2"` → `"core-contract installer"`
(`core_contract/test_base.py::test_identity_is_frozen_and_denied`); storage preflight message "(FUND01.2)" →
"(core contract)" (`storage/test_install_pg.py` match and `storage/test_preflight.py` parameter, whose id changes).
Other assertions changed with intent kept: ADR-079 §7.

## Evidence log

- Baseline (before, 5c57a6b0): `make lint` exit 0; `make test` exit 0 (2846 passed in 241 s incl. PostgreSQL 18 via
  Docker, 0 skipped; 356 self-test; node 108/108; Chromium 31/31); `make test-pg-teardown` exit 0;
  `check_review.py map` PASS; `landed --ticket CODEORG04 --rev 5c57a6b0` FAIL (518 problems).
- After: `make lint` exit 0 (ruff, format, mypy strict, wire check, ESLint, Prettier, review ruff/mypy, inventory,
  map, live PASS); `make test`: 2853 passed in 230 s incl. PostgreSQL, 0 skipped; 356 self-test; node 108/108;
  Chromium 31/31 on the rerun (see Progress); `make test-pg-teardown` exit 0 (container and volume confirmed absent).
- Collection: 2846 → 2853, 490 renamed, 0 lost, 11 new (`docs/build/reports/CODEORG04-proof/test-id-map.json`). The four
  hashing-site cases of the core-contract installer are replaced (ADR-079 §7).
- SQL bytes: SHA-256 of the four files identical before/after (`sql-sha256-before/after.txt`).
- Identities: `identities-before.json` vs `identities-after.json` differ only in the four `artifact_path` values,
  `completion_owner` and the new storage `resource` field; `INTEGRATED_DEFINITION_SHA256` 392325cd…, `STORAGE_DEFINITION_SHA256`
  929cfb4a…, `ROW_SECURITY_POLICY_DIGEST` 5c9b6931…, `MIGRATION_LOCK_KEY` -3357862077551910764, sequence digests,
  statement counts, 131 policies + 18 ALTERs, guards and registrations equal. The fresh-install verifiers compare the
  live definitions with these pins in the PostgreSQL suite.
- Wheel: `uv build --wheel --offline`, installed `--no-deps` into a fresh venv under /tmp, locked dependencies exposed by
  a `.pth`, the probe run with `python -I` from /tmp: same results as `baseline-support.json` (645, 2, 5c9b6931…,
  `('serving_gateway',)`; the checkout-only entries fail as before); the wheel lists the four SQL files under
  `engine/database/` (`wheel-probe.json`).
- Original checkout, `UV_PROJECT_ENVIRONMENT` unset: `engine.__file__` = /Users/stevenvitali/Enargeia/engine/__init__.py.
- Controls: 20/20 as expected (`docs/build/reports/CODEORG04-proof/controls.json`, runner `controls.py`): on an isolated copy (engine.__file__ and its realpath = /Users/stevenvitali/Enargeia-wt/codeorg04-scratch/copy/engine/__init__.py) each seeded mutation fails its tests and the restored file passes: the four re-pin reverts, the lock-key preimage and a second lock key, a paths-only storage evidence check (the same-path variant), an artifact_path naming another file, security → database, an internal core-contract import, a ticket-named module, a vacuous removed-edge filter, a hashing site in the core-contract installer, JSON beside the lock-key hash, a moved harness name from a conftest, a renamed and an unscanned isolation test (threat map), two patch-target bypasses (storage loader, base reader) and a widened library API. Patch targets: the 19 `monkeypatch.setattr` sites in the moved tests name attributes of the new modules (raising=True) and each test asserts the patched effect; the two bypass controls show a patch that does not intercept fails its test.
- Fail-before: at 5c57a6b0 `landed --ticket CODEORG04` FAILs (518 problems) and the new test modules cannot import `engine.database`.

## Evidence report

See docs/build/pr/CODEORG04.md (the PR body is written from this ledger).
