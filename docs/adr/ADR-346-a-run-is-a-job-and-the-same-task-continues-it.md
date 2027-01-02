# ADR-346: A run is one kernel job, each partition is kept, and the same task continues it

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §5.1; G4; canonical §12.3; D202 `BlockAccounting.continuation_ref`; dispatch question 8

## Context

A search may outlast its budget. What it had must stay, and what it did must not be counted twice.

## Decision

1. **A run is one child job of the job that owns the named root**, of the kind `normalize` with a payload prefix of its own (`candidate-run:`). G4's closed kinds have none for resolution (D-RES02A-5). `root_budget_id` has to be the budget root of the command.
2. **Each partition is searched and recorded in a transaction of its own**, after the kernel said again that the job may act under its fence. The record is named by the frame, the pass and the partition, so there is one whichever run made it.
3. **The run ends** when every partition is recorded, when the time that the task allows an attempt is over, or when the frame does not stand any more. `CandidateRun` is recorded once, in the last transaction. An unknown COMMIT there is settled by `recorded`.
4. **Continuation is the same task again under another command.** `continuation_ref` of a row names the task. The new run has the same frame, takes what is recorded and searches the rest. Another body under the same `task_id` is refused `task_differs`, a second run while one is open `task_run_open`, and one after all is searched `task_already_searched`.
5. **An overflow is no continuation.** Searching it again under the same bounds gives the same; it needs another policy, and so another task.
6. **Not counted twice:** pairs and octets of the recorded partitions are taken from the limits before the first new one.
7. **Locks:** the tenant's (advisory, class 164), then the kernel's. An admission does not wait for the first. The clock is read after the wait.
8. **One document holds a run**: at most 1,000,000 octets as it is written (a page is under 1 MiB). Keys that do not fit are left as an overflow (D-RES02A-7). The bound of 100,000 pairs in D202 cannot be reached.

## Consequences

- A run that ended keeps its own document. The next one has all pairs, its own and those before.
- A rebuilt generation ends a task for good: a new task is needed.

## Alternatives considered

- *One job for each partition.* It would spend an attempt of the root on each, and the kernel has no set of jobs.
- *Continue inside the same run.* A finished job takes no further attempt.

## Revisit trigger

G4 gets a kind for resolution, or a run has to hold more than one document can.
