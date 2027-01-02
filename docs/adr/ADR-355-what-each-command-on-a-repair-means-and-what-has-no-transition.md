# ADR-355: What each command on a repair means, and what has no transition

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016, REQ-P2-RES-0021, REQ-P2-RES-0022
- **Spec:** D202 `x_repair_transitions`, `RepairObligation`; E201 RES-C09, RES-C14; D-OPS02-2

## Context

E201 gives six commands with three closed inputs. D202 gives the transitions. Nothing says which transition a command is, where the barrier, the plan or the run that takes over is named, or which identifier an obligation has: its record has none.

## Decision

1. **What a command rests on is named in `basis_refs`, by its kind.** One `ServingBarrier` for a resume or a replan, one `RepairPlan` for a replan, one `RepairRun` for a cancellation. Two of one kind are ambiguous and refused. The rest of the basis is evidence, and every reference must be exact.
2. **`target_ref` is the run at the revision that was seen**, with the digest of its record. Another revision is 412 and appends nothing. This is the compare and set of the writer, beside the admission that is bound to the whole inspection.
3. **Request.** The run and its effect are named by the plan, the tenant and the root. So one plan under one root is one repair. The containment record comes from a repair of the scope that is planned with it now, or from the connected planner. Nobody has it: 422 at its place in the plan.
4. **Pause is refused** (`g4_transition_unapproved`, D-OPS02-2). Neither the transitions of a repair nor those of its job have a pause, and the workbench shows it blocked with that reason. None is invented: a repair that should wait is one that is interrupted by whoever works on it.
5. **Resume** is for a repair that was interrupted, or only asked for. Before its decision it is contained again, behind the named barrier or the one that it has; after it, it goes on with what is owed. A stale one needs a new plan. `checkpoint_ref` is kept as the frontier.
6. **Cancel** needs that nothing is owed or that the named repair owes all of it. The writer's rule is unchanged. The named repair must be as it was seen.
7. **Replan** names a plan version that the planner (`PlannedRepairs`, RES04C) has. A repair at work becomes stale first, which says why it has a new plan; both transitions are in one transaction, so a refused plan leaves the repair as it was. No planner: 503, and the action is shown blocked.
8. **A disposition** states one obligation. Assigned and waiting are `pending`, escalated is `requires_decision`, failed is `failed`. Completed needs a receipt, and the owner of the layer must say the same of it now; nobody is connected who does, so today it is 503. An obligation that is settled is not opened again. What was evidence stays. The owner must be a member of the tenant. The due time goes into the next action, because the record has no member for it. A disposition never ends a repair.
9. **An obligation's identifier** is made of its run, its layer and a digest of its own ID, so that it fits a path however long that ID is, and stays the same under a new plan. It gives no access: whose the run is decides that. The list gives exact records, which have no identifier, so an obligation is opened from the links of its run, and the list says so.
10. **Its history** has the one moment that its record states, its completion. The states before are kept nowhere, and the answer says that.
11. **People are named by a digest** of the tenant and their ID, in what is sealed and in an obligation's owner. A reader is told only whether it is themselves.
12. **Two words stand side by side**: the phase of the repair, and the state of the job that owns its budget root. Where that job is over, no step can be recorded under it, and the answer says that only a repair of another root can take over.

## Consequences

- A repair can be completed only by the worker's forward steps (166, 167), and only when a maker of receipts and the owners of the layers are connected (D-RES04B-4, D-RES04B-10).
- A repair whose root is used up waits for a repair of another root or for the operator (D-RES04B-5, D-RES04B-11). Nothing here accepts an exhausted root.

## Alternatives considered

- *Pause as `blocked_authority`.* It would say that an authority is missing, which nobody found.
- *The effect key from the client.* The kernel keeps it for ever, and a second sending under another key would be a second repair of one plan.
- *Invented entries for the earlier states of an obligation.* They would be evidence that nobody recorded.

## Revisit trigger

An approved pause transition in G4 and D202, or an E201 list item with its identifier.
