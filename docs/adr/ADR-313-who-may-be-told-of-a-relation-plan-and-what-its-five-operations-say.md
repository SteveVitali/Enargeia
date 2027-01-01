# ADR-313: Who may be told of a relation plan, and what its five operations say

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES01D
- **Requirement ids:** none of its own; consumes REQ-P2-RES-0013, REQ-P2-RES-0016
- **Spec:** canonical v0.9.1 §8; 09 RES-C07; `docs/design/engine-phase2/10_admin_api.md`; E201 `res_c07_1` to `res_c07_5`; ADR-104, ADR-280, ADR-302, ADR-308, ADR-311, ADR-312

## Decision

### 1. Who may be told

A plan names both subjects, the observations it rests on and its contract. It is told while all of these hold: the contract is current for its owner; every `derive` use that the facts were read under is current in its scope (`UsesNow`); no open repair holds a record it names (`ReleaseHolds`). This closes nothing of D-RES04B-1 but adds no new gap to it: a new release path asks at its landing.

It is judged from the snapshot, and again with the current witness and a clock read last. The grant is judged again after that; a changed policy epoch is 412.

- Withheld, another tenant's and never recorded are one 404, byte for byte but for the request's own ID.
- "Nobody can say" is 503, never an absence. In a list it is the omission `relation_plan_unknown`, without a count or a name.
- A list that left a withheld plan out equals the list of a tenant that never had it: items, order, total, cursor and completeness. `test_the_list_without_a_withheld_plan_equals_the_one_that_never_had_it` puts the two side by side.

### 2. The operations

| operation | says |
|---|---|
| `res_c07_1` list | the latest 200 plans, in signed pages. That it covers only those is said always. A changed list is 410, start again |
| `res_c07_2` inspect | the exact recorded body, and a state |
| `res_c07_3` history | what became of it: created, superseded, sent, applied |
| `res_c07_4` create | 202. `succeeded` says that a plan was recorded; the progress says what it decided |
| `res_c07_5` apply | the receipt names the accepted group |

E201 has no member for what became of a plan, so the state's `lifecycle` says it: the decision, `superseded`, `applied` or `outcome_unknown`. The plan that took another's place is not named, since its own reading judges it; every history says that a name may be missing. Every answer says that a supported association is not verified and is no identity.

### 3. Commands

| case | answer |
|---|---|
| a lost answer of a creation | 503 `outcome_unknown`, and again for the same key; the list shows the one plan |
| a lost answer of an apply | the plan says `outcome_unknown` until an apply settles it (ADR-312 §3) |
| the same key again; with one member changed | the same plan; 409 |
| a plan superseded since its admission | 412 |
| a changed policy epoch | refused, nothing recorded |
| an exhausted, absent or unknown budget root | 429, 422, 503 |

Cancellation has no case: both commands are one transaction without a job, and the root's state is asked before they start.

### 4. The view

The knowledge module gets a view in the asset that is loaded on demand (`frontend/src/knowledge/relation-plan-records.ts`): no new component, all by keyboard. A new plan starts from the open one. For an apply the view fills in the plan and its activation; what others must state is left blank. With nothing connected it says so.

## Consequences

- Nothing is connected in the shipped runtime: each route is a typed 503.
- A plan whose contract is superseded is 404 to everybody, its author too. The alternative would tell of a contract that its owner does not (D-RES01D-4).

## Alternatives considered

- **Say `restricted` for a withheld plan.** It would tell that there is one. The same question is with the operator for other records (D-RES01C-5, D-RES04A-4, D-DATA02E-2).
- **Name the later plan in the history.** Rejected: it may be withheld.

## Revisit trigger

The operator's answer on withheld records; D-RES01D-1 connected.
