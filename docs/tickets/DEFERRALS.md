<!--
  Template: docs/tickets/DEFERRALS.md (BM-DEFER-01). Seeded by build-memory init; rows
  appended by implement-spec (and closed by later runs). Append-only companion — NOT a
  chain ticket, never overwritten or deleted. The rules below are stated verbatim (rule 5
  since build-memory 0.3.0; an existing file adopts it by appending it).
-->
# Deferred obligations ledger

> **Maintained companion — NOT a generated ticket.** Committed and hand-maintained; preserved
> across any ticket regeneration; never overwritten or deleted. It has no `NN_` sequence prefix
> so it is not mistaken for a chain ticket.

The rules:
1. **Every run, first:** read this file. If the ticket you are about to implement — or a
   prerequisite it depends on — unblocks any `OPEN` row, **closing that row is part of your
   run**: verify it for real, then flip it to `DONE` with the `date -u +%F` date and evidence.
2. **Never delete a row.** Flip `OPEN` → `DONE` (verified) or `WONTFIX` (with a reason).
   History stays.
3. **When you defer something new,** append a row here in the same run that defers it. A
   deferral that is not in this file did not happen.
4. **Gates refuse to pass** while any `OPEN` row scoped to that phase remains. Treat an open
   row as gate-blocking.
5. **Human work is scheduled, not deferred by default.** A `P` (human-prerequisite) row, or any
   row whose `unblocked by` names a person, carries:
   - `owner: <who>` and `trigger: <date -u +%F | ticket id>` in `unblocked by`;
   - `withholds: <claim>` in `why deferred`.
   The same obligation deferred a second time (an appended `DEFERRED-AGAIN <date -u +%F>` note)
   stops the chain for the operator's explicit choice: keep with a plan (a new trigger), amend
   the spec, or waive by ADR. (`H` is a handoff seam, not human work.)

Status values: `OPEN` (owed) · `PARTIAL` · `DONE` (verified — add `date -u +%F` + evidence) ·
`WONTFIX` (add reason) · `ACCEPTED-SKELETON` (intentionally minimal for now; revisit at the
named ticket). Optional `kind`: V (verification) | F (functionality) | D (deviation) |
H (handoff seam) | P (human prerequisite) | X (other).

Pre-existing normalized debt is tracked in `docs/build/BACKLOG.csv`; a row here cites its
`BL-` id where one exists (no duplication).

| id | item | why deferred | unblocked by | how to verify | proxy now | status |
|---|---|---|---|---|---|---|

## Prospective activation landings

| id | item | why deferred | unblocked by | how to verify | proxy now | status |
|---|---|---|---|---|---|---|
| D-LIVE.1-1 | LIVE.1: Authorized finite study activation | Kind P; phase later-activation; withholds: actual live/public/human evidence and dependent claims; Actual environment/actors/permissions/exposure and mutation scripts cannot be derived yet. | owner: actual action owner with implementation coordinator; trigger: GATE-G2 | Exact current authority, actor, environment and required original evidence; scoped contract and readout | Admission-disabled synthetic fixtures only | ACCEPTED-SKELETON 2026-11-12; planning placeholder, no gate passed |
| D-READ.1-1 | READ.1: Actual source human economic and renewal readouts | Kind P; phase later-activation; withholds: actual live/public/human evidence and dependent claims; Readout scope and observed T0/maturity/evidence must exist; no fabricated success. | owner: actual action owner with implementation coordinator; trigger: actual authorized LIVE.1 checkpoint/maturity; READ.1 readout precedes earned GATE-G3 | Exact current authority, actor, environment and required original evidence; scoped contract and readout | Admission-disabled synthetic fixtures only | ACCEPTED-SKELETON 2026-11-12; planning placeholder, no gate passed |
| D-PUB.1-1 | PUB.1: Authorized exact public artifact release | Kind P; phase later-activation; withholds: actual live/public/human evidence and dependent claims; Exact destination/artifact/owner and scripted mutation/prestate/rollback remain unestablished. | owner: actual action owner with implementation coordinator; trigger: GATE-G4 | Exact current authority, actor, environment and required original evidence; scoped contract and readout | Admission-disabled synthetic fixtures only | ACCEPTED-SKELETON 2026-11-12; planning placeholder, no gate passed |
| D-GROW.1-1 | GROW.1: Activated native addition and separate reuse proof | Kind P; phase later-activation; withholds: actual live/public/human evidence and dependent claims; Exact addition/foreign wire/migration/native evidence/conditions are unknown, not design defaults. | owner: actual action owner with implementation coordinator; trigger: HUMAN-H5/H2 exact native addition readiness and action authorization; GATE-G6 achieved proof follows | Exact current authority, actor, environment and required original evidence; scoped contract and readout | Admission-disabled synthetic fixtures only | ACCEPTED-SKELETON 2026-11-12; planning placeholder, no gate passed |
| D-READ.1-2 | D-LAUNCH prospective promotion | Kind P; phase launch; withholds: general availability and validated commercial claim | owner: founder with I4/I3/G6; trigger: GATE-G5 | Actual required mature evidence and prospectively adopted conditions | Bounded experiment only if separately authorized | ACCEPTED-SKELETON 2026-11-12; no launch criterion invented |

| D-RUNTIME.1-1 | RUNTIME.1 isolated runtime safety proof | Kind P; phase later-activation; withholds: actual deployed/provider/recovery safety; exact environment/script/authority unknown | owner: implementation coordinator and actual environment/action owner; trigger: HUMAN-H1/H2 and separate exact runtime/mutation authorization before GATE-G2 | Reviewed scoped script/prestate/rollback/containment and actual roles/transport/recovery evidence for exposed subset | Local fixtures only | ACCEPTED-SKELETON 2026-11-12; no authority or gate passed |

## 2026-11-16T08:47:20Z — v0.9 successor routing; no waiver or achieved proof

- D-LIVE.1-1 → LIVE.2 at GATE-G104. Full original duty/status preserved; no source right or evidence transferred.
- D-READ.1-1 → READ.2 accountable; MARKET.2 contributes all original commercial/payment/renewal legs at activation; do not close the full old obligation at a first-source readout. Full original duty/status preserved; no source right or evidence transferred.
- D-PUB.1-1 → PUB.2 at GATE-G108. Full original duty/status preserved; no source right or evidence transferred.
- D-GROW.1-1 → NATIVE.2 accountable; TRANSFER.2 untouched/reuse contributor at GATE-G106/107. Full original duty/status preserved; no source right or evidence transferred.
- D-READ.1-2 → GATE-G110 earned launch. Full original duty/status preserved; no source right or evidence transferred.
- D-RUNTIME.1-1 → RUNTIME.2 at GATE-G101. Full original duty/status preserved; no source right or evidence transferred.

| id | item | why deferred | unblocked by | how to verify | proxy now | status |
|---|---|---|---|---|---|---|
| D-MARKET.2-1 | Future commercial activation with original offer/customer/payment/renewal legs | Kind P; phase later-commercial; withholds: commercial/launch/scale claims; exact people, rights, action and observation envelope unknown | owner: founder and actual commercial/evidence owner; trigger: GATE-G109 | Reviewed scoped MARKET.2 contract, current authority and full original actual evidence; earned G110/G111 separate | Synthetic engine proof only | ACCEPTED-SKELETON 2026-11-16; no act or gate passed |
| D-FUND01.1-1 | FUND01.1 denied base: runtime and independent verification | Kind P; HUMAN-H101 pending; withholds: actual runtime/composed evidence and independent verification. Only disposable-container results exist (postgis/postgis:18-3.6 index digest 4a43e3c3…, PostgreSQL 18.6) plus hosted CI; no appointed verifier, actual roles/grants, restore or deployment environment | owner: founder/build coordinator with actual environment owner; trigger: HUMAN-H101 readout, then OPS04/PROOF04 (return-pass home) | Appointed independent verifier re-runs the base (and FUND01.2 integrated) structural, tenant-RLS, grant and immutability negatives in the H101-approved runtime with actual role/grant/restore probes; readout recorded | Fixture-verified PG18 tests (tests/engine/foundation/fund01_1); base grants no schema/relation/function privilege to PUBLIC or any non-owner role (only PostgreSQL's default PUBLIC USAGE on types remains, unreachable without schema USAGE); no deployment-qualified dependency lock is claimed (ADR-001) | OPEN 2026-11-16 |
| D-FUND01.1-2 | FUND01.2 consumes the exact base and closes its declared later guards | Kind H; handoff seam; withholds: integrated-installation and installation-complete claims. The base alone is incomplete by design: LATER_GUARDS absent and refuse_incomplete_installation fails closed | FUND01.2 (ticket 106) | FUND01.2 builds lines 1-1853 from load_base() plus the tail, matches full SHA 45f3d52f…, stores assembly_binding() in its evidence, and after its integrated install missing_later_guards(conn) == () and catalog_objects equals declared_objects of all statements | Base-only PG18 tests; fail-closed probe; no installer, marker or grant in FUND01.1 | OPEN 2026-11-16; verified by FUND01.2 (2026-11-16T18:27:34Z, fixture layer, PostgreSQL 18.6), ready to flip to DONE: `assemble()` builds lines 1-1853 from `load_base()` + the packaged tail and checks full SHA 45f3d52f…793f and the pinned 645-statement order; `InstallationEvidence.manifest.base_binding` is `assembly_binding()` (re-verified by `verify_installation_evidence`); after `install()` `missing_later_guards(conn) == ()`, `refuse_incomplete_installation` passes and `catalog_objects == declared_objects(all statements)` (tests/engine/foundation/fund01_2/test_install_pg.py, test_manifest.py; runs/FUND01.2.md#evidence). The DONE flip is left to the next boundary: check-history rejects a same-day OPEN→DONE flip as undated (status-date), so it cannot be flipped on its opening date without a validator violation |
| D-FUND01.2-1 | FUND01.2 integrated J1 installation: runtime, deployment and independent verification | Kind P; HUMAN-H101 pending; withholds: actual runtime/composed evidence and independent verification. Only disposable-container results exist (postgis/postgis:18-3.6 index digest 4a43e3c3…, PostgreSQL 18.6) plus hosted CI: `install`/`dry_run`/`verify_installation` were run by agents in throwaway databases; no appointed verifier, actual migration/runtime roles and grants, release manifest, backup/restore or deployment environment exists (G5 §4 preflight/expand/switch steps) | owner: founder/build coordinator with actual environment owner; trigger: HUMAN-H101 readout, then OPS04/PROOF04 (return-pass home) | Appointed independent verifier runs `install` (or the H101-approved release migration that reuses it) in the H101-approved runtime under the actual migration role, re-runs `require_complete_installation` and the tenant-RLS/typed-guard/immutability/refund/grant negatives with actual role/grant/restore probes, and records the readout; deployment qualification stays OPS04's | Fixture-verified PG18 tests (tests/engine/foundation/fund01_2); installer refuses superuser/BYPASSRLS/non-empty/default-ACL/non-UTF8/non-18 targets and grants nothing; ADR-003 | OPEN 2026-11-16 |
| D-FUND02.1-1 | FUND02.1 storage-schema installation: runtime, deployment and independent verification | Kind P; HUMAN-H101 pending; withholds: actual runtime/composed evidence, PostGIS provisioning by an actual administrator and independent verification. Only disposable-container results exist (postgis/postgis:18-3.6 index digest 4a43e3c3…, PostgreSQL 18.6, PostGIS 3.6.4) plus hosted CI: `install`/`dry_run`/`verify_installation` were run by agents in throwaway databases; no appointed verifier, actual migration/runtime roles and grants, managed-database extension policy, backup/restore or deployment environment exists | owner: founder/build coordinator with actual environment owner; trigger: HUMAN-H101 readout, then OPS04/PROOF04 (return-pass home) | Appointed independent verifier has the H101-approved administrator create PostGIS, runs `fund02_1.install` (or the approved release migration reusing it) under the actual migration role after the J1 installation, re-runs `require_complete_installation` and the privilege/RLS/type/FK/rollback negatives with actual role/grant/restore probes, and records the readout; deployment qualification and the extension policy (F-004) stay OPS04's | Fixture-verified PG18 + PostGIS 3.6 tests (tests/engine/foundation/fund02_1); installer refuses superuser/BYPASSRLS/non-J1-owner/default-ACL/non-exact-J1/missing-or-unsupported-PostGIS/foreign-object targets and grants nothing; ADR-005 | OPEN 2026-11-16 |
| D-FUND02.1-2 | Canonical defect: platform overlay `platform_contract.check_page_tokens()` does not compile on PostgreSQL 18 | Kind D; deviation surfaced, not decided by the worker; withholds: every `platform_contract.page_result` write and any claim that all overlay guards are executable. Overlay statement 59 (line 535) puts an unparenthesized `CASE ... THEN ... END` inside a PL/pgSQL `IF` condition; the exact bytes are installed with body checking off for that one statement, so the `page_tokens` trigger rejects every insert (fail closed) | owner: operator (founder) with the build coordinator, via a canonical spec amendment; trigger: before the first ticket that writes `platform_contract.page_result`, at the latest REC.2 | Operator approves or rejects a canonical correction (e.g. parenthesize the `CASE`) with version/delta; then the packaged overlay bytes and pins are updated, `DEFERRED_BODY_CHECKS` emptied, the storage digest re-pinned, and matching/mismatching page-token inserts tested | `test_the_deferred_page_token_guard_fails_closed`; verification compiles every other body and fails if this one compiles without the record changing; ADR-005 | OPEN 2026-11-16 |
