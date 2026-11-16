# ADR-003: FUND01.2 integrated J1 installation: manifest, atomic installer and verification

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND01.2
- **Requirement ids:** none (contributor only)
- **Spec:** ticket 106 deliverables 1-2, AC1-AC3, AC-DISABLED; packet FUND01.2 landing boundary; J1 §3; G5 §4

## Context
FUND01.2 is the sole owner of the complete integrated J1 installation: FUND01.1's byte-pinned base
(original J1 lines 1-1213) plus the original tail (lines 1214-1853), checked against the full
original SHA-256 `45f3d52f…793f`, executed in original order, with its own migration/rollback and
installation-complete evidence. The SQL is adopted design and may not be changed. G5 §4 requires a
singleton migration lock, a dry run, explicit grants and no assumed reverse migration. Later
tickets (mostly a 256k-context worker) must be able to rely on "the J1 schema is complete" with a
single call.

## Decision
- **Package** `engine/foundation/fund01_2/` with an exact copy of the tail at
  `sql/j1_tail_lines_1214_1853.sql` (SHA-256 `6d8c5bc5…70fd`; tests prove it equals the original
  range and the packet copy). The base is never copied: `assemble()` takes it from `load_base()`.
- **Manifest** (`manifest.py`): `assemble()` verifies tail bytes, concatenates base + tail, checks the
  full original SHA, byte length and line count, proves `split(whole) == base statements + tail
  statements` and pins the ordered statement list (`INTEGRATED.sequence_sha256`, 645 statements).
  `InstallationManifest.record()` carries FUND01.1's `assembly_binding()`.
- **Installer** (`installer.py`): `install(conn)` commits, `dry_run(conn)` always rolls back and then
  proves the database is empty. Both require an idle non-autocommit connection (the installation is
  its own transaction), verify the manifest before sending SQL, take a transaction-scoped advisory
  lock (`MIGRATION_LOCK_KEY`), set `search_path` to `pg_catalog, pg_temp`, and refuse (preflight)
  any target that is not PostgreSQL 18, not UTF8 (the tail contains one non-ASCII byte), a superuser
  or BYPASSRLS role, a role without CREATE, a database with default privileges, or a database with
  any existing object (prior, partial/base-only installation or a marker: tables, views, functions,
  sequences, standalone types, extensions other than plpgsql, event triggers). Every statement runs in
  order; any failure, including post-install verification, rolls the whole installation back.
- **Verification** (`verify_installation` / `require_complete_installation`, read-only): within the
  `g2_contract`/`j1_contract` schemas, catalog objects equal the declared SQL; FUND01.1's
  `missing_later_guards()` is empty and `refuse_incomplete_installation()` passes; every function
  body is its last declared definition (the tail's `CREATE OR REPLACE check_refund_capacity`); the
  `typed_document_reference` triggers equal the J1 contract's `/typed_document_projections` (44,
  `TYPED_DOCUMENT_PROJECTIONS`) as enabled BEFORE INSERT OR UPDATE row triggers whose record types
  are catalogued; both schema catalogs hold exactly the declared rows; no non-owner privilege
  except PostgreSQL's default PUBLIC USAGE on types; one owner; and the digest of the complete
  definition snapshot (columns, constraints, domains, indexes, triggers, policies, RLS flags, view,
  function definitions, privileges with role names normalised, comments, catalog rows) equals
  `INTEGRATED_DEFINITION_SHA256`, measured on PostgreSQL 18.6.
- **Evidence**: `InstallationEvidence` (JSON) records the manifest record with the base binding,
  committed flag, database, migration role, server version, transaction start time, lock key,
  definition digest, FUND01.1 later guards missing after the base and after the tail, and the
  `catalog_interface` diff between base and tail. `verify_installation_evidence()` rejects stored
  evidence once the base or tail bytes change. No marker table or comment is written into the
  database: the canonical SQL declares none, and catalog equality would then fail.
- **No post-commit uninstall.** Rollback is the transaction. Dropping the installed schemas is an
  irreversible decision for the custodian under G5 §4 ("Contract"), not an automatic reverse
  migration.
- **Grants**: none. Customer/payment/evaluation tables stay unreachable to every runtime role.
- Shared fixture `j1_db` (tests/conftest.py) gives later tickets a committed installation.

## Consequences
- Consumers call `require_complete_installation(conn)` before relying on the schema; it proves
  structure only. Current actor/remedy/root/G5 authority and runtime guards still govern every use.
- Any intentional schema change (a later ticket adding objects inside the J1 schemas) changes the
  definition digest and needs its own manifest/verification extension and ADR. Objects in other
  schemas do not affect the J1 verdict.
- The digest depends on PostgreSQL 18's deparse output; a server whose output differs fails closed
  (verification reports a digest mismatch) rather than passing.
- Finding F-001 (default PUBLIC USAGE on J1 types) is left as the canonical SQL leaves it; the tests
  assert it is the only non-owner privilege and unusable without schema USAGE. Revoking it is
  privilege isolation, owned by FUND03; the canonical bytes are not extended here.
- Under the canonical `document_tenant_isolation` policy, rows with a NULL tenant cannot be written
  or read by any NOSUPERUSER NOBYPASSRLS role, including the owner (tested). The dedicated shared
  writer role that J1 storage semantics names is a later owner's duty (FUND03 / OPS02).
- Fixture-level only: an isolated PostgreSQL 18 install/rollback is not deployment qualification
  (OPS04, HUMAN-H101; DEFERRALS D-FUND01.2-1).

## Alternatives considered
- An installation-complete marker table or COMMENT: SQL beyond the canonical bytes, and breaks
  "catalog equals declared".
- A `DROP SCHEMA ... CASCADE` down-migration: an assumed reverse migration that G5 §4 rules out.
- Letting `install` join a caller's open transaction: the caller could commit a partial or unverified
  installation after an error.
- Event-trigger fault injection in tests: needs a function in a user schema, which the empty-target
  preflight rightly refuses; tests replace one statement in an in-memory manifest instead.
- Checking only object names (no digest): would miss dropped constraints, columns, defaults and
  changed trigger/policy definitions.

## Revisit trigger
A later ticket adds objects to `g2_contract`/`j1_contract`, the canonical J1 SQL is amended, the
deployment PostgreSQL minor changes deparse output, FUND03/OPS04 define the runtime roles and
grants (then the "no non-owner privilege" check gains their exact allowed set), or a managed
deployment database ships extensions the empty-target preflight would refuse (OPS04 decides).
