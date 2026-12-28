PR-Identity: OPS04

# OPS04 — Runtime qualification, bounded repair/release and compatibility (partial: B71 policy-registry schema)

Implements part of docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md (chain row 141):
operator decision B71's dedicated policy-registry schema (D-OPS03-9). Decision: ADR-219.

**Partial.** AC1-AC5, AC-UI, AC-LAYERS and the phase gate are owed by the continuation (D-OPS04-1). No BUILD_INDEX row.

## What changes

- `engine.database.policy_registry` (setup step 6): schema `policy_registry` with the append-only journal `registry_write`, its own
  forced row security (writer-only tenantless SELECT/INSERT), byte-pinned SQL, pinned definition and a verifier that composes
  `require_row_security`. The pinned core, storage, isolation and AM-02 schemas are unchanged.
- `engine.use_policy`: every `PolicyRegistry` write is one `RegistryFact` applied through one state transition; `PolicyRegistry.load`
  rebuilds a registry from the journal and `refresh()` catches one up; a registry behind the journal is refused. `UNSTORED_WRITES` is
  empty.
- Tests: the use-policy suite rebuilds every registry from its journal at teardown; a separate OS process rebuilds all nine kinds.

## Deferrals

- D-OPS03-9 → DONE (fixture layer). D-FUND04-2 stays PARTIAL (grants F-018; per-read refresh of a multi-process mount; sealed
  evaluations in process). Notes on D-DISC01A-4, D-AMEND01-2, D-OPS02-1. Opened D-OPS04-1.

## Changed existing assertions (intent kept; ADR-219)

`test_a_second_registry_never_forks_a_stored_history`, `test_concurrent_writers_take_distinct_commit_points` (the stale registry is
now refused by the journal before the head compare-and-set, then refreshes and continues).

No grant ships (F-018). Synthetic fixture success supplies no source, runtime, human or production evidence.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
