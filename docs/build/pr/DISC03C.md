PR-Identity: DISC03C

# DISC03C — complete native acceptance and V2 batch handoff (C201-UI13)

Implements docs/tickets/130_DISC03C__complete-native-acceptance-and-v2-batch-handoff.md (chain row 130),
including the 2026-12-24T04:42:55Z dispatch note. Decisions: ADR-170 (native acceptance, the V2 batch
handoff and the C201-UI13 owner), ADR-171 (native registration runs only at SERIALIZABLE; corrects the
wording of ADR-168 §4; D-DATA02B-10), ADR-172 (repair round 1: native acceptance gates what it stores
and where the head moves).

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

## Repair round 1 (ADR-172)

Inputs: the independent review (CHANGES REQUIRED: MAJOR-1 the `store` gate never checked its scope)
and the adversarial audit (findings 1-11). Fixed, each with a test that fails when the fix is removed:

- The `store` evaluation must cover the intake's resource and every projected field policy, at the
  proposal and in the acceptance transaction; the review's tenant guard is tested (coordinator m4).
- An older capture never becomes the comparable head (`capture_not_after_head`).
- One live interpretation per run (`run_already_staged`; stored batches refuse a second,
  `run_already_accepted`); a re-extraction supersedes the current interpretation only and keeps the
  run's epoch, namespace and key.
- `accept_batch` runs only at READ COMMITTED or SERIALIZABLE (two-connection race test), refuses a
  retired stream and bytes no longer retained, and writes in a savepoint.
- Closed rebaseline `Frame` decoding, tenant-keyed preservation profiles, stable handle seed
  identities with continuity from the key status.
- New tests for the act-time `extract` check, an observation batch after a comparable head, a partial
  run's verdicts and the tenantless 403.

Opened D-DISC03C-8 (stranded `proposed` intake), -9 (F6 retention at acceptance), -10 (production
stager), -11 (`NativeBatchReady` packet body), -12 (REQ-ACQ-0001/0002 legs); D-DISC03C-3 now names
SEM01A (131) / DATA08 (198) as its trigger.

## Evidence

See docs/build/runs/DISC03C.md (commands, test counts, mutants: first run 6/6, repair round 1 in its
repair table, gap table). Bundle 153,354 of
153,600 compressed bytes.

## Coordinator verification

- **Coordinator mutants** (each on a `git archive` copy, `engine.__file__` checked inside it; native acceptance library
  and route suites):
  - first run (5e8b5ab8): 4 of 6 killed. Survivors: m3 (the store evaluation may be the extract evaluation; equivalent)
    and m4 (a store review from another tenant; a real gap, given to the review).
  - repair round 1 (12aef3e9): 9 of 9 killed. They cover m4, store resource scope, store field-policy scope, capture
    order, a re-extraction keeping its origin, run already staged, run already accepted, the isolation pin and the
    retired stream. The unmutated control passed 122 tests.
- **Independent review: CHANGES REQUIRED.** MAJOR-1: the store gate ignored the evaluation's resource and field-policy
  scope. Ten minors.
- **Adversarial audit:** the store gate (high once connected), capture order on the comparable head, re-extraction under
  a later-version profile, double staging and acceptance, and items 5-10. None is reachable in the shipped runtime (typed
  503).
- **Repair round 1 (ADR-172)** fixed or deferred each item (D-DISC03C-8..12).
- **Focused re-review: READY WITH MINORS.** MAJOR-1 and audit items 1-9 are fixed, each with a test that fails without
  the fix; item 10's F6 half is D-DISC03C-9. Its mutants: 14 of 18 killed (B13 equivalent). New minors:
  - an intake that can never be decided blocks its run, and a re-extraction of a non-head batch is refused for ever
    (new D-DISC03C-13);
  - three correct guards have no test: the stage re-check under the lock, the batch in the seed id and the capture
    boundary (new D-DISC03C-14, owned by SEM01A).
- **CI:**
  - 51532157507 on fd6c3227: tests green (Python 8106 + 3 skipped, checker 356, Chromium 165). The history check failed
    on coordinator record edits; fixed in 078fa0c7.
  - 51551689299 on 40b8b6a0: tests green (Python 8137 + 3 skipped, checker 356, Chromium 165). The history check failed
    only because the pinned validator a135161 refuses a same-day status flip dated by a full timestamp (D-DATA02B-3,
    D-DATA02B-10). ADR-173 moves the pin to agent-skills main, ca89962 (upstream fix ad39ff1). At that pin the tree,
    this range and main's first-parent history pass with 0 violations.

## Deferrals

Opened D-DISC03C-1 (durable intake store), -2 (production registration of the native definitions),
-3 (the `NativeBatchReady` outbox consumer), -4 (readings to confirm), -5 (applying a rebaseline), -6
(staging and live layers), -7 (dedicated UI13 panels). D-DISC03A-5 DONE; D-DATA02B-3 PARTIAL
(-3 owes the trigger); D-DATA02B-10 delivered (ADR-171). Notes on D-DISC03A-6, D-ADMIN01A2-2,
D-DISC03B-2/-3, D-DISC04 rows, D-DATA02B-5, D-OPS03-10, D-AMEND01-2, D-OPS02-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
