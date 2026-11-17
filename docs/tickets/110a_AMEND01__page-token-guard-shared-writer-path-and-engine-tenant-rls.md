# AMEND01 — Page-token guard fix, shared-writer path and engine tenant RLS

- **Sequence:** 110a · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND04, FUND03, FUND02.1, FUND01.2
- **Run:** `implement-spec spec=docs/tickets/110a_AMEND01__page-token-guard-shared-writer-path-and-engine-tenant-rls.md`
- **Gate status:** none for authorized isolated engineered/fixture work. Authority: operator decisions B7 (AM-01) and B9 (AM-02), `docs/build/LEDGER.md` GATE DECISIONS. **Before dispatch the coordinator puts the four readings O1–O4 (Notes) to the operator**; a confirmation or contrary ruling is recorded first, and a contrary ruling as a dated amendment to this contract. Actual runtime/people evidence keeps its scheduled gates (HUMAN-H101)
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; plan-method estimate 119,362 (46.6% of 256k): above the 115,200 screen, below the strict 128,000 boundary; a recorded exception (profile `docs/build/planning/v09/context-profiles/AMEND01.json`); about 1,050 changed lines excluding generated files. Actual preflight governs, not changed-line count.

> Run-time insert (decompose-spec mode=extend, scoped), Round 1, 2026-11-17. See the manifest `## Plan extensions` and `## Decomposition decisions`.

## Goal
Apply the two approved amendments on top of the pinned canonical bytes, each with its delta recorded:
- **AM-01:** the platform overlay's page-token guard compiles, so `platform_contract.page_result` inserts are checked instead of always refused.
- **AM-02:** G3 §3's writer-only path for tenantless (shared) rows, plus forced tenant RLS on the tenant-carrying `engine_p2` tables.

The result has no declared uncompilable body. The policy objects are exactly those listed below, each proved by a verifier and by negative tests. No runtime role gains any table privilege.

## Load (read these — do not re-read others)
Line numbers are as of chain tip `a9cbcae`; re-confirm at build time.
- Authority:
  - `docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md` (AM-01, AM-02);
  - `docs/build/LEDGER.md` GATE DECISIONS B7, B8, B9 and OPEN FINDINGS F-001, F-003, F-006, F-007, F-013;
  - `docs/adr/ADR-013-…`, and ADR-005 and ADR-008 (Decision and Consequences sections).
- Spec: `docs/build/planning/v09/packets/FUND03/prose.md` line 46 (G3 §3 "Database seam", the writer-only path sentence) and line 39 (the "Validated writer/publisher" row); `docs/design/G3_artifacts/P01_contract.json` `/role_qualifiers` `validated_writer`, `all`.
- SQL:
  - `engine/foundation/fund02_1/sql/platform_overlay.sql` 418–430 (`page_result`), 535–541 (statement 59 and the `page_tokens` trigger), 699–701 and 728–735, plus the `cursor_authority` table;
  - `engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql` 51–57, 169–173, 248–251, 449–454, 488–500, 553–560, 870–874;
  - `engine/foundation/fund01_2/sql/j1_tail_lines_1214_1853.sql` 215–232;
  - `engine/foundation/fund02_1/sql/d201_schema.sql` 772–788, 838–853, 913–924.
- Code:
  - `engine/foundation/fund02_1/artifacts.py` and `definition.py` (full);
  - `engine/foundation/fund02_1/installer.py` 184–257 and 496–643;
  - `engine/foundation/fund03/isolation.py` 1–190 and 198–334;
  - `engine/foundation/fund01_2/definition.py` 170–270 (snapshot queries, `policy`/`rls`).
- Tests: `tests/engine/foundation/fund02_1/test_artifacts.py` 1–60; `test_schema_pg.py` 1–40 and 362–372; `test_install_pg.py` 1–120 and 550–558; `tests/engine/foundation/fund03/test_isolation_pg.py` 1–106; `tests/conftest.py` 185–263.
- Re-read this complete ticket at implement-spec 4.1.

## In scope — deliverables

### A. AM-01 — page-token guard compiles (B7; closes D-FUND02.1-2, F-006)
1. **One substitution** in `engine/foundation/fund02_1/sql/platform_overlay.sql`, line 537 (statement 59): replace `<> CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END` with `<> (CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END)`. The substring occurs exactly once; no other byte changes. The planning computation is below. The worker recomputes every value; a mismatch is a finding, never silently adopted.

   | fact | before | after |
   |---|---|---|
   | file SHA-256 | `6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1` | `cdffa6b49eba5449556cfcf79296c62f49f297f656a781de68a2fa12ff1fad19` |
   | bytes / lines / statements | 84755 / 1123 / 313 | 84757 / 1123 / 313 |
   | statement 59 (lines 535–540) SHA-256 | `8d14ea9536778ec1071b39b5093971f09204ae6e0e39fcb0b46382eeb9b90229` | `d3bdeba14fbc5d73f6528f819399ffc664b8f1e7a632754b33476a8f76d702fe` |
   | `sequence_sha256` | `97a70b250c526c98038683f1c302d132988bb8b21f8ef3f9488fbbc9de54cb16` | `53833553325027cbae43444bb4b9c9b60c986d7d1afbe292d019bd879a90571a` |
   | `STORAGE_DEFINITION_SHA256` | `56d6d7bcba67778d40a9c1b74dd0e0a3a3f479ce736e1f8587e5669bd8d8c260` | re-derived from a fresh install (planning probe: `929cfb4a33b5394116d852ec84da30caf2de1ea20efd9e5acf1ca45fbde2fec5`) |

2. **Sources stay byte-identical.** Do not edit `docs/design/platform_v0_4/storage/platform_overlay.sql` or `docs/build/planning/v09/packets/FUND02.1/platform_overlay-1-1123.sql`; `recipe.json` keeps `6ab3d5b1…`. `artifacts.py` declares a `SourceAmendment` record with these fields:
   - id `AM-01`, artifact `platform_overlay`, ordinal 59, line 537;
   - the exact old and new byte strings;
   - the source SHA-256 and the old and new statement SHA-256.

   The overlay identity keeps `source_path` and records the source SHA-256. `test_artifacts.py` proves: packaged = source with exactly that substitution applied once. D201 stays byte-equal to its source.
3. **`DEFERRED_BODY_CHECKS = ()`.** Keep the type and mechanism, so any future deferral is a declared record. Nothing turns `check_function_bodies` off, and `_compile_problems` requires every PL/pgSQL body in `platform_contract` and `engine_p2` to compile.
4. **Re-pin `STORAGE_DEFINITION_SHA256`** from a fresh install, with its derivation in the ADR. `verify_installation_evidence` refuses pre-AM-01 evidence (test).
5. **Page-token tests.** Run on a fresh storage installation, as the non-superuser owner, in a rolled-back transaction with `app.tenant_id` set and minimal FK-valid rows built by the test.
   - Accepted: equal input and output digests matching one `cursor_authority` row of the same tenant and session; distinct digests that both match.
   - Rejected with `page token tenant/session mismatch`: only one of two distinct digests present; a digest from another session; a digest from another tenant; no authority row.

   Replace `test_the_deferred_page_token_guard_fails_closed` and `test_a_deferred_body_that_was_fixed_is_reported` with these tests, plus one in which an overlay function replaced by a non-compiling body is named by `verify_installation`.
6. **No upgrade path for pre-AM-01 installations.** None exists outside throwaway fixtures, and B8 means no post-commit migration. The verifier reports such a database as incomplete. Record this in the ADR.

### B. AM-02 — shared-writer path and engine tenant RLS (B9; closes D-FUND03-4, F-003, F-007)
New package `engine/foundation/amend01/` (proposed anchor; library, migration and test entrypoints only).

7. **Writer role.**
   - B9's "dedicated NOLOGIN writer role" is the deployment role bound to FUND03's `validated_writer` runtime function, `RoleBinding.role("validated_writer")`. `administrator_statements` already creates it NOLOGIN with `ROLE_ATTRIBUTES`.
   - G3 assigns this writer the "explicit writer-only shared/null-tenant policy" (`/role_qualifiers`), and FUND03 forbids memberships, so no second role is created.
   - This ticket creates and alters no role. LOGIN and authentication stay H101/OPS04 choices. Record the reading in the ADR (Notes: operator item).
8. **Declared table sets.** Sorted tuples. A test re-derives each one from the catalog of a fresh FUND03-isolated installation and requires equality, so drift fails.
   - `SHARED_WRITER_NULLABLE_TENANT`: J1 schemas, RLS forced, nullable `tenant_id`. Exactly 5 tables: `g2_contract.evidence_projection`, `g2_contract.serving_projection`, `g2_contract.validated_record`, `j1_contract.analytics_event`, `j1_contract.document`.
   - `SHARED_WRITER_TENANTLESS`: `platform_contract`, RLS forced, no `tenant_id` column, no installed policy. Exactly 29 tables: `binding_head`, `binding_successor`, `binding_version`, `case_version`, `event_occurrence`, `event_version`, `mapping_predicate`, `policy_vector`, `policy_vector_member`, `profile_registration`, `profile_rule_registration`, `profile_scope`, `profile_semantic_binding`, `public_identity`, `public_projection`, `publication`, `publication_coverage`, `publication_event_member`, `publication_evidence`, `publication_member`, `record_dependency`, `record_edge`, `record_version`, `schema_revision`, `scope_head`, `scope_revision`, `semantic_definition`, `semantic_head`, `semantic_version`.
   - `ENGINE_TENANT_TABLES`: `engine_p2` tables with a `tenant_id` column. Exactly 2: `engine_p2.engine_delivery`, `engine_p2.query_session`. Today neither has RLS.
9. **Declared statements**, generated from the sets and a `RoleBinding`; `<w>` is the quoted writer identifier.
   - Each `SHARED_WRITER_NULLABLE_TENANT` table gets four policies:
     - `shared_writer_select`: `AS PERMISSIVE FOR SELECT TO <w> USING (tenant_id IS NULL)`;
     - `shared_writer_insert`: `AS PERMISSIVE FOR INSERT TO <w> WITH CHECK (tenant_id IS NULL)`;
     - `shared_writer_update`: `AS PERMISSIVE FOR UPDATE TO <w> USING (tenant_id IS NULL) WITH CHECK (tenant_id IS NULL)`;
     - `shared_writer_update_scope`: `AS RESTRICTIVE FOR UPDATE TO <w> USING (tenant_id IS NOT DISTINCT FROM nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id IS NOT DISTINCT FROM nullif(current_setting('app.tenant_id', true),''))`.
   - Each `SHARED_WRITER_TENANTLESS` table gets three policies, `shared_writer_select` / `shared_writer_insert` / `shared_writer_update`, with the same form but every expression `true`.
   - Each `ENGINE_TENANT_TABLES` table gets `ENABLE` and `FORCE ROW LEVEL SECURITY`, plus `CREATE POLICY tenant_isolation ON <t> USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''))`. This is J1's tenant policy text (base line 454), `TO PUBLIC`.

   Total: 109 policies and 4 `ALTER TABLE` statements. There is no DELETE policy. An offline test asserts the list contains no `GRANT`, `REVOKE`, `CREATE`/`ALTER ROLE`, `BYPASSRLS`, `SECURITY DEFINER`, type, function or trigger.

   Rationale for the ADR, checked against PostgreSQL 18 RLS rules:
   - The tenantless-only SELECT policy is this contract's reading of B9's "no broader read access" (operator item O2). PostgreSQL applies SELECT policies to `UPDATE … WHERE`/`RETURNING` and to `INSERT … RETURNING`. SECURITY INVOKER guard triggers also read referenced tenantless rows as the writer; for example, J1 tail 222–230 reads `g2_contract.validated_record` for `j1_contract.document.policy_binding_id`.
   - The RESTRICTIVE policy keeps every writer UPDATE inside its current scope. Without context, the writer updates only tenantless rows, into tenantless rows. With `app.tenant_id='t1'`, it updates only t1 rows, into t1 rows. Moves null→t1, t1→null and t1→t2 are rejected. Without this policy, permissive USING and WITH CHECK expressions combine independently, which would allow those moves. The writer's tenant-private updates under the PUBLIC tenant policy (G3 "scoped private writes", "policy-checked projections") stay possible.
   - Permissive policies OR together, so with a tenant context the writer's SELECT and INSERT see or accept t1 rows and tenantless rows, never t2 rows. Tests assert exactly that.
10. **`apply_amendment(conn, binding)`** and **`dry_run(conn, binding)`**.
    - Run in one READ COMMITTED transaction on an idle, non-autocommit connection, under FUND01.2's `MIGRATION_LOCK_KEY`.
    - Refuse unless the caller is the non-superuser, non-BYPASSRLS schema owner, `fund03.isolation.require_isolated_installation(conn, binding)` passes (the exact AM-01 installation, isolated), and no AM-02 object exists.
    - Execute, verify, and commit only if complete. `dry_run` always rolls back and re-confirms `require_isolated_installation`.
    - `verify_amended_installation`'s savepoint step takes `MIGRATION_LOCK_KEY` first. Its `DROP POLICY`/`ALTER TABLE` take ACCESS EXCLUSIVE locks on the 36 tables until rollback, so it is a migration-owner tool, never a runtime health check. Document this in the docstring and the ADR.
    - No post-commit uninstall (B8).
11. **`verify_amended_installation(conn, binding)`** / **`require_amended_installation`**. Read-only: a rolled-back savepoint, run as the migration owner. It extends FUND03's verifier by composition:
    - (a) In a rolled-back savepoint, drop exactly the AM-02 policies, run `NO FORCE` and `DISABLE` on the two engine tables, and require `fund03.isolation.verify_isolation(conn, binding)` complete. This covers types (F-001/F-013), CONNECT/TEMP, roles and the absence of runtime privileges.
    - (b) The policy rows `(table, name, permissive, cmd, roles, USING, WITH CHECK)` across the four schemas equal the pre-amendment set plus exactly the AM-02 set, with roles compared through the binding.
    - (c) RLS flags change only on the two engine tables.
    - (d) No new type, domain or function exists, and no type in the four schemas has PUBLIC USAGE.
    - (e) No bound runtime role and not the schema owner is SUPERUSER or BYPASSRLS.
    - (f) A pinned `AM02_POLICY_DIGEST` holds: SHA-256 over the sorted canonical JSON of the AM-02 rows as PostgreSQL 18 deparses them, with the writer name replaced by `validated_writer`, so it is identical in every deployment.

    `verify_isolation` itself is unchanged. On an amended database it reports the AM-02 policies, by design, the way FUND02.1's verifier reports FUND03's ACL delta; consumers call `require_amended_installation`. Update only the stale `fund03/isolation.py` docstring paragraph ("The writer-only shared/null-tenant path … is NOT created") to point at `amend01`.
12. **No grants.** This ticket grants no privilege, so FUND03's "no runtime role holds any privilege" still holds. ADMIN01A, the first chain ticket that writes shared rows (the durable principal documents, D-FUND03-2), adds the writer's minimum grants with an amendment-aware verifier. Later writers (OPS02, OPS03) extend the same verifier. This is deferral D-AMEND01-2 (deliverable 15).
13. **Tests** (PG18 + PostGIS; never superuser connections). FUND03 forbids memberships, so neither the owner nor the test can `SET ROLE` to the writer.
    - The behavioural tests use their own throwaway amended database. There the test superuser commits test-only table grants to the bound roles, so that RLS, not ACLs, decides.
    - Each role connects with `pg_cluster.connect(name, role=…)` and runs `assert_not_superuser`, and each test rolls back its data.
    - That database is never passed to a verifier test; verifier and apply tests use a separate grant-free amended database.
    - Behavioural tables:
      - `j1_contract.document` (F-003);
      - `g2_contract.validated_record` (D-FUND04-2);
      - one mutable shared table, `platform_contract.scope_head` or `binding_head`;
      - `platform_contract.record_version` (the policy permits the UPDATE and the immutability trigger still denies it);
      - both engine tables.

      Catalog equality covers every declared table.
    - Writer without context:
      - tenantless INSERT is allowed and a tenant-row INSERT is rejected;
      - SELECT shows tenantless rows only;
      - tenantless → tenantless UPDATE is allowed where mutable;
      - DELETE affects nothing.
    - Writer with `app.tenant_id='t1'`:
      - SELECT shows t1 and tenantless rows, never t2;
      - INSERT of a t2 row raises an RLS error (the D-FUND03-4 "private wrong-tenant rejects" oracle);
      - t1 → t1 UPDATE is allowed where mutable;
      - t1 → null and t1 → t2 UPDATEs raise an RLS WITH CHECK error;
      - UPDATE targeting a t2 row, a tenantless row, or a tenantless row into t1 is filtered by USING: it affects 0 rows, raises no error, and leaves the data unchanged. The tests assert the row count and the unchanged data.
    - The owner (FORCE RLS) and every other bound runtime role (`serving_gateway`, `collector`, `parser`, `policy_controller`, `billing_notice_worker`, `support_operator`, `agent_sandbox`, `audit_reader`), even with privileges: no tenantless read, insert or update.
    - Engine tables, any granted role including the writer:
      - only own-tenant rows are visible; wrong-tenant reads return none and wrong-tenant writes are rejected;
      - no context sees nothing;
      - tenantless rows are visible to nobody.
    - The verifier reports each tampering:
      - an extra policy; a missing policy;
      - a widened USING; a policy re-targeted to another role or to PUBLIC;
      - RLS un-forced on an engine table;
      - a GRANT to the writer; a BYPASSRLS writer (set by the test superuser);
      - a new `engine_p2` type with PUBLIC USAGE.
    - `apply_amendment` refuses:
      - a non-isolated or pre-AM-01 target;
      - a superuser or non-owner caller;
      - an already-amended target;
      - an autocommit or busy connection.
    - `dry_run` leaves the pre-state.
    - Add an `amended_db` fixture for later tickets: storage + roles + `apply_isolation` + `apply_amendment`.
14. **ADR-014** (`docs/adr/ADR-014-amend01-…md`). It records:
    - the AM-01 delta and the re-derived digest;
    - the AM-02 objects, the writer-role reading and the SELECT/RESTRICTIVE rationale;
    - verification by composition, the grant deferral and the pre-AM-01 refusal;
    - the rejected alternative: a `BEFORE UPDATE` trigger forbidding `tenant_id` changes for all roles, which adds functions to canonical schemas and goes beyond "tenantless rows only".

    It amends ADR-005 (the deferred body) and ADR-008 (the writer path). Regenerate `docs/adr/README.md` with `build-memory adr-index`.
15. **DEFERRALS.**
    - Flip D-FUND02.1-2 and D-FUND03-4 to DONE with dated test evidence.
    - Append D-AMEND01-1, kind P. Owner: founder/build coordinator with the actual environment owner. Trigger: HUMAN-H101 readout, then OPS04/PROOF04. Withholds runtime, deployment and independent verification of AM-01/AM-02 under actual roles; the appointed verifier re-runs `apply_amendment` and the item 13 matrix.
    - Append D-AMEND01-2, kind H. Unblocked by ADMIN01A (the first shared-row writer; OPS02 and OPS03 extend it). Withholds any operational shared write; that ticket adds the minimum writer grants with an amendment-aware isolation verifier and re-runs the matrix with real grants.
    - Leave the F-003/F-006/F-007 resolution rows to the coordinator.

## Out of scope
- Byte changes to the canonical spec, the design-source SQL or the frozen FUND02.1 packet, or any J1/D201 SQL change other than the AM-01 line.
- Grants, role creation, LOGIN, and deployment migration (writer tickets; H101/OPS04). Writer functions, command channel or durable stores (D-FUND03-2, D-FUND04-2).
- Pending operator items O3/O4 (Notes), tenant-carrying tables outside the declared sets keep their current isolation:
  - J1 tables with `tenant_id` and no RLS: `g2_contract.outbox`, `j1_contract.job`, `j1_contract.evaluation_unit`, `j1_contract.origin_reference`, `j1_contract.effect_witness_binding`, `j1_contract.reconciliation_unit`;
  - `engine_p2` children carrying tenant data via `query_id`/`delivery_id`: `query_scope`, `query_result`, `query_page`, `engine_result`, `engine_result_part`, `engine_delivery_part`, `engine_delivery_receipt`;
  - a shared-writer path for tenantless `engine_p2` rows (operator item O4; the default reading applies B9 (a) to the J1 and `platform_contract` tables whose shared rows the SQL already declares writer-owned).
- SEC01 (row 124a); other FUND03 deferrals.

## Acceptance criteria
- [ ] AC1: The packaged overlay differs from its unchanged source by exactly the declared AM-01 substitution. Every delta-table pin holds, with old and new values recorded, and `DEFERRED_BODY_CHECKS` is empty. *(deterministic · layer: fixture-verified)*
- [ ] AC2: A fresh install compiles every PL/pgSQL body and matches the re-pinned `STORAGE_DEFINITION_SHA256`. Pre-AM-01 evidence and installations are refused. *(deterministic · layer: fixture-verified)*
- [ ] AC3: Matching page-token inserts (equal and distinct digests) are accepted. Every mismatching case in deliverable 5 is rejected. *(deterministic · layer: fixture-verified)*
- [ ] AC4: The three table sets equal their catalog-derived rules. The installed AM-02 objects are exactly the 109 policies and 4 RLS statements of deliverable 9 (catalog equality and `AM02_POLICY_DIGEST`). *(deterministic · layer: fixture-verified)*
- [ ] AC5: Through AM-02 the writer reaches tenantless rows only: insert, select and update, no tenantless delete. Every UPDATE stays within its current scope: no null↔tenant or tenant↔tenant move. A move is either a WITH CHECK error or filtered to 0 rows. Under a t1 context the writer sees t1 and tenantless rows. Inserting t2 rows raises an error, and t2 rows are never updated. The owner and every non-writer runtime role are denied tenantless rows even with privileges. Nothing is BYPASSRLS, and no role, grant, type or function is created. *(deterministic · layer: fixture-verified)*
- [ ] AC6: Engine tenant tables enforce forced RLS: wrong-tenant reads return none, wrong-tenant writes are rejected, no context sees nothing, and tenantless rows are invisible. *(deterministic · layer: fixture-verified)*
- [ ] AC7: `verify_amended_installation` proves the FUND03-isolated pre-state by composition and reports every tampering case. `apply_amendment`/`dry_run` are one locked transaction, refuse unsafe or repeated targets, and leave the pre-state on failure. *(deterministic · layer: fixture-verified)*
- [ ] AC-DISABLED: Only isolated test, library and migration entrypoints exist. No grant, mounted handler or writer process; operational shared writes stay unavailable (D-AMEND01-2). *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: Runtime, deployment and independent verification under actual roles stay owed (D-AMEND01-1, HUMAN-H101). No container result is reported as runtime evidence. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

None owned. This insert owns no requirement ID and re-binds none.

## Requirement contributions (cite in the PR; not ownership)
- REQ-SEC-0002 (sole owner FUND03; index unchanged): the writer-only shared path and engine tenant RLS, at the fixture layer. Staging and live layers stay with D-FUND03-1/OPS04.

## Cross-cutting invariants
- The manifest's complete Cross-cutting invariants apply, especially 2, 7 and 8. Canonical bytes change only by the recorded AM-01 delta. There is no owner or BYPASSRLS bypass (G3 §3).

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Operation ownership
None operational. This is a disabled amendment and migration library. The first shared-row writer (ADMIN01A) consumes it.

## Final ownership and dispatch record
- Sole operation handlers: none. Owns the AM-01 packaged delta, the AM-02 policy objects and `verify_amended_installation`. Later tickets reuse them and never re-declare them.
- Context record: `docs/build/planning/v09/context-profiles/AMEND01.json` (run-time insert profile). Preflight actual model, harness, memory and code sizes before dispatch.

## Notes
Pre-dispatch operator items. The coordinator raises these with context and alternatives; the contract text is the recommended default.
- **O1, writer role.** "Dedicated NOLOGIN writer role" is read as FUND03's `validated_writer` runtime role (G3 `/role_qualifiers`). A separate NOLOGIN policy-target role would need a membership (FUND03 forbids that) or a SECURITY DEFINER function path (a design change).
- **O2, read access.** The writer gets SELECT on tenantless rows of the 34 tables (`USING (true)` on the 29 platform tables). This is the minimum PostgreSQL needs for `UPDATE … WHERE`/`RETURNING` and for the SECURITY INVOKER guard triggers. The manifest's AM-02 line says "no read widening", and a dated clarifying line is appended under `## Spec amendments applied`. B9's "insert and update" cannot be met without this tenantless SELECT. Without it, UPDATE … WHERE affects no row, and the J1 document guard fails closed for the writer.
- **O3, which engine tables are "tenant-carrying".** Default: tables with a `tenant_id` column (2). The alternative adds parent-join policies to the 7 children carrying tenant data via `query_id`/`delivery_id`, for example `USING (EXISTS (SELECT 1 FROM engine_p2.query_session s WHERE s.query_id = <t>.query_id))`, which inherit the parent's RLS: +7 policies and +14 ALTERs.
- **O4, tenantless engine rows.** Both engine `tenant_id` columns are nullable. Under the J1-model policy, tenantless `query_session`/`engine_delivery` rows (for example admin or workbench queries) become unusable by every role. The alternative extends the writer's tenantless path to these 2 tables (+8 policies). The J1 tables with `tenant_id` and no RLS are a further residual, recorded and not in scope.
- If O3/O4 are not ruled before dispatch, the worker records them in ADR-014 and appends one kind-D DEFERRALS row.
- **Ordering:** AM-01 lands first within the run, because AM-02's precondition is the exact isolated AM-01 installation. `build_storage_database` picks up the new bytes automatically.
- D-FUND02.1-2 and D-FUND03-4 opened 2026-11-16, so a later-dated run can flip them (F-005).

## Context admission
- Method: the plan's (`docs/build/planning/v09/CONTEXT.md`) fixed pool, mandatory companions, ticket ×2, work reserves, 10% reread and 8% uncertainty. Profile: `docs/build/planning/v09/context-profiles/AMEND01.json`.
- **Deviation:** `tiktoken` was unavailable offline at planning time, so tokens are a byte proxy (prose/4.0, code/3.6), not max(cl100k_base, o200k_base). The fixed pool is re-measured at current sizes (about 45,500, up from the seed's 30,868 because AGENTS, DEFERRALS and LEDGER grew). The worker re-measures at preflight.
- **Plan-method total 119,362** at insert time, made up of fixed 47,377 + companions 24,754 + ticket ×2 14,276 + work reserves 28,500 (the standard 24,500 plus 4,000 for the policy matrix) + reread 2,475 + uncertainty 1,980.
  - This is 4,162 over the 115,200 conservative screen and below the strict 128,000 boundary, so it is not a clean fit under the plan's screen. It is recorded as an exception for coordinator acceptance.
  - Accepting it rests on the B14 Opus 1M assignment. Otherwise split at AM-01 | AM-02: AM-01 alone is roughly 93k and AM-02 roughly 108k by the same method.
  - Exact line ranges in Load bound the companions. The worker may read adjacent code within the 4,000 code-read reserve.
- One ticket, as B7/B9/B13 recorded it. AM-02's precondition and verifier compose with AM-01's re-pinned installation. The reviewer recommended splitting AM-01 | AM-02 now; that is recorded as a coordinator/operator choice (manifest Phase-4 record), not made silently.
- **Empirical calibration:** landed Opus 5.5 runs FUND02.1–FUND03 peaked at about 190k–290k against plan estimates of about 98k–106k. Expect roughly 2–3× the plan figure. B14 assigns this row to Claude Code / Opus 5.5 (1M). On a 256k noncompacting harness, split at the seam first.

> Amended 2026-11-17: operator rulings on O1–O4 (LEDGER GATE DECISIONS B15–B18, 2026-11-17T01:26:36Z).
> - O1 (B15): confirmed. Policies target `validated_writer`.
> - O2 (B16): confirmed. Tenantless-only SELECT for the writer on the 34 tables; "no broader read access" means no read beyond what the write path requires.
> - O3 (B17): **contrary to the default.** The 7 `engine_p2` child tables that carry tenant data through `query_id`/`delivery_id` are in scope. Each gets ENABLE and FORCE ROW LEVEL SECURITY and a parent-join policy, for example `USING (EXISTS (SELECT 1 FROM engine_p2.query_session s WHERE s.query_id = <child>.query_id))` (respectively `engine_p2.engine_delivery` via `delivery_id`), so the parent's RLS carries through (+7 policies, +14 ALTERs). The worker enumerates the 7 tables from the D201 SQL and records them in its ADR.
> - O4 (B18): **contrary to the default.** `validated_writer` gets the same tenantless select/insert/update path plus the scope-preserving restrictive update policy on `engine_p2.query_session` and `engine_p2.engine_delivery` (+8 policies). Through the O3 parent joins, the writer reaches child rows of tenantless parents only. Reads of tenantless engine rows by other roles stay closed until a later ticket adds their path.
> - Consequently, AC and test expectations extend to the new objects: cross-tenant child reads and writes rejected, writer tenantless-only on parents and children, owner and non-writer denied. `verify_amended_installation` covers them. The size estimate grows modestly. That is accepted for the B14 Opus assignment.
> - The six J1 tables with `tenant_id` and no RLS stay out of scope (finding F-018).

