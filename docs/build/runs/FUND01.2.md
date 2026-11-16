# Run ledger — FUND01.2 Typed guards and complete integrated installation

- **Spec:** `docs/tickets/106_FUND01.2__typed-guards-and-complete-integrated-installation.md`
- **Base:** `stevenvitali/enargeia-v09-fund01.1` @ `06df9b10379906190e6688f6415fea551d20eae3`
- **Branch:** `stevenvitali/enargeia-v09-fund01.2`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills e981ec5 (`e981ec57d487a2c41d416672483b5a4df15b1233`)
- **Started:** 2026-11-16T18:01:24Z
- **Closed:** 2026-11-16T18:45:14Z
- **ci:** pass #4@b6b5235 (check 43931718098) · stack: #3 pass — read by ci-boundary.sh --pr 4 --stack on the code head; one `pull_request` run for the head (F-002 resolved); record docs/build/logs/ci-FUND01.2.json (gitignored)

## Deferrals read

Full `docs/tickets/DEFERRALS.md` read first (BM-DEFER-01). Later-activation/commercial skeleton
rows (D-LIVE.1-1, D-READ.1-1, D-PUB.1-1, D-GROW.1-1, D-READ.1-2, D-RUNTIME.1-1, D-MARKET.2-1) are not
unblocked by this ticket. D-FUND01.1-1 (kind P, HUMAN-H101) stays OPEN: H101 is still PENDING.
D-FUND01.1-2 (kind H, this ticket's handoff) was verified for real (see Gap table and Evidence log)
and annotated in place; its OPEN→DONE flip could not be committed today because check-history
rejects a status change whose only date equals a date already in the row (the row was opened
today), see Findings. Opened D-FUND01.2-1 (kind P, HUMAN-H101 rule).

## Requirements

The ticket owns no requirement ids ("Contributor only"; `requirements-owner.json` has no nodes).
Deliverables:
- R1 Sole complete integrated J1 installation manifest and final typed-guard owner: consume the
  FUND01.1 base unchanged, append original lines 1214-1853 in order, verify the full original SHA,
  execute the complete tree; never concatenate the older G2 source separately.
- R2 Own full integrated migration/rollback, typed guards, final replacement functions and
  installation-complete evidence; unsupported source/customer/payment/provider/runtime operations
  stay denied.
- Coordinator-directed: F-002 CI trigger (`push` only for `main`); decide F-001 ownership.

## Acceptance criteria

- AC1 assemble base + tail into the original SQL, assert SHA and order, no duplicate/reordered
  statement; full installation and rollback in isolated PG18 (engineered + fixture-verified).
- AC2 typed ref / schema_catalog / RLS / immutable evidence / deferred cycles against the base, plus
  final refund-capacity/invoice/dispatch and reconciliation invalidation functions; runtime authority
  still governs (engineered + fixture-verified).
- AC3 reject missing/changed base, missing tail, partial-install marker/grant, incompatible
  schema/role/version, failed final function installation; atomic whole rollback; no deployment
  qualification inferred (engineered + fixture-verified).
- AC-DISABLED only isolated test/library/migration entrypoints (fixture-verified).
- AC-LAYERS preserve actual layers; owed evidence recorded with owner/trigger/claim/control.
- Universal phase-gate AC (verification green, tests fail if behaviour removed, ADRs, ledger, clock,
  CI read, no living-record pins, append-only records, harness header).

## Plan

- `engine/foundation/fund01_2/`: `sql/j1_tail_lines_1214_1853.sql` (exact copy), `manifest.py`
  (TAIL/INTEGRATED identities, `assemble`/`assemble_from`, pinned statement-sequence digest),
  `definition.py` (complete definition snapshot + pinned digest, final function bodies, contract
  typed projections), `installer.py` (`install`, `dry_run`, preflight, `verify_installation`,
  `require_complete_installation`, evidence), `__init__.py`.
- Reuse FUND01.1: `load_base`, `assembly_binding`/`verify_assembly_binding`, `split_statements`,
  `declared_objects`/`catalog_objects`/`catalog_interface`, `LATER_GUARDS`,
  `missing_later_guards`/`refuse_incomplete_installation`. No byte of the base changes.
- Shared `j1_db` fixture in `tests/conftest.py` (+ `encoding` option for `pg_cluster.database`).
- Tests in `tests/engine/foundation/fund01_2/`. CI trigger per F-002 (ADR-004). ADR-003 records the
  installer/verification decisions. AGENTS.md gains two Engineering-commands bullets.

## Test matrix

| AC | planned tests |
|---|---|
| AC1 | test_manifest (tail = original range = packet copy; full SHA; order; base statements = load_base; binding; G2 once); test_install_pg (catalog == declared(all 645); later guards; evidence; dry run rolls back to empty; tail interface diff) |
| AC2 | test_integrated_guards_pg (catalog FK, authority refs, document RLS incl. null tenant, immutability, typed-reference function + wired guards + validated_record typed FKs, principal/mailbox, deferred cycles, generation/identity guards, invoice fence, final refund capacity/authority/uniqueness, dispatch assertion, invalidation, paid-subscription view, no grants) |
| AC3 | test_manifest (missing/changed/reordered/duplicated tail, forged/changed/missing base, sequence pin); test_install_offline (preflight incompatibilities, autocommit, non-idle); test_install_pg (reinstall, base-only partial, marker, default ACL, superuser/BYPASSRLS, no CREATE, LATIN1, changed/missing base and tail before SQL, singleton lock, concurrent installers, failed first-tail/final-function statement rollback, runtime grant during install) ; test_detection_pg (tampering and minus-one-statement installs never verify) |
| AC-DISABLED | test_manifest `test_only_library_and_migration_entrypoints_are_published`; grants test |
| F-002 | tests/test_harness_config.py `test_each_pr_head_is_checked_once` |

## Progress

- 2026-11-16T18:01:24Z — Phase 0 reads complete; baseline `make lint` clean, `make test` 96 passed at the base commit.
- 2026-11-16T18:26:57Z — Implementation + tests green locally (200 passed); independent review dispatched (fresh subagent, Claude Opus 5.5, high effort; given the ticket, packet, FUND01.1 interface and the working tree, not this ledger).
- Review: 0 blockers, 2 majors, 7 minors. Major 1: column-level grants (`attacl`) invisible to verification → `column` ACL kind + tamper test. Major 2: `verify_installation_evidence` accepted a rolled-back `dry_run` record → requires `committed` and empty measured `later_guards_missing_after_tail`, malformed → ValueError. Minors: preflight blind to sequences/types/extensions/event triggers (→ `other_objects`); non-owner verify aborted the caller's transaction and autocommit verify mis-deparsed (→ savepoint/own transaction + unreadable-schema report); REPEATABLE READ concurrent installers hit duplicate-schema instead of refusal (→ `SET TRANSACTION ISOLATION LEVEL READ COMMITTED` first); hard-coded `later_guards_missing_after_tail` (→ measured); vacuous early return in minus-one test (→ removed); dry_run failure path untested (→ parametrized). Coordinator-side additions during review: payment-table tenant isolation and semantic_head exclusion tests.
- 2026-11-16T18:41:28Z — Affected recheck by the same reviewer: all 9 fixed, nothing newly broken; two notes applied (docstring on verify transaction; ADR-003 revisit trigger for managed-database extensions → OPS04). `make lint` clean, `make test` 215 passed.

## Gap table

Rebuilt after re-reading the full ticket (4.1). Layers per BM-STATUS-01.

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| R1 consume base unchanged via `load_base()`, append 1214-1853 in order, full SHA, execute whole tree | engineered | engineered + fixture-verified | met | `manifest.py` `assemble`/`assemble_from`; test_manifest (range = original = packet, full SHA, order, base statements, sequence pin); test_install_pg `test_installation_realizes_exactly_the_complete_declared_sql`; FUND01.1 bytes untouched (`git diff 06df9b1 -- engine/foundation/fund01_1` empty) |
| R1 never concatenate older G2 source | engineered | engineered | met | `test_g2_ddl_is_never_concatenated_a_second_time`; no G2 file read anywhere |
| R1 sole manifest + final typed-guard owner | engineered | fixture-verified | met | `InstallationManifest`, `TYPED_DOCUMENT_PROJECTIONS` (= contract), `_typed_guard_problems`; `test_typed_projections_equal_the_j1_contract`, `test_every_typed_projection_has_one_tail_trigger_and_a_catalog_row`, `test_installed_typed_guards_are_exactly_the_contract_projections` |
| R2 integrated migration/rollback, final replacement functions, installation-complete evidence | engineered | fixture-verified | met | `installer.py` `install`/`dry_run`/`verify_installation`/`InstallationEvidence`; dry-run and failure-rollback tests; `test_final_refund_functions_are_the_tail_definitions`; evidence tests; ADR-003 (rollback = transaction; no post-commit uninstall per G5 §4) |
| R2 unsupported operations denied | engineered | fixture-verified | met | no grants: `test_installation_grants_no_runtime_access`, `_privilege_problems`, runtime-grant-during-install rollback test |
| AC1 | engineered + fixture-verified | engineered + fixture-verified (PG 18.6 container; CI service) | met | as R1/R2 plus `test_dry_run_installs_verifies_and_rolls_back_to_an_empty_database`, tail interface diff test |
| AC2 | engineered + fixture-verified | engineered + fixture-verified | met | test_integrated_guards_pg (27): catalog FK, authority refs, document + payment RLS, null-tenant denial, immutability, typed function/wired/validated-record FKs, principal/mailbox, semantic_head exclusion, deferred cycles (base + reconciliation), generation/identity guards, invoice fence, refund capacity/authority/uniqueness, dispatch, invalidation, paid view; runtime authority stays external (docstrings, ADR-003) |
| AC3 | engineered + fixture-verified | engineered + fixture-verified | met | test_manifest refusals; test_install_offline; test_install_pg refusals (reinstall, base-only, markers incl. sequence/enum/composite, default ACL, superuser/BYPASSRLS, no CREATE, LATIN1, changed/missing base and tail, lock, concurrency incl. REPEATABLE READ, failed first-tail/final-function for install and dry_run, runtime grant); test_detection_pg (tamper incl. column grant; 12 minus-one installs). Version incompatibility verified offline only (one PG18 server) |
| AC-DISABLED | fixture-verified | fixture-verified | met | `test_only_library_and_migration_entrypoints_are_published`; no grants |
| AC-LAYERS | actual layers at their gates | engineered + fixture-verified | met-engineered(D-FUND01.2-1) | no owned requirement ids; runtime/deployment/independent verification withheld under HUMAN-H101 (D-FUND01.2-1; base: D-FUND01.1-1) |
| Universal phase-gate AC | agentic | see Evidence report | met (CI recorded at closeout) | ADR-003/004, D-rows, ledger/index in closeout; no living-record pins (pins are frozen canonical artifacts: SHA, sequence and definition digests) |
| D-FUND01.1-2 handoff | engineered | fixture-verified | met (flip deferred, see Findings) | row annotated with evidence; validator blocks same-day flip |
| F-002 coordinator-directed | engineered | engineered (hosted run count at closeout) | met | ci.yml trigger; `test_each_pr_head_is_checked_once`; ADR-004 |
| F-001 coordinator-directed decision | decision | decision | met | not covered by canonical tail (no type REVOKE); owner FUND03; tests assert it is the only non-owner privilege |
| Out of scope (no SEM/DATA/RES duplicate authority, no activation) | engineered | engineered | met | no writer/witness/registry/policy/scheduler code; nothing grants or mounts |
| Operating clauses (clock, CI read, layers, no pins, append-only, gate words, harness header) | agentic | agentic | met | dates from `date -u`; harness header; append-only edits (DEFERRALS grown, ADRs new) |

Gaps found after first implementation and closed: see Progress (independent review, 9 findings).

## Findings for the coordinator

- check-history `status-date` rule makes a same-day OPEN→DONE flip impossible (the only clock date
  already appears in the row). D-FUND01.1-2 is verified and annotated but still reads OPEN; flip it
  at the next boundary (or fix the validator). Reproduced: staged flip → `row-annotate [status-date]`.
- Canonical `document_tenant_isolation` denies NULL-tenant documents to every NOBYPASSRLS role,
  owner included (tested). The J1 "dedicated shared writer role" therefore has no path yet; owner
  FUND03/OPS02.
- F-001 stays as canonical: PUBLIC USAGE on J1 types is the only non-owner privilege; FUND03
  (privilege isolation) owns any REVOKE. No SQL was added.

## Evidence log

- Bytes: packaged tail `shasum -a 256` = `6d8c5bc5…70fd` = packet `P01_schema-1214-1853.sql` = `tail -n +1214` of the original; 640 lines, 86744 bytes, 394 statements. Base (FUND01.1, untouched) + tail = 174118 bytes, SHA-256 `45f3d52fb513fc7bd0f1f3c7d5fe11a70f6b77d49db6f2d6a77a78445158793f` = original; split = 645 statements; sequence digest `e7a101a9…93a8`.
- Server: "PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) on x86_64-pc-linux-gnu" in `postgis/postgis:18-3.6@sha256:4a43e3c3…89c4` (linux/amd64 under emulation).
- Installation evidence (shared `j1_db`, committed): `definition_sha256` `392325cde62388d47ed41f9e542b37a07929def432f7821f069b013cdc256b3f` (3713 definition keys: 1258 constraints, 1076 privilege entries, 732 columns, 274 catalog rows, 163 indexes, 86 RLS flags, 76 triggers, 25 policies, 20 functions, 2 domains, 1 view), identical across fresh databases with different role names; `later_guards_missing_after_base` = all 13 FUND01.1 LATER_GUARDS, after tail = (); interface diff base→integrated: 283 added keys, changed = `column:j1_contract.invoice.provider_charge_id`, removed = its NOT NULL constraint (canonical tail `DROP NOT NULL`); base binding = `assembly_binding()`; verify report problems = ().
- Non-owner privileges after install: only PUBLIC USAGE on the created types (178 entries; F-001 posture), unusable without schema USAGE.
- `make lint` → ruff check clean, ruff format clean, mypy strict "no issues found in 11 source files".
- `make test` (Docker harness) → 215 passed (FUND01.1 96 + harness 4 + FUND01.2 115); `docker ps --filter label=enargeia-test=1` empty afterwards.
- CI-equivalent path: manual container + `ENARGEIA_TEST_PG_DSN` → 215 passed; afterwards 0 extra databases and 0 `j1_*`/`fund01*` roles remained.
- Validator: same-day DEFERRALS flip reproduced as `row-annotate [status-date]` with `check-build-memory.sh . --staged` (then unstaged; row annotated instead).
- Live verification (5.3): ticket `Live stage: offline-only`; the runtime surface is the isolated database, driven above (install, dry run, refusals, failure rollback, concurrency, tamper detection, guard behaviour). No deployed/runtime environment exists or is authorized → D-FUND01.2-1.

## Evidence report

The PR body `docs/build/pr/FUND01.2.md` is this report. Per AC: AC1, AC2, AC3, AC-DISABLED MET at
engineered + fixture-verified (isolated PostgreSQL 18.6; hosted CI service); AC-LAYERS
MET-ENGINEERED (D-FUND01.2-1, HUMAN-H101); universal AC met with CI as recorded in `ci:` above.
Gap analysis closed 9 independent-review findings (see Progress). Not run: any deployed, staging or
production environment (not authorized), and a non-18 server (version refusal tested offline).
Deviations: none; no canonical SQL changed or added. Coordinator-directed: F-002 applied (ADR-004);
F-001 owner FUND03.
