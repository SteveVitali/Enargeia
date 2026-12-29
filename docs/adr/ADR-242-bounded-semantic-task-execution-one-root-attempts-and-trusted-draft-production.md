# ADR-242: Bounded semantic task execution, one-root attempts and trusted draft production

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** SEM03B (146), branch `sem03b-work` from 8c1ead49
- **Requirement ids:** REQ-P2-SEM-0007 (delivered in part, rest owed); contributes to REQ-JOB-0002 (OPS04's)
- **Spec:** the SEM03B packet: 07 §§5-6 and §8.1 (method selection, the bounded broker, budgets, one
  root), C202 SEM-C06/SEM-C13 (`TaskInvocation`, `TaskResult`, `ModelCallReceipt`, the eleven
  operations), O207 `DraftProductionV1` (origin `trusted_semantic_task_owner`), O208 BR-PROOF
  (`sem_c06_4` run, `sem_c06_2` read), G4 §3 (job kinds), the SEM03A receipts (ADR-182..184) and
  the PROOF03A guard (ADR-238/239)
- **Extends:** ADR-104 (the shared command protocol), ADR-125/126 (the one kernel and scheduler),
  ADR-128 (exhausted-root declarations), ADR-182 (task configurations and kernel ceilings),
  ADR-239 (`MilestonePhases.admit` with a read invocation)

## Context

SEM03B executes bounded semantic tasks. The engine already holds the one task-configuration registry
(SEM03A), the one intake of accepted packets (SEM01C), the one kernel and scheduler (OPS02), the
shared command protocol (ADMIN01B) and the milestone guard (PROOF03A). The packet leaves several
choices open: what a method returns, which G4 kind an attempt is, where a milestone association
comes from, how a draft is produced and proved, and how unknown outcomes count. No model, provider
or paid call may be made, so every provider call goes through a seam that only test doubles answer.

## Decision

1. **Two packages, one owner each.** `engine.semantic_tasks` is a library with the layer
   `semantic_tasks -> semantic_intake, task_configuration, execution, control, schemas, codec`.
   It holds `SemanticTasks` (the in-process task store, D-SEM03B-1), `Broker`, `KernelTasks` and
   `SemanticTaskHandler`. `engine.workbench.semantic_tasks` is the owner of the eleven operations
   on the shared protocol: three `with_handler` commands (`sem_c06_4`, `sem_c06_6`, `sem_c13_5`)
   and eight reads, under the purpose `semantic tasks`. `Runtime.semantic_tasks` is `None` in the
   shipped runtime, so every route is a typed 503. No grant ships (F-018).
2. **The method is chosen before any input is read (AC1).** `invoke` judges the policy first:
   - the exact current head, with no policy omission;
   - a brokered method, and the least-discretionary one the policy permits;
   - tools that are a subset of the policy's tools, never `submit_proposal` (the sink is the
     policy's `output_sink`, reached only through the trusted result);
   - scope, result schema, budget and program equal to the policy's;
   - the kernel ceiling, and a deadline that has not passed and is not beyond the policy.

   Only then does `Packets.packet` read the packet, and it must be the exact accepted packet with an
   accepted receipt. `canonical_write_authority` must be `false`. Every refusal records nothing.
   There is no URL or fetch tool: the tools are SEM03A's closed `TOOLS`, and the packet tool
   returns a section as a data envelope, never as instructions.
3. **Every dimension is metered (AC2).**
   - The broker takes each call from the frozen reservation before dispatch. A zero or missing cap
     dispatches nothing (`budget_exhausted`).
   - An unknown maximum charge is `price_unknown`. A charge bound above the cash left is
     `paid_dispatch_blocked`.
   - A send whose answer is lost is `outcome_unknown`. Usage beyond the reservation is
     `outcome_unknown` (`usage_exceeds_reservation`).
   - Every answered model call is recorded with `TaskConfigurations.record_receipt`
     (D-SEM03A-6, executor side). A receipt that requires revalidation stops the attempt
     (`blocked_policy`, `model_revalidation_required`), so a changed version is never dispatched
     silently.
   - A policy's ceiling is enforced at runtime too. SEM03A refuses a zero model cap on a model
     policy, so that runtime path is proved on `Broker` directly.
4. **The output envelope.** A method returns one closed object with these members:
   - `status`;
   - the three C202 draft lists `profile_outputs`, `mapping_outputs` and `join_outputs`;
   - `support`, `contrary`, `checkable_rationale` and `unresolveds`.

   Each draft is validated by the one validator against its registered C202 definition. The
   broker seals each draft with a server identity. A profile must cite the task's exact packet, and
   a mapping names the task as its author. A `proposed` output without support is
   `needs_evidence`.
5. **One root (AC2).** `KernelTasks.register` admits each attempt as a child job of the job that
   owns the task's `budget_root_id` ledger, before the attempt is recorded. It never opens a root.
   - The job id is scoped by realm, tenant, root ledger, task and ordinal, so an in-process store
     restarted with the same task ids never meets another root's job.
   - Every attempt of a task uses one lease key.
   - The reservation is what remains of the task's profile after earlier attempts: committed
     attempts count their actual usage, while admitted, running and unknown attempts count their
     whole reservation.
   - A retry (only after `failed_transient`) is another child of the same root.
   - Through the routes, the task's root must equal the root the shared protocol admitted
     (`budget_root_not_admitted`). A cancel or retry must name the task's own root
     (`budget_root_not_task`).
6. **The G4 kind is `normalize`.** G4 §3's closed job-kind list has no semantic kind, and an attempt
   normalizes packet evidence into proposals. The payload prefix `semantic-task:` composes the
   handler with others through `PayloadHandlers`. Lifecycle names are G4 job states: `ready` while
   admitted and `reconciliation_hold` while an outcome is unknown. Those are the states the shared
   protocol presents. A dedicated kind is D-SEM03B-5.
7. **No stored milestone association yet.** A C202 `TaskPolicyVersion` has no member for a milestone
   protocol, and a `TaskInvocation` has no role. `sem_c06_4` therefore calls
   `MilestonePhases.admit` in the trusted `run` phase with the policy's stored task kind and `None`
   for both. A milestone-role task kind is refused with 409 `milestone_protocol_required` before
   the packet is read, and never runs as ordinary. `sem_c06_2` calls the guard in the `read` phase
   and serves its pending checks as omissions. The source of the association is D-SEM03B-3
   (D-PROOF03A-3 (a), in part).
8. **Cancel accepts the task's own exhausted root.** `sem_c06_6` is declared with
   `accepts_exhausted_root` (ADR-128 §1), as the jobs, discovery and acquisition owners do, so a
   task whose root ran out can still be stopped. Retry is not declared.
9. **The draft is produced by the trusted worker (AC3).** `_produce` builds the O207
   `DraftProductionV1` only from what the attempt recorded:
   - the stored invocation and `TaskResult`;
   - the inputs: the packet, with role `admitted_sample` or `source_documentation`, its access
     receipt, and the trace as exposure;
   - the accounting refs (usage and kernel job) and the origin `trusted_semantic_task_owner`.

   No route accepts a client-authored draft (POSTs are invoke, cancel and retry). The test oracle
   validates drafts against O207 in an extended copy of the one registry. It rewrites O207's
   absolute C202 references to the file-relative `C202-contracts.json#`, because the C202 bodies'
   own references are file-relative. The pinned bytes are unchanged and the oracle is test-only.
10. **Decoders are at least as strict as the validator.** `format` is annotation-only in the one
    validator. The invocation decoder also requires an RFC 3339 deadline. A test pins that the
    decoder refuses what the validator would pass.
11. **Refusal codes are field errors.** A library refusal maps to its typed Problem (absent 404,
    conflict 409, forbidden 403, invalid 422, stale 412, unavailable 503, exhausted 429). Its exact
    code is a field error at its pointer under `/input`.
12. **The packet seam.** `IntakePackets` adapts `SemanticIntake.packet`/`use_state`. An unknown
    intake answer is `unavailable`, never "absent". No new intake owner is added.

## Consequences

- AC1, AC2 and AC3 are fixture-verified with the library and a PostgreSQL kernel bridge.
- AC-UI is proved over direct HTTP only. The mounted panel is D-SEM03B-2 (F-054), and staging is
  not authorized.
- The task store is in process (D-SEM03B-1). The producer implementation ref is this library's
  code identity, not a deployed artifact digest (D-SEM03B-4).
- `sem_c06_6` does not cancel the attempt's kernel job. It raises the task's generation: a ready
  task is cancelled at once and never runs, and a running attempt stops at its next step with
  `cancelled`. Kernel cancellation belongs to the job owner's `arch_c11_6`.
- Independent evaluation of challenger programs against independent truth (REQ-P2-SEM-0007) stays
  with the evaluator and PROOF04.

## Alternatives considered

- *A new G4 kind:* G4's list is closed and pinned, and adding one is the design owner's change.
- *Accepting a client draft and checking it:* this contradicts O207's `const` origin and AC3.
- *Reading the packet first to choose a method:* that is exactly what AC1 forbids.
- *Treating a missing milestone association as ordinary:* ADR-239 §1 forbids letting an omission
  demote a claim.

## Revisit trigger

Reopen this decision when any of these happens:
- C202 gains a milestone association on task policies, or a role on invocations;
- G4 adds a semantic job kind;
- the durable task store or the deployed producer identity lands;
- the bundle budget allows the mounted panel.
