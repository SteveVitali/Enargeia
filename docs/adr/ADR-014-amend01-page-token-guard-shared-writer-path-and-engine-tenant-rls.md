# ADR-014: AMEND01 — AM-01 page-token guard delta, AM-02 shared-writer path and engine tenant RLS

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** AMEND01 (row 110a)
- **Requirement ids:** none owned; contributes to REQ-SEC-0002 (owner FUND03) at the fixture layer
- **Spec:** amendment record docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md (AM-01, AM-02); LEDGER GATE DECISIONS B7, B8, B9, B15–B18; G3 §3 "Database seam" and the "Validated writer/publisher" row (packets/FUND03/prose.md lines 39, 46); G3 `/role_qualifiers`; ADR-005, ADR-008, ADR-013. Amends ADR-005 (the deferred body) and ADR-008 (the writer path).

## Context
FUND02.1 installed overlay statement 59 (`platform_contract.check_page_tokens()`) with body checks off
because its unparenthesized `CASE` inside an `IF` condition does not compile on PostgreSQL 18, so every
`page_result` insert failed closed (ADR-005, F-006, D-FUND02.1-2). FUND03 left tenantless (shared) rows
unwritable by every non-BYPASSRLS role and `engine_p2` tenant tables protected by privileges alone
(ADR-008, F-003, F-007, D-FUND03-4). The operator approved AM-01 (B7) and AM-02 in principle (B9) and
ruled the AMEND01 readings O1–O4 (B15–B18; O3 and O4 contrary to the contract defaults).

## Decision
**AM-01 (one substitution, applied as declared data).** The design source
`docs/design/platform_v0_4/storage/platform_overlay.sql` and the frozen packet copy stay byte-identical.
`fund02_1.artifacts.SOURCE_AMENDMENTS = (AM_01,)` records id, artifact, ordinal 59, line 537, the exact old
and new bytes, the source SHA-256 and the old/new statement SHA-256; `apply_source_amendments` re-derives
the packaged bytes (old bytes must occur exactly once in the pinned source). `SqlArtifactIdentity` gains
`source_sha256` (both artifacts; D201 stays byte-equal to its source). Re-derived values, all equal to the
contract's planning table:

| fact | before | after |
|---|---|---|
| file SHA-256 | `6ab3d5b1…c4f1` | `cdffa6b49eba5449556cfcf79296c62f49f297f656a781de68a2fa12ff1fad19` |
| bytes / lines / statements | 84755 / 1123 / 313 | 84757 / 1123 / 313 |
| statement 59 (lines 535–540) SHA-256 | `8d14ea95…0229` | `d3bdeba14fbc5d73f6528f819399ffc664b8f1e7a632754b33476a8f76d702fe` |
| `sequence_sha256` | `97a70b25…cb16` | `53833553325027cbae43444bb4b9c9b60c986d7d1afbe292d019bd879a90571a` |
| `STORAGE_DEFINITION_SHA256` | `56d6d7bc…c260` | `929cfb4a33b5394116d852ec84da30caf2de1ea20efd9e5acf1ca45fbde2fec5` |

The storage digest was re-derived from a fresh installation (FUND01.2 `install`, superuser
`CREATE EXTENSION postgis`, FUND02.1 `install`, then FUND02.1's `installed_definition` over
`platform_contract` and `engine_p2` on PostgreSQL 18.6 / PostGIS 3.6.4): the installer first refused with
exactly "definition digest 929cfb4a… is not the pinned storage definition" and no other problem, and after
re-pinning a fresh install verifies complete. `DEFERRED_BODY_CHECKS = ()`; the type and mechanism stay, so a
future deferral is a declared record; nothing turns `check_function_bodies` off and `_compile_problems`
requires every PL/pgSQL body in both schemas to compile. `verify_installation_evidence` refuses pre-AM-01
evidence (old artifact record, deferral list or digest). **No upgrade path:** no pre-AM-01 installation
exists outside throwaway fixtures and B8 forbids post-commit migrations, so such a database is reported
incomplete (its guard "does not compile" and is "not its final declared definition") and AMEND01 refuses it.

**AM-02 objects** (`engine.foundation.amend01.policies.declared_objects(binding)`), no GRANT, REVOKE, role,
BYPASSRLS, SECURITY DEFINER, type, function or trigger:

| set | tables | per table |
|---|---|---|
| `SHARED_WRITER_NULLABLE_TENANT` (J1, FORCE RLS, nullable `tenant_id`) | 5 | `shared_writer_select`/`_insert`/`_update` (`tenant_id IS NULL`) + RESTRICTIVE `shared_writer_update_scope` (`tenant_id IS NOT DISTINCT FROM` the context) |
| `SHARED_WRITER_TENANTLESS` (`platform_contract`, FORCE RLS, no `tenant_id`, no policy) | 29 | the three writer policies with `true` |
| `ENGINE_TENANT_TABLES` (`engine_p2` with `tenant_id`) | 2 | ENABLE + FORCE RLS, `tenant_isolation` (J1 base line 454 text, TO PUBLIC), plus the four writer policies (B18) |
| `ENGINE_CHILD_TABLES` (B17) | 7 | ENABLE + FORCE RLS, `parent_tenant_isolation` (TO PUBLIC, USING = WITH CHECK) + RESTRICTIVE writer `shared_writer_delete_scope` |

Total **131 policies and 18 `ALTER TABLE` statements** (contract 109 + B17 7 + B18 8 + 7 child DELETE
restrictions). The seven children, enumerated from the D201 SQL as the `engine_p2` tables without
`tenant_id` reachable by foreign key from a tenant table (a test re-derives the closure from the catalog):
`query_scope`, `query_result`, `query_page`, `engine_result` (via `query_id` → `query_session`),
`engine_result_part` (via `result_id` → `engine_result`, whose own policy carries the scope),
`engine_delivery_part`, `engine_delivery_receipt` (via `delivery_id` → `engine_delivery`).

- **Writer role (O1/B15).** Policies target `RoleBinding.role("validated_writer")`, the NOLOGIN role
  `administrator_statements` already creates; no second role (FUND03 forbids memberships). LOGIN and
  authentication stay H101/OPS04 choices.
- **Tenantless-only SELECT (O2/B16).** PostgreSQL applies SELECT policies to `UPDATE … WHERE`/`RETURNING`
  and `INSERT … RETURNING`, and SECURITY INVOKER guard triggers (for example J1 tail 222–230 reading
  `validated_record` for `document.policy_binding_id`) read referenced rows as the writer; "no broader
  read access" means no read beyond what the write path requires. The writer never sees a tenant row
  through AM-02.
- **RESTRICTIVE update scope.** Permissive USING and WITH CHECK combine independently, which would allow
  null→t1, t1→null and t1→t2 moves; the restrictive policy keeps every writer UPDATE inside its current
  scope (no context: tenantless only; `app.tenant_id='t1'`: t1 only). With a context the permissive
  policies OR, so the writer's SELECT/INSERT reach t1 and tenantless rows, never t2.
- **Child scope (decision within B17's "for example").** The child policy requires the parent row to be
  visible to the caller (the subquery runs as the caller, so the parent's RLS applies) **and** the parent's
  `tenant_id IS NOT DISTINCT FROM` the context. Without the second condition the writer under a t1
  context would see both t1 and tenantless parents and could move a child between them; with it a child
  is always in exactly its parent's scope, for every role and command.
- **Child DELETE (deviation from B17's "+7").** The child policy covers ALL commands and the writer sees
  tenantless parents (B18), so without a further object the writer could DELETE children of tenantless
  parents, against AM-02's "insert and update only" and AC5's "no tenantless delete". Each child therefore
  also gets `AS RESTRICTIVE FOR DELETE TO <writer> USING (<context> IS NOT NULL)`: the writer deletes child
  rows only under a tenant context, where the child policy limits it to that tenant (G3 "scoped private
  writes"). It only restricts. Reported to the coordinator for operator visibility.
- **`apply_amendment` / `dry_run`.** One READ COMMITTED transaction on an idle, non-autocommit connection
  under FUND01.2's `MIGRATION_LOCK_KEY`; refuse unless the caller is the non-superuser, non-BYPASSRLS
  owner of the four schemas, no AM-02 object exists, and `fund03.isolation.require_isolated_installation`
  passes (the exact AM-01 installation, isolated); execute, verify, commit only if complete; `dry_run`
  always rolls back and re-confirms the pre-state. No post-commit uninstall (B8).
- **Verification by composition** (`verify_amended_installation` / `require_amended_installation`). In a
  rolled-back savepoint: drop exactly the AM-02 policies, `NO FORCE` + `DISABLE` the nine engine tables and
  require `verify_isolation` complete (types/PUBLIC USAGE, CONNECT/TEMP, roles, no runtime privilege, the
  exact storage and J1 definitions); then re-execute the declared statements there to obtain PostgreSQL's
  own deparse. Outside it: the live policy rows of the four schemas equal that expected set; RLS flags
  change only on the nine engine tables; no PUBLIC type USAGE; no bound runtime role and not the owner is
  SUPERUSER or BYPASSRLS; and `AM02_POLICY_DIGEST`
  (`5c9b693195a567f334b9a8ab4056182ee8c1d11a08fafdc7c97e90f1d58fa9aa`, SHA-256 of the sorted canonical JSON
  of the 131 `pg_policies` rows, roles normalized through the binding) pins the deparse in every
  deployment. The savepoint takes `MIGRATION_LOCK_KEY` and its DROP POLICY / ALTER TABLE take ACCESS
  EXCLUSIVE locks on the amended tables until the enclosing transaction ends: a migration-owner tool,
  never a runtime health check. `verify_isolation` itself is unchanged and reports the AM-02 policies on an
  amended database by design.
- **No grants.** FUND03's "no runtime role holds any privilege" still holds. ADMIN01A, the first ticket
  that writes shared rows, adds the writer's minimum grants with an amendment-aware verifier; OPS02/OPS03
  extend it (D-AMEND01-2). A role granted access to a child table also needs SELECT on its parent, because
  the policy subquery runs with the caller's privileges (fails closed otherwise).

## Consequences
- D-FUND02.1-2 and D-FUND03-4 close at the fixture layer; F-003, F-006 and F-007 are resolved by this
  object list (their resolution rows are the coordinator's). Runtime, deployment and independent
  verification stay owed (D-AMEND01-1, HUMAN-H101).
- Consumers of an amended database call `amend01.require_amended_installation` (the shared `amended_db`
  fixture builds storage + roles + `apply_isolation` + `apply_amendment`).
- Residuals, not changed here: the six J1 tables with `tenant_id` and no RLS (F-018);
  `engine_delivery.tenant_id` is not cross-checked against its `query_session`'s tenant (a D201
  trusted-owner guard; the parent tenant policy on `engine_delivery` uses its own column); foreign-key
  checks run as the table owner, so an FK violation versus an RLS violation distinguishes a nonexistent
  parent key from another tenant's (a standard PostgreSQL RLS limitation for guessable keys).
- The behavioural tests seed their world as the superuser with `session_replication_role = replica` and
  test-only table grants, then exercise every case through NOSUPERUSER role connections; that database is
  never given to a verifier test.

## Alternatives considered
- A `BEFORE UPDATE` trigger forbidding `tenant_id` changes for all roles: adds functions to canonical
  schemas and goes beyond "tenantless rows only" (rejected in the contract).
- The literal parent-join example without the scope condition: lets the writer move a child between a t1
  and a tenantless parent under a t1 context.
- Splitting the child policy per command (tenant ALL + writer SELECT/INSERT/UPDATE): 21+ more objects for
  the same effect as one restrictive DELETE policy.
- Hard-coded expected deparse strings: brittle per column type; the verifier instead re-applies the
  declared statements inside its savepoint, and the pinned digest catches deparse drift.
- A separate NOLOGIN policy-target role (O1 alternative): needs a membership or a SECURITY DEFINER path.

## Revisit trigger
The operator reverses B7, B9 or B15–B18, or rejects the child scope condition or the child DELETE
restriction; a PostgreSQL major other than 18 (deparse and both digests); ADMIN01A adds the writer grants
(its verifier must extend `require_amended_installation`); any later migration adds tables, types or
policies in the four schemas (F-013); REC.2.
