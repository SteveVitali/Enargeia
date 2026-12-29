# ADR-245: Semantic task repair 3: unclaimed attempts, closed roots and opposed locators

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** SEM03B (146) repair round 3, branch `sem03b-fix3` from b0bc1a1d
- **Requirement ids:** REQ-P2-SEM-0007 (in part, rest owed); contributes to REQ-JOB-0002 (OPS04's)
- **Spec:** 07 §6.1, §6.2 (one lifecycle); C202 `EvidenceRef`, `MeaningClaim`, `MappingEdge`; G4 §3
  (cancellation scopes, terminal parents)
- **Amends:** ADR-244 §§1, 5 and its Consequences (where they differ, this record wins)

## Context

The second focused re-review of PR #91 at b0bc1a1d (READY WITH MINORS: 3 MINOR, 2 nits) found:

- **MINOR-1.** `_settle` asked the kernel only about `staged` attempts. A root whose cancellation scope
  is cancelled before any worker claims the attempt leaves the kernel job `cancelled` while the task
  stays `ready` with an `admitted` attempt (probe P3). A `retry_wait` task under a cancelled root
  keeps offering retry, which the kernel then refuses `cancelled` (probe P4).
- **MINOR-2.** `packet_evidence` unions `locator_ids` into both roles, so a packet `contrary` locator
  that `locator_ids` also lists resolves as support (probe Q1). The tests emptied `locator_ids`.
- **MINOR-3.** No test kills mutant N8 (nested claim and edge `contrary` judged in role `support`).
- **Nits.** `_settle` opens a database connection under the store lock on every read and list. The
  PostgreSQL heartbeat test renews every 0.75 s against a 1 s lease.

## Decision

1. **The store follows the kernel before a claim too (MINOR-1).**
   - Every read (`task`, `tasks`), every control and every invoke replay settles each attempt that
     has a job and is `admitted` or `staged`. The same settle path and the same read-only
     `TaskJobs.job_state` are used. There is no second writer.
   - An admitted attempt whose job the kernel ended before any claim:
     - `cancelled` (the root's cancellation scope) or `dead_letter` → the attempt is a known
       no-effect (`no_effect`), and the task takes that state;
     - any other final state (`reconciliation_hold`, `quarantined`, `suspended`, or `succeeded` for
       a job this store never ran) → the attempt is `unknown` at its whole reservation and the task
       is `reconciliation_hold`.
     - No result and no draft are recorded. The event is `kernel_ended_unclaimed:<state>`, dated at
       the task's last recorded time (the kernel's job view carries no time).
   - `TaskJobs.root_closed(realm, tenant, budget_root_id)` reads, read-only, whether the root still
     admits a child: `cancelled` (its cancellation scope is cancelled: the kernel's own refusal
     code), `root_<state>` (its job is final), `budget_root_absent`, else `None`. It raises when it
     cannot answer. It is asked for each `retry_wait` task. A closed root never reopens, so the
     answer is kept. `TaskState.root_closed` shows it only in `retry_wait`, and the projection then
     shows `sem_c13_5` blocked with that reason. Cancel stays available. `retry` itself is still the
     kernel's to refuse: the store does not refuse it a second time.
   - The offline `FixtureJobs` answers `unclaimed_state` (default `ready`) for a job no worker
     claimed yet (`SemanticTaskWorld.run` claims it), `kernel_state` for a claimed one, and
     `closed` for every root.
   - PostgreSQL pins P3 (`test_a_root_cancelled_before_any_claim_ends_the_task_as_the_kernel_did`,
     read and listed) and P4 (`test_a_retry_wait_task_under_a_cancelled_root_offers_no_retry`).
2. **The opposed list wins (MINOR-2).** `packet_evidence(packet, role)` subtracts the opposed list's
   locators after the union with `locator_ids` and the other lists. A locator the packet lists as
   `contrary` is never support, and the reverse, whatever else lists it. A locator in both lists is
   neither role's. Q1 is pinned with `locator_ids` filled.
3. **Nested roles are pinned (MINOR-3).** Through the broker, for a profile claim and a mapping edge:
   a packet `support` locator cited as nested `contrary` is `locator_not_contrary`, a packet
   `contrary` locator cited as nested `support` is `locator_not_support`, and each in its own role is
   proposed.
4. **No kernel question under the store lock (nit 1).** `_settle` reads what to ask under the lock,
   asks the kernel outside it (it opens a database connection), then applies each answer under the
   lock only if its attempt is still in the state it was asked for. Otherwise the answer is dropped
   and asked again at the next read. Admission (`register`) still runs under the lock: it is the
   store's serialization point for one admission per attempt.
5. **Heartbeat slack (nit 2).** `test_a_long_attempt_heartbeats_and_succeeds` uses a 2 s lease and
   four 0.8 s waits around its three reads (3.2 s in all): each renewal has 1.2 s of slack. No real
   wait exceeds 0.8 s.

## Changed existing assertions (intent kept)

- `test_a_long_attempt_heartbeats_and_succeeds`: lease 1 s → 2 s, steps 4 × 0.75 s → 4 × 0.8 s. The
  intent (an attempt longer than its lease renews between steps and succeeds) is unchanged. Its
  docstring said "three times its lease"; now it is 1.6 times.
- `FixtureJobs.job_state` answers `ready` for an unclaimed job (it answered `kernel_state` for every
  job). `SemanticTaskWorld.run` and the `_run` helper of `test_kernel_agreement.py` claim the job
  first. Each test's assertions are unchanged.

## Consequences

- ADR-244 §1's "any other kernel state records no result and no draft" now holds for attempts that
  never ran too. The D-OPS02-13 note of 2026-12-29T15:55:18Z is narrowed by a dated note.
- ADR-244 §5's "never the opposed list" now holds when `locator_ids` lists the opposed locator too.
- `SemanticTasks` API: `TaskJobs.root_closed`; `TaskState.root_closed`; event
  `kernel_ended_unclaimed:<state>`.

## Alternatives considered

- **Narrowing the D-OPS02-13 note instead of following unclaimed attempts:** rejected. The store
  would show `ready` indefinitely for a job the kernel has ended.
- **Moving a `retry_wait` task under a cancelled root to `cancelled`:** rejected. The task's own
  last attempt was recorded. The root's closure blocks only a new attempt, and a store cancel still
  ends the task.
- **Refusing `retry` in the store when the root is closed:** rejected. The kernel already refuses
  it, and a second judge could disagree with the kernel.

## Revisit trigger

- A durable task store (D-SEM03B-1) that records attempts in the kernel's own transaction.
- Versioned C201 packet evidence that binds locators to captures (D-SEM03B-7).
