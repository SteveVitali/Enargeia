# ADR-015: AMEND01 independent-review corrections (amends ADR-014)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** AMEND01 (row 110a)
- **Requirement ids:** none owned; contributes to REQ-SEC-0002 (owner FUND03)
- **Spec:** AMEND01 contract deliverables 10, 11, 13 and 15; ADR-014

## Context
One fresh-context security review of the AMEND01 change (Claude Code subagent, Claude Opus 5.5, effort
high) found no blocker or major issue, three minor issues and three nits. ADR-014 is immutable, so the
corrections that change its statements are recorded here.

## Decision
- **Lock duration (corrects ADR-014).** `verify_amended_installation` holds `MIGRATION_LOCK_KEY` until the
  enclosing transaction ends; the ACCESS EXCLUSIVE locks its savepoint's DROP POLICY / ALTER TABLE take are
  released when that savepoint is rolled back (`ROLLBACK TO SAVEPOINT` releases locks taken after it). It
  stays a migration-owner tool, never a runtime health check.
- **Default tenant context.** AM-02 relies on "no context" meaning the tenantless scope. FUND03 checks the
  bound roles' own settings and a per-database default for every role, but not a cluster-wide default
  (`ALTER ROLE ALL SET app.tenant_id`) or an owner default. `verify_amended_installation` now reports any
  `app.*` default for every role or for the schema owner, in this database or cluster-wide (tests for all
  three placements). FUND03's verifier is unchanged.
- **Cross-scope delivery linkage (residual, not fixed).** `engine_delivery.tenant_id` is not tied to its
  result's query scope, so a delivery and its parts can reference another scope's result rows (no data of
  that scope becomes readable; FK-versus-RLS errors reveal key existence). Closing it in policy text would
  change the operator-approved J1-model tenant policy on `engine_delivery`, so it is surfaced as
  D-AMEND01-3 for the operator (policy amendment or the delivery owner's trusted command).
- **Grant constraint for D-AMEND01-2.** RLS does not apply to TRUNCATE, so ADMIN01A's (and every later)
  writer grant set must exclude TRUNCATE on every amended table; a role granted a child engine table also
  needs SELECT on its parent (the policy subquery runs as the caller).
- **Tests.** The unrelated FUND02.1 test `test_a_role_that_cannot_read_the_schemas_gets_no_verdict`,
  removed by mistake while replacing the deferred-body tests, is restored. Added: non-writers' t2 engine
  inserts, child updates and parent deletes rejected or filtered under a t1 context; the page-token guard's
  own tenant predicate exercised with RLS out of the way (as the superuser, where t2's authority row is
  visible), since under RLS `cursor_authority`'s policy alone would hide it.

## Consequences
ADR-014's object list (131 policies, 18 ALTER TABLE) and `AM02_POLICY_DIGEST` are unchanged. D-AMEND01-3
is open for the operator. The reviewer's mutation checks (removing the child scope condition, the
restrictive update scope or the restrictive child DELETE policy each fails tests) confirm the deviations
recorded in ADR-014 are load-bearing.

## Alternatives considered
- Adding the result-scope `EXISTS` to `engine_delivery`'s policy now: safe, but it changes approved policy
  text without a ruling.
- Leaving the default-context gap to FUND03: AM-02 is the consumer that relies on it, and the check is
  read-only and composes with FUND03's.

## Revisit trigger
The operator rules on D-AMEND01-3; ADMIN01A adds writer grants; FUND03's verifier gains the default-context
check (then this one is redundant but harmless); REC.2.
