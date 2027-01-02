# ADR-259: Same-frame comparison, claim eligibility, promotion proposals and bounded investigations

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150)
- **Requirement ids:** contributes to REQ-NYCPERMIT-0009, REQ-P2-EPI-0006, REQ-P2-DISC-0014, REQ-P2-ADMIN-0013, REQ-P2-EVAL-0002, REQ-P2-EVAL-0004, REQ-P2-REFINE-0002; none is stamped as solely owned
- **Spec:** E201 `EvaluationComparison`, `ReviewInput`, SP-CLAIM; 11 §3-§4; 17 §5; G4 §8

## Context

An evaluation run (EVAL02A) produces one readout per arm, and a reviewer can lock it (EVAL02C).
Nothing said whether the arms could be compared, whether a method claim follows, or what happens to a
method that stays unresolved. The packet fixes the records but leaves several rules open.

## Decision

### 1. One library, no new authority

`engine.method_comparison` (layer `-> evaluation_runs, evaluation_design, economics`) derives and
records. It calculates no metric, cost or threshold, writes no exposure and activates nothing.
C202/SEM04E stays the only promotion and activation writer. It is in process (D-EVAL02B-1). It uses the
run owner's reviewer, appointment, evidence and readout checks, which that package now exports.

### 2. The same frame is proved, never assumed

A comparison is one completed run, and its ID is derived from the run's. Every arm must account for
exactly the frozen included opportunities, with counts that add up. Its own recorded evidence must name
the same frame, split, rubric, metric policy, protocol, oracle, truth, groups and units. Any difference
is 409 `arms_not_same_frame:<members>:<arm>`. A proposal that cites another run's readout is told
which members differ. Rows that failed, were cancelled, abstained or never ran stay in the denominator.

### 3. Judged now, on one state

Every read judges each arm again through `EvaluationRuns.judged` and answers from one unchanged stored
run, else 503 after four tries. The version is a digest of what was judged. As in ADR-257, a judgement
dated before the run request, a binding or a standing lock is 503 and records nothing. A recorded
invalidation or ended lock only restricts, so it is served whatever the clock says. A new record is
never dated before any event of the run.

### 4. Metrics and claim eligibility

Identification bounds from unknown truth and confidence intervals are separate metrics; a null
confidence interval stays null. Counts are exact. A ratio is the nearest binary float, because JSON
numbers on the wire are such floats, and the limits say so.

`eligible_scoped` needs every one of these; each one missing is a named blocker, in this order: an
exact study protocol; all three methods; nothing unexecuted; a complete frame; every required stratum
sufficient (a stratum's distinct dependence groups, counted at the freeze); every required metric
measured on untouched rows, by an estimand whose frozen protocol states that metric (`metric_id`,
whatever the estimand is called); independent truth; and for every arm, one common scope, an eligible readout,
a standing lock and a result the run owner decided. No threshold policy is adopted, so the run owner
decides nothing and every comparison today is `inconclusive`.

### 5. Methods and costs come from their owners

`ArmMethods` and `ArmCosts` are seams. No method owner, one that raises, or an answer outside the
three methods is 503. No cost owner is the named absence `cost_unavailable`; one that fails, or a
document that breaks an economics rule, another root's or an unverified whole, is 503. Costs are cited
beside quality and never ranked.

### 6. Promotion proposals

A proposal is one append-only `ReviewInput` on one arm's exact binding. The reviewer must be
independent by recorded authorship (the lock's own list) and appointed now. It must cite the frozen
frame's rubric, exactly the latest readout of every arm, an impact and obligations their owner resolves,
and the charter's admitted root. Only `approve` makes a claim, so only it must pass every blocker, a
`pass` for the arm, a known cost, and a recorded incremental benefit when a less autonomous arm also
passed. No owner records that benefit, so such an approval is refused. The other decisions are kept
whatever the result. A read shows a proposal as `current`, `superseded` or `unsupported`; the
record itself never changes.

### 7. Continuing bounded investigations

An unresolved method keeps an append-only record: question, failure, hypothesis, the charter's own
baseline, compared alternatives, evidence, contrary findings (or where they were searched for), a finite
effort, a stopping rule, an owner, an executor and one next action. `continue` names an exact recorded
study that no run has looked at. `reject` names an arm that is not the baseline. `adopt` names a
current approving proposal by someone else, and promotes nothing. Revisions need the exact head.

### 8. The recurring review themes

| theme | answer | test |
|---|---|---|
| same frame | §2 | `test_same_frame.py` |
| counting groups | the freeze's distinct-group count per stratum; two groups below ten stay null | `test_metric_readouts.py`, `test_claim_eligibility.py` |
| the caller's word | methods, costs, evidence and truth come only from owners | `test_claim_eligibility.py`, `test_promotion_proposals.py` |
| outages | typed 503 that records nothing | `test_current_judgement.py`, `test_proposal_routes.py` |
| time | §3, boundary instants included | `test_current_judgement.py` |
| independence | §6, recorded authorship and current appointment | `test_promotion_proposals.py` |

## Consequences

- Nothing can be approved in the shipped system. That follows from the missing owners, and each missing
  one is named.
- One person holding two principals is not detected (D-EVAL02C-1).
- Readings the packet does not settle are listed for the operator in D-EVAL02B-2.

## Alternatives considered

- *Letting a caller name the runs to compare*: it invites comparisons across frames.
- *Applying the packet's proposed thresholds*: they are not adopted.
- *Exact decimal ratios*: one fifth has no exact binary float, so the whole read became a 503.
- *Ranking arms by cost*: a cheaper arm is not thereby better, and wholes are unknown.

## Revisit trigger

An adopted threshold policy, a method or incremental-benefit owner, a durable store, or an operator
answer to D-EVAL02B-2 that differs.
