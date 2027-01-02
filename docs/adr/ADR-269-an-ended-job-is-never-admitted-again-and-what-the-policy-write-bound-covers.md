# ADR-269: An ended job is never admitted again, and what the policy write bound covers

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** SEM04E (151), repair round 3, branch `sem04e-fix3`
- **Requirement ids:** none stamped (contributor only)
- **Spec:** G4 §3 (final job states); SP-RUN
- **Amends:** ADR-268 §1 (two guarantees of a run's admission; the bound on a policy write) and its Consequences

## Context

The second re-review, of 7a5eee68, found the hang closed and four minor faults. One is in the code: an admission
repeated with the same command could record a run on a job that the kernel had already ended. The others are in what
ADR-268 and two texts say.

## Decision

### 1. A repeated admission is refused once its job has ended

A command's run has one kernel job. When the first admission is refused after registration, or its answer is lost, a
worker may take that job before the command is repeated. It finds no run, and the kernel ends the job for good. A run
recorded on it would use the study protocol's one look and serve nothing.

Such an admission is now refused `conflict run_job_ended`, and nothing is recorded. A new command is admitted on a job
of its own. Two facts decide it, because neither covers both cases:

- **The kernel's own state.** `register_job` already answers with the state of the job it found, so this needs no new
  read. `KernelRuns.register` refuses unless the job may still run an attempt (`waiting`, `ready`, `running`,
  `retry_wait`). This also covers a job that was cancelled, held or never seen by this process.
- **The registry's own memory.** Between a worker's "no run" and the kernel's `finish`, the kernel still says
  `running`. `stage` therefore notes the run when it finds none, and `admit_run` reads the note under the registry's
  lock, before it records. Neither can fall between the other's steps, because `stage` waits for an admission in
  progress.

**Who reads `refused_admissions`: nobody yet.** It is a library call with no operation and no screen. The job itself
appears in the job owner's lists, without the reason its run was refused. D-EVAL02A-8 owes a reader.

### 2. What the bound on a policy write covers

ADR-268 said that a policy write is refused after 5 s and that a policy read waits up to 5 s behind it. Both are too
low. `LOCK_WAIT` is PostgreSQL's `lock_timeout`, which applies to **each lock** a statement waits for.

- One write may wait for the scope's row, then for each record's object lock and head row. Once it holds the scope's
  row, only a writer of another registry scope can hold the others.
- Writes queue on the registry's lock, and each has the bound for itself. A reader, the eligibility check included,
  may wait behind several.
- The total is finite, so there is still no hang. There is no fixed number of seconds for it.

One deadline for the whole write was considered and not made. It needs a new setting before every statement that
locks, and the queue would still have no total.

**What a refusal means for the caller.** A hold, a revocation or any other policy write can now be refused behind a
long check, with `StoreUnavailable(unknown=False)`. Nothing was stored and **nothing makes the write again**. Until its
caller does, the hold or revocation is not in force and the use it was to stop is still permitted. No engine code
records a hold or revokes an entitlement today, so that caller is the operator's tool. The admission desk answers
`policy_store_unavailable` for the writes it makes. D-SEM04E-7 records what an operator's caller owes.

### 3. Corrections

- ADR-268 §1, first guarantee: a second call with the same command is refused `command_reused`, or
  `protocol_outcomes_exposed` when its charter has a study protocol. It is not refused `identifier_exhausted`.
- `engine/semantic_tasks/tasks.py` said that the kernel is asked outside its store lock. That holds for the job and root
  states it reads. `invoke` and `retry` still register under the lock (D-SEM04E-7), and the text now says so.

## Consequences

- A command refused `run_job_ended` stays refused. The caller sends a new command.
- The note of a job that found no run is kept in process, like the registry. After a restart the kernel's state alone
  decides, which leaves the moment before `finish` to the durable store (D-EVAL02A-1).

## Alternatives considered

- **Read the job's state again after registration.** The registration already gives it, and a second read would leave
  the same gap before `finish`.
- **Give the repeated command a new job.** One command would then have two jobs, against ADR-246.
- **Let the handler report a missing run as transient.** The kernel would retry a job whose run was refused until its
  attempts ran out.

## Revisit trigger

A durable evaluation run registry (D-EVAL02A-1), or an operator surface that records holds.
