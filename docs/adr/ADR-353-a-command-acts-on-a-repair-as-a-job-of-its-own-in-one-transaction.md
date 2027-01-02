# ADR-353: A command acts on a repair as a job of its own, in one transaction

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016
- **Spec:** canonical §13; 09 §7.3; D202 `x_repair_transitions`; E201 `res_c09_4` to `_8`, `res_c14_5`

## Context

Every step of `RepairRuns` takes an `Actor`: a job at a live fence, in one scope (ADR-301). An HTTP command has none. Three landed owners admit work for a command:

| Owner | What the command does | What the 202 says |
|---|---|---|
| `engine.relation_planning` | records a plan under the command's own authority; the kernel job belongs to the staged change | the plan is recorded |
| `engine.generation_releases` | registers a child job that a worker runs later | the job waits |
| `engine.resolution_candidates` | registers a child job that a worker runs later | the run is recorded |

A queued child is right where the work is long or reads much. A step of a repair is neither: it is one append and one compare and set. Queued, it would have to keep what the person said in a store that does not exist, it could find the run moved on when it is claimed, and a cancellation would be "accepted" while nobody knows whether it can be done.

## Decision

1. **One way for all commands: `act_as_job`** (`engine/repair_runs/acting.py`). In one SERIALIZABLE transaction it registers a child of the job that owns the budget root which the Guard names, claims it, takes the step under its fence, and finishes it with the step's result. Every part is the kernel's own function. There is no second scheduler, ledger or writer.
2. **What the 202 says.** `succeeded`, with that job's ID, and it is true when it is sent: the job and the step commit together. Nothing is queued, so nothing queued is told as done. A refused step leaves no job and no charge, and has its exact Problem.
3. **Nobody else sees such a job before it is over.** A worker that looks for due jobs never finds one. Two commands on one run exclude each other by the lease key of the run and by the run's row.
4. **A command is what was said**: the operation, the run, the revision that the person saw, the reason, the references, the person and the root. The job's ID is the digest of that. The same command sent again after a COMMIT that did not answer finds its job, takes no second step, and is answered with the run as it is now. That needs no guess about what happened: a job of this kind that is there has done its step.
5. **The person's reason** goes into the step's evidence as the exact reference `RepairCommand`, whose digest is of what was said. Nothing is stored under that name, as with `RepairRequest` (ADR-301). The reason's own text stays in the command's receipt.
6. **The actor** of a transition is a digest of the tenant and the principal, not the principal's ID: the transition is a sealed document that is served whole.
7. **Who pays.** One child job and one attempt of the named root. No operation here accepts an exhausted root: B70 answers for the jobs owner only. So a run whose root is used up waits for the operator (D-RES04B-5), or is handed to a run of another root, which pays for the cancellation.
8. **Which transaction.** SERIALIZABLE, by the landed `transact`: a new plan that holds less reads what was accepted since, and only that level tells it of a change which commits meanwhile (ADR-305). A conflict is tried again three times and is then a 503 that says so, with nothing written.
9. **One order of locks**: the control scope, the cancellation scope, the lease, the job, the root ledger, then the run. It is the kernel's order with the run after it, as the writer has it.

## Consequences

- A reader follows a command through the run's history: the transition names the job.
- The forward steps of a worker (166, 167) are not commands. They keep their own job and its lease.
- A root whose job has ended admits no child, so no step can be recorded under it: `repair_root_over`.

## Alternatives considered

- *A queued child, as the two owners above.* See Context. It would also need a handler, a reconciler and a stored request for five commands that each take milliseconds.
- *One long job for the whole run.* It would hold a lease for days, and a lost worker would stop every person.
- *A step without a job.* It would be a second writer with weaker authority.

## Revisit trigger

The first command on a repair whose own work does not fit in one short transaction.
