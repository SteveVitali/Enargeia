# ADR-080 — engine.database shared migration modules: one runner, one pinned-SQL verifier, one error base

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG05A (115i), B45
- **Requirement ids:** B45; CODEORG05A AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115i_CODEORG05A__database-shared-migration-modules.md; ADR-069 §5–§8,
  ADR-079
- **Findings landed:** FOUNDATION-SRC-02 (database part), -03, -05 (database part), -15 (database
  constants), -23, -24, -25 (definition part), -26; FOUNDATION-TESTS-07 (database seams)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

After CODEORG04 the four setup steps lived in one package, but each still carried its own copy of
the migration machinery: three `_run` functions (connection refusal, `SET TRANSACTION ISOLATION
LEVEL READ COMMITTED`, `pg_advisory_xact_lock`, rollback on any exception, commit or rehearsal
rollback) plus a fourth inside `apply_isolation`; three byte verifiers for the base, the tail and
the storage artifacts; two `_privilege_problems` with the same owner query; two
`ALLOWED_NON_OWNER_PRIVILEGE`; `_declared_keys`/`_policy_keys`; two comment skippers (one not
nesting-aware); three `Conn` aliases; seventeen error classes with no common base; `assert` on
database rows; and a `_PreState` tuple-or-string sentinel. The generic snapshot helpers lived in
`core_contract/definition.py`, the hygiene queries in the storage installer. This ticket
deduplicates them without changing any installed object, digest, lock or refusal.

## Decision

1. **`engine/database/migration.py`** owns: `Connection` (the one alias, a PEP 695 `type`),
   `MigrationError` (the package error base), `InstallationEvidenceError`, `CatalogReadError`,
   `MIGRATION_LOCK_KEY` (preimage unchanged), `READ_COMMITTED`, `InstallationReport`,
   `run_migration`, `take_migration_lock`, `execute_statements`, `SqlStep`, `numbered_steps` and
   `one_row`. `run_migration(conn, prepare, step, *, commit, refused, connection_refusal=None,
   read_committed=True)` refuses an autocommit or non-idle connection (nothing is sent), runs
   `prepare()` before any SQL (pinned bytes are loaded and verified there, as before), then in one
   transaction sets READ COMMITTED, takes the lock, runs the step, and commits, or rolls back for
   a rehearsal; any exception rolls back and propagates. All four steps use it.
   - **Refusal messages are the steps' own.** Core contract and storage keep their two messages
     ("refusing autocommit: …", "connection must be idle … (status X)"); isolation and row
     security keep their single messages through `connection_refusal`.
   - **Isolation keeps the connection's isolation level** (`read_committed=False`): it never set
     READ COMMITTED, and changing that would change transaction semantics. Its
     `with conn.transaction()` block becomes the runner's implicit transaction: the server sees the
     same BEGIN, lock, statements and COMMIT/ROLLBACK (the differential run below confirms it).
     Whether isolation should also force READ COMMITTED is recorded here, not decided.
2. **One error base.** Every database error derives from `MigrationError` and keeps its original
   built-in base by multiple inheritance (`BaseIntegrityError(MigrationError, ValueError)`,
   `InstallationRefusedError(MigrationError, RuntimeError)`, …), so every `except ValueError` /
   `except RuntimeError` catches exactly what it caught before. Names and messages are unchanged.
   Bare built-in raises become specific subclasses with the same message and built-in base:
   `InstallationEvidenceError` (ValueError; both evidence verifiers), `RoleBindingError`
   (ValueError; `RoleBinding`), `CatalogReadError` (RuntimeError; the ambiguous interface keys and
   `one_row`). `TenantContextError` (runtime tenant context) and `SqlSplitError` are database
   errors too, so they derive from the base (conventions rule 15: one base per package).
3. **Explicit checks.** Every `assert row is not None` on a catalog row is `one_row(...)`, which
   raises `CatalogReadError`. `_PreState` is a frozen dataclass and the string sentinel is the
   private `_PreStateUnavailableError`; `verify_row_security` turns it into the same report problem
   inside the same savepoint (the SQL sequence is unchanged).
4. **One pinned-SQL verifier, `engine/database/pinned_sql.py`** (a new shared module; the module
   map listed none, so architecture.md names it): `packaged_bytes` (the one reader of packaged SQL),
   `SqlPin`, `verify_pinned_sql(data, pin, *, label, error)` (SHA-256 and length, line structure,
   split, then the count, or the count with `statement_sequence_digest` when pinned), and both
   sequence algorithms byte for byte: `record_sequence_digest` (compact JSON objects, the manifest's
   `INTEGRATED.sequence_sha256`) and `statement_sequence_digest` (compact JSON lists, each storage
   artifact's `sequence_sha256`), plus `statement_sha256`. Base, tail and storage keep their own
   error class and label (`base`, `tail`, the artifact name), so every message is unchanged; the
   empty-tail and empty-artifact messages stay with their callers.
5. **`engine/database/definition.py`** takes the generic snapshot (`SAFE_SEARCH_PATH`,
   `safe_search_path`, `installed_definition`, `definition_digest`, `non_owner_privileges`,
   `declared_function_bodies`, `installed_function_bodies`) plus `function_body_problems` and
   `unreadable_schemas` (the core and storage copies merged). The schema list is now a required
   argument (it defaulted to the J1 schemas); callers pass `core_contract.SCHEMAS`. The J1 facts
   stay in `core_contract.definition` (`SCHEMAS`, `INTEGRATED_DEFINITION_SHA256`,
   `TYPED_DOCUMENT_PROJECTIONS`, `installed_typed_projections`, `TYPED_GUARD_TGTYPE`).
6. **`engine/database/hygiene.py`** takes `uninventoried_objects` (core preflight),
   `foreign_objects`, `undeclared_property_problems`, `disabled_trigger_problems` (storage) and
   `privilege_problems` with the one `ALLOWED_NON_OWNER_PRIVILEGE`. The owner SUPERUSER/BYPASSRLS and
   members check stays storage-only (`check_owner_role=True`): no core-contract test requires it,
   so per the contract it is recorded, not added. The core verifier keeps
   `report_undeclared=False` for function bodies for the same reason.
7. **Single definitions.** `_declared_keys` is gone; both users call `policies.policy_keys()`.
   `catalog_inventory` uses `sql_script.strip_leading_comments`, which skips nested block comments
   with the splitter's `_skip_block_comment`; `declared_function_bodies` uses it too (it used a
   `--`-only regex). On every pinned statement both give exactly the former results (the static
   identity comparison below). `objects_within` and `object_difference` replace the two `_within`
   and `_object_difference` copies.
8. **Named fault-injection seams** (conventions rule 26): `migration.execute_statements` and
   `pinned_sql.packaged_bytes`, looked up on their modules at call time so one patch intercepts
   every core-contract, storage and row-security statement (isolation's composed REVOKE/GRANT
   statements run directly, as before) and every packaged-SQL read. The tests that patched `_execute`, `_read`, `_read_packaged_bytes` and
   `load_tail_bytes` now patch these through `tests/support/database/seams.py`
   (`replace_packaged_sql`, `packaged_sql`) or `monkeypatch.setattr(migration,
   "execute_statements", …)`; `installer._within` became the public `objects_within`. Each still
   intercepts: the grant-injection and changed-bytes tests fail when an installer bypasses the
   seam, and a row-security test records every declared statement through the seam (controls
   below).
9. **Entry-point pins restored** (coordinator routing note of 2026-11-26T16:18:28Z): every database
   step package and shared module (`core_contract`, `storage`, `row_security`, `isolation`,
   `migration`, `sql_script`, `catalog_inventory`, `definition`, `hygiene`, `pinned_sql`) pins its
   complete `__all__` (`callables_only=False`) and is checked for no `main`, no package
   `__main__.py` and no module `if __name__ == "__main__"` block, with seeded controls for both
   checks.

### Test assertions changed with their intent kept

- `tests/engine/database/test_migration.py::test_every_installer_takes_the_one_lock_key` read each
  installer's imported `MIGRATION_LOCK_KEY`; installers no longer import it to lock. Replaced by
  a static check (only `migration.py` takes the advisory lock, sets the isolation level or defines
  the key; every step calls `run_migration`) with seeded controls, and by new lock-wait tests for
  isolation and row security (core contract and storage already had them).
- `tests/engine/codec/test_digest_allowlist.py::test_the_dumps_allowlist_is_exact`: six entries
  become five. `core_contract/definition.py` → `engine/database/definition.py` (same sites);
  `core_contract/manifest.py` and `storage/artifacts.py` leave (they still hash but serialize no
  JSON) and `engine/database/pinned_sql.py` joins with the two sequence digests. Their
  parametrized cases move to the new keys, and
  `test_a_former_sequence_digest_module_needs_no_entry_until_it_dumps_json` shows the two former
  modules are reported once JSON sits beside their hash. Codec allowlist entries need an ADR: this
  one.
- `tests/architecture/test_library_entry_points.py`: the core-contract pin drops the moved snapshot
  names, and every database pin is now the full `__all__` (stricter).
- Imports in the database tests follow the moves (`installed_definition(conn, J1_SCHEMAS)` where the
  J1 default was used). The full old → new test-id map is
  `docs/build/reports/CODEORG05A-proof/test-id-map.json` (2853 → 2904, 0 lost).

## Consequences

- One hardening of the transaction, lock, executor or byte verification now changes every step
  at once; a seeded change to the runner fails the core-contract, storage, isolation and
  row-security groups (controls).
- Byte-identical database results: SQL bytes, BASE/TAIL/INTEGRATED/storage identities, both
  sequence digests, `INTEGRATED_DEFINITION_SHA256`, `STORAGE_DEFINITION_SHA256`,
  `ROW_SECURITY_POLICY_DIGEST`, the lock key, every declared object and function body, and a full
  base-vs-head differential (pg_dump, role globals, catalog ACL/policy/RLS/role reads, every
  verifier report, evidence records and adverse refusal messages at each of the five setup
  stages) are identical; the only difference is the added `MigrationError` in each error's MRO
  (`docs/build/reports/CODEORG05A-proof/`).
- Evidence records keep their exact shape and digests.
- Isolation still runs at the connection's isolation level (a REPEATABLE READ caller keeps it).

## Alternatives considered

- **Force READ COMMITTED for isolation too.** Rejected here: it changes transaction semantics,
  which this ticket must preserve. Recorded for a functional owner.
- **Add the owner SUPERUSER/members check to the core verifier.** Rejected: no core test requires
  it (contract item 3: record, not add).
- **Keep per-installer `_execute`/`_read` wrappers as the patch targets.** Rejected: three wrappers
  of one function are the duplication this ticket removes; one module-level seam intercepts all.
- **Change each error's built-in base to the new base only.** Rejected: callers catching
  `ValueError`/`RuntimeError` would change behaviour.

## Revisit trigger

A functional ticket decides isolation's isolation level or the core verifier's owner-role check;
a new setup step is added (it must run through `run_migration` and extend the static check); or a
new packaged SQL artifact is added (it must use `verify_pinned_sql`).
