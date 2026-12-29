# ADR-247: The evaluation run kernel bridge, served-after-commit readouts and protocol cutoffs

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL02A (147), continuation 1, branch `eval02a-work`
- **Requirement ids:** REQ-NORM-0003, REQ-P2-ELE-0006, REQ-P2-ONT-0007, REQ-P2-RES-0014 (parts, as
  ADR-246)
- **Spec:** the EVAL02A packet (`x-study-enforcement` SP-RUN: "features/evidence/labels obey exact
  declared cutoffs"; the run owner binding's original budget root), G4 §3 (closed job kinds,
  claims, heartbeats, `finish`), the SEM03B re-review MAJOR-A (a store must never show a trusted
  result while the kernel holds the attempt as unknown)
- **Extends:** ADR-246 (§4 run admission, §5 truth, §10 the owed bridge), ADR-106/107/125 (the
  kernel and the one scheduler), ADR-142/152 (payload-prefix composition), ADR-242 §6 (the
  `normalize` routing of a kind G4 lacks)

## Context

ADR-246 §10 named the `RunJobs` seam and left the kernel bridge and its PostgreSQL proof owed. It
also named the job kind `evaluate`, which is not in G4 §3's closed list (`engine.execution.
JOB_KINDS`): a plan of that kind is refused. The SEM03B re-review showed the trap a bridge must
avoid: a handler that records its result before the scheduler's `finish` can leave the store
showing success while the kernel reclaims the attempt (lease expiry) or holds it after a root
cancellation. ADR-246 also left per-label and per-feature cutoff filtering owed.

## Decision

1. **`engine/evaluation_runs/stepping.py`** is the one bridge (named by file in
   `test_disabled_kernel.py`; layer `evaluation_runs -> evaluation_design, execution, control,
   codec`, the kernel only here). `KernelRuns` implements `RunJobs`: `register` admits a run as a
   child of the job that owns the charter's budget root ledger (its limits and cancellation scope,
   one `child_jobs` unit; job ID, effect key and lease key scoped by realm, tenant, ledger and run),
   `root_state` is `root_budget_state`, and the new `outcome` reads the job's state and its last
   recorded attempt outcome (`read_job`, `read_attempts`).
2. **Job kind.** A run is a `normalize` job with payload `evaluation-run:<realm>/<tenant>/<run>`,
   composed with other owners by exact prefix through `PayloadHandlers` (the semantic task owner's
   `semantic-task:` shares the kind). This supersedes ADR-246 §10's `evaluate`. A dedicated kind
   is the G4 owner's change (D-EVAL02A-2, as D-SEM03B-5).
3. **Served only after the kernel commits.** `EvaluationRuns.produce` is replaced by:
   `stage(realm, tenant, run, *, job_id, attempt_id, now, step)` computes the results inside a
   claimed attempt of the run's own job (`job_not_the_runs` otherwise), calling `step` (the
   heartbeat) before each arm, and keeps them unserved with a `result_ref` that commits to every
   binding and readout digest; `settle` serves them only when `RunJobs.outcome` says `succeeded`
   with exactly the staged attempt, `committed` and the same `result_ref`; a `cancelled` or
   `dead_letter` job, or a success of anything else, withholds them (`withheld:<reason>`, state
   `withheld`); every other kernel state, and unknown control, keeps them unserved. Every owner
   read settles first. No path serves a result the kernel has not committed.
4. **`EvaluationRunHandler`** (the `JobHandler`): reservation one attempt (the arms' own costs are
   their producers', cited by reference); heartbeat before reading, before each arm and after the
   last (a refused heartbeat, i.e. a lost lease or a cancelled root scope, keeps nothing staged and
   raises, so the scheduler records an unknown effect or the stopped attempt); a refused run is a
   known no-effect (`transient` when authority or a report is unavailable, else `payload`).
5. **Cutoffs at production.** Under a study protocol, only labels whose current version was
   recorded by its `label_cutoff` count (`resolved_truth(..., label_cutoff=)`; only later labels:
   `truth_after_label_cutoff`), and an emitted output counts only when the producer reports
   `Observation.features_at` at or before `feature_cutoff` (later: `feature_after_cutoff`;
   unreported: `feature_time_unreported`); both are `unknown_truth`, kept in the denominator. The
   current read (SP-READ) re-resolves truth under the same cutoffs. `evidence_cutoff` is not
   applied: label evidence refs carry no observation time (D-EVAL02A-4).
6. **Test worlds.** `run_world` moves a library protocol's instants to the world clock with the
   shared `retime` (order and gaps kept), so labels recorded by the fixture fall within the
   `label_cutoff`; `FixtureObservations.features_at` reports the protocol's `feature_cutoff`.
   Existing assertions are unchanged; their `produce` calls now stage, commit and settle.

## Consequences

- Guarded PostgreSQL tests prove: a run is a `normalize` child of the charter's root (no second
  root; `child_jobs` 1); its readouts are served only after `finish`; a lease lost during
  production (1 s lease, 2.5 s report) and a root cancel during production both leave the kernel in
  `reconciliation_hold` and the run unserved; an absent root records nothing.
- Owed: the G4 kind (D-EVAL02A-2), the evidence cutoff (D-EVAL02A-4); unchanged: ADR-246's other
  owed legs.

## Alternatives considered

- Recording the readout inside `run` (as SEM03B did): rejected, MAJOR-A.
- A second worker or a post-`finish` hook in the scheduler: rejected, one scheduler only.
- Dropping a row whose feature is late: rejected, it breaks all-opportunity conservation.

## Revisit trigger

A G4 evaluation kind, a durable evaluation store (a settlement that survives restart), or feature
and evidence times carried by their own owners.
