# ADR-079 — engine.database: the database setup steps in one package, with identity-preserving moves

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG04 (115h), B45
- **Requirement ids:** B45; CODEORG04 AC1–AC5 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115h_CODEORG04__engine-database-package-moves.md; ADR-069 §5–§8, ADR-070 §2–§3
- **Findings landed:** FOUNDATION-SRC-01/-02/-04/-05/-10/-21/-22/-25 (database part), FOUNDATION-TESTS-01
  (database part), -11, -18 (database part), APP-TESTS-07 (SQL paths)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The database setup was spread over four ticket-named packages and one security module
(`engine/foundation/{fund01_1,fund01_2,fund02_1,amend01}`, `fund03/isolation.py`). Security
imported the installers and row security imported security back. ADR-069 fixed the target layout
(§1), the re-pin of `artifact_path` (§5), the frozen lock-key preimage (§6), no aliases (§7) and
single objects (§8); ADR-070 §2 named the SQL packages after what they install. This ADR records
how CODEORG04 applied them, the decisions the contract left to the ticket, and every test
assertion that changed while keeping its intent.

## Decision

1. **Layout as landed.** `engine/database/__init__.py` states the setup order, including the
   administrator's PostGIS step, and exports nothing (`__all__ = []`), so importing one step loads
   only that step. Steps: `core_contract/` (`base.py`, `manifest.py`, `definition.py`,
   `installer.py`, `sql/core_base.sql`, `sql/core_tail.sql`; the base fragment and the integrated
   installer are one package), `storage/` (`sql/platform_overlay.sql`, `sql/engine_storage.sql`),
   `isolation.py`, `row_security/`. Shared modules: `sql_script.py`, `catalog_inventory.py`,
   `migration.py` (`MIGRATION_LOCK_KEY`, `InstallationReport`). The test-only base applier is
   `tests/support/database/base_fragment.py`. Every package `__init__` and the shared modules
   declare `__all__`; each symbol has one public path (FOUNDATION-SRC-21).
2. **Public seams.** Storage, isolation and row security import only from
   `engine.database.core_contract` (`SCHEMAS`, `SAFE_SEARCH_PATH`, `safe_search_path`,
   `installed_definition`, `definition_digest`, `non_owner_privileges`, …),
   `engine.database.migration`, `engine.database.catalog_inventory`, `engine.database.sql_script`
   and each other's packages. The dependency-rules test enforces this (no internal-module
   exception is left for the database). Isolation takes the sealed `Decision` from the security
   package root (`engine.foundation.fund03`, `database → security`, allowed); nothing in security
   imports the database. Until CODEORG06 makes the security root light (ADR-070 §3), importing
   `engine.database.isolation` or `row_security` still loads Django through that root, as it did
   inside `fund03`; `core_contract` and `storage` do not.
3. **`artifact_path` re-pinned, resource looked up separately (ADR-069 §5).** The four
   `artifact_path` values name the new repository paths as literals. The loaders read a separate
   package-relative resource name: `ARTIFACT_RESOURCE` / `TAIL_RESOURCE` for the base and tail, and
   a new `resource` field on the storage `SqlArtifactIdentity`. Nothing derives a resource from a
   package-path prefix any more. `resource` is not part of `StorageArtifact.record()`, so evidence
   records keep their exact shape; a test checks that each storage `artifact_path` and `resource`
   name the same file. `tests/engine/database/test_installation_evidence.py` shows evidence with
   each old path refused by both evidence verifiers with their existing errors
   (`BaseIntegrityError … ['artifact_path']`, `evidence manifest does not match`, `artifacts do not
   match`). The historical pre-AM-01 overlay record keeps its old path and now also has a
   same-path variant, which is still refused, so the refusal comes from its content digests.
4. **The lock key keeps its preimage (ADR-069 §6).** `MIGRATION_LOCK_KEY` is defined once, in
   `engine/database/migration.py`, from the literal `b"enargeia:fund01.2:j1-integrated-installation"`.
   `tests/engine/database/test_migration.py` pins the preimage and the value
   `-3357862077551910764`, and checks that every installer takes that key.
5. **Names.** The module-map renames, plus three the map did not list, for coherence:
   `LaterGuard` → `CompletenessGuard` (beside `COMPLETENESS_GUARDS`), `build_j1_database` →
   `build_core_contract_database`, and `AmendedFactory` → `RowSecurityFactory`. Fixtures:
   `j1_db` → `core_contract_db`, `amended_db` / `amended_factory` → `row_security_db` /
   `row_security_factory(with_policies=)`, `j1_conn` → `core_contract_conn`. The two core-contract
   conftests are merged; the base fragment's fixtures that collided are `base_seed`,
   `base_rejected`, `base_empty_conn` and the class `BaseSeed`. **Kept on purpose:** evidence keys
   (`later_guards_missing_after_base/_tail`), `SqlArtifactIdentity.name` values (`d201_schema`),
   problem messages that are not ticket IDs ("successor", "later guards", "amended") and every
   database identity.
6. **Listed expected-value changes (ticket IDs → domain wording; none is part of a digest or of
   evidence).** `BASE.completion_owner` `"FUND01.2"` → `"core-contract installer"` (the assertion in
   `tests/engine/database/core_contract/test_base.py`); the storage preflight problem
   "the complete integrated J1 installation (FUND01.2) is required first" → "(core contract)" (two
   assertions: `storage/test_install_pg.py`, and `storage/test_preflight.py`, whose parameter id
   changes with it). Not asserted by any test: the `IncompleteInstallationError` text ("owned by the
   core-contract installer"), the manifest's base-identity message and the J1-delta digest message.
7. **Test assertions changed with their intent kept.**
   - `tests/architecture/test_library_entry_points.py`: the `core-contract-base` package is
     merged into `core-contract`, whose callable set now includes the base's callables and the
     two shared seams; the `core-contract-base` cases become `database` (the package root, which
     publishes nothing and has no `__main__`).
   - `tests/architecture/test_dependency_rules.py`: the database prefixes become one
     `engine.database` layer row; the CODEORG04 known edges, internal imports, ticket names and the
     pending layer move are removed (each no longer occurs). The removed-edges invariant now
     requires a known edge only for a plan edge whose importer still exists (and refuses an empty
     comparison). Seeded controls that named removed modules are retargeted: the
     use-policy → database import names `engine.database.storage`; the known-edge controls use the
     remaining `fund04.evaluate` edge; the two "engine module mapped to test support" controls seed a
     hypothetical `engine/database/fixture_applier.py` with a layer-table override.
   - `tests/engine/foundation/fund03/test_threat_coverage.py` also scans the moved
     `tests/engine/database/test_isolation_pg.py` for the named G3-SEC tests.
   - `storage/test_artifacts.py::test_a_missing_packaged_file_is_refused` makes the `resource`,
     not the `artifact_path`, point at a missing file (the loader no longer reads the path).
   - Codec allowlist (`tests.support.codec_guard.ALLOWLIST`, one table): entries are re-keyed to the
     new paths. With the lock key gone, the core-contract installer imports no hash module and
     becomes a non-hashing entry that pins only `InstallationEvidence.to_json`. Its four
     parametrized hashing-site cases (`test_a_new_site_in_an_allowlisted_module_fails_the_guard
     [fund01_2/installer.py-…]`) are replaced by the non-hashing case for the same module (the
     non-hashing test is now parametrized over every non-hashing entry) and by
     `test_the_lock_key_module_needs_no_entry_until_it_dumps_json`, which shows `migration.py`
     needs no entry and is reported once a JSON dump sits beside its hash.
   - Two test functions named after tickets are renamed (`test_fund01_2_verifier_alone_…` →
     `test_core_contract_verifier_alone_…`, `test_manifest_stores_the_fund01_1_assembly_binding` →
     `…_the_base_assembly_binding`). The full old → new test-id map is
     `docs/build/reports/CODEORG04-proof/test-id-map.json`.
8. **The isolation tests' security helpers.** `tests/engine/database/test_isolation_pg.py`
   imports `ORIGIN`, `T0`, `AlwaysAvailable`, `later` and `make_owner` from the security tests'
   conftest by its dotted path (it used `from .conftest` before the move). This is the same
   conftest-helper debt D-CODEORG02-1 already records; CODEORG07 moves these helpers into a support
   module and repoints this import.
9. **SQL paths in other areas' tests** (APP-TESTS-07): the fund04 and data00j0 catalog-pin tests
   read the J1 SQL through `core_contract.assemble()` instead of two file paths; the codec,
   use-policy and schema tests import the moved packages.
10. **Oracles (FOUNDATION-TESTS-18, database part).** The AM-01 statement is located by the
    amendment's ordinal instead of `statements[58]`; the pre-AM-01 sequence digest and the D201
    contracts digest copies are marked as deliberate copies with their source. The duplicated
    seed builders stay for CODEORG05B.

## Consequences

- A reader finds the database setup, in order, in `engine/database/`; the old ticket paths are
  gone and no alias remains. All SQL bytes, SHA-256 pins, statement counts, sequence digests,
  `INTEGRATED_DEFINITION_SHA256`, `STORAGE_DEFINITION_SHA256`, `ROW_SECURITY_POLICY_DIGEST`,
  the lock key and every policy/role/grant result are unchanged (fresh-install tests and
  `docs/build/reports/CODEORG04-proof/identities-*.json`).
- Evidence recorded before this ticket no longer verifies; only throwaway databases and run
  ledgers held it (ADR-069 Consequences).
- `engine.database.isolation` still loads Django through the security package root until
  CODEORG06.

## Alternatives considered

- **Keep deriving the storage resource from `artifact_path`.** Rejected: ADR-069 §5 and the
  contract require the lookup not to depend on the repository path.
- **Put `resource` into the evidence record.** Rejected: it would change the evidence shape; the
  record stays exactly the pre-move fields.
- **Keep a hash use in the core-contract installer so its four allowlist cases survive.**
  Rejected: an unused import or a contrived hash would be code written for a test.
- **Move the security helpers for the isolation tests into `tests/support` now.** Rejected: that
  regrouping is CODEORG07's (D-CODEORG02-1); doing half of it here would leave two homes.

## Revisit trigger

CODEORG05A introduces the shared migration runner, definition and hygiene modules; CODEORG06
makes the security root Django-free (then importing isolation must not load Django); CODEORG07
moves the security conftest helpers; or any evidence record starts being persisted.
