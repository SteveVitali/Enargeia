# ADR-106: Durable-execution and root-budget kernel, disabled, over the installed J1/G2 rows

- **Status:** Accepted
- **Date:** 2026-11-28
- **Ticket:** FUND06
- **Requirement ids:** none owned (contributor only; ticket "Requirement IDs")
- **Spec:** docs/tickets/117_FUND06__durable-execution-and-root-budget-kernel.md; G4 production jobs sections 2-6 and `docs/design/G4_artifacts/P01_contract.json` (`/design_schema`, `/job_states`, `/budget_dimensions`, `/dependency_predicates`, `/semantic_invariants`, `/proposed_limits`, `/g2_persistence_bridge`, `/cases`); J1 `/storage_semantics`

## Context

FUND06 lands the one G4/J1 job-state, dependency, lease/cancel/fence, effect-identity and
original-root reservation kernel before the current-control service (OPS01) and the operational
job owner (OPS02) exist. The J1 core contract already installs every row the kernel needs
(`j1_contract.job`, `root_budget`, `lease_scope`, `cancellation_scope`, `outbox_binding`,
`staging_attempt`, `document`; `g2_contract.worker_lease`, `outbox`, `staging_bundle`,
`control_scope`), with typed-document triggers and document RLS. No runtime role holds any
privilege on them (FUND03), and F-018 (six J1 tenant tables without RLS, including `job` and
`outbox`) must reach the operator before a ticket grants runtime access. ADMIN01B's command
protocol asks a `CommandProvider.budget_root` for `admitted`/`exhausted`/`absent` and refuses on
`None` (ADR-104/105).

## Decision

1. **Package and layer.** The kernel is `engine.execution` (named by responsibility). Its layer
   `execution` may import `control` and `codec` only (dependency-rules `ALLOWED`,
   `module-map.json`, architecture.md). Its transactions take a caller-owned psycopg connection;
   `engine.database` exports no connection alias (its root imports nothing), so
   `transactions.Connection` names the same psycopg type locally rather than importing an
   internal module of the database package.
2. **No new database objects or grants.** The kernel writes only installed rows and issues no
   GRANT/CREATE/ALTER (tested). The row-security verifier (F-013) is unchanged because no table,
   type or policy is added. No runtime role can reach the kernel's rows; F-018 stays with the
   coordinator for OPS02, and D-AMEND01-2's writer grants stay with their first runtime writer.
3. **Positive operations need current control twice.** Admission, claim, renewal, success at
   the effect boundary, promotion to ready, reconciliation and the budget-root answer require the
   `CurrentControl` witness to answer exactly `True` (an exception or a truthy non-boolean is
   unavailable) **and** the stored `g2_contract.control_scope` row to be available, unbarriered
   and at the context's policy epoch. The shipped `CONTROL_UNAVAILABLE` therefore refuses every
   positive operation. Restrictive operations (cancellation, recording a failure or unknown
   outcome, completing a cancellation, reclaiming an expired claim) never wait for control.
4. **Lock order and clock.** Every transaction locks control scope, cancellation scope, lease
   scope, then job, worker lease, root budget and outbox rows by identifier (G2/G4 order), checks
   the fence inside the same transaction and uses database `clock_timestamp()` as the only clock.
   Admission takes the control-scope row `FOR UPDATE`, serializing same-key admission per scope;
   other transitions take it `FOR SHARE`.
5. **Stored representations.** `root_budget.cumulative_spent` is the G4 `spent` object;
   `outstanding_reserved` maps each reservation reference to its worst-case usage (the G4
   `reserved` totals are its sum); `unknown_reservations` lists unresolved references and
   `certainty` follows them. The attempt journal is two immutable `G4.Attempt` documents per
   attempt (`<attempt>#claim`, then `#outcome` or `#reclaimed`); each cancellation appends a
   `G4.CancellationScope` snapshot document and repoints `authority_id`. A document's
   `body_sha256` is the SHA-256 of the codec's canonical bytes; documents cite the caller's
   actual F1 use-evaluation and F6 retention records, and the caller sets the tenant context.
   `worker_lease` starts at fence 1 (G2 requires `fence > 0`) with `lease_until = created_at`:
   a non-authorizing projection; authority is only the current `lease_scope` pointer and fence.
6. **Readings of the G4 tables.** (a) Three transitions are added to the section 3 table:
   `reconciliation_hold → dead_letter` (a reconciled absent effect with no attempt, time or
   budget left stops explicitly; G4 section 4 "Budget/time exhausted"),
   `reconciliation_hold → cancelled` (a reconciled absent effect in a cancelled scope never
   returns to the queue) and `cancel_requested → succeeded` (a stopped attempt whose effect had
   actually completed keeps it; the bridge `completion` rule: accepted truth is never rewritten
   as cancelled). A completed effect reported with a failure class is refused, never retried.
   (b) A claim's expiry is clamped to the absolute deadline, so a
   heartbeat at the deadline is refused as expired (no separate deadline guard). (c) A
   self-dependency is refused as the shortest cycle. (d) A child shares its parent's scope, root
   ledger, approved limits and cancellation scope and is charged one `child_jobs` unit at
   admission. (e) A claim binds the lease scope to the claiming job's cancellation scope and
   generation. (f) The 30 G4 cases are partitioned: 12 exercised by named kernel tests, 18 routed
   to their owners with the release-only ones kept for OPS04
   (`tests/engine/execution/test_contract_case_coverage.py`).
7. **Budget-root seam.** `root_budget_state(ledger, tenant, context)` answers `admitted`,
   `exhausted` or `absent` behind current control for the caller's tenant and scope; a root of
   another tenant or scope is `absent` (not disclosed). OPS02 connects it to
   `CommandProvider.budget_root` (D-ADMIN01B-1).
8. **Boundaries kept explicit.** `require_effect_authority` refuses outside an open transaction
   (its locks must hold until the writer commits). Admission refuses a tenantless job
   (`tenant_required`): a tenantless document needs the AM-02 shared-writer path and grants that
   the operational owner adds. The kernel checks the context's policy epoch against the stored
   current epoch at each positive operation; the epoch a staged effect was prepared under is the
   TX-A writer's check (`staging_bundle.expected_policy_epoch`). Attempt identifiers are
   namespaced by job (`<job>/<attempt>` reservations, `attempt:<job>:<attempt>#…` documents) and
   never reused. Dependency results are supplied by the caller (their owners' durable predicates
   are wired by the operational owner) and are not rechecked at claim.

## Consequences

- One scheduler-free kernel exists; OPS02 mounts it (API, workbench, scheduler, grants) instead
  of writing a second scheduler, budget ledger or effect writer.
- Nothing is operational: no route, worker, `__main__`, grant or importer outside tests
  (`test_disabled_kernel.py`). Fixture results are engineered/fixture evidence only.
- Not done here and recorded as deferrals: the database-level staging rebind (`StagingAttempt`
  plus the one `staging_bundle` row; the pure rule is `effects.next_recovery_revision`), clock
  uncertainty and skew suspension, a scheduler and deadline sweep, and actual budget adoption.

## Alternatives considered

- **New SQL functions with EXECUTE grants to a runtime role:** rejected; the kernel is disabled,
  F-018 is unresolved and grants belong to the operational owner.
- **Importing `engine.database.migration.Connection`:** rejected by the dependency rules (an
  internal module of a package whose root exports nothing).
- **A separate reservation table:** none exists in J1, and adding one would change the core
  contract; the reservation map fits the installed `outstanding_reserved` object.

## Revisit trigger

OPS01 lands the current-control witness, or OPS02 mounts the kernel (grants, F-018 decision,
scheduler), or a writer implements TX-A staging recovery, or the operator amends the G4 tables.
