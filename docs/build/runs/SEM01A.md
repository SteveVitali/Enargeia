# SEM01A — C201 packet intake, selective receipts and evidence needs

Spec: docs/tickets/131_SEM01A__c201-packet-intake-selective-receipts-and-evidence-needs.md (incl. the 2026-12-24T09:57:53Z coordinator dispatch note)
Base: ca8f439d (the coordinator's SEM01A dispatch on the DISC03C tip 956b1fa1)
Branch: sem01a-work (worktree /Users/stevenvitali/Enargeia-wt/sem01a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized mid-run (the trace counts 2 compactions); the obligations carried forward in full)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T09:57:53Z (dispatch)
Closed: see the PHASE LOG done entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem01a.md, worker-common.md), the ticket in
full with its dispatch note, the packet companions (contract.factored.json decoded in full; its 109
selections for C201 `SemanticPacket`/`ConsumerReceipt`/`EvidenceNeed`/`NativeAcceptedBatchRef`, C202
`C201Packet`/`SemanticEvidenceView`, F1 `UseEvaluation`, E201 C201-UI14 and SEM-C01 wires and
capabilities), the LEDGER head through OPEN FINDINGS and the last PHASE LOG entries, manifest rows
129-132, ADR-133/139/150/170/172, architecture.md and conventions.md (relevant sections), and every
DEFERRALS row and note naming SEM01A, NativeBatchReady, the C201 packet, receipts, EvidenceNeed,
C201-UI14 or SEM-C01 (D-DISC03C-3, -11, -12, -14, D-DATA02B-3, D-DISC04-1..9, D-OPS03-10).
Rule slips: DEFERRALS rows outside those were read by grep and headings, not in full; ACTIVE_WORK.md,
EXECUTION_PROTOCOL §2 and the manifest's global rules section were not re-read in full.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-DISC-0011 | MET-ENGINEERED / fixture-verified (C201 packets consumed into receipts that never claim activation; selective receipts; C201-UI14 over the shared protocol); staging and live legs D-SEM01A-4 |
| REQ-P2-SEM-0001 | MET-ENGINEERED / fixture-verified (task-scoped C202 evidence views over exactly one accepted packet; evidence needs as proposals with no fetch; SEM-C01 over the shared protocol); staging and live legs D-SEM01A-4 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_evidence_views.py (parent ref, kind, version and fingerprint equal the recorded packet's; SEAM-FINGERPRINT-MISMATCH refused before authoring; selection receipt names exactly the consumed refs; `unassessed` denominator, no sample count; validation re-checks the parent and receipt; no authority upgrade: a withdrawn use blocks); test_packet_consumption.py (receipt never activation; exact refs; duplicates name the first receipt) |
| AC2 | fixture-verified | test_packet_consumption.py (a metadata-only packet naming a batch is rejected; a metadata packet has no batch), test_evidence_views.py (needs proposed, bounded, `auto_fetch_authority` false, handed to the inbox before recording; unavailable inbox refuses), test_no_fetch_boundary.py (no fetching package is importable from the library) |
| AC-UI | met-engineered at direct HTTP; staging and mounted-browser legs D-SEM01A-4 | test_semantic_intake_routes.py (binding of the 10 routes, typed 503, list/item/history/receipts, redeliver and validate with If-Match and exact target, assemble, 400/403/404/409/412/422, use-not-current omission and 403, tenantless 403, lost answer); the panel mounts in the meaning module (budget test passes); no browser spec drives it |
| AC-AUTH | engineered | test_materialized_closure.py decodes the pinned packet and follows every `$ref` of the interpreted roots through the current design bytes: every definition reached is a packet selection with exactly its current body; source SHA-256 pins hold. Stop condition not triggered (0 missing) |
| universal | locally-green | commands below; ci pending |

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 380 files |
| `pytest tests/engine/execution tests/architecture tests/engine/native_acceptance tests/engine/semantic_intake tests/engine/workbench` | 2352 passed, 0 skipped (21 min; PostgreSQL throwaway container) |
| `npm run test:unit` | 246 passed |
| Playwright layout-accessibility, common-inspection | 22 passed; bundle 1,489 + 150,150 + 1,955 = 153,594 of 153,600 |
| Playwright refresh-acquisition, document-extraction, native-acceptance (the refactored panels) | 9 passed |
| build-memory validator (pin ca89962), tree and history `--range 956b1fa1..HEAD` | tree 0 violations (19 warnings, pre-existing); `--staged` closeout 0 violations; range result in the PHASE LOG worker hand-back |

## Mutants (isolated scratch copy /private/tmp/claude-501/s/634250339942/scratchpad/m-sem01a/src, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/m-sem01a/src/engine/__init__.py; runner m-sem01a/run.py, log mutants.log)

23 of 23 killed. D-DISC03C-14: B2 (stage re-check under the lock removed) killed by
test_concurrent_staging.py; B9 (batch dropped from the seed id) by test_handoff_pg.py; B3 (`<=` → `<` at
the capture boundary) by test_interpretation_order_pg.py. Semantic intake: S1 view fingerprint/kind/
version check, S2 metadata packet naming a batch, S3 batch locator, S4 stream version, S5 coverage, S6
batch identity, S7 admission tenant, S8 act per kind, S9 purpose, S10 all-zero digest placeholder, S11
incompatible continuity, S12 identity reuse, S13 rejected is final, S14 assemble only accepted, S15
assemble use current, S16 validate use current, S17 `max_bytes`, S18 exact command target, S19 list
omission of use-not-current, S20 closed packet schema. The closure test fails when a selection is
dropped or its body summarized (checked in-process, engine.__file__ the worktree's).

## Fixes and changes outside the new packages

- `tests/support/semantic_intake.py` imports siblings relatively (mypy saw `support.*` and
  `tests.support.*` twice otherwise).
- The acquisition, extraction and native acceptance wrapper panels became `RecordPanel` configurations
  (`*-records.ts`); behaviour unchanged (their browser specs pass). The pure renames were staged into
  c3a29944 with the old contents, so that one intermediate commit does not build the frontend; 330e5747
  and later do.
- The batch's `contract_ref` is an F2 `VersionRef` (`{id, version}`); the consumer compares the packet's
  stream version exactly (found by the PG test over real accepted rows).

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM01A-1 |
| Production `References` resolver | D-SEM01A-2 |
| Admission evidence inbox | D-SEM01A-3 |
| AC-UI staging and browser legs | D-SEM01A-4 |
| Readings to confirm | D-SEM01A-5 |
| Dedicated forms, load on selection (6 bytes of budget left) | D-SEM01A-6 |
| Delivery caller (outbox consumer) | D-SEM01A-7, D-DISC03C-3 |
| Producer packet builder and batch fingerprint | D-DISC03C-11 PARTIAL |
| Kernel outbox lease/retry/completion protocol absent | reported, not built (D-DISC03C-3) |
