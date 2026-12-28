# OPS04 — Runtime qualification, bounded repair/release and compatibility

Spec: docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md (with its dispatch note and operator decision B71 on D-OPS03-9)
Base: b7cc29ce (the ADMIN02 tip) + the coordinator's dispatch commit 3c277795
Branch: ops04-work (worktree /Users/stevenvitali/Enargeia-wt/ops04); coordinator pushes as stevenvitali/enargeia-v09-ops04
Config: implement-spec, autonomous. Live stage offline-only; production mutations none. One worker context (one compaction).
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962 (CI-pinned validator)
Started: after the 2026-12-28T19:48:54Z dispatch (B71 commit b2684089)
Status: PARTIAL. B71 (the policy-registry journal schema, D-OPS03-9) is built and verified. AC1-AC5, AC-UI, AC-LAYERS and the phase gate are not started (D-OPS04-1). There is no BUILD_INDEX row.
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md was read by row: every row naming OPS04 (141) with its dated notes, D-OPS03-9 (with its B71, DISC01A and OPS03 notes),
D-FUND04-2 (all its notes), D-DISC01A-4, D-AMEND01-2, D-OPS02-1. The OPS04 packet's contracts.json was decoded and read for the
G4 repair steps, the release guard and the ten ARCH-C17/C18 operation contracts (for the continuation); prose.md, recipe.json and
requirements-owner.json were not read in this run.

## What changed (B71, ADR-219)

- `engine.database.policy_registry` (setup step 6): schema `policy_registry`, table `registry_write` (one row per accepted registry
  write, contiguous epochs per control scope, FKs into `g2_contract`), forced row security with writer-only tenantless SELECT/INSERT,
  append-only trigger for every role; byte-pinned SQL and pinned definition; verifier composing `require_row_security`. No core,
  storage, isolation or AM-02 byte or digest changes.
- `engine.use_policy.registry_facts` (`RegistryFact`, `SourceIdentity`, `FACT_KINDS`); closed JSON forms for delegations, holds and
  entitlements; `PolicyRegistry._apply` is the one state transition for live writes and replay; `PolicyRegistry.load`, `refresh()`.
- `DatabaseRecordStore` writes each fact to the journal (commit points only for core records), refuses a write behind the journal,
  reads back with digest and stored-record checks; `UNSTORED_WRITES` is empty.
- Tests: tests/engine/database/policy_registry/ (22), tests/engine/use_policy/durable/test_registry_journal.py (31, offline),
  test_registry_journal_pg.py (12, incl. a separate-process rebuild of all nine kinds); the use-policy suite rebuilds every registry
  from its journal at teardown. Two existing durable tests changed with their intent kept (ADR-219, flagged to the coordinator):
  `test_a_second_registry_never_forks_a_stored_history`, `test_concurrent_writers_take_distinct_commit_points`; one test marked
  `planted_registry_state`.

## Verification

- make lint: exit 0 (before the final records commit).
- Guarded: tests/engine/use_policy + tests/engine/database/policy_registry, both backends with mirror and rebuild teardown: 840 passed
  (exit 0, no trip, peak PG 272 MiB). Offline: tests/engine/use_policy + tests/architecture 752 passed.
- Removal mutants on an archive copy of b2684089 (engine imported from the copy): 13 of 13 killed. Offline: identity check, skipped
  epoch, closed hold shape, transition from-state, atomic refresh, fact purpose class, sorted sets. Guarded: journal epoch check, body
  digest, stored record differs, fact-to-record match, verifier privileges, row-security step first (the first M12 mutation did not compile, exit 4; rerun valid and killed). The pinned definition digest
  and SQL pin are pinned by their own tests (not mutated).
- Fail-before on base 3c277795: the new tests cannot import (`engine.database.policy_registry` absent): exit 1.
- Validator: see the PHASE LOG entry.

## Not done

D-OPS04-1 (everything in OPS04 beyond B71). No grant ships (F-018). No panel.
