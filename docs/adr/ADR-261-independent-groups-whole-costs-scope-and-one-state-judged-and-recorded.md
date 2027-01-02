# ADR-261: Independent groups, whole costs, a maximum scope, and one state judged and recorded

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150), repair round 1, branch `eval02b-fix1`
- **Requirement ids:** none solely owned; contributes to REQ-P2-EVAL-0002, REQ-P2-EVAL-0004, REQ-P2-REFINE-0002, REQ-P2-EPI-0006
- **Spec:** E201 `EvaluationComparison`, `ReviewInput`, `PromotionPredicate.max_scope`, SP-CLAIM; 11 §3-§4; 17 §5
- **Amends:** ADR-259 §2 (same frame), §3 (judged now), §4 (eligibility), §5 (costs), §6 (proposals), §7 (investigations), §8 (counting groups)

## Context

The review found two MAJOR and nine MINOR defects, the audit two HIGH, six MEDIUM and eight LOW. All of
them failed open in the fixture world where a threshold is adopted; none is reachable as shipped.
ADR-259 also said two things the code did not do: that a stratum's count is a count of dependence
groups, and that each arm's own evidence names its rubric and metric policy.

## Decision

### 1. A stratum is sufficient by independent untouched groups

A frozen stratum's `count` and `state` count every included row, whatever its role. They stay as they
are, bytes and digests included, and are never read as groups. `untouched_groups` (beside the freeze, in
`engine.evaluation_design`) counts the study protocol's `untouched_representative`, unexposed rows of a
cell. Rows that share the split's group key, or any value of its grouping dimensions, are one group, also
through a third row. The comparison requires that count to reach the frozen minimum and to be at least
one. A run with no protocol has no groups. A short stratum is named with both numbers.

### 2. An unknown cost supports no approval

A cost is known only when a cited readout states a known amount. `engine.economics.charges_of` gives the
receipt, attempt and effect a readout charges. Two arms that share any of them, under whatever readout
ID, have no cost of their own. The same receipt twice under one arm is named and counted once. An
approval also needs a known whole. No owner verifies a whole yet (D-EVAL03-2), so no approval can pass on
cost today. A reference that is not a valid ref is 503, never served.

### 3. No claim reaches beyond the predicate's `max_scope`

Each arm's own `eligible_scope` is compared in every member. Task kind, relation class, consequence class
and population are equal. Families (the horizon), sources, jurisdictions and representation versions are
named and among the maximum's. An empty list names nothing, so it is unknown and lies within only a
maximum that names nothing there. An arm outside is the blocker
`scope_beyond_maximum:<arm>:<members>`.

### 4. Investigations are decided by someone independent, and lose nothing

- `adopt`, `reject` and `continue` need an actor outside the one shared author list
  (`barred_reviewers`). Any member, an author included, may append evidence, contrary findings or
  limitations and nothing else. Such a version keeps `decided_by` and `decided_in` of the decision.
- Only the recorder or the named owner may change anything else.
- `continue` asks the design owner's `runnable_protocol` now, and refuses a study a run already bound.
  The read names the study again (`next_study_not_runnable:<code>`) when that stops being true.
- `reject` cites the rejected arm's own evidence. The least autonomous arm is never rejected.
- The record gains the evidence scope, its limitations and acceptance references, each one resolved.
- The effort is a whole number no larger than the stop rule's own number in the same unit
  (`stop_limit`), which is at most 2^53-1. A revision never raises it or changes its unit. The packet
  gives no cap, so none is invented (D-EVAL02B-2).
- A next version keeps every evidence, contrary and limitation entry of the head.

### 5. What "same frame" compares

Each arm's own evidence states its protocol, frame, split, oracle, truth basis, rows, groups, weights and
units. The rubric, metric policy and truth production are the run's: equal for every arm of one run, they
separate only arms of different runs. An arm whose binding names another charter, oracle, input manifest
or truth basis than its run is 409. The feature cutoff is compared only inside the protocol. No evidence
view is recorded, so none is compared.

A whole-frame or stratum interval pools exposed rows with untouched ones, and its `limits` now say so.
A weighted count that equals no JSON number is null with its exact value in `limits`; the comparison is
served instead of failing whole.

### 6. A proposal stands only while everything under it does

Its standing is judged again on every read: each arm's readout, lock and invalidation; the approval's
own conditions; the reviewer's independence and appointment; the cited impact and obligations. An owner
that cannot answer leaves it `unknown`. `adopt` needs `current` (422, or 503 when unknown), and a read
names an adoption that no longer rests on one.

### 7. The state judged is the state recorded

A judgement rests on one `EvaluatedState`: the run, its charter and the design registry's revision. An
act is judged twice, the second time after every owner has answered the first, then written while both
registries are held on exactly that state. Any difference is 409 `evaluation_changed`. Limit: an outside
owner (appointment, impact) that changes after its second answer is seen by the next read, not by the
write.

### 8. Charter, milestones and baseline

An approval on a superseded charter is 409 `charter_superseded`, like the lock. A lock's pending milestone
duty is a blocker. The baseline must be the least autonomous arm (11 §4).

### 9. Reads

The comparison's version covers its locks, invalidations, proposals and investigations, and the ETag
covers everything the read names. A proposal's reason, impact and the omissions it was made under are
named (256 characters each). A duty is named once. When a comparison cannot be judged, the list still
names what was recorded on it, and the single read's 503 points to the list. An untyped owner failure is
503. Without an evidence owner the proposal action is blocked.

### 10. Existing assertions that changed

| test | change | intent kept |
|---|---|---|
| `test_arms_of_different_scopes_support_no_common_claim` | a second blocker follows `scope_differs` | the differing arm is named first and nothing is eligible |
| `test_a_continued_method_names_its_next_bounded_study`, `test_versions_append_under_the_exact_head` | the next study is over a second frame; the old helper used the refused case | a runnable prospective study is recorded; versions append |
| `test_evidence_and_contrary_findings_resolve` | the unresolved finding is cited beside the arm's own readout | an unresolved finding records nothing |
| `test_an_adoption_cites_an_independent_current_approval` | the adopter is a reader, not the run's evaluator | another principal's current approval is needed |
| `claimable_world` (support) | the predicate's scope is the arms' own and the whole cost is declared verified | the one positive path stays a fixture |

## Consequences

- Approvals are now impossible as shipped for one more named reason, the unverified whole cost.
- Every act costs two judgements, so its owners are asked twice.
- A durable store must keep §7 in one transaction (D-EVAL02B-1).

## Alternatives considered

- *Changing the frozen stratum count to groups*: it would change frozen bytes and digests.
- *A fixed effort cap*: the packet gives none.
- *Refusing an author's evidence*: contrary findings would be lost.
- *Rounding a count to a float*: it would state a number the study did not measure.

## Revisit trigger

An owner that verifies whole costs, an adopted threshold policy, a durable store, or an operator answer to
D-EVAL02B-2 that differs.
