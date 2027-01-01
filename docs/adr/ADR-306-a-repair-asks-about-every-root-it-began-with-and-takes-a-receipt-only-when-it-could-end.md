# ADR-306: A repair asks about every root it began with, and takes a receipt only when it could end

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES04B (158), repair round 2, branch `res04b-fix2` from b91af0a4
- **Amends:** ADR-305 §1, §5, §6 and §8. Where they differ, this one is right.
- **Requirement ids:** REQ-TIME-0003, REQ-P2-ELE-0005, REQ-P2-ADMIN-0014
- **Spec:** 09 §7.2, §7.3; canonical §11.4, §13; D202 `x_repair_transitions`

## Context

ADR-305 made the end of a repair rest on its impact as it is now. A re-review found three ways around that, or into a dead end: a new plan could leave out a root, a run could take a receipt that it could never end with, and a repair's own accepted change could count as growth.

## Decision

### 1. A new plan and an heir ask about as much

The impact is asked about the roots that the containment names. A root that is left out is never asked about again, nor is what rests on it. So:

| who | must | else |
|---|---|---|
| a new plan | name every root of the plan before it | `plan_drops_roots` |
| a new plan | have every scope of the base before it, none at an older commit | `plan_base_older` |
| the plan of an heir | both | `replacement_unfit` |

Roots are compared as stored nodes, exactly.

*Why no older base.* A new plan that holds less is proven at its **own** base. Something that was reached only through a later commit, such as an artifact that a later change describes again, would look clear there, and so be let go. An heir may not clear more than the run before it, but its own next plan could, so the
rule is the same for it.

`GraphImpacts.complete` also refuses a plan that calls a node clear which the graph did not read at the plan's base. Until now a node accepted after the base passed, because nothing had reached it there.

### 2. No receipt for a run that could not end

`ready → propagating` with a control or comparison receipt asks of the impact exactly what the end asks (`_require_nothing_new`): the plan says that its impact is complete, its owner says so at the last commits, and nothing is reached that the plan does not hold. That is for every containment that holds something, whole ones too, and for every comparison.
Refused, the run is still undecided and can be planned again or handed over.

*The way through an accepted change.* A run is `ready` with a change only if the plan says that its impact is complete and the owner proves it. While it is `ready` its plan cannot change, and `require_acceptable` lets a change be accepted only then. One gap was left: a run that had named a change could be planned again with a plan that says `false`, and
then find the change accepted by somebody who had not asked the guard. So a run that ever named a change gets a new plan only if that plan says that its impact is complete (`impact_incomplete`).

What can still go wrong after the receipt is growth: D-RES04B-11.

### 3. The repair's own change is no growth

Where a root has no version, as an entity has none, the correction stands under the same root as what it corrects. At the end, the nodes that the run's recorded group accepted are therefore not counted. They are read from the rows of exactly that group (`assertion_version` and `accepted_artifact` at its members' commits), after the group was compared with
its receipt. What rests on them, and what anybody else accepted, still counts.

### 4. Another job

"Another job" compares the jobs that **requested** the two runs (their first transitions), not the last to write.

### 5. The order of locks (corrects ADR-305 §1)

- A completion takes the acting scope and every scope in which the tenant has an accepted group, in one ascending order, before the kernel's locks.
- `require_acceptable` now takes the `owning_scopes` of the change first, `FOR UPDATE` and in the same order. Before, its caller had the root ledger and then asked for scopes, while a completion had the scopes and asked for the ledger. This was a small change, so it was preferred.
- *What is left*: an acceptance takes the scopes that it only **reads** after the ledger. It can meet another acceptance that owns such a scope and waits for the ledger. A caller that names too few scopes has the same problem. PostgreSQL then ends one of the two, and `transact` runs it again. Nothing wrong is stored.
- The scopes may be shared with other tenants: a completion makes their acceptances there wait too, until its COMMIT.
- These locks say nothing of a row that a consumer domain writes. Each domain owes that (D-RES04A-3).

### 6. Rows

A run that is undecided, or that was decided by an accepted change, has no `control_receipt_ref`; one that has is `repair_rows_differ`.

### 7. Tests

The re-reviewer's probes are tests now, turned around: `test_repair_handover.py`, `test_repair_completion.py` and `test_release_holds.py`. The stand-in logs where the kernel would take its locks, so the order is tested without a database; the locks themselves are not. Landed assertions that changed, with their intent kept:

| test | change |
|---|---|
| `test_an_impact_that_nobody_proves…` | the whole repair is refused at its receipt, no longer at its end |
| `test_what_each_kind_of_pair_needs` | `ready → propagating` needs the impact too |
| `test_the_impact_now_reaches_what_was_accepted_since` | the node that the plan calls clear is accepted, and so was read |
| the two cases of `require_acceptable` | they name the owning scopes |

## Consequences

- Every plan that can be made today says that its impact is not complete, so no repair gets a receipt today. Before, such a run took one and was lost.
- A repair can add roots and never drop one. A root that was named by mistake is repaired with the rest.

## Alternatives considered

- **Proving the impact of both plans' roots together.** Refused: more than any case needs.
- **Taking the group's nodes from the plan or the caller.** Refused: then a planner could call any growth its own.
- **Leaving the lock order and relying on the retry.** Possible, but a caller outside `transact` would see the deadlock.

## Revisit trigger

The operator answers D-RES04B-5 or -11, or RES04C lands the acceptance of a correction.
