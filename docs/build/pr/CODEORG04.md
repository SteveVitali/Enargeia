PR-Identity: CODEORG04

## Summary

CODEORG04 (115h, B45) puts the ordered database setup in one package named by responsibility:
`engine/database/` with `core_contract/` (step 1), the administrator's PostGIS step (2, documented),
`storage/` (3), `isolation.py` (4) and `row_security/` (5), plus the shared `sql_script.py`,
`catalog_inventory.py` and `migration.py`. The package docstring states the order. Security no
longer imports the installers, and the installers reach each other only through package seams.
Every SQL byte, digest, the migration lock key and every database identity are unchanged;
`artifact_path` is re-pinned to the new paths and evidence with an old path is refused
(ADR-069 §5). Decisions: ADR-079.

## What changed

- **Moves (module-map.json).** `engine/foundation/fund01_1` + `fund01_2` → `engine/database/core_contract/`
  (`artifact.py` → `base.py`; `sql/core_base.sql`, `sql/core_tail.sql`), `fund01_1/sqlsplit.py` →
  `engine/database/sql_script.py`, `fund01_1/inventory.py` → `engine/database/catalog_inventory.py`,
  `fund01_1/apply.py` → `tests/support/database/base_fragment.py` (test-only), `fund02_1` →
  `engine/database/storage/` (`sql/engine_storage.sql`), `fund03/isolation.py` →
  `engine/database/isolation.py`, `amend01` → `engine/database/row_security/`. New
  `engine/database/__init__.py` (setup order, exports nothing) and `migration.py`
  (`MIGRATION_LOCK_KEY` with its literal preimage, `InstallationReport`).
- **Public seams.** Storage, isolation and row security import `engine.database.core_contract`
  (`SCHEMAS`, `SAFE_SEARCH_PATH`, `safe_search_path`, `non_owner_privileges`, …),
  `migration`, `catalog_inventory` and `sql_script`; isolation takes `Decision` from the security
  package root. Each package `__init__` declares `__all__`, one path per symbol.
- **Renames.** `COMPLETENESS_GUARDS`, `missing_completeness_guards`, `CompletenessGuard`,
  `ENGINE_STORAGE`, `STORAGE_ARTIFACTS`, `load_storage_artifacts`, `StorageArtifact`,
  `StorageArtifactIntegrityError`, `CORE_CONTRACT_CHANGES`, `core_contract_change_problems`,
  `apply_row_security`, `require_row_security`, `verify_row_security`,
  `ROW_SECURITY_POLICY_DIGEST`, `RowSecurity{Refused,Failed,Verification}Error`;
  `SqlArtifactIdentity.name` values and evidence keys unchanged. Ticket IDs in names and messages
  became domain wording (`completion_owner = "core-contract installer"`).
- **artifact_path (ADR-069 §5).** Literal new paths; the loaders read a separate resource name
  (`ARTIFACT_RESOURCE`/`TAIL_RESOURCE`, a new storage `resource` field that is not part of the
  evidence record). New `tests/engine/database/test_installation_evidence.py`: evidence with each old
  path is refused by both evidence verifiers with their existing errors. The historical pre-AM-01
  overlay record keeps its old path, and a same-path variant is refused too.
- **Lock key (ADR-069 §6).** New `tests/engine/database/test_migration.py` pins the preimage
  `b"enargeia:fund01.2:j1-integrated-installation"` and the value `-3357862077551910764`, and that
  every installer uses that key.
- **Fixtures.** `j1_db` → `core_contract_db`, `amended_db`/`amended_factory(amend=)` →
  `row_security_db`/`row_security_factory(with_policies=)`, harness types `CoreContractDb`,
  `RowSecurityDb`; the two core-contract conftests merged (`base_seed`, `base_rejected`,
  `base_empty_conn` for the base fragment).
- **Tests** moved to `tests/engine/database/{core_contract,storage,row_security}/`,
  `test_isolation_pg.py`, `test_sql_script.py`; the fund04/data00j0 catalog tests read the J1 SQL
  through `core_contract.assemble()`.
- **Guards updated.** Dependency-rules layer table and known lists (every CODEORG04 departure
  removed; controls retargeted), codec allowlist (one table, re-keyed; the core-contract installer
  is now a non-hashing entry), support-import names, library entry points, the G3-SEC threat map's
  scan of the moved isolation tests.
- **Docs.** architecture.md current layout, AGENTS dated note, DEFERRALS locator notes, the
  support probe (dated note), ADR-079.

## Design decisions

ADR-079: layout as landed; seams; `resource` beside `artifact_path`; lock key in `migration.py`;
three unmapped renames for coherence; listed expected-value changes; every assertion changed with
its intent kept (library entry points, removed-edge invariant, retargeted controls, threat-coverage
scan, missing-file test, codec allowlist); the isolation tests' security helpers (D-CODEORG02-1,
CODEORG07). `engine.database.isolation` still loads Django through the security root until CODEORG06.

## Verification

- Baseline (5c57a6b0): lint 0; 2846 pytest passed (PostgreSQL 18 via Docker, 0 skipped), 356
  self-test, 108 node, 31 Chromium; test-pg-teardown pass; landed FAIL (518 problems).
- After: lint 0 (incl. inventory, map, live PASS); 2853 pytest passed incl. PostgreSQL, 0 skipped;
  356 self-test; 108 node; 31 Chromium (rerun after the shared Playwright cache was removed outside
  this run and reinstalled by the setup step); test-pg-teardown pass; `landed --ticket CODEORG04`
  PASS.
- Collection 2846 → 2853: 490 renamed, 0 lost, 11 new (`docs/build/reports/CODEORG04-proof/test-id-map.json`).
- SQL SHA-256 identical; identities identical except the four `artifact_path`, `completion_owner`
  and the new `resource` (`identities-before/after.json`).
- Wheel built and installed outside the checkout: probe results equal `baseline-support.json`.
- Original checkout, `UV_PROJECT_ENVIRONMENT` unset: `engine.__file__` is the original checkout's.
- Scratch-copy controls: 20/20 as expected (each seeded mutation fails its tests, the restored file passes; isolated copy with engine.__file__ in the copy) (`controls.json`): re-pin reverts, lock key, same-path variant, artifact/resource agreement, dependency rules, codec allowlist, support imports, threat map, patch-target bypasses, library API.
- CI: read by the coordinator at the pushed head.

## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 old packages gone, landed PASS, no security→database exception | engineered → engineered | met | old dirs absent; landed PASS; no known security→database edge; control "security imports database" |
| AC2 bytes/digests/lock key/identities unchanged; re-pin; old evidence refused; lock key pinned | fixture-verified → fixture-verified | met | SQL SHA-256; identities diff; fresh-install PG suite; `test_installation_evidence.py`; `test_migration.py`; re-pin and lock-key controls |
| AC3 no import of a non-exported internal; fixtures renamed; AGENTS note | engineered → engineered | met | internal-import rule (control); grep; AGENTS 2026-11-26T15:46:05Z |
| AC4 full suite, teardown, lint, wheel probe, no lost test | fixture-verified → fixture-verified | met | counts above; test-id map |
| AC5 universal phase gate | engineered → engineered | met (CI pending at push) | controls, ADR-079, run ledger, BUILD_INDEX, LEDGER, dates from the clock |

## Requirement ids

B45; CODEORG04 AC1–AC5. No canonical REQ id changes owner.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
