# ADR-312: Applying a relation plan hands one prepared change to the one acceptance act

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES01D
- **Requirement ids:** none of its own; consumes REQ-P2-RES-0013, REQ-P2-RES-0016
- **Spec:** canonical v0.9.1 §11.1, §11.3, §12.5; E201 `ApplyPlanRequest`, `x-command-protocols/apply`, `x-semantic-guards`; D202 `ContentManifest.relation_plans`; 08 §4.3; ADR-191, ADR-265, ADR-285 to ADR-287, ADR-308

## Context

E201 says that an apply starts from "validated complete impact and expected head vector; actual independent review/readout if required", that its effect is an "owner atomic canonical commit, separately authorized publication", and that it fails on "partial impact", "stale membership", "current policy loss" and "changed compiled digest". ADR-285's act already accepts semantic content atomically and judges most of this.

## Decision

`PlanApplication.apply` writes no assertion, head, receipt or group. It shows that every member of the request holds, then hands one change that somebody else staged to `SemanticAcceptance.commit`.

### 1. Which owner answers each member

| member | answered by | without an owner |
|---|---|---|
| `plan_ref` | the planner: exactly the recorded plan, told to this caller now, standing, and supported again by every check made now | |
| `activation_binding_ref` | must be the activation of the plan's effect; the act judges it before and after it writes | |
| `expected_heads` | must be exactly those of the prepared change; the canonical transaction compares them under its locks | |
| `validation_ref`, `review_refs`, `evaluation_refs`, `impact_ref` | `ApplyEvidence`, asked about each, **also when its list is empty** | 503 `<member>_unknown` |
| the prepared change | `ChangeStager` | 503 `change_not_staged` |
| the act | `SemanticAcceptance` | 503 `acceptance_not_connected` |

**Nobody answers for `ApplyEvidence` or `ChangeStager` today**, and nothing constructs the act, so no plan can be applied outside tests (D-RES01D-3). An empty list of reviews is asked about because E201 says "if required", and that is not the caller's word.

### 2. Exactly this plan

The staged content must hold this plan and its effect, and nothing else. Whoever applies one plan accepts one plan.

### 3. A lost answer

After an unknown COMMIT the same change is kept beside the plan, which says `outcome_unknown`. The next apply first reads whether that group was accepted. If it was, the plan is applied and nothing is sent. If not, every check is made again and **exactly that change** is sent again; the act accepts an effect once. Another change is staged only after the act itself has refused the first one. An error that is no refusal, and a refusal that says "unavailable", settle nothing. This is E201's "reconcile same effect if unknown". A plan that a later one took the place of meanwhile is not sent again; if its group was never accepted, it goes on saying `outcome_unknown`. In process, the memory of it ends with the process (D-RES01D-2).

### 4. Relation plans as accepted content

`relation_plans` is a category of accepted content that no owner judged.

- `RelationHandler` (a `ContentHandler`): the plan is a recorded one, byte for byte, and supported again at the moment of the transaction; its effect is exactly one assertion of the same change; the scope is that of the predicate's owner. A candidate, an abstention, a contradiction and a plan without an effect are refused. Two plans never share an assertion: an effect fixes the question of its plan, and of two plans about one question only the later stands.
- `RelationRows` (a `ContentRows`): no table holds a plan. Canonical §11.3 has `accepted_artifact` bind plans to commits, so each is one artifact row bound to its commit, and is read back before COMMIT.

### 5. Who may be told of them

ADR-308 refused any content with relation plans, because nobody said who may be told. `engine.content_inspection` now has the rule, through its own seam: **an accepted plan is told under the conditions of its change**. Every assertion's use is asked already, and the plan's effect must be one of them; the plan itself is asked about by name at each open repair. One may not be told: none of the change is.

What this does not ask: the plan's own `derive` uses and whether its contract is still current. Both live in the planner's process, and no row keeps them. It adds nothing that the assertion does not tell already except the checks' reasons, which are constant texts, and the contract's reference, which the assertion has too.

### 6. Cost

One creation or apply asks each use that the facts were read under (at most 100) and each named record (at most 1,000 observations, two subjects, one contract) once at the open repairs; the locks are those of the scopes. An apply adds the read of the staged content, within the landed limits, and the act's own statements. Each accepted plan is one artifact, its binding to the commit, and one read.

| statement | DDL | PostgreSQL case |
|---|---|---|
| `_STORED` (the written plan read back) | `accepted_artifact`, `artifact_version`, both keyed by `(scope_id, kind, artifact_id, version)` | `test_rows_that_differ_from_the_plan_refuse_the_whole_change`, `test_a_plan_is_accepted_with_its_effect_and_told_with_its_change` |
| `store_artifact`, `accept_artifact`, `change_content` | landed statements | the same |

These cases are in `tests/engine/relation_planning/test_accepted_plans_pg.py`. Whether they have run is in the run ledger and D-RES01D-5.

## Consequences

- There is still one writer of assertions, and one act.
- A later stager cannot put a second plan or another assertion into an apply.

## Alternatives considered

- **Build the change here from the plan.** Rejected: it would need an assertion's identity (08 §4, "minted once within the staged effect"), the retention and the participants. That is the stager's (RES04C first).
- **Take an empty review list as "none required".** Rejected by E201's own words.
- **A table of plans.** The storage SQL is byte-pinned, and the contract names none.

## Revisit trigger

RES04C (166), the first production stager; an owner of `ApplyEvidence`.
