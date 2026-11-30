# ADR-113: Current-control repair round: per-step rechecks, fail-closed witnesses and honest reads

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), repair round after the independent review and audit of PR #62
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-110 §§3-4 and §7, ADR-112 §§2, 7 and 9 (each point below names what it
  replaces); otherwise unchanged. ADR-110/111/112 are pushed and stay as written.
- **Spec:** G5 §3 (`control_protocol.request_context`, release and head coverage), packets/OPS01
  contracts.json and the OPS01 contract's injection anchors

## Context

Two independent passes over PR #62 found that deliverable 4 was over-claimed (the controller
rechecked only the root budget at each step), that `evaluate_use` asked its witness directly, and
fourteen smaller gaps (listed in docs/build/runs/OPS01.md, repair round). This record carries the
decisions; D-OPS01-2 (cross-scope deny and RB7 readmission) is not part of this round (see
Consequences).

## Decision

1. **Every consumer asks through `engine.control.is_available`.** `evaluate_use` no longer
   calls `control.available` itself: `"yes"`, `1`, `None`, a truthy `int` subclass or a raising
   witness is `current_epoch_unavailable`, never a sealed permit or an escaping exception.
2. **Per-step rechecks (deliverable 4; replaces ADR-110 §4's budget-only guard and ADR-112 §9's
   "no policy-epoch compare").** Inside each step's transaction, after the scope row lock:
   - *Policy epoch.* G5 `ControlMutation` carries no epoch, so the authoritative row decides: T1
     reads `control_scope.policy_epoch` under its row lock as the mutation's baseline, and the
     pending write, T2, the ready write, T3 and a repeated finalization refuse
     `policy_epoch_changed` when it moved. A change before T1 is T1's baseline (nothing earlier
     names an epoch); a change concurrent with T1 waits behind its row lock.
   - *Job, lease and fence.* `Mutation` takes the kernel's own `engine.execution.Claim` of the
     root ledger's root job (the controller's work is that G4 job). New
     `engine.execution.require_root_claim(conn, ledger_id, scope_id, claim)` (read-only, FOR
     SHARE in the kernel's order cancellation → lease → job → ledger) refuses unless the ledger's
     root job is the claim's job in the controller's scope (`budget_root_absent`,
     `budget_root_scope`, `budget_root_job`), the lease names it with the claim's fence, active,
     unexpired, on an unchanged uncancelled generation (`stale_fence`, `lease_expired`,
     `cancelled`), the job is `running` before its deadline, the attempt's reservation is still
     outstanding (`reservation_absent`) and the root has capacity (`require_root_capacity`). It
     replaces the budget-only call at every step; there is still one kernel and one ledger.
   - *Current snapshot.* `_expect_mirror`: before T2 the mirror must still be T1's prepared state
     (deployment, incarnation, revision, nonce, snapshot, coverage, pending, generation); from
     T2 on exactly the intended pending head (`mirror_mismatch`).
   - Tests inject each change before T1, the pending write, T2, the ready write and T3
     (tests/engine/current_control/test_protocol_rechecks_pg.py): the step refuses, writes no
     head, the durable phase does not move and the scope stays denied.
3. **Intended state and nonce (G5 fingerprint).** `RequestContext.problems` refuses a `restrict`
   or `revoke` whose intended state is available (`operation_state_mismatch`). The pending and
   ready heads carry the intended envelope's own `mutation_nonce` (the fingerprint covers it), not
   a separately generated one; T1 refuses a nonce equal to the current mirror's (`nonce_reused`).
4. **T1 and repeated finalization.** T1 authenticates (context, authority, claim) before it
   answers `already_prepared`/`fingerprint_conflict`/`open_intent`. A T1 that fails inside its
   transaction (e.g. its row lock timed out) rolled back: it refuses `prepare_not_committed`
   (a typed 503 at the handler), and only a failure at the commit itself stays `outcome_unknown`.
   A repeated finalization rechecks `recovery_incarnation.blocked` and the whole mirror like T3.
   Evidence `body_sha256` uses `engine.execution.canonical_digest`.
5. **Lost context through the API (replaces ADR-112 §2's "unknown is only reported").** The
   handler's session ends with its request, so it never resumes an unknown outcome. A later
   `arch_c16_5` naming exactly a visible scope's *open* intent (ID, version, fingerprint) with no
   live context runs `fence_abandoned` on that scope's own session (receipt `blocked`; the scope
   stays denied and is readmitted only by a new mutation). Any permitted operator may fence: it
   only denies. Keeping the pinned session across requests for a same-session resume needs the
   controller service (new D-OPS01-8). `fence_abandoned` refuses a session of a deployment that
   does not mirror the scope (`foreign_deployment`).
6. **Release gate.** The deployment head must be exactly the revision and ETag
   `recovery_incarnation` records. Response nonces are single-use per caller connection (one book
   shared by every gate on it). A decision's row and deployment locks last until the caller's
   transaction ends, so a stream gated by `available` in one transaction blocks T1 for the whole
   stream; G5 requires the gate before each ≤ 64 KiB chunk and a restriction to serialize with
   releases, so `ReleaseGate.chunk_gate(tenant)` runs each chunk's decision in a savepoint rolled
   back after the answer: a T1 can commit a revocation between chunks and the next chunk is denied.
7. **Barrier reads (replaces ADR-112 §9's `installed_at` = `review_at`).** `installed_at` is the
   recorded time of the scope's latest control evidence (its T1). Without one, and always for
   `required_obligations` while impact is unavailable, the page and the state declare it:
   `barrier_installed_at_unknown` (the value is then only `review_at`) and
   `required_obligations_unavailable` (the page is `partial`). A durable installation time and
   the obligations are D-OPS01-9.
8. **`engine.control.serves` (replaces ADR-112 §7/§9's "unbound witnesses are unchanged").** The
   only unbound witness it serves is `CONTROL_UNAVAILABLE` itself (identity, not equality); any
   other unbound witness, a raising `bound_to` lookup or a non-`True` answer refuses. The test
   stand-in `tests.support.execution.AvailableWitness` is bound to any connection.
9. **D-REPAIR01A-1 reopened.** `gate` compares a `ReleaseAudience`, but no production code builds
   one from the minted `SecurityContext`: `use_policy` may not import `security` and no layer that
   could mounts `gate` yet. The row is reopened with that note; its owner is the first composed
   release handler (D-FUND04-4).
10. **Smaller fixes.** Rehearsals are shown, validated or cut over only while every scope of every
    version is visible to the grant, and a plan naming a hidden scope is 404 (no existence oracle).
    `recovery_check` reads the fence before taking the deployment-exclusive session, so an unfenced
    validation never stalls running mutators.
11. **Flagged test changes (intent kept).** `ControlWorld` claims its root job and gives each
    context a fresh intended nonce; tests that need one identity twice pass `nonce=`.
    `test_t1_refuses_conflicts_and_open_intents_before_writing` passes one nonce for its same-ID
    contexts; `test_exhausted_root_budget_mid_protocol_stays_denied` leaves the controller's own
    reserved attempt out of "spent everything"; `test_the_gate_serializes_with_protocol_transactions`
    expects `prepare_not_committed` (still nothing committed, still `LockNotAvailable` as cause);
    `test_the_barrier_list_and_inspection_show_current_control` expects a `partial` page with the
    two omissions; `_StoppedMutation` takes the claim; `LiveRequestBook` holds one claim.

## Consequences

Deliverable 4 is met at the engineered/fixture layer for the controller's own job, lease, fence,
reservation, budget, epoch and mirror. Not done here: D-OPS01-2 (cross-scope global deny and RB7
readmission; the worker stopped before starting it, see the run ledger), D-OPS01-8 and -9 (new).
The shipped runtime still connects nothing.

## Alternatives

- Add an epoch to `ControlMutation`: rejected, the G5 type is fixed; the row is authoritative.
- Keep pinned sessions in the workbench process across requests: rejected for now, a request
  handler cannot safely own a connection and its locks beyond the request (D-OPS01-8).
- Omit barrier items with an unknown installation time: rejected, a never-controlled scope must
  stay reachable for its first unblock; the omission codes state what is unknown.

## Revisit trigger

The controller service (D-OPS01-4/-8), RES04A impact (D-OPS01-9), the cross-scope flow
(D-OPS01-2) or the first composed release handler (D-REPAIR01A-1).
