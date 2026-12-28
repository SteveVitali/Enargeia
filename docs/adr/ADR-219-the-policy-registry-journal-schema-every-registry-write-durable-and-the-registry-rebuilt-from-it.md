# ADR-219: The policy-registry journal schema: every registry write durable, the registry rebuilt from it

- **Status:** Proposed
- **Date:** 2026-12-28
- **Ticket:** OPS04 (141), branch `ops04-work` from 3c277795
- **Requirement ids:** REQ-POL-0010 (stamped by the ticket); FUND04's REQ-POL-0001/0003/0004/0009 registry, persisted part
- **Spec:** LEDGER GATE DECISIONS B71 (verbatim: "New schema, build at OPS04 (Recommended)": "Add a
  separate policy-registry schema with its own row security. It sits beside the locked core schema
  without changing it or its checksums."); DEFERRALS D-OPS03-9 (and its B71 and DISC01A notes),
  D-FUND04-2; ADR-132..135 (the durable store), ADR-108 (commit order), ADR-136 §7 (source
  identity); F-018, D-OPS02-1 (no grant)
- **Amends:** ADR-132 §1-§2 (what the store holds) and its `UNSTORED_WRITES` list; ADR-009 §4 (the
  registry is no longer in-process only)

## Context

ADR-132 stored the four F1 record types the core schema holds (`g2_contract.validated_record`)
and left transitions, exceptions, delegations, holds, entitlements, source identities and the
registry's own facts (purpose class, recorder, proposer, reviewer) in process, so a restart lost
them and no second process could share the authority. The operator chose a separate schema with
its own row security beside the pinned core schemas (B71), built at OPS04.

## Decision

1. **One journal table.** `engine.database.policy_registry` (setup step 6, after row security)
   installs schema `policy_registry` with one append-only table `registry_write`: one row per
   accepted registry write, keyed `(scope_id, epoch)`, naming `previous_epoch` (a foreign key, so
   the journal is contiguous from epoch 1), the record kind (`F1.SourceResource`,
   `F1.LifecycleTransition`, `F1.FieldPolicy`, `F1.AdmissionDecision`, `F1.ExceptionCase`,
   `registry.Delegation`, `registry.SourceHold`, `registry.CustomerEntitlement`,
   `registry.SourceIdentity`), the record's identity in the registry's history, its exact body
   and SHA-256 (the codec's bytes), the actor, a decision's purpose class, a qualification's
   reviewer and the recording clock. A record the core schema holds is also named by its
   `storage_id` and commit point (foreign keys into `g2_contract`); the core row stays the F1
   authority row (ADR-132). The SQL is byte-pinned (`POLICY_REGISTRY_SQL`); the installed
   definition is pinned with the writer's name normalized (`POLICY_REGISTRY_DEFINITION_DIGEST`).
2. **Its own row security.** ENABLE + FORCE RLS; the installer generates exactly two policies for
   the bound validated writer: SELECT and INSERT outside a tenant context (every journal row is
   tenantless). No policy permits UPDATE or DELETE, and a trigger refuses UPDATE, DELETE and
   TRUNCATE for every role, the superuser included. PUBLIC has nothing. No grant ships (F-018):
   tests grant the writer SELECT and INSERT in throwaway databases only.
3. **Beside, not inside.** No core, storage, isolation or AM-02 byte, digest, catalog row or policy
   changes; `require_row_security` still passes on a policy-registry database (tested). The
   verifier composes it and adds the schema's own checks (owner, pinned definition, privileges,
   triggers, undeclared properties).
4. **One state transition per fact.** `RegistryFact` (`engine.use_policy.registry_facts`) is the
   record and the facts of one write. Every registry write now checks its rules, builds its fact
   and applies it through `PolicyRegistry._apply`, the one state transition, which replay uses
   too; `_apply` refuses a fact out of place (wrong identity, a version already recorded, a
   transition from another state, a hold version that does not release an active hold).
   Delegations, holds and entitlements get closed JSON forms (`to_json`/`from_json`).
5. **Load, refresh and one history per scope.** `PolicyRegistry.load(appointments, store=)`
   rebuilds a registry from the journal (a restart or another process); `refresh()` applies
   the writes after the registry's epoch, all or none. The store serializes a scope's writers on
   the control-scope row and refuses a write whose epoch is not the journal's next ("refresh the
   registry from the store"), so a registry that is behind never forks the history. Reading back
   re-checks every row's digest and that a core record has the same body.
6. **Commit points.** A commit point is still allocated only for a write that stores a core record
   (ADR-132's dense validated-record sequence is unchanged); the journal epoch orders every write.
7. **What stays.** Appointments are not stored: they govern only the loaded registry's next writes
   (the journal records what was accepted). Evaluations stay sealed in process (the seal is the
   object), so a gate in another process re-evaluates. A registry does not refresh on every
   snapshot: a multi-process mount calls `refresh()` before it judges (a stale registry cannot
   write). The writer's runtime grants follow F-018.

Existing tests changed (intent kept, assertions strengthened; flagged to the coordinator):
`test_a_second_registry_never_forks_a_stored_history` (the second registry is now refused by the
journal before the head CAS; after `refresh` it moves the head from the stored version) and
`test_concurrent_writers_take_distinct_commit_points` (the waiting writer is refused as behind the
journal, then refreshes and takes the next epoch and commit point);
`test_writes_without_an_installed_home_store_nothing` gains journal assertions; the planted-state
guard test is marked `planted_registry_state` (its private state is not in any journal). The
use-policy suite's postgres run now also rebuilds every registry from its journal at teardown and
compares the whole state.

## Consequences

Policy authority survives a restart and is shared by processes over one database scope, at the
fixture layer (no grant, no deployment). D-OPS03-9 is met at that layer; D-FUND04-2 keeps its
grant leg and the per-read freshness of a multi-process mount.

## Alternatives

Catalog rows plus a registry-metadata record in `g2_contract` (changes the pinned core: refused by
B71). One table per record kind (more DDL, the same guarantees; a single journal keeps the one
order replay needs). Re-running the write rules at replay (appointments change between processes,
so replay would refuse writes that were lawfully accepted).

## Revisit trigger

The F-018 grant decision; a deployment that needs the gate to read the durable epoch on every
check; a new registry write kind (add it to `FACT_KINDS`, the SQL kind list and `_apply`).
