# ADR-264: What a bound needs from every plan, every row and every report

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150), repair round 4, branch `eval02b-fix4`
- **Requirement ids:** none solely owned; contributes to REQ-P2-EVAL-0002, REQ-P2-EVAL-0004, REQ-P2-REFINE-0002
- **Spec:** E201 `StudyOpportunity`, `StudyIntervalPlan`, `x-study-protocol.guard_order`, SP-AUTHOR, SP-LOCK, SP-READ; 11 §3; the EVAL01B packet
- **Amends:** ADR-231 §3 (which plans need stated groups); ADR-263 §1 (a missing value), §3 (when a bound is served), §4 (recorded locks), §5 (a partly silent producer)

## Context

The third re-review found six MINOR defects, none reachable as shipped. A report that left out one member ended an
approval. A lock recorded on the old count still served its bound. The order of two interval plans decided whether a
bound was served. A plan could group by a dimension that no row states and still get a bound. Two guards had no
failing test. One record was incomplete.

## Decision

### 1. A producer that leaves out what it said

A run remembers which members of each emitted report it was told. On a later read:

| member | left out later | a different value later |
|---|---|---|
| the whole report | 503 `observations_unreported:…` (ADR-263 §5) | not applicable |
| `status` | 503 `observation_authority_unknown` (undeclared) | not `emitted`: `invalidated:observation_changed:<id>` |
| `claim_ref` | 503 `claim_missing:…` | truth is judged on the new claim |
| `features_at` | 503 `observation_incomplete:features_at:<arm>/<id>` | truth is judged on the new time |
| `output_refs`, `cost_refs` | 503 `observation_incomplete:<member>:<arm>/<id>` | not compared, as before |
| `harm_stop` | no silent value: `None` is undeclared (503) | the recorded stop stays, as before |
| `useful` | nothing: it is never read (ADR-248 §3) | nothing |

An empty `output_refs` or `cost_refs` counts as left out, because the contract cannot tell the two apart. A member the
producer left out of the run as well is no new silence. None of these answers records a fall.

The remembered members are held in process, beside the truth bucket of each row, and are in no recorded document.

### 2. A lock already recorded on an earlier count

A lock can already stand on a readout that the rule in force would refuse. No such record exists in production: nothing
is connected there and the registry is in process. If one is held:

- Every read of it names `lock_counted_by_earlier_rule:<estimand>`, also after an invalidation or an ended lock. The
  evaluation list names `lock_counted_by_earlier_rule:<evaluation id>`.
- That estimand is served with no confidence bound. An `eligible_scoped` result or readout is served `inconclusive`,
  with `invalid_sampling_design`, and `locked_without_pass:` says `inconclusive`.
- The old group count is still served, next to the name that says which rule made it. Nothing is counted again.
- The stored versions, digests and lock keep their bytes. The comparison still refuses the readout (409).

The test is the lock's own check: the group count, or a bound that §3 or §4 does not allow. An unlocked readout is
unchanged from ADR-263 §4: its own read serves its stored bytes, and it cannot be locked.

These reads now ask the design owner for the groups, so they are 503 `independent_groups_unavailable` without an answer.

### 3. Several interval plans of one estimand

All plans of an estimand are read together, in any order:

- The group count is the fewest any of them counts, as in the power check. `interval_plan_index` names that plan, or the
  first of equals.
- The highest minimum of the inferential plans is held against that count.
- A bound is served only when every plan is `exact_binomial_independent`, with the same tail and alpha, and allows it.
  Otherwise it is null with `invalid_sampling_design`, and the omission `interval_plans_differ:<estimand>` when the plans
  do not ask for the same bound.

The lock applies the same functions (`counted_groups`, `bound_allowed`). An estimand with one plan keeps its bytes.

### 4. A dimension a counted row does not state

An exact-binomial plan that groups by a dimension gets no bound when any counted row states no value of it. The reason is
`invalid_sampling_design`, and the omission `grouping_dimension_not_carried:<estimand>:<dimension>` names the dimension.

"Any" and not "every" is read from the packet:

- E201 guard order: "exact binomial requires actual independent-unit evidence; grouped bootstrap needs exact sampled
  dependence groups".
- EVAL01B: "Missing design/variance evidence or too few independent groups produces descriptive/inconclusive output".

One row without its group is a unit whose independence under that plan is not shown, so the count of units is not known.
The bootstrap already followed this rule (ADR-231 §3). Authoring now refuses both kinds of plan with
`grouping_dimension_not_carried`, over every row the estimand reads. No row has a member for `source_cycle`, so an
inferential plan cannot group by it.

A null cluster that no plan names is unchanged: it joins nothing and removes no bound (ADR-263 §1).

### 5. Two guards that had no failing test

The code was right and is unchanged. The lock refuses a bound over linked rows also when the group count is right. The
groups come from the exact manifest and split versions the frame cites, also after either gets a later version.

## Consequences

- A protocol that an earlier version accepted can now be refused when authored. One already recorded is not judged again;
  its readouts get no bound.
- An estimand with a descriptive plan beside an exact-binomial one gets no bound, in either order.
- `count_by_split_keys` (test support) now also applies the old rule at the lock. No expected value changed.

## Alternatives considered

- *No bound only when no row states the dimension*: two rows of three would then vouch for the third.
- *Serving the bound of the first plan that allows one*: the order would decide, or the most favourable plan would.
- *Ending an old lock on read*: it would record a change nobody made; the read names it instead.

## Revisit trigger

An operator answer to D-EVAL02B-2 that differs, a producer contract that can state an empty list, or a protocol member
that names a source cycle.
