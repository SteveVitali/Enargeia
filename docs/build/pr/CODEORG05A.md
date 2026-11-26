PR-Identity: CODEORG05A

## Summary

CODEORG05A (115i, B45) removes the duplicated installer machinery inside `engine.database`. All
four setup steps (core contract, storage, isolation, row security) now run through one migration
runner. That runner refuses an unusable connection, prepares, sets READ COMMITTED, takes the one
lock, and commits or rolls back. The package also gains:

- one error base, `MigrationError`; each error keeps its built-in base;
- one pinned-SQL verifier that keeps both statement-sequence digest algorithms byte for byte;
- one definition-snapshot module and one hygiene module;
- single definitions of the constants that were duplicated;
- two named fault-injection seams.

Every SQL byte, digest, the lock key, every grant, policy, verifier result and refusal message is
unchanged. A base-vs-head differential install shows this. Decisions: ADR-080.

## What changed

- **`engine/database/migration.py`** now holds:
  - `Connection`, the one alias for the connection type;
  - the errors `MigrationError`, `InstallationEvidenceError` and `CatalogReadError`;
  - the runner pieces `run_migration`, `take_migration_lock`, `READ_COMMITTED`, `execute_statements` (the seam), `SqlStep`, `numbered_steps` and `one_row`;
  - the existing `MIGRATION_LOCK_KEY` and `InstallationReport`.
- **`engine/database/pinned_sql.py`** (new) has the reader seam `packaged_bytes`, plus `SqlPin`, `verify_pinned_sql`, `record_sequence_digest` (the manifest's records), `statement_sequence_digest` (the storage lists) and `statement_sha256`.
- **`engine/database/definition.py`** (new) holds the snapshot, the digest, privileges, function bodies and `unreadable_schemas`. The J1 facts stay in `core_contract/definition.py`.
- **`engine/database/hygiene.py`** (new) holds the uninventoried and foreign objects, undeclared properties, disabled triggers and `privilege_problems` with the one `ALLOWED_NON_OWNER_PRIVILEGE`.
- **The four steps:**
  - Core contract and storage keep their two refusal messages; isolation and row security keep their single ones.
  - Isolation keeps the connection's isolation level, as before.
  - Every error class now has the dual base. Bare `ValueError`/`RuntimeError` raises became `InstallationEvidenceError`, `RoleBindingError` and `CatalogReadError`, with the same messages.
  - Asserts became `one_row`; `_PreState` is now a dataclass and the string sentinel is now an exception.
  - `policy_keys` and `strip_leading_comments` (nesting-aware) are the single definitions.
- **Tests:**
  - Fault injection goes through the seams (`tests/support/database/seams.py`).
  - New `test_migration.py` runner, error-base, no-assert and no-bare-raise checks, each with seeded controls.
  - New `test_pinned_sql.py` and `test_catalog_inventory.py`.
  - New lock-wait tests for isolation and row security, and a row-security executor-recording test.
  - Exact full-`__all__` entry-point pins for 10 database packages and modules (coordinator note of 2026-11-26T16:18:28Z), with main/API checks and controls.
  - The codec allowlist is re-keyed (5 entries).
- **Docs:** ADR-080, `architecture.md` (target and current layout), the AGENTS.md dated note, and the proof folder `docs/build/reports/CODEORG05A-proof/`.

## Design decisions (ADR-080)

- **Error base:** dual inheritance keeps every `except ValueError` / `except RuntimeError` exactly as before.
- **Isolation:** it does not force READ COMMITTED (semantics preserved). This is recorded, not decided.
- **Owner check:** the owner SUPERUSER/members check stays storage-only, because no core test requires it. This is recorded, not added.
- **Assertions changed with intent kept:**
  - The lock-key attribute test is now a static one-runner check plus lock-wait tests.
  - The allowlist exact list has 6 entries → 5, with the former modules shown to need no entry until they serialize JSON.
  - The entry-point pins are stricter.
  - Imports follow the moved names.
- **Test-id map:** 2853 → 2908 tests, none lost (`test-id-map.json`).

## Verification

- `make lint`: 0 problems.
- `make test` on the committed head: 2908 pytest (0 skipped, PostgreSQL 18), 356 self-test, 108 node, 31 Chromium.
- `make test-pg-teardown`: passes before and after.
- `check_review.py landed --ticket CODEORG05A --rev HEAD`: PASS. It FAILs at the base, as expected.
- Differential install: built through all five setup steps from the same base and head.
  - Compared: pg_dump, role globals, catalog ACL/policy/RLS/role reads, every verifier report, evidence and 15 adverse refusals.
  - Result: 0 differences except the added `MigrationError` in error MROs.
  - Static identities, SQL SHA-256 and declared objects/function bodies are identical.
- Scratch-copy controls: 26/26. Removing the runner's lock fails all four installer test groups. Bypassing each seam fails its test.
- Wheel probe outside the checkout equals the baseline.
- The original checkout imports its own `engine`.
- Independent fresh-context review: no major findings. Its three minor findings are fixed.

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 one runner/verifier/error base/snapshot/hygiene; no duplicates; landed | engineered | met | `migration.py`, `pinned_sql.py`, `definition.py`, `hygiene.py`; duplication check in runs/CODEORG05A.md; `landed` PASS |
| AC2 sequence digests and database digests byte-identical | fixture-verified | met | `test_pinned_sql.py`; identities base = head; differential 0 non-MRO differences |
| AC3 suites + teardown, no lost test, seams intercept | fixture-verified | met | 2908/356/108/31 green; teardown pass; 0 lost; seam controls |
| AC4 phase gate | engineered | met-engineered | ADR-080, docs, run ledger, BUILD_INDEX, LEDGER; CI pending at push |

Requirement ids: B45; CODEORG05A AC1–AC4 (no canonical REQ id changes owner). Spec:
docs/tickets/115i_CODEORG05A__database-shared-migration-modules.md.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
