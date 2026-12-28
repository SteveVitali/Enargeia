# OPS04 — Runtime qualification, bounded repair/release and compatibility

Spec: docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md (with its dispatch note and operator decision B71 on D-OPS03-9)
Base: b7cc29ce (the ADMIN02 tip) + the coordinator's dispatch commit 3c277795
Branch: ops04-work (worktree /Users/stevenvitali/Enargeia-wt/ops04); coordinator pushes as stevenvitali/enargeia-v09-ops04
Config: implement-spec, autonomous. Live stage offline-only; production mutations none. One worker context (one compaction).
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962 (CI-pinned validator)
Started: after the 2026-12-28T19:48:54Z dispatch (B71 commit b2684089)
Status: DONE at the fixture layer (continuation 1, branch ops04-cont1 from a3cfe6f9). B71 by the first run; AC1-AC5 and AC-UI (direct HTTP) by the continuation; AC-LAYERS as D-OPS04-2…D-OPS04-9. The phase gate readout is the coordinator's. Earlier status: PARTIAL (first run; B71 only).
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

## Continuation 1 (ops04-cont1, a3cfe6f9..HEAD; ADR-220, ADR-221)

Harness: claude-code/claude-opus-5-5/subagent (one compaction). Brief: briefs/ops04-cont1.md.

### Deferrals read (continuation)

The D-OPS04-1 row and every row naming OPS04 (141) in its owner, trigger or verify cell (listed in the new DEFERRALS section's
notes), D-SEC01-1, D-ADMIN02-10, D-FUND06-1 and D-OPS02-1. The packet's contracts.json (decoded: G4 `/repair_steps`,
`/release_guard`, `/cases`, `/design_schema`; the ten ARCH-C17/C18 operations and their E201 wire shapes) and prose.md were read.

### What changed

- `engine.release` (new layer `release -> control, codec`): `evidence`, `compatibility` (AC1), `records` + `guard` + `repair`
  (AC2/AC3), `operational` (AC4), `licenses` (AC5). Codec-guard ALLOWLIST entry for the G4 proposal digest (ADR-220 §3); layer
  tables (dependency rules, module map, Django-free imports).
- `engine.workbench.qualification` (AC-UI): `QualificationOwner` (`arch_c17_4`, `arch_c18_6` via `with_handler`; eight reads via
  `serve_owned`), `routes.QUALIFICATION_ROUTES`, `views/qualification.py`, `Runtime.qualification = None`, `OWNED_PURPOSES`,
  `installed()`. `inventory._metric` became the public `inventory.metric_observation` (behaviour unchanged). No panel (F-054).
- Tests: tests/engine/release/ (155, offline), tests/engine/workbench/qualification/ (46, offline, direct HTTP); support
  tests/support/qualification.py, tests/engine/release/support.py. No existing assertion changed.

### Verification (continuation)

- make lint: exit 0. Offline: release + qualification + architecture 556 passed; architecture + workbench (`-m "not pg"`) 1797
  passed before the last two tests were added. No PostgreSQL test was needed or run (every new behaviour is offline); CI is the
  full-suite gate.
- Fail-before on an archive of a3cfe6f9 with the new tests copied in (engine imported from the copy): tests/engine/release 6
  collection errors; tests/engine/workbench/qualification conftest ImportError (`engine.workbench.qualification` absent).
- Removal mutants on an archive copy of 8f879003 (engine imported from the copy; offline pytest): 26 sites; 24 killed at once, 2
  survived (`installed()`'s owner check; the tenant filter of the record list, masked by the receipt check). Two tests were added
  (`test_a_command_is_installed_only_with_its_owner_handler_and_owner`, `test_another_tenant_reads_no_history_and_shares_no_head`)
  and both mutants were then killed: 26/26. Sites: release guard (digest, impact, tested artifact, base, deployed artifact, time,
  reviewer, self-admission), repair (impact, self-admission, recovery), compatibility (lock differs, evidence class), operational
  (design never observed), licenses (restricted data, product not activated, publisher is deployer), qualification (activation
  const, head CAS, window order, retention max, audit pseudonym and code, eligibility, closed metric check, tenant filter,
  installed()).
- Validator (ca89962 copy): `--range a3cfe6f9..HEAD` no violations; tree mode warnings only (nextTicket vs ADMIN02, REPAIR01D
  reqindex), none naming this ticket's files.
- BUILD_INDEX: no row yet. BM-INDEX-01 needs the real PR number, so the row is added at close by the coordinator or the closing
  worker after the PR exists (row 141, ADR-219..221, D-OPS04-1 DONE, D-OPS04-2..9, fixture-only).

### Not done (continuation)

Every staging, live, human, public and runtime leg: D-OPS04-2…D-OPS04-9. No grant ships (F-018). No mounted panel (D-OPS04-8).

