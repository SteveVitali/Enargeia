# ADR-115: The recovery fence, RB7 from its exact fence, one scope order and an offline in-place RB7

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), repair round 2 after the review and audit of D-OPS01-2 (ADR-114)
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-114 §§1-2, §5, §§6-7 and its Consequences (each point below says what it
  replaces); ADR-110 to ADR-114 stay as written.
- **Spec:** G5 §3 (`control_protocol.request_context.loss_or_expiry`, `recovery_lock_ownership`,
  `current_intent_proof`, the cross-scope paragraph, "do not reuse the old order scope: retire
  it, readmit a new scope/baseline"), the G5 runbook rows RB1 and RB7, J1 §3 lock order

## Context

Two independent passes over the D-OPS01-2 continuation found one blocker, four major findings,
eight minor findings and 33 surviving mutants. The blocker: `recovery_incarnation.blocked` carried
no reason, so a plain cross-scope `unblock` after `global_deny` (lost context) reopened the
original incarnation, even under a reviewed `reset_only` decision. G5 says the original is never
reopened after lost context: only RB7 reset and readmission, or staying offline.

## Decision

1. **The recovery fence has durable, fingerprinted evidence.** `global_deny` first reads the
   latest direct deployment head (a read only). In one transaction it then commits the durable
   denial and the immutable evidence of the blocked head it is about to write: a
   `G5.WitnessEnvelope` document (`fence_document_id` = `scoped_ref("recovery-fence", deployment,
   incarnation, nonce)`; its `body_sha256` is the fingerprint). Only then does it write that head.
   Each 412 retry records its own evidence before its write. `fenced_sql` / `recovery_fenced` is
   the one spelling of "this incarnation is under the recovery fence".
   - On a fenced incarnation every cross-scope mutation except RB7 refuses `recovery_fenced`
     (409) before anything is written: unblock, restrict, revoke and entitlement alike.
   - The release gate denies every scope of a fenced active incarnation, whatever `blocked`
     says (defence in depth).
   - `capture_frontier` reads only under recorded fence evidence.
   - Barrier reads label it `recovery_fenced`. `ScopeControl.recovery_fenced` sets this label,
     and `deployment_denied` now says "a cross-scope control mutation or restriction". The old
     label called every denial a recovery fence.
   - Edge cases:
     - A lost fence write still leaves the incarnation fenced.
     - An unreadable head leaves only the ordinary denial. No evidence and no head are written,
       and the frontier refuses.
   - An aborted recovery leaves the original offline until RB7.
2. **RB7 runs only from exactly the fence its decision read.**
   - `DeploymentMutation(..., recovery_fence=nonce)`. A `recover_incarnation` deny requires:
     - the deployment to be denied and fenced (`recovery_fence_absent` otherwise, so a revoke's
       denial or a stopped run's denial is not a fence);
     - fence evidence of exactly that nonce, and the fresh direct deployment head to be that
       blocked head (`fence_differs`);
     - a new incarnation that was never fenced (`incarnation_reused`).
   - A non-RB7 request that names a fence is `invalid_mutation`.
   - `RecoveryCheck.fence_nonce` records the fence the frontier was read under, and the
     validation ref's digest binds it. `arch_c15_5` passes the fence to `ControlState.readmit`,
     whose signature gains `fence_nonce`.
3. **RB7 runs only the validated plan version.**
   - `arch_c15_5` refuses 409 `validation_stale` unless the latest validation is of the
     rehearsal's head version.
   - `readmission_eligible` checks the same, and the action's reason is `validation_stale`.
4. **One scope order: code point.**
   - The manifest and `DeploymentRequest.problems` use Python `sorted`.
   - SQL uses `COLLATE "C"` in `_inventory`, the frontier, the barrier list and the test
     support's inventory.
   - The finalize locks scope rows in that order, then the deployment row. A lock-order
     assertion tests this, so a reversed order (deadlock only) is killed.
5. **RB7 today is in place, so it stays offline (MAJOR 5, interim; the faithful part is not
   started).** RB7 still readmits every scope's control head into the new incarnation on the
   *same* scope IDs, whose old data is not retired. Rather than claim "old data unavailable":
   - its finalize records the readmission evidence (its ready deployment head, a
     `G5.WitnessEnvelope` under `scoped_ref("readmission", deployment, incarnation)`), which
     `fenced_sql` also matches;
   - it leaves `blocked = true`.
   So the release gate denies every scope, and a later plain cross-scope mutation on the new
   incarnation refuses `recovery_fenced`.

   This is G5's "or offline". It replaces ADR-114 §5's claim that RB7 readmits with "old data
   unavailable", which nothing enforced.

   G5's faithful RB7 is owed as the new DEFERRALS row D-OPS01-11 (D-OPS01-2 is reopened in
   part; its status token stays DONE because the history validator refuses a same-day flip). It is: retire the old scopes,
   and readmit *new* scope IDs and a new baseline, with the history and replay loss recorded
   explicitly. It needs:
   - a create-if-absent witness write;
   - an admission mode of the per-scope protocol;
   - retirement evidence, and its exclusion from inventory, frontier and release;
   - new-scope visibility in the workbench;
   - the new scopes' definitions from current F1/F6/G3 decisions.

   The run ledger records the sizes. The view copy, the docstrings and the in-memory browser
   state now say exactly this.
6. **The deny step checks before any write.**
   - Every scope's mirror is at its context's expected revision (`revision_conflict`), and no
     intended scope nonce is the mirror's (`nonce_reused`).
   - A fresh direct deployment head is the expected ETag and does not carry the intended nonce
     (`revision_conflict` / `nonce_reused`; `witness_unavailable` is a 503 Problem).
   - Open intents are checked before the per-scope baselines.
   - A single-scope T1 refuses `deployment_denied` on a denied deployment, before any witness
     write (it used to fail only at T3, leaving a ready head and an open intent).
7. **The intent frontier counts generations per incarnation.** This is D-OPS01-10's engineering
   clause.
   - `capture_frontier` counts the intents prepared on the incarnation being recovered (their
     evidence names it as `next_incarnation`) and those of them completed. No open intent is
     excluded.
   - Before any RB7 this equals the mirrors' cumulative counters. Intents fenced on an old
     incarnation are no longer that new incarnation's prepares, so a frontier on the new
     incarnation can be complete.
   - This replaces ADR-114 §5's "stays `reset_only` until an OPS04 baseline policy".
8. **The deployment writes resume after a lost answer.**
   - From `pending_unknown` / `ready_unknown`, a readable direct head that is ours is recorded.
     One that is readable and not ours is written again (the per-scope protocol's resume). An
     unreadable one stays unknown.
   - A pending head whose record commit was lost is kept as the candidate. `require_held`
     accepts either recorded head, and the next step resolves it (no wedge).
   - A delayed ready write that lands after the session is lost leaves the direct head and the
     record different. This is recorded as fail-closed: every new request is
     `revision_conflict`, nothing is released, and the exit is the recovery fence and RB7
     (tested).
9. **Correction of ADR-114's evidence claims.**
   - ADR-114's Consequences say revoke, reopen and RB7 work "through the library, the shared
     HTTP handler and the mounted view". The mounted-view browser spec
     (`frontend/tests/browser/operations-control.spec.ts`) covers only RB7, and only against the
     in-memory `MemoryControlState`.
   - Revoke and reopen are covered through the library and the shared HTTP handler over
     PostgreSQL, not through the mounted view.
   - No browser spec was added in this round.

## Mutation evidence

Every listed surviving mutant was re-run against the new suite (receipts:
`docs/build/reports/OPS01-proof/repair-round-2-mutants.json`, runner
`repair-round-2-mutate.py`). Three are equivalent:

- **audit-M02** (`list(ids)[1:] != sorted(set(ids))[1:]`): with duplicates the lengths differ,
  so the tails differ; without them, equal tails of one permutation force equal heads.
- **audit-M15 / audit-M16** (`if ours is None` for `if not ours`): `_write` and `_resume` now
  return `ours or None`, and `Controller.cas` never reports `written` without an ETag. `ours` is
  therefore never `""` there.

## Flagged test changes (intent kept)

- **`test_cross_scope_pg::test_a_tenant_revoke_over_all_scopes…`**
  - The single-scope mutation now refuses at T1 (§6), so `fence_abandoned` answers `none`
    (it was `blocked`), and an added assertion shows no intent was opened.
  - Kept: one scope never reopens a denied deployment, and the later revoke covers the
    inventory.
- **`test_cross_scope_pg::test_rb7_readmits…`**
  - It passes `recovery_fence` (§2).
  - The deployment is `(inc-2, True)`, with no scope released (it was `(inc-2, False)`, all
    released; §5).
  - A request prepared on the old incarnation now refuses `deployment_denied` at T1 (it was
    `revision_conflict`, the next check).
  - The final restriction on the new incarnation refuses `deployment_denied` at T1 (it was
    `completed`).
  - Kept: the old incarnation never serves again, late writes are fenced, and a request on the
    old incarnation is refused.
- **`test_cross_scope_operations_pg::test_a_tenant_revoke…`**: the barrier label (§1). Kept:
  every barrier shows the deployment denial.
- **`test_cross_scope_operations_pg::test_rb7_readmits…`**: `(inc-2, True)` with nothing
  released (§5). Kept: RB7 completes once, through the reviewed decision.
- **`test_recovery_rehearsals_pg::test_validation_needs_the_fence…`**: the fence label (§1).
- **Support changes:**
  - `ControlWorld.inventory` is in `COLLATE "C"`.
  - `MemoryControlState.readmit` stays fenced, and its `RecoveryCheck` names a fixture fence.

## Consequences

- The blocker and the major findings are closed at the engineered/fixture layer. RB7 can never
  serve old data. It also cannot reopen service at all until the faithful RB7 lands (D-OPS01-11).
- D-OPS01-10 keeps its staged, human and witness-service parts.
- The shipped runtime is unchanged: every operations route is still a typed 503.

## Alternatives considered

- **A reason column on `recovery_incarnation`:** rejected, because it changes the pinned J1
  definition. Immutable catalogued evidence suffices and is fingerprinted.
- **A per-incarnation fence document** (one per incarnation): rejected. A 412 retry writes
  another blocked head, so the evidence would not name the head actually written.
- **Keeping RB7 open in place and only rewording the copy:** rejected. The release gate cannot
  tell old data from new data on the same scope ID, so the old data would be served.

## Revisit trigger

The faithful RB7 (new scopes and baseline, retirement evidence; D-OPS01-11) lands, a G5/J1
deployment-intent or retirement record is adopted, or OPS04 stages RB1/RB7.
