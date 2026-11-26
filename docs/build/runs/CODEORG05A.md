# CODEORG05A — engine.database shared migration modules

Spec: docs/tickets/115i_CODEORG05A__database-shared-migration-modules.md (incl. the 2026-11-26T06:27:26Z admission note and the 2026-11-26T16:18:28Z coordinator routing note on entry-point pins)
Base: 421b54dd (local tip of stevenvitali/enargeia-v09-codeorg05a at dispatch: CODEORG04 ready + CODEORG05A dispatch record)
Branch: codeorg05a-work in /Users/stevenvitali/Enargeia-wt/codeorg05a (coordinator pushes stevenvitali/enargeia-v09-codeorg05a; PR base stevenvitali/enargeia-v09-codeorg04 while #42 is open)
Config: implement-spec full preset; committed build memory; offline-only (refactor of the database setup internals, tests, docs; no runtime surface). Phase 5.3 is the fresh-install PostgreSQL suite, a base-vs-head differential install, the scratch-copy control run and the wheel probe outside the checkout.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T16:31:56Z (git reflog: branch codeorg05a-work created)
Closed: 2026-11-26T17:24:11Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. No OPEN row is unblocked by this ticket: D-CODEORG02-1
(database conftest helpers, seed builders) belongs to CODEORG05B; D-AMEND01-2 names
`row_security.require_row_security`, unchanged; D-FUND01.x/D-FUND02.1/D-AMEND01-1 (runtime and
independent verification under H101) are untouched. No row opened.

## Requirements

1. `migration.py`: one runner (isolation level, lock, execute with error wrapping, report) used by
   core_contract, storage, isolation, row_security; one error base `MigrationError` with the
   existing classes as subclasses (names and messages unchanged); explicit checks instead of
   `assert` on rows; one `Connection` alias; `_PreState` dataclass, sentinel → exception.
2. One pinned-SQL verifier for base, tail, storage, keeping both sequence-digest algorithms.
3. `definition.py` (generic snapshot from core_contract/definition.py; J1 projections stay) and
   `hygiene.py`; owner SUPERUSER/members check added only if tests show it is required.
4. Single definitions: `ALLOWED_NON_OWNER_PRIVILEGE`, `_declared_keys`/`_policy_keys`, nesting-aware
   comment skipping (D201 contracts digest untouched).
5. Fault-injection tests use the runner's named seams and still intercept.
6. Routing note: exact entry-point pins (full `__all__`, no main) for sql_script,
   catalog_inventory, migration, isolation, with seeded controls.
Out of scope honoured: no SQL/digest/grant/policy/refusal change; no seed-builder, `role_conn` or
fixture rename (CODEORG05B); no package move; no other CODEORG ticket's work.

## Acceptance criteria

- AC1 one runner/verifier/error base/snapshot/hygiene module; no duplicated `_run`/`_execute`/privilege query; `landed` PASS (engineered)
- AC2 both sequence-digest algorithms and all database digests byte-identical (fixture-verified)
- AC3 full suites and `make test-pg-teardown` pass, no lost test, patch targets intercept (fixture-verified)
- AC4 universal phase-gate AC (engineered)

## Plan

Draft the shared modules in scratch while the baseline ran, then apply: `migration.py` (runner,
errors, alias, executor seam, `one_row`), `pinned_sql.py` (reader seam, verifier, both digests),
`definition.py`, `hygiene.py`; rewrite the four steps onto them keeping every message; move the
tests to the seams (`tests/support/database/seams.py`); restore exact entry-point pins; ADR-080;
differential install base vs head; scratch-copy controls; wheel probe.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `test_migration.py` (runner order/refusals/rollback on a recording connection; static one-runner check; error-base and no-assert and no-bare-raise scans, each with seeded controls); `test_library_entry_points.py` (10 full-`__all__` pins, main check, controls); `check_review.py landed` |
| AC2 | `test_pinned_sql.py` (verifier branches; both algorithms vs pins and independent copies; algorithms distinct); existing manifest/storage pin tests; differential identities |
| AC3 | full `make test`; `make test-pg-teardown`; seam tests (core/storage grant injection, changed bytes, row-security executor recording); lock-wait tests for isolation and row security |

## Progress

- Baseline at 421b54dd: lint 0; 2853 pytest (0 skipped) + 356 self-test + 108 node + 31 Chromium; teardown pass; `map` PASS; `landed` FAIL (3).
- Implemented; independent fresh-context review (no major; 3 minor fixed: row-security seam interception test, docstring scope of the seam, broader runner-guard patterns with controls).
- Final gate on committed head 4dc3b9cd: see Evidence log.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 one runner used by all four steps | engineered | engineered | met | `migration.run_migration`; core/storage `_run_installation`, `isolation.apply_isolation`, row-security `_run_amendment`; `test_every_step_runs_through_the_one_runner_and_only_it_takes_the_lock` + 4 seeded controls |
| D1 error base, names/messages unchanged | engineered | engineered | met | 20 classes derive `MigrationError`, built-in bases kept (`test_every_database_error_derives_…`); differential: identical messages, MRO gains `MigrationError` only |
| D1 explicit checks, no assert | engineered | engineered | met | `one_row`/`CatalogReadError`; `test_no_runtime_check_…_is_an_assert` (+control) |
| D1 one `Connection` alias | engineered | engineered | met | `migration.Connection` (only `psycopg.Connection[Any]` in the package) |
| D1 `_PreState` dataclass, sentinel exception | engineered | engineered | met | `row_security/installer.py` `_PreState`, `_PreStateUnavailableError`; same SQL sequence (review) |
| D2 one pinned-SQL verifier, both algorithms | fixture-verified | fixture-verified | met | `pinned_sql.verify_pinned_sql`, `record_sequence_digest`, `statement_sequence_digest`; `test_pinned_sql.py`; identities identical |
| D3 definition.py / hygiene.py; J1 projections stay | engineered | engineered | met | `landed` PASS (create rows + `safe_search_path` symbol row); `core_contract/definition.py` keeps J1 facts |
| D3 owner SUPERUSER/members check | engineered | engineered | met (recorded, not added) | no core test requires it; storage-only `check_owner_role=True` (ADR-080 §6) |
| D4 single constants, nesting-aware comment skip | engineered | engineered | met | one `ALLOWED_NON_OWNER_PRIVILEGE` (hygiene), `policies.policy_keys`, `sql_script.strip_leading_comments`; nested-comment test; same results on all 1067 pinned statements |
| D5 seams intercept | fixture-verified | fixture-verified | met | `migration.execute_statements`, `pinned_sql.packaged_bytes`; controls bypassing each seam fail 6 seam tests |
| Routing note: entry-point pins | engineered | engineered | met | 10 exact pins + no-main/no-`__main__`-block checks; controls `guard-api-blind`, `guard-main-blind`, `seeded-extra-export-migration`, `seeded-main-block-isolation` |
| AC1 duplication check, `landed` | engineered | engineered | met | Evidence log "duplication"; `landed` PASS at 4dc3b9cd, FAIL at 421b54dd |
| AC2 digests byte-identical | fixture-verified | fixture-verified | met | SQL SHA-256 equal; identities digest d30084e0… both; differential install 0 differences except MRO |
| AC3 suites, teardown, no lost test | fixture-verified | fixture-verified | met | 2853 → 2908, 0 lost (`test-id-map.json`); teardown pass before/after |
| AC4 phase-gate | engineered | engineered | met-engineered | dates from `date -u`; ADR-080; architecture.md + AGENTS.md note; CI read by the coordinator at push (`ci: pending`) |
| Out of scope / invariants 1–9 / no alias | engineered | engineered | met | no SQL or digest change; no shim; seals untouched; CODEORG05B items untouched |
| Conventions / B45 layout preflight | engineered | engineered | met | rules 10, 13–17, 25–27 followed; new modules inside `engine.database` (dependency test passes); deviations ADR-080 |

## Evidence log

- **Baseline (421b54dd):** `make lint` 0; `make test`: 2853 passed (0 skipped), 356 self-test, 108 node, 31 Chromium; `make test-pg-teardown` pass; collected inventory recorded (2853 ids).
- **Final (4dc3b9cd):** `make lint` 0; `make test`: 2908 passed (0 skipped, PostgreSQL 18 via Docker), 356 self-test, 108 node (0 skipped), 31 Chromium; `make test-pg-teardown` pass (container and volume confirmed absent).
- **landed:** `check_review.py landed --ticket CODEORG05A --rev HEAD` PASS (0); at 421b54dd FAIL (3). `map`/`inventory`/`live` PASS.
- **Duplication:** no `_run`/`_execute`/`_within`/`_object_difference`/`_privilege_problems`/`_unreadable_schemas`/`_schema_usable`/`_declared_keys` left; `pg_advisory_xact_lock` and `SET TRANSACTION` only in `migration.py`; the owner query only in `hygiene.py`; one `ALLOWED_NON_OWNER_PRIVILEGE`; one connection alias; no `assert`. Storage keeps one `_read` (maps a missing resource to its own error around the shared reader).
- **Differential (docs/build/reports/CODEORG05A-proof):** `identities.py` (all identities, manifest/storage statements and records, declared objects and function bodies, policies, administrator statements) base = head (sha256 d30084e0…). `fingerprint.py` built one database through the five steps with fixed role names on a dedicated PostGIS 18-3.6 container: pg_dump (schema + data), role globals, catalog ACL/policy/RLS/role/setting reads, every verifier report (owner and probe), evidence records and 15 adverse refusals at each stage — 0 differences between two base runs; base vs head: 14 differences, all the added `MigrationError` in an error MRO (`fingerprint-compare.txt`). SQL SHA-256 before = after.
- **Controls:** 26/26 OK on a scratch copy (engine.__file__ = the copy's): runner lock removed fails the core, storage, isolation and row-security groups and the runner unit test; READ COMMITTED removed, no rollback on error, idle check removed, three executor-seam bypasses, two reader-seam bypasses, sequence check removed, record digest changed, owner-role and undeclared-function checks off, non-nesting comment skip, `one_row` check removed, seven guard blindings and four seeded violations — each fails, each passes restored (`controls.json`).
- **Wheel:** built, installed `--no-deps` outside the checkout, `probe_support.py` with `python -I`: database/codec/security/use-policy probes equal the baseline; checkout-only probes fail as in the baseline (`wheel-probe.json`).
- **Original checkout:** `uv run --frozen python -c "import engine; print(engine.__file__)"` from /Users/stevenvitali/Enargeia with `UV_PROJECT_ENVIRONMENT` unset → `/Users/stevenvitali/Enargeia/engine/__init__.py`.

## Evidence report

See docs/build/pr/CODEORG05A.md (the PR body). Deviations and owned decisions: ADR-080. Not run
here: hosted CI (the coordinator reads it at the pushed head); no runtime, staging or human layer
is claimed (fixture-verified at most).

## 2026-11-26T17:54:22Z — coordinator review record and corrections

A fresh independent review at a2f00cfe found no major issue. AC1–AC3 are met, and seam interception was proven by four mutations on a verified copy. A second whole-diff audit found no major issue and no regression on installable input. It compared full pg_dump and catalog fingerprints at all five stages, 117 refusal and transaction cases per version, 192 verifier results, isolation levels under SERIALIZABLE and REPEATABLE READ defaults, and pinned_sql outputs over pinned and mutated bytes. Every waiting installer blocked on the same-database advisory lock. CI at a2f00cfe passed (run 45867663554).

Corrections, recorded here because ADR-080 is immutable:
- ADR-080 gives the test-id map as "2853 → 2904". The map, this ledger, the PR body and the reviewer's run all show 2908 collected tests.
- The `MigrationError` docstring and ADR-080 §2 ("base of every error the database package raises") overstate the hierarchy. A missing core base or tail file still raises a bare FileNotFoundError, and a failing isolation GRANT or REVOKE still raises the raw psycopg error, both exactly as at base. The wording correction lands with the next ticket that edits engine/database (CODEORG05B or later).
- `_PreStateUnavailableError` is new (it replaced a string sentinel). The error-base test's "original RuntimeError base" label is a misnomer and does not change behaviour.
- Disclosed behaviour difference, unchanged for all pinned SQL: comment skipping now also covers `/* */` comments, including nested ones (ADR-080 §7).
Harness: claude-code/claude-opus-5-5/coordinator.

