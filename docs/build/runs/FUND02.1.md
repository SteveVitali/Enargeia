# Run ledger — FUND02.1 Additive platform and engine storage schema

- **Spec:** `docs/tickets/107_FUND02.1__additive-platform-and-engine-storage-schema.md`
- **Base:** `stevenvitali/enargeia-v09-fund01.2` @ `f9137cfc321dea985f5985a19e00e6b75a869ccb`
- **Branch:** `stevenvitali/enargeia-v09-fund02.1`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (SETUP commit `e981ec57d487a2c41d416672483b5a4df15b1233`)
- **Started:** 2026-11-16T19:13:38Z
- **Closed:** 2026-11-16T20:16:41Z
- **ci:** pass #5@bc59cbe (check 43947467338) · stack: #4 #3 pass — ci-boundary.sh --pr 5 --stack on the code head; record docs/build/logs/ci-FUND02.1-code.json (gitignored)

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01).
- The later-activation and commercial skeleton rows (D-LIVE.1-1, D-READ.1-1, D-PUB.1-1, D-GROW.1-1,
  D-READ.1-2, D-RUNTIME.1-1, D-MARKET.2-1) are not unblocked by this ticket.
- D-FUND01.1-1 and D-FUND01.2-1 (kind P, HUMAN-H101) stay OPEN, because H101 is still PENDING.
- D-FUND01.1-2 is verified but stays OPEN. `date -u +%F` at closeout is still 2026-11-16, its opening
  date, so the check-history status-date rule blocks the flip (F-005).
- Opened D-FUND02.1-1 (kind P, HUMAN-H101) and D-FUND02.1-2 (kind D, canonical defect, operator).

## Requirements

This ticket owns no requirement ids: it is "Contributor only", and `requirements-owner.json` has no
nodes. Deliverable R1: the complete exact ordered platform overlay, then the D201 schema
installation and rollback. It makes no runtime grants and activates no source. The original J1
authority and its type/PK/FK/RLS/check subjects are preserved. No handler, codec or registry is
activated.

## Acceptance criteria

| AC | Requirement | Layer |
|---|---|---|
| AC1 | Apply both exact artifacts after FUND01.2, once. Validate PG/PostGIS/roles, dependency order, typed constraints, rollback and the absence of implicit grants. | engineered + fixture-verified |
| AC2 | New tables are inaccessible to unsupported runtime writers. No install result supplies admission, current-control readiness or deployment qualification. | engineered + fixture-verified |
| AC-DISABLED | Only isolated test/library/migration entrypoints exist. | fixture-verified |
| AC-LAYERS | Actual layers are preserved, and owed evidence is recorded with owner, trigger, claim and compensating control. | — |
| Universal phase-gate AC | — | — |

## Plan

- `engine/foundation/fund02_1/`:
  - `sql/` holds byte-exact copies of `platform_overlay.sql` and `D201-schema.sql`;
  - `artifacts.py` holds the identities, pinned statement-sequence digests, the one bound
    deferred-body check, the PostGIS constants and the D201 handle registration row;
  - `definition.py` holds the exact `J1_DELTA` and the storage definition digest;
  - `installer.py` holds `install`, `dry_run`, preflight, verification and evidence.
- Reuse FUND01.2 (`verify_installation` as the J1 prerequisite, `MIGRATION_LOCK_KEY`,
  `installed_definition` with a new `schemas` keyword, `definition_digest`, `non_owner_privileges`,
  `declared_function_bodies`) and FUND01.1 (`split_statements`, inventories, later guards). No second
  J1 installer is created.
- Shared fixtures `storage_db` / `storage_factory`; ADR-005 (decisions) and ADR-006 (review
  hardening).

## Test matrix

| AC | Tests |
|---|---|
| AC1 bytes/order | test_artifacts: bytes equal the accepted source and the packet, recipe digests, statements cover every byte, sequence pin, changed/truncated/empty/reordered/missing refusals, deferred body bound to its statement, registration derived from D201-contracts.json |
| AC1 install/rollback/once | test_install_pg: verifies completely; declared objects; exact J1 delta and restore digest; dry run then reapply; second install refused; partial install refused; failed overlay/D201 statement and failed registration roll back everything (including the re-added g2 check); changed bytes refused before SQL |
| AC1 PG/PostGIS/roles | test_preflight_offline (each incompatibility); test_install_pg: J1 required, PostGIS required / outside public refused, SUPERUSER/BYPASSRLS refused, non-owner refused, owner with INHERIT/SET members refused (ADMIN-only allowed), default ACL refused, stray schema/table/function/extension/operator/collation/text-search refused, singleton lock, concurrent installers |
| AC1 typed constraints | test_schema_pg: domains/checks, temporal invariants, geometry SRID 4326 + transform, FK negatives, D201 triggers, schema_catalog owner set, V2 handle CHECK, inherited immutability, deferred page-token guard fails closed |
| AC2 | test_schema_pg: probe and PUBLIC hold no table/schema/function privilege; probe statements refused; shared FORCE-RLS tables closed to the owner; tenant WITH CHECK and visibility isolation; install writes no admission/control/runtime record; test_install_pg drift: grants, owner membership/BYPASSRLS |
| verification drift | test_install_pg `test_verification_detects_drift` (grants, schema USAGE, dropped/disabled triggers incl. internal RI, replaced body, dropped constraint, NO FORCE RLS, J1 policy, J1 delta constraint, owner membership/BYPASSRLS, rules, collation, reloptions, replica identity, statistics, storage, compression, statistics target, column comment); deferred body that compiles is reported; unreadable role gets no verdict |
| evidence | test_install_pg: evidence binds artifacts/prerequisites; rehearsal, foreign digests, artifacts, PG major, PostGIS minor and lock key rejected; malformed rejected; changed bytes invalidate |
| AC-DISABLED | test_artifacts `test_only_library_and_migration_entrypoints_are_published` |

## Progress

- 2026-11-16T19:13:38Z: Phase 0 reads complete (AGENTS, SETUP, worker-context, full DEFERRALS,
  manifest global sections, LEDGER head, ticket, full packet, FUND01.1/FUND01.2 code).
- Trial execution against a throwaway PG 18.6 / PostGIS 3.6.4 established four facts:
  - every statement executes except overlay statement 59, `check_page_tokens`, a PL/pgSQL syntax
    error, plus its dependent trigger;
  - PostGIS 3.6.4 is untrusted (superuser-only);
  - D201 alters three g2_contract constraints;
  - the D201 comment assigns a schema_catalog registration to the installer.
- Implementation and tests were green locally (321 passed). The code was committed at e4de797 and an
  independent review was dispatched to a fresh subagent (Claude Opus 5.5, effort high). The reviewer
  was given the ticket, packet, prior code and diff, not this ledger.
- Review: 0 blockers, 2 majors, 10 minors/nits.
  - **Major 1:** owner role attributes and membership were unverified, while engine_p2 has no RLS.
    Fix: preflight refuses an owner with members, and verify requires a NOSUPERUSER NOBYPASSRLS
    memberless owner.
  - **Major 2:** ADR-005 states as decided two things that are pending the operator. Fix: ADR-006
    marks them pending, since ADR-005 is immutable once committed.
  - **Minors:**
    - rules, collations, storage, reloptions, persistence, replica identity and statistics went
      unverified; now an undeclared-property check;
    - the stray-object scan missed operators, collations, casts, conversions, opclasses/opfamilies,
      text-search objects and statistics; now scanned, and ADR-005's "built-ins win" wording is
      corrected in ADR-006;
    - closeout records were not yet written; done here;
    - circular and incomplete evidence checks; now the measured J1 digest plus PG major, PostGIS
      minor and lock key;
    - the fail-closed test could pass for the wrong reason; it now asserts the error context;
    - the concurrency test was too weak; it now asserts the refusal reason and the final state;
    - there was no PG test for changed bytes before SQL; added;
    - dry_run's post-check ran without the lock; it now takes the lock;
    - misleading docs; corrected;
    - data-author additions unhandled; recorded below as consumer/FUND02-owned.
- a050bd8: fixes, then a recheck by the same reviewer: 10/12 fixed, nothing regressed, 340 passed.
  New findings:
  - **N1 (minor):** ADMIN-only membership (PostgreSQL 16+ CREATEROLE creator) was refused. Now only
    INHERIT/SET memberships count, with a test.
  - **N2 (nit):** compression and statistics-target drift were missed; now checked.
  - **N3 (nit):** ADR-006 Consequences wrongly says column comments are unverified. A column comment
    breaks the storage digest (tested), and this note is the correction, since ADR-006 cannot be
    edited.

  These were fixed at bc59cbe.

## Gap table

Rebuilt after re-reading the full ticket (implement-spec 4.1). Layers per BM-STATUS-01.

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| R1 exact ordered overlay then D201, after J1, once | engineered | engineered + fixture-verified | met | byte/sequence pins; `_install_in_transaction` order; preflight foreign-object refusal; second/partial install tests |
| R1 rollback | engineered | fixture-verified | met (transactional reading per ADR-003; operator confirmation pending) | dry run then reapply; failure rollback incl. after the g2 ALTERs; registration failure rollback |
| R1 no runtime grants or source activation | engineered | fixture-verified | met | privilege tests; runtime-grant-during-install rollback; install writes no admission/control/runtime record |
| R1 preserve J1 authority and type/PK/FK/RLS/check subjects | engineered | fixture-verified | met | `J1_DELTA` + restore to FUND01.2's pinned digest; owner-check/V2-CHECK/immutability tests |
| R1 no handler/codec/registry activation | engineered | engineered | met | no such code; the catalog row is the D201-assigned installer registration (ADR-005) |
| AC1 | engineered + fixture-verified | engineered + fixture-verified (PG 18.6 / PostGIS 3.6.4 container; hosted CI service) | met, with the surfaced canonical defect D-FUND02.1-2 | test matrix above |
| AC2 | engineered + fixture-verified | engineered + fixture-verified | met | test matrix above; engine_p2 has no RLS, so isolation is privilege-only until FUND03 (finding) |
| AC-DISABLED | fixture-verified | fixture-verified | met | entrypoint test; no grants |
| AC-LAYERS | actual layers at their gates | engineered + fixture-verified | met-engineered (D-FUND02.1-1) | no owned requirement ids; runtime/deployment/independent verification withheld under HUMAN-H101 |
| Test obligations (FK/type/tenant/privilege negatives, rollback/reapply, unchanged inherited semantics) | fixture | fixture-verified | met | test_schema_pg, test_install_pg |
| Packet `data_author_exact_additions` (AcceptedAssertionEnvelope, digest_vectors 0-4, D201§4.2/§4.6, D202§7.5) | — | not implemented here | owned by consumers | their `ownership_limit` assigns writers to D201/D202 consumers, and digest subjects/codecs belong to FUND02 (ticket 108). FUND02.1 installs the storage only. |
| Universal phase-gate AC | agentic | see Evidence report | met (CI recorded at closeout) | ADR-005/006, D-rows, ledger/index in closeout; pins are frozen canonical artifacts (SHA, sequence, definition digests), not living records |
| Operating clauses (clock, CI read, layers, no pins, append-only, gate words, harness header) | agentic | agentic | met | dates from `date -u`; harness header; DEFERRALS appended; new ADRs only |

## Findings for the coordinator

- **F-new-1, canonical defect (operator decision).** `platform_contract.check_page_tokens()`
  (overlay statement 59, line 535; also `docs/design/platform_v0_4/storage/platform_overlay.sql`)
  cannot compile on PostgreSQL 18: there is an unparenthesized `CASE … THEN … END` inside a PL/pgSQL
  `IF` condition.
  - **As installed:** the bytes are exact, with body checking off for that statement only. The
    trigger refuses every `page_result` insert (fail closed).
  - **Proposed correction:** parenthesize the `CASE`. The reviewer confirmed it compiles and then
    reaches the intended mismatch error.
  - **Home:** D-FUND02.1-2. Owner: operator via spec amendment. Trigger: before the first ticket
    writes `page_result`, at the latest REC.2.
- **F-new-2: `engine_p2` has no RLS.** Tenant-carrying tables such as `query_session` and
  `engine_delivery` are isolated only by privileges. Shared `platform_contract` tables are FORCE RLS
  with no policy, so no writer path exists, which is the same pattern as F-003. Owner: FUND03 (runtime
  roles / privilege isolation).
- **F-new-3: deployment order.** The order is J1, then an administrator runs
  `CREATE EXTENSION postgis` (schema `public`, 3.6.x), then the storage migration. PostGIS is
  untrusted, and the FUND01.2 installer refuses it beforehand (F-004). Owner: OPS04. ADMIN-only owner
  membership is accepted, but INHERIT/SET members are refused.
- **F-001 analogue.** The new domains and row types keep PostgreSQL's default PUBLIC USAGE. That is
  unusable without schema USAGE. Owner: FUND03, together with F-001.
- **Consumer note.** On a storage database, FUND01.2's `require_complete_installation` fails by
  design. Consumers must call `fund02_1.require_complete_installation` (AGENTS.md).
- **Unverified drift classes:** access method, tablespace, and `pg_proc` attributes that
  `pg_get_functiondef` does not show. ADR-006's claim about column comments is wrong: they are
  verified.

## Evidence log

- **Bytes.** Packaged `platform_overlay.sql` is 84755 bytes, 1123 lines, 313 statements, SHA-256
  `6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1`, sequence `97a70b25…cb16`.
  Packaged `d201_schema.sql` is 64866 bytes, 924 lines, 109 statements, SHA-256
  `ea84e76ea175ddc53e25d174cc268f421e5ae125ed898844ab86360a019bc480`, sequence `45c48816…ead1`.
  `cmp` with the accepted sources and the packet copies shows them equal.
- **Server.** PostgreSQL 18.6 with PostGIS 3.6.4 (`pg_available_extension_versions`:
  trusted=f, superuser=t) in `postgis/postgis:18-3.6@sha256:4a43e3c3…89c4`.
- **J1 delta (exactly five keys).**
  - `schema_catalog_semantic_owner_check` changes: `D201` is added.
  - `native_occurrence_source_record_id_storage_id_key` is added: a UNIQUE constraint and its index.
  - `validated_record_check5` is added: the V2 handle CHECK.
  - `catalog_row:g2_contract:D201.SourceRecordHandleV2` is added.
  - Reverting the five keys gives `392325cd…6b3f`, which is FUND01.2's pinned digest.
- **Storage definition.** Digest `56d6d7bcba67778d40a9c1b74dd0e0a3a3f479ce736e1f8587e5669bd8d8c260`
  over 4504 keys. Every PL/pgSQL body compiles except the declared `check_page_tokens()`.
- **`make lint`** is clean: ruff check, ruff format, mypy strict.
- **`make test`:** 321 passed at e4de797, 340 at a050bd8 and 344 at bc59cbe (the pushed code
  head).
- **Validators** (check-build-memory tree + range history) and the CI line are in the PHASE LOG
  `done` entry.
- **Live verification (5.3).** The ticket's live stage is offline-only. The runtime surface exercised
  is the isolated database: install, dry run, refusals, rollback, concurrency, drift, guard
  behaviour. No deployed environment exists or is authorized, so this is D-FUND02.1-1.

## Context (estimates)

- **Worker (this run):** peak about 200k tokens, an estimate, over the 89.6k target and the 128k
  "well below" line.
  - The drivers were the full packet bodies (~38k), the FUND01.1/FUND01.2 code reads, the test
    outputs and two review hand-backs.
  - The 153.6k outer line was likely exceeded too.
- **Reviewer:** about 120k tokens (first pass) and about 150k (recheck), per its own estimates.

## Evidence report

The PR body `docs/build/pr/FUND02.1.md` is this report.
- **AC1, AC2 and AC-DISABLED: MET** at engineered + fixture-verified.
  - AC1 carries the surfaced canonical defect D-FUND02.1-2.
- **AC-LAYERS: MET-ENGINEERED** (D-FUND02.1-1, HUMAN-H101).
- **Not run:** any deployed, staging or production environment (not authorized); a non-18 server or
  another PostGIS minor (refusals tested offline / with PostGIS outside `public`).
- **Deviations:** none to the canonical bytes. One statement executes with `check_function_bodies`
  off, and the operator's confirmation of that is pending (ADR-005/006).
