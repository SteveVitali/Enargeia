# ADR-114: The cross-scope control mutation and RB7 reset and readmission

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), continuation for DEFERRALS D-OPS01-2
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-110 §2 ("scope mutations refuse an incarnation change": they still do, except
  on the cross-scope path below), ADR-112 §§2-3 (`arch_c16_5` also runs cross-scope requests;
  `arch_c15_5` runs RB7 under a `reset_only` decision). ADR-110 to ADR-113 stay as written.
- **Spec:** G5 §3 (the cross-scope paragraph, `lock_lifetime`, `recovery_lock_ownership`,
  `request_context.loss_or_expiry`), the G5 runbook table row RB7, J1 §3 global lock order

## Context

OPS01's contract (deliverable 1) owns "selective recovery/reset/readmission" and forbids splitting
protocol phases across owners. G5 says a mutation that spans scopes (deployment restore, or a
tenant revoke over all scopes) takes the deployment-exclusive session lock, persists a global deny
intent first, then processes scope IDs in sorted order. The global deny remains until every
required head and mirror is reconciled to the same coverage manifest, and no partial ready subset
reopens. RB7 (no trustworthy current witness or intent evidence) retires the old incarnation and
readmits from current authority with a new baseline, never from old data. Until now only the
single-scope protocol, `global_deny` (the recovery fence) and `fence_abandoned` existed
(D-OPS01-2). G5 and J1 have no table for a deployment-level intent, and E201 has no RB7 operation.

## Decision

1. **`engine.current_control.deployment`.** `DeploymentRequest` is the live context of one
   cross-scope mutation: a deployment-head `RequestContext` (scope `@deployment`) and one
   `RequestContext` per scope. The deployment's intended snapshot *is* its coverage manifest
   (`coverage_manifest`: engine-cjson/1 bytes of the deployment, the next incarnation and the
   sorted scope IDs). Its digest is the deployment head's and every scope head's coverage digest.
   `problems` refuses a request whose scopes are unsorted or repeated, whose manifest or any
   scope's coverage digest, operation, actor, budget ledger or incarnations differ, or whose
   incarnation changes for anything but `recover_incarnation` (and not for it).
2. **Protocol** (`DeploymentMutation`, on an exclusive `ControlSession`, one `step` at a time):
   - **Global deny.** One transaction takes the deployment row lock and authenticates the whole
     request, the actor and the controller's G4 claim (`require_root_claim`). It requires that
     the recorded deployment head is the expected revision and ETag, that the mirrored inventory
     is exactly the manifest (`coverage_incomplete`) and that no scope intent is open
     (`open_intent`). It then commits the deployment mutation's `G5.ControlMutation` evidence
     (`deployment_evidence_id`) and `recovery_incarnation.blocked = true`. Nothing external is
     written first.
   - **Deployment pending write.** The expected head is compare-and-set to `pending` with the
     intended envelope's own fingerprinted nonce. Its revision and ETag are then recorded.
   - **Scopes in sorted order,** each through the whole per-scope protocol (§3).
   - **Coverage check and ready write.** Every scope is settled to the manifest: its own intent
     completed, its mirror the intended head, pending false, its epoch still the one its T1
     read, its control the intended value. Then the pending deployment head is compare-and-set
     to `ready`.
   - **Deployment finalize.** One transaction locks the scope rows in sorted order, then the
     deployment row. It repeats every check, plus fresh direct reads of the ready deployment
     head and every scope's ready head. RB7 switches the active incarnation and every mirror's
     incarnation together. `blocked` becomes the *intended* value, so a restriction (tenant
     revoke) keeps the deployment denied.
   A refusal or unknown outcome writes nothing further and leaves `blocked = true`. A lost
   unknown write stays `pending_unknown`/`ready_unknown`; only a 412 with a foreign head is
   `conflict`.
3. **The already-held-exclusive path (`Mutation(..., hold=)`).** The per-scope protocol accepts
   a `DeploymentHold`: it runs on the hold's exclusive session (no scope session lock: every
   single-scope mutator and release try-locks the deployment shared lock first). Every step's
   guard also runs `hold.require_held`: the deployment is blocked, on the old incarnation,
   recording exactly the head the hold last wrote, with its evidence present. T3 requires the
   direct deployment head to be the hold's pending head instead of an open deployment. Only a
   hold may change the incarnation. **The mirror's incarnation never moves in a per-scope step**:
   T2 writes the mirror's own (`old_incarnation`), and only the deployment finalize switches all
   mirrors with `active_incarnation` (the J1 foreign key is deferred, so one transaction
   satisfies it). For single-scope mutations this is unchanged behaviour: there
   `old_incarnation` equals the intended incarnation.
4. **No durable deployment phase.** G5/J1 define no deployment intent table and OPS01 adds no
   schema object. The durable record is the evidence document, `blocked` and the recorded
   deployment head. The protocol phase lives in the pinned session, like a per-scope mutation's
   live context. A lost session or context leaves the deployment denied, and only a new
   cross-scope mutation readmits it, after abandoned scope intents are fenced.
5. **RB7 is `recover_incarnation` on this path.** Readmission requires the deployment to be
   already denied (`recovery_fence_absent` otherwise), and open intents must be fenced first
   (`fence_abandoned` on the same exclusive session). Each scope is readmitted from its current
   (blocked or ready) direct head with a new baseline snapshot. The old incarnation's heads and
   late writes are fenced by ETag. A single-scope request prepared on the old incarnation is
   `revision_conflict`. Fenced intents stay counted as unsettled (ADR-111: lost context is never
   read as reconciled), so a later frontier on the new incarnation stays `reset_only` until an
   OPS04 baseline policy says otherwise. This is a recorded limitation, not a new duty.
6. **Operator flows on the shared command protocol** (`engine.workbench.operations`):
   - `arch_c16_5` whose `target_ref` names a live cross-scope request runs it on the
     deployment-exclusive session. Every manifest scope must be visible (404 otherwise). Actor,
     exact request version and fingerprint and the budget root are checked as for one scope.
     Refusals before the global deny are Problems. Added there: `coverage_incomplete`,
     `recovery_fence_absent`, `already_prepared` and `fingerprint_conflict` as 409, and
     `invalid_session` as 422. Any later stop is a `blocked`/`outcome_unknown` receipt whose
     progress counts "G5 cross-scope step" 0-5. A `recover_incarnation` request is refused there
     (422 `readmission_through_recovery`).
   - **RB7 is `arch_c15_5` (cutover) under a reviewed `reset_only` decision.** E201 has no
     separate RB7 operation, and ARCH-C15 is the recovery capability whose reset-only branch RB7
     is. The approve review must cite exactly the latest validation readout (`readout_refs`;
     409 `validation_differs`). The plan must equal the live readmission request (deployment,
     incarnations and scope set; 409 otherwise; 404 without one). A completed readmission
     cannot repeat (409). An undecided or `selective` rehearsal still answers 503
     `restore_readiness_unavailable` (D-OPS01-3 unchanged). Each run is appended to the
     rehearsal (`Readmission`, lifecycle `readmitted`/`readmission_<state>`, history "reset and
     readmit: …"). The `arch_c15_5` action is `available` only while eligible, otherwise
     `blocked` with `readmission_completed` or `restore_readiness_unavailable`.
   - `ControlState` gains `readmit`, and `LiveRequests` gains `readmission(deployment, old,
     new)` and may resolve a `DeploymentRequest`. `ControlOutcome.evidence_id` names a
     cross-scope mutation's evidence for the receipt's `audit_ref`.
7. **View.** `RecoveryDetail` shows "Reset and readmit every scope (RB7)" only while the server
   offers `arch_c15_5` and the latest receipt cites the validation. It is reviewed through the
   same `CommandReview`, and the review cites that validation. No restore cutover is offered.
   The browser server gains `reset_only_recovery` (mirrored in `ServerCommand`).
8. **Shipped runtime unchanged.** No witness, controller, provider or owner is connected: every
   operations route, including `arch_c15_5` and `arch_c16_5`, is still a typed 503
   (`test_operations_routes_fail_closed.py`).

## Consequences

D-OPS01-2 is met at the engineered/fixture layer: tenant revoke over all scopes, deployment
reopen only after one coverage manifest matches, refusal at each step and RB7 readmission,
through the library, the shared HTTP handler and the mounted view. These remain at their gates:
the actual witness service, custody and transport (D-OPS01-4); operator preparation of live
requests through a route (D-OPS01-7); cross-request resume (D-OPS01-8); restore/candidate
cutover (D-OPS01-3); and OPS04/H101 staging qualification, the founder recovery owner's
actual RB7 decisions and the frontier-count baseline policy (new D-OPS01-10).

## Flagged test changes

None. Existing assertions are unchanged. `ControlWorld.context` gains keyword arguments
(`old_incarnation`, `next_incarnation`, `coverage`) whose defaults reproduce the previous values.

## Alternatives

- A new J1 deployment-intent table: rejected, because it changes the pinned J1 definition and
  G5 does not define one. The evidence, `blocked` and the recorded head suffice to deny.
- Switching each mirror's incarnation in its own T2: impossible under the J1 foreign key without
  first switching the active incarnation, which would strand the other mirrors.
- RB7 through `arch_c16_5`: rejected. Readmission must follow a reviewed `reset_only` decision,
  not an ad hoc barrier change.

## Revisit trigger

OPS04 (staged RB1/RB7 rehearsal, the witness service, a readmission baseline policy for the
frontier counts), D-OPS01-7 (the operator preparation route) or a G5/J1 deployment-intent record.
