PR-Identity: DISC03C

# DISC03C — complete native acceptance and V2 batch handoff (C201-UI13)

Implements docs/tickets/130_DISC03C__complete-native-acceptance-and-v2-batch-handoff.md (chain row 130),
including the 2026-12-24T04:42:55Z dispatch note. Decisions: ADR-170 (native acceptance, the V2 batch
handoff and the C201-UI13 owner), ADR-171 (native registration runs only at SERIALIZABLE; corrects the
wording of ADR-168 §4; D-DATA02B-10).

Requirements:

- **REQ-ACQ-0003** — MET-ENGINEERED / fixture-verified; staging and live legs D-DISC03C-6
- **REQ-P2-ELE-0001** — MET-ENGINEERED / fixture-verified; staging and live legs D-DISC03C-6
- **REQ-P2-DISC-0007** — MET-ENGINEERED / fixture-verified; staging leg D-DISC03C-6

Acceptance layers: AC1, AC2, AC3 fixture-verified; AC-UI staging-verified layer as the mounted fixture
run only (direct HTTP and headless Chromium against a real PostgreSQL storage installation with fixture
providers; D-DISC03C-6); AC-AUTH engineered. Synthetic fixture success supplies no source, runtime,
human or production evidence.

## What changes

- `engine.native_acceptance` (layer `-> acquisition, native_contracts, extraction, use_policy,
  execution, control, schemas, codec`): `NativeIntake` (preservation profiles of exact stream versions;
  intakes of finished runs under `extract`, duplicates and conflicts kept, re-extraction keeping the
  capture clock; coverage; proposals checked against the `store` sidecar and evaluation; F2 decisions;
  `RebaselineDraft` versions), `accept_batch` (the fenced write of the `engine_p2.native_*` rows and the
  `NativeBatchReady` outbox row; the comparable head moves only for a complete comparable frame),
  `KernelAcceptances`/`NativeAcceptanceHandler` (one deciding job per proposal, a child of the run's
  root), `read_native_batch`, `handle_seeds`.
- `engine.workbench.native_acceptance`: `c201_ui13_1`..`8` and `e201_native_intake_inspect`
  (`routes.NATIVE_ACCEPTANCE_ROUTES`; typed 503 in the shipped runtime; tenantless grant 403).
- Catalog module view: a `RecordPanel` configuration (`RecordConfig.listed` takes per-collection lists).
- `engine.native_handles.accept_registration` refuses below SERIALIZABLE (`serializable_required`).
- Layer table, module map, architecture guide, disabled-kernel bridges updated. No grant, role,
  policy, pinned SQL, fixture or digest change.

## Evidence

See docs/build/runs/DISC03C.md (commands, test counts, mutants 6/6, gap table). Bundle 153,354 of
153,600 compressed bytes.

## Deferrals

Opened D-DISC03C-1 (durable intake store), -2 (production registration of the native definitions),
-3 (the `NativeBatchReady` outbox consumer), -4 (readings to confirm), -5 (applying a rebaseline), -6
(staging and live layers), -7 (dedicated UI13 panels). D-DISC03A-5 DONE; D-DATA02B-3 PARTIAL
(-3 owes the trigger); D-DATA02B-10 delivered (ADR-171). Notes on D-DISC03A-6, D-ADMIN01A2-2,
D-DISC03B-2/-3, D-DISC04 rows, D-DATA02B-5, D-OPS03-10, D-AMEND01-2, D-OPS02-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
