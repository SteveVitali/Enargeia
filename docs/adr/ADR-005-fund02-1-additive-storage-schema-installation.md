# ADR-005: FUND02.1 additive platform + engine storage schema: exact installer, J1 delta and one deferred body

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND02.1
- **Requirement ids:** none (contributor only)
- **Spec:** ticket 107 deliverable 1, AC1, AC2, AC-DISABLED; packet FUND02.1 (`platform_overlay-1-1123.sql`, `D201-schema-1-924.sql`, contracts.json, prose.md §2-§3); ADR-003

## Context
FUND02.1 owns the "complete exact ordered platform overlay then D201 schema installation and
rollback; no runtime grants or source activation", preserving the original J1 authority and its
type/PK/FK/RLS/check subjects. Running the two accepted SQL artifacts against FUND01.2's committed
J1 installation on PostgreSQL 18.6 / PostGIS 3.6.4 (the pinned harness image) established facts the
design never executed ("PLATFORM 0.1 DESIGN OVERLAY ONLY. Never executed"; "NOT installed or runtime
tested"):

1. D201 needs PostGIS (`geometry(Geometry,4326)`, unqualified). PostGIS 3.6.4 is not a trusted
   extension: only a superuser can create it. FUND01.2's installer refuses any extension but
   `plpgsql` (finding F-004), so PostGIS can only appear after J1.
2. D201 alters three J1 (`g2_contract`) objects: it redefines `schema_catalog_semantic_owner_check`
   to add `D201`, adds `UNIQUE(source_record_id,storage_id)` to `native_occurrence` and adds a
   `D201.SourceRecordHandleV2` CHECK to `validated_record`. Its comment also says "Installer registers
   D201.SourceRecordHandleV2, owner D201, identity_shape=id, tenant_private=false, exact D201 schema
   URI/digest; no guessed hardcoded file digest". So FUND01.2's pinned J1 definition digest and
   catalog-row set no longer hold after this installation.
3. Exactly one statement cannot be executed as written: overlay statement 59 (line 535),
   `CREATE FUNCTION platform_contract.check_page_tokens()`. PL/pgSQL reads an `IF` condition up to
   the first `THEN`, so the unparenthesized `... <> CASE WHEN a=b THEN 1 ELSE 2 END THEN` is a syntax
   error; with body checking on, the CREATE fails and its trigger (statement 60) cannot be created.
   Every other statement of both artifacts executes.

ADR-003 read "installation and rollback" as transactional rollback with no post-commit uninstall;
the operator has not yet confirmed that reading.

## Decision
- **Package** `engine/foundation/fund02_1/` with byte-exact copies `sql/platform_overlay.sql` (SHA-256
  `6ab3d5b1…c4f1`, 313 statements) and `sql/d201_schema.sql` (`ea84e76e…c480`, 109 statements).
  Tests prove they equal the accepted sources and the ticket packet; `load_successor()` re-verifies
  bytes, line structure, statement count and a pinned ordered-statement digest before any SQL.
- **Separate migration after J1, once.** `install` / `dry_run` (idle, non-autocommit connection, one
  READ COMMITTED transaction, FUND01.2's `MIGRATION_LOCK_KEY` so every schema migration shares one
  singleton lock) refuse a target unless: PostgreSQL 18; FUND01.2 `verify_installation` passes
  (exact J1); the role is NOSUPERUSER NOBYPASSRLS and owns J1; no default ACLs; PostGIS 3.6.x exists
  in schema `public` and the role can use `public.geometry`; no other extension; and no object
  outside J1 that no extension owns (a prior/partial/marker storage installation included). The
  installer never creates an extension: PostGIS is an administrator prerequisite, created between
  the J1 and storage migrations.
- **Execution**: the overlay under `search_path = pg_catalog, pg_temp`; D201 under
  `pg_catalog, public, pg_temp` (built-ins win; only PostGIS's types resolve in `public`); then the
  registration row `('D201.SourceRecordHandleV2','D201',
  'urn:enargeia:phase2:D201:contracts:1#/$defs/SourceRecordHandleV2','716a8564…ad13','id',false)`:
  the URI is the accepted `D201-contracts.json` `$id` plus the definition pointer (the F1-F6 rows'
  pattern) and the digest is that file's accepted SHA-256, which the reviewed D201/D203/E201 records
  cite; an offline test re-derives both from the file.
- **One deferred body.** Statement 59 is executed byte-exact with `check_function_bodies` off for that
  statement only (`DEFERRED_BODY_CHECKS`, bound to its ordinal, line and statement SHA-256). Its
  trigger is created; at run time the body fails to compile, so every `platform_contract.page_result`
  INSERT is refused (fail closed; no weaker guard). Verification compiles every other PL/pgSQL body
  in both schemas (`plpgsql_validator` with body checks on) and requires exactly the declared one to
  fail. The canonical bytes are not corrected here: that is a spec amendment for the operator
  (D-FUND02.1-2). The obvious correction is to parenthesize the `CASE`.
- **Verification** (`verify_installation` / `require_complete_installation`, read-only, savepoint):
  the J1 snapshot must equal FUND01.2's pinned `INTEGRATED_DEFINITION_SHA256` after reverting exactly
  the declared `J1_DELTA` (the five keys above: changed owner check, added unique constraint + its
  index, added CHECK, added catalog row), and each delta key must have its exact post-D201 value; the
  two new schemas must realize exactly the declared objects, final function bodies, compiled bodies
  and the pinned `STORAGE_DEFINITION_SHA256`; no non-owner privilege but PostgreSQL's default PUBLIC
  USAGE on types (as F-001); one owner across J1 + storage schemas; no default ACL; no disabled
  trigger in J1 or storage schemas (including internal FK triggers, which the definition snapshot
  omits); PostGIS present and supported. FUND01.2's own verifier deliberately fails on a storage
  database (it sees the delta), so consumers of the storage schema call FUND02.1's
  `require_complete_installation`, which also proves J1.
- **FUND01.2 readers** `installed_definition` and `installed_function_bodies` gain a keyword
  `schemas` (default the J1 schemas, so FUND01.2 behaviour and digest are unchanged).
- **Rollback** follows ADR-003 and depends on the same pending operator confirmation: any failure,
  including after D201 dropped and re-added the J1 constraint, rolls the whole transaction back;
  `dry_run` always rolls back and proves exactly the complete J1 installation remains. There is no
  post-commit uninstall.
- **Fixtures**: `tests/conftest.py` gains `storage_db` (session; J1 + PostGIS + storage) and
  `storage_factory` for tests that need a fresh target.

## Consequences
- Later tickets get one call that proves J1 + platform + engine storage structure; it proves nothing
  about writers, admission, current control or deployment (AC2). All new tables stay unreachable to
  every non-owner role. Shared `platform_contract` tables are FORCE RLS with no policy, so even the
  owner cannot read or write them until a reviewed writer policy exists; `engine_p2` tables have no
  RLS at all, so their isolation is privilege-only until runtime roles are designed (FUND03).
- `platform_contract.page_result` cannot hold a row until the canonical defect is corrected.
- Definition digests are PostgreSQL-18 deparse output and embed PostGIS's schema (`public`), so a
  PostGIS elsewhere is refused rather than silently accepted.
- Deployment order is J1 → administrator `CREATE EXTENSION postgis` → storage. Whether a managed
  production database allows that (and which PostGIS minor) is OPS04's (F-004).

## Alternatives considered
- **Correct the SQL here** (parenthesize the `CASE`): semantically obvious, but it changes accepted
  canonical bytes, which needs a spec amendment the worker cannot grant; surfaced instead.
- **Turn body checks off for the whole run**: would hide any other uncompilable body; rejected in
  favour of one bound exception plus explicit compilation of every other body.
- **Stop the chain**: the defect affects one trigger of one table no current ticket writes, and the
  installed behaviour fails closed; recorded as a deferral and an operator question instead.
- **Create PostGIS in the installer**: needs a superuser migration role, contrary to ADR-003's
  NOSUPERUSER posture; rejected. **A dedicated PostGIS schema**: cleaner isolation, but the deparsed
  definitions embed the schema name; deferred to OPS04 rather than normalizing digests now.
- **Install inside FUND01.2's transaction**: the ticket requires the artifacts "after FUND01.2 once",
  and FUND01.2 refuses a database holding PostGIS.
- **Skip the catalog registration**: the D201 SQL assigns it to the installer and its
  `validated_record` CHECK is meaningless without it.
- **Import FUND01.2 private helpers**: rejected for a backward-compatible public keyword.

## Revisit trigger
The operator decides the `check_page_tokens` correction (then drop the deferral and re-pin the
storage digest); OPS04 qualifies a managed database (PostGIS schema/minor, extension policy, F-004);
FUND03 designs runtime roles/RLS for `engine_p2`; PostgreSQL or PostGIS major/minor changes; or the
operator rejects ADR-003's transactional reading of "rollback".
