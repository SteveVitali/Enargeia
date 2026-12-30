# ADR-254: Independent readout lock, invalidation and re-judged reliance

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02C (149), branch `eval02c-work` from 79154bd1
- **Requirement ids:** none solely; contributes to REQ-QUALITY-0001 (see D-EVAL01A-5)
- **Spec:** the EVAL02C packet: SP-LOCK, SP-READ, MP-LOCK, landing-boundary.md; E201
  `EvaluationProtocolLockRequest`, `ReviewInput`, `ControlInput`, `StudyReadout`; O207
  `MilestoneLockRequest`; the E201 study fixtures A and B and their lock negatives
- **Extends:** ADR-246 to ADR-249 (runs, readouts, current reliance), ADR-238 to ADR-240 (the
  milestone guard), ADR-104 (the command protocol)

## Context

EVAL02A produces immutable, unlocked readouts. `sem_c07_6` must lock exactly one of them under an
independent review, and `sem_c07_7` must end reliance on one. Neither may compute a metric, turn an
inconclusive result into a pass, or accept the caller's word for anything it cites. No threshold
policy is adopted, no reviewer is appointed and no owner of impact evidence exists.

## Decision

1. **Same registry.** `EvaluationRuns.lock_readout` and `invalidate` run under the registry's own
   lock and record nothing until every rule passed at `now`. The rules are pure functions in
   `engine/evaluation_runs/locking.py`; the recorded states moved to `states.py`. In process, no
   writer, no grant (D-EVAL02A-1).
2. **The stored charter selects the branch.** A protocol-bound run takes only the protocol lock
   request, a milestone-bound run only the whole milestone request, an unbound run only a
   `ReviewInput`. Any other shape is 409; a malformed one is 400. The branch is judged before the
   milestone guard, so a lesser lock of a milestone run is a conflict, never a 503.
3. **Where each submitted value is resolved.**

   | Submitted | Resolved against | Otherwise |
   |---|---|---|
   | evaluation id | the tenant's stored runs | 404 |
   | `candidate_ref` | the stored C202 binding | 409 |
   | `study_protocol_ref` | charter, run and readout, all three | 409 |
   | `study_readout_ref`, `readout_refs` | the arm's latest stored readout | 404 unknown, 409 another's |
   | `rubric_ref` | the frozen frame's rubric | 409 |
   | `milestone_protocol_ref`, `study_role` | the stored charter and run, then the milestone guard | 409, 503 |
   | `milestone_readout_ref`, `impact_ref`, each `remaining_obligation_refs` item, each `basis_refs` item | the `LockEvidence` seam, in the role it is cited in | 404, 503 unknown or unconnected |
   | `target_ref` (invalidate) | the stored C202 binding | 409 |
   | budget root | the stored charter's root | 422 |
   | `decision` | only `approve` locks | 422, nothing recorded |
   | the reviewer | recorded authorship and the appointment owner (4) | 403, 503 unknown |

4. **Independence is recorded authorship.** Barred: the run's author; the author of any version of
   the charter, study protocol, milestone protocol or metric policy; the author of any label
   version and the actor of any adjudication on the frame's opportunities; each arm's authors, by
   the arm owner's word. The reviewer must also hold the stored charter's `reviewer_role` now, from
   `ReviewerAuthorities`. A lock on a charter that has a newer version is 409.
5. **The readout is checked, not recomputed.** Its digest and its embedded protocol's digest are
   recomputed; it must name this charter, run, binding, frame and split; each metric must match its
   frozen estimand, role, design, estimator, interval plan and rows, and an unknown outcome is never
   an estimate or eligible.
6. **What is recorded.** A lock records the `ReviewInput` and readout version 2: `locked`,
   `locked_by`, `locked_at`, `lock_review_ref`, nothing else changed. An invalidation records the
   `ControlInput`, the reason and the next version: `current_eligibility: invalidated` and
   `invalidation_refs`, with any lock kept. It is final. A `checkpoint_ref` is 422: a readout has no
   checkpoint. An empty basis is accepted, because the act only restricts and its reason is kept.
7. **Every read judges again** (`current_reliance`, all four evaluation reads). New reasons: a
   recorded invalidation, a lock reviewer who is no longer independent or appointed, a cited impact
   or milestone readout no longer current, and a revised metric policy or threshold predicate.
   Unknown authority is 503. Remaining obligations are not re-resolved: discharging one must not
   end the lock.
8. **A lock is never a pass.** The read names `locked_without_pass:<eligibility>`, each remaining
   obligation, each duty the milestone guard reported pending (`lock_pending:<state>`) and
   `milestone_readout_unavailable`.
9. **Promotion expiry** (D-EVAL01A-5). An `eligible_scoped` readout whose promotion predicate has
   no `expires_after_seconds` is served `inconclusive` with `promotion_blocked:…`; a defined
   expiry ends reliance at exactly that many seconds after production. The stored version keeps
   what was computed.
10. **Exhausted root.** `sem_c07_7` declares `accepts_exhausted_root`: it spends nothing, and a
    spent budget must not keep a bad result relied on. `sem_c07_6` keeps the protocol's 429.
11. **Wire.** The evaluation's ETag changes with either act. Its lock and invalidate actions name the
    exact binding and readout refs as prerequisites and why each is blocked for this reader. Another
    principal's `locked_by` is served as a pseudonym.

## Consequences

- In the shipped runtime nothing is connected: both routes are a typed 503, and no lock is possible
  until an appointment owner and a `LockEvidence` owner exist (D-EVAL02C-2).
- The run's evaluator, the charter author and any labeler can never lock, so a small tenant needs a
  further appointed person.
- A lock can fall after it was made, for example when its reviewer later labels the frame.
- Points 3 (approve only), 4 (metric policy author barred), 6 (empty basis, no checkpoint), 7
  (obligations not re-resolved), 9 (the expiry's start) and 10 are readings the packet does not
  settle; the operator ratifies them (D-EVAL02C-1).

## Alternatives considered

- *The review-decision book* (`engine.review_decisions`): it owns C202 `SemanticReviewDecision`
  records; the packet's lock cites an E201 `ReviewInput`, so a second meaning there was refused.
- *Recomputing the metrics at the lock*: a second metric owner; the digest and structure checks
  prove the readout is the produced one.
- *Recording a rejecting review*: the packet defines only the lock; a rejection has no home yet.

## Revisit trigger

An adopted threshold policy, a `LockEvidence` or role-chain owner (PROOF03B, PROOF03D), a durable
evaluation store, or an operator ruling on D-EVAL02C-1.
