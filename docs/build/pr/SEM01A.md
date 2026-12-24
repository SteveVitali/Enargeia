PR-Identity: SEM01A

# SEM01A — C201 packet intake, selective receipts and evidence needs (C201-UI14, SEM-C01)

Implements docs/tickets/131_SEM01A__c201-packet-intake-selective-receipts-and-evidence-needs.md (chain
row 131), including the 2026-12-24T09:57:53Z dispatch note. Decision: ADR-175 (semantic packet intake,
selective receipts and evidence needs).

Requirements:

- **REQ-P2-DISC-0011** — MET-ENGINEERED / fixture-verified; staging and live legs D-SEM01A-4
- **REQ-P2-SEM-0001** — MET-ENGINEERED / fixture-verified; staging and live legs D-SEM01A-4

Acceptance layers: AC1 and AC2 fixture-verified; AC-UI met-engineered at direct HTTP (states and
negatives) with the panel mounted in the meaning module, the staging and mounted-browser legs owed
(D-SEM01A-4); AC-AUTH engineered (closure test: no producer body missing). Synthetic fixture success
supplies no source, runtime, human or production evidence.

## What changes

- `engine.semantic_intake` (layer `-> admission, use_policy, schemas, codec`; imports no fetching
  package): `SemanticIntake` consumes closed C201 `SemanticPacket`s into `ConsumerReceipt`s (accepted,
  rejected, blocked, duplicate; never activation). The admission is a desk use review of the caller's
  tenant whose act is the kind's and whose purpose is the packet's, re-judged now. A
  `native_batch_ready` packet's batch is resolved by exact ID, locator, stream version and coverage;
  every versioned ref is resolved exactly. `EvidenceViews` assembles a closed C202
  `SemanticEvidenceView` for exactly one accepted packet whose ref and fingerprint match exactly, with a
  selection receipt, exclusions and `EvidenceNeed` proposals (bounded, `auto_fetch_authority` false,
  handed to the admission inbox before anything is recorded), and validates it (`valid`/`blocked`).
- `engine.workbench.semantic_intake`: `c201_ui14_1`..`5`, `sem_c01_1`/`2`/`3`/`5`/`6` over the shared
  protocol (typed 503 shipped; tenantless 403; use-not-current omitted from lists and 403 on items);
  `StoredBatches` over native acceptance's `read_native_batch`.
- Frontend: the semantic packets `RecordPanel` configuration in the meaning module. The three
  single-config wrapper panels (acquisition, extraction, native acceptance) became configurations
  mounted by the shell, to fit the budget (153,594 of 153,600 compressed bytes).
- Tests pinning DISC03C guards B2, B9, B3 (D-DISC03C-14).
- Layer added to the dependency rules, module map, review checker and architecture guide.

## Evidence

See docs/build/runs/SEM01A.md (commands, test counts, 23/23 mutants killed on an isolated copy, gap
table). No grant, role, policy, schema object or pinned SQL is added (F-018).

## Deferrals

Opened D-SEM01A-1 (durable store), -2 (production `References`), -3 (admission evidence inbox), -4
(AC-UI staging and browser legs), -5 (readings to confirm), -6 (dedicated forms, load on selection),
-7 (the delivery caller). D-DISC03C-14 DONE; D-DISC03C-11 PARTIAL (producer packet builder and batch
fingerprint open); D-DISC03C-3 stays OPEN (no outbox delivery protocol in the kernel; trigger DATA08).
Notes on D-DATA02B-3, D-DISC03C-12, D-DISC04 rows, D-OPS03-10.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
