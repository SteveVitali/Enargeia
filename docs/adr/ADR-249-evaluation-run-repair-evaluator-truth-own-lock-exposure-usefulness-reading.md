# ADR-249: Evaluation run repair round 2: the evaluator's own truth, a role study's own lock, the usefulness reading

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL02A (147), repair round 2, branch `eval02a-fix2` from 2c3a0f56
- **Requirement ids:** as ADR-246 (parts)
- **Spec:** the EVAL02A packet: global_rules.independence, `x-semantic-guards` (independent
  author/evaluator), SP-RUN and SP-READ, BR-PROOF `descriptive_lock`, prose 11 §3 (K "confirmed
  useful"; human utility a separate readout), F201 oracle EVAL01 (`useful` 7, `supported` 8)
- **Extends:** ADR-248 (§1 exposure and `exposed_before`, §3 usefulness, §5 evaluator
  independence), ADR-238/239 (the milestone guard)

## Context

The focused re-review of PR #92 at 2c3a0f56 (READY WITH MINORS: 4 MINOR) found: the evaluator's
independence was judged only at admission, so labels or an adjudication it made afterwards
counted as its own run's truth (probe q2a); `milestone_inputs` serves both `run` and
`descriptive_lock` without `exposed_before`, so once a role study's run is served its own lock is
blocked (probe q1); "confirmed useful" equal to "supported on an independent basis" is a reading
the packet does not make; and D-OPS03-3 had no EVAL02A note.

## Decision

1. **The evaluator's own truth never counts for its run.** `EvaluationDesigns.resolved_truth`
   gains `excluded_actors=` (default empty; the signature is otherwise unchanged). A current label
   any version of which an excluded actor recorded is set aside before the cutoff and basis
   filters, and an adjudication an excluded actor made never decides. When only such labels are
   current the result is no verdict with reason `truth_by_evaluator`. `EvaluationRuns` passes the
   run's evaluator (`run.request.author_id`) at production (`stage`) and on every current read
   (`current_reliance`), with or without a study protocol. Such a row is `unknown_truth` and stays
   in the denominator. Another labeler's label beside the evaluator's still counts (setting aside
   is not a veto). Admission's refusal (ADR-248 §5) is unchanged.
2. **A role study's own lock.** `EvaluationDesigns.milestone_inputs` gains `exposed_before=`
   (default `None`), forwarded to `runnable_protocol`. The descriptive lock passes the admission
   instant of the role study's own bound run, so the outcomes that run served never block its own
   lock, while an exposure recorded before that instant (another run's) still does. The guard
   `MilestonePhases.admit` gains `stored_run_admitted_at=` (the lock owner's stored word) and
   forwards it only on `descriptive_lock`; every other phase ignores it, so a run admission is
   blocked by every recorded exposure. Reading: "the run's own exposure" is identified by time,
   as SP-READ's re-judgment already does (`current_reliance`, ADR-248 §1), because exposure is
   first-writer per opportunity and a pending run blocks a second protocol-bound look. The role
   chain that knows the bound run is PROOF03D's (D-PROOF03A-3).
3. **Usefulness reading (operator ratification item, no code change).** ADR-248 §3 reads "confirmed
   useful" (K) as "resolved `supported` on an independent basis". Against it: prose 11 §3 keeps
   human utility a separate readout, commercial labels ask whether a buyer's task benefited, and
   the F201 EVAL01 oracle has `useful` 7 but `supported` 8, so the packet does not equate them. The
   alternative is K = 0 with every row unresolved (U_use) until a usefulness owner records a
   verdict. Neither can produce a pass or a promotion today (every binding is `inconclusive`). The
   operator ratifies one (D-EVAL02A-7).
4. **D-OPS03-3.** EVAL02A registers no P11 `LayerAdapter`: its charters, runs, bindings and readouts
   are in process (D-EVAL02A-1). The P11 leg stays with the row's owners (the evaluation owners and
   the durable evaluation store owner).

## Consequences

- Tests: `tests/engine/evaluation_runs/test_evaluator_independence.py` (production with and
  without a protocol, an independent label beside the evaluator's, the evaluator's adjudication,
  a current read), `tests/engine/evaluation_design/test_milestone_current_state.py` (the role
  study's own lock and another run's earlier exposure, per role) and
  `tests/engine/workbench/evaluation_design/test_milestone_phases.py` (the guard with the fixture
  role chain).
- No existing assertion changed.
- Owed: the usefulness reading (D-EVAL02A-7, operator); the bound run's admission instant from the
  role chain (D-PROOF03A-3, PROOF03D).

## Alternatives considered

- Re-running admission's `_independent` at `stage` and on read: rejected, it would refuse the run
  (or every read) outright instead of leaving the other rows' truth standing.
- Identifying the run's own exposure by the exposing run's identity: rejected for now, it would
  block a lock on another run's later exposure that cannot touch the bound run's look, and diverge
  from SP-READ's time rule.

## Revisit trigger

The operator's usefulness ruling, a usefulness label owner, or the PROOF03D role chain.
