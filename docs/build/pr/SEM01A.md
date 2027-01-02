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

## Coordinator verification

- **Coordinator mutants** (each on a `git archive` copy, `engine.__file__` checked inside it; semantic intake library and route suites):
  - first run (975fd85e): 9 of 10 killed. s9, the view parent-fingerprint re-check, survived; the review found it equivalent today and asked for a tamper test.
  - repair round 1 (6b8b3ec7): 9 of 9 killed. They covered the duplicate path re-judging use, catalog and stream-source coverage, admission being the batch store evaluation, batch resources, view reuse, policy and batch epochs, and s9.
- **Independent review: CHANGES REQUIRED.** MAJOR-1: redeliver and duplicate skipped current use. MINOR-1..5.
- **Adversarial audit:** nine findings. The HIGH one was that the admission was not bound to the packet's own sources. None is reachable in the shipped runtime (typed 503).
- **Repair round 1 (ADR-176)** fixed them, except 9b, which is D-SEM01A-3.
- **Focused re-review: READY WITH MINORS.** Its mutants: 14 of 17 killed. New rows:
  - D-SEM01A-8: a batch DISC03C accepted under a store review that covers only the stored resource is rejected for good. This needs an operator reading.
  - D-SEM01A-9: a same-key replay through the shared protocol still answers 202 after a denial.
  - D-SEM01A-10: need bodies change on retry.
- **CI:**
  - 51573325060 on 975fd85e: success (Python 8240 + 3 skipped, checker 356, Chromium 165; validator 0 and 0).
  - Repair-round CI: see the ledger.

## Deferrals

Opened D-SEM01A-1 (durable store), -2 (production `References`), -3 (admission evidence inbox), -4
(AC-UI staging and browser legs), -5 (readings to confirm), -6 (dedicated forms, load on selection),
-7 (the delivery caller). D-DISC03C-14 DONE; D-DISC03C-11 PARTIAL (producer packet builder and batch
fingerprint open); D-DISC03C-3 stays OPEN (no outbox delivery protocol in the kernel; trigger DATA08).
Notes on D-DATA02B-3, D-DISC03C-12, D-DISC04 rows, D-OPS03-10.

## Repair round 1 (ADR-176)

Fixes the review (CHANGES REQUIRED) and the audit:

- **Every act re-judges current use.** A redelivery or repeated delivery of an accepted packet whose use
  is withdrawn is 403, with nothing recorded. The redeliver precondition read is 403 like the item read.
  A validation still records `blocked`.
- **The admission is bound to the packet's own sources.** The review must cover every catalog object and
  every source of the stream version (new `References.stream_sources`), so a hold on any of them blocks
  the packet. A native packet's admission must be exactly the stored batch's `store` evaluation, at its
  epoch, covering every observation's resource and the source epoch. This is re-checked at assembly and
  validation, and the stream kind is pinned.
- **Packet refusals.** An unsupported envelope version, a non-canonical or other policy epoch and a wrong
  admission locator are rejected. NUL text is refused at decode.
- **Views and needs.** A reused command answers its recorded view or is a conflict. Need ids no longer
  depend on the command, and a recorded need is reused. The coverage bound as `population_ref` is a
  consumed ref. Selectors are bounded by `MAX_SELECTORS`, with the rest named as an exclusion.
- **Records honesty.**
  - History names each entry's operation.
  - No schema URI is invented for the owner's budget record.
  - The omitted producer bodies (the stored batch inspection) are named with `read_native_batch` and
    DISC03C's conformance tests.
  - ADR-175's "mounted-shell" claim is corrected.
  - The tenantless 403 is now tested at the owner; over HTTP the shared check answers 404.
- **Tests.** New tests kill the reviewer's surviving mutants R2, R3, R5, R6, R7, R8, R9 and R10, and the
  coordinator's s9.
- **Mutants:** 37 of 37 killed on isolated copies. Fail-before on 975fd85e is in the run ledger.

No new deferral row. There are notes on D-SEM01A-1, -2, -3, -4, -5 and -7 and on D-OPS03-10. No frontend
byte, grant, role, policy, schema object or pinned SQL is added.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
