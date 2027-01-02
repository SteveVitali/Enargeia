# ADR-307: A root that nothing ever had the name of may be left out, and a new plan lets nothing go that is reached now

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES04B (158), repair round 3, branch `res04b-fix3` from 9eaa3ffe
- **Amends:** ADR-306 §1, §5 and its Consequences. Where they differ, this one is right.
- **Requirement ids:** REQ-TIME-0003, REQ-P2-ELE-0005, REQ-P2-ADMIN-0014
- **Spec:** 09 §7.2, §7.3; canonical §11.4, §13; D202 `x_repair_transitions`

## Context

ADR-306 says: "A root that was named by mistake is repaired with the rest." That is true of a root that exists. Of an assertion or support that nobody ever accepted it is false: the graph can never say that its impact is complete, and no plan could leave it out. Such a repair could never end, and it held back its tenant for ever. The re-check also found two ways in which a new plan still let go of something that is known to be reached.

## Decision

### 1. Roots

**A root that cannot be a node is refused.** `checked_plan` asks the graph's own rule (`engine.causal_lineage.root_problem`): `root_malformed`, `root_version_missing` or `root_version_unknown`. The graph refuses every question about such a root.

**A new plan, and the plan of an heir, may leave out a root of the plan before it only if the owner of the impact shows now that nothing accepted of this tenant ever had that name.** This is `Impacts.never_accepted`, over one reading of the dependency graph at the last commits. `GraphImpacts` says it of a root only if all of this holds:

| condition | why |
|---|---|
| the graph has no unread record, no scope held whole, met no bound, and every consumer domain answered | else the root, or what rests on it, may be in what was not read |
| the root is an assertion or support, and was not read | only of these has the graph every one |
| no accepted group lists it, and no edge names it | something that rests on it would be let go with it |

In every other case the root stays, also without an owner or an answer. The refusal is the one that was there before (`plan_drops_roots`, `replacement_unfit`) and does not say which case it was.

*Every other kind stays.* Of an artifact, an entity, a source or a policy record the graph knows only what it came to, so "never accepted" and "not seen" look the same. Such a root is no dead end: nothing rests on it, so the impact can be complete with it.

*Another tenant's record.* The question is about this tenant. A name that only another tenant has is like one that nobody has, and may be left out. To refuse there would tell the caller that the other tenant has it.

### 2. What a new plan lets go

A new plan that holds less than the one before it was proven at its own base only. Now it is also asked what the roots reach at the last commits, by the same rule as at the end: everything reached is held by name or by scope, or it is `impact_grew`. A plan that calls nothing clear lets nothing go, whatever domains it lists. This covers a plan read at the **same** base, before another change described an artifact again.

The base of a plan is its `base_snapshot`. `checked_plan` lets the containment record of a whole scope have no base, and ADR-306 compared the records, so a plan with an older base could follow such a plan. Now the plans are compared, for an heir too.

No scope is locked for this. What is accepted between the reading and the COMMIT is as if it were accepted just after it, and the end asks again. Only the end needs the locks, because nothing asks after it.

### 3. The order of locks (completes ADR-306 §5)

| who | order |
|---|---|
| a completion | the acting scope and every scope in which the tenant has an accepted group (`FOR SHARE`), the kernel's locks with the root ledger, the run |
| `require_acceptable` | the **acting scope** and the `owning_scopes` (`FOR UPDATE`), the kernel's locks with the root ledger, the run |
| every other step | the kernel's locks (the acting scope first, the root ledger last), the run, then the heir's run if one is named |

Scopes are always taken in one ascending order. Before, `require_acceptable` left the acting scope to the kernel: a change that owned only B, with a job in A, locked B and then A, against an acceptance that owns both.

What is left, beside ADR-306 §5: two runs under different roots that are each cancelled in favour of the other at once. PostgreSQL ends one of the two, and `transact` runs it again.

`owning_scopes` must be a collection of non-empty texts (`scopes_malformed`, `identifier_malformed`). A text alone was read as its letters, and locked nothing. A scope that does not exist is still skipped: the list decides nothing but locks.

### 4. Tests

`test_replaced_plans.py` has the re-checker's probes turned around, and each case of §1 by a new plan and by an heir. Two landed cases of `require_acceptable` passed the text `"AB"`; they now pass `["A", "B"]`, with the same intent.

## Consequences

- A repair with a mistaken root can be corrected once the tenant's accepted records can all be read and every consumer domain answers. Until then it stays open and holds. No domain is connected today, so no root can be left out today. That costs nothing more: no repair can end before every domain answers.
- On a proved index no root can be left out yet either: the index leaves out support and dependency manifests, so it cannot show what rests on a name.
- An heir is unfit as soon as anything unrelated was accepted after the first plan, if it was planned at the last commits: its plan then calls more clear than the run before it. An honest caller plans the heir **at exactly the base of the plan before it**, or holds everything. After the handover, the heir's own next plan may let go what it can prove.
- A record with a malformed root that was stored before this is no answer when it is read. None exists outside tests.

## Alternatives considered

- **Letting a planner declare a root a mistake.** Refused: then a planner could drop any root.
- **Saying in the refusal why a root stays.** Refused: it would tell a caller what it may not read.
- **Asking the store for the name of a root of any kind.** Possible, but it needs a new statement over rows that other owners keep. No dead end calls for it.

## Revisit trigger

A kind other than assertions and support can make an impact incomplete by not being found, or the operator answers D-RES04B-5 or -11.
