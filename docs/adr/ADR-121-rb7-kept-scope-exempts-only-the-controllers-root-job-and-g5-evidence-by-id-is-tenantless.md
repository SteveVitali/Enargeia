# ADR-121: RB7's kept scope exempts only the controller's root job, and G5 evidence read by ID is tenantless

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** OPS01 (118), repair round 7 after the review of ADR-120
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-120 §1 (which G4 rows of the kept scope are control-plane state, and which
  columns the readability check covers) and §5 (which G5 evidence reads are tenantless). ADR-110
  to ADR-120 stay as written; this record states the corrections.
- **Spec:** G5 §3 (the RB7 row: "do not restore old data for service ... with explicit
  history/replay loss"), G5-OPS-02 (oracle "fresh admitted scope only"), J1 §3 (`job`,
  `root_budget`, `lease_scope`, `effect_witness_binding`), G2 `worker_lease`, G4 (child jobs
  share their root's ledger), AM-02 (ADR-014).

## Context

The independent review of round 6 (cc57f038; probes ported in this round) found:

- **MAJOR.** ADR-120 §1 exempted every job of the controller's root budget ledger `L`. The G4
  kernel (`engine/execution/transactions.py` `_require_parent`, `_admit_child`) admits a *child*
  under `L` from any session acting for the scope and the root's tenant (same scope, tenant,
  ledger and cancellation scope as the parent). A child registered in the kept scope `S` before
  the loss passed `kept_scope_data`, RB7 completed, and `claim(child, ...)` at the new epoch
  succeeded: pre-loss work replayed.
- **MINOR m2.** Once the controller's root moves to a new ledger, the previous (terminal)
  controller root's rows in `S` are data to every later RB7, with no typed escape and no owner
  (ADR-120's flagged test move is the same wedge in miniature).
- **MINOR m3.** The nested isolation refusal was pinned only for REPEATABLE READ (mutant F,
  "also accept SERIALIZABLE", survived).
- **NIT n4.** `_LEDGER_READABLE` typed only some of the columns the predicates read; a missing
  privilege on another (`lease_scope.current_job_id`, `effect_witness_binding.root_ledger_id`)
  raised an untyped error (`prepare_not_committed`). Mutants D1, D2 survived.
- **NIT n5.** The `tenant_id IS NULL` pin of ADR-120 §5 was not applied to the G5 evidence reads
  that look a document up by exact ID.
- Mutant A (the ledger subquery without `j.scope_id = t.scope_id`) survived; H, O, Q, R were not
  run by the reviewer.

## Decision

1. **Only the controller's root job and its own rows are control-plane (MAJOR).** In the kept
   scope `S`, a G4 row is control-plane state only when it is the root job of the controller's
   root budget ledger `L`, or one of that root job's own rows; every other row, every child of
   that root job included, is pre-loss work, hence data, and RB7 refuses
   `kept_scope_holds_data` (409) before writing anything.
   *Identifying the root job.* `L` is identified as in ADR-120 §1 (the request's
   `budget_ledger_id`). Its root job is `root_budget.root_job_id` for `ledger_id = L` (J1:
   `root_job_id` is `NOT NULL UNIQUE` and references `job`; the kernel writes it once, when it
   opens the ledger for the root job, and never updates it). That is exactly the job
   `require_root_claim(conn, L, controller.budget_scope_id, claim)` proves is the controller's
   current claim (`JOIN root_budget b ON b.root_job_id = j.job_id WHERE b.ledger_id = L`, then
   `job.job_id = claim.job_id` and `job.scope_id = controller.budget_scope_id`), and every
   control-only check runs in the same transaction, after that guard, which holds the root
   ledger row `FOR SHARE` (the kept T1 and the finalize; the deny's check also follows its
   `_guard`). The predicates read the same join in the same statement as the check.
   *The exact predicates* (row `t` with `t.scope_id = S`; `R(t)` is
   `SELECT 1 FROM j1_contract.root_budget b JOIN j1_contract.job j ON j.job_id = b.root_job_id
   WHERE b.ledger_id = L AND j.scope_id = t.scope_id`; each predicate is wrapped
   `NOT coalesce((...), false)`):
   - `j1_contract.job`: `EXISTS (R(t) AND j.job_id = t.job_id)` (the row is the root job);
   - `g2_contract.worker_lease`: `EXISTS (R(t) AND j.job_id = t.job_id)` (its `job_id` is the
     root job's; `worker_lease.job_id` is its primary key, so one row);
   - `j1_contract.lease_scope`: `EXISTS (R(t) AND j.lease_key = t.lease_key) AND
     (t.current_job_id IS NULL OR EXISTS (R(t) AND j.job_id = t.current_job_id))` (the root
     job's lease key, held by nobody or by the root job);
   - `j1_contract.effect_witness_binding`: `EXISTS (R(t) AND j.job_id = t.executor_job_id)`
     (the root job executes it; `FOREIGN KEY (executor_job_id, root_ledger_id)` to
     `job(job_id, root_ledger_id)` then makes its ledger `L`).
   `j.scope_id = t.scope_id` keeps the exemption to the root job's own scope: an effect binding's
   scope is its effect's, not its executor's, so a binding in another scope that the root job
   executes is that scope's data (this kills review mutant A; see below).
   A child that shares the root's lease key shares its (exempt) lease scope, but the child's job
   and worker-lease rows are data, so RB7 still refuses. The controller registers no child jobs
   (nothing under `engine/current_control` or `engine/workbench` calls `register_job`), so this
   never refuses a controller's own work. The kernel is unchanged; G5 sanctions offline. Who may
   register children under the controller's ledger is the operational job owner's (D-FUND06-1
   dated note).
2. **A previous controller root stays data: recorded, not guessed (m2).** No durable record
   identifies a previous controller root of this deployment:
   - `root_budget` carries no controller binding (ledger, root job, limits, spend, certainty);
   - `G5.ControlMutation` evidence (reached through `control_intent`) carries `budget_ledger_id`,
     so it shows that the ledger's root held the controller's claim when one mutation of one
     scope was prepared; but it is keyed by the mutated scope, not by deployment or controller;
     a root that never prepared a mutation has none (the probe's case); and nothing records a
     *rotation* (that the controller retired that root and the current one succeeds it), so a
     "previous" root cannot be told from a second, concurrent controller root over the same
     budget scope;
   - proving such rows "terminal and never claimable under lock" would take job and lease locks
     after `require_root_claim`'s ledger lock, against J1 §3's lock order
     (cancellation scope → lease scope → job → root ledger).
   So the current fail-closed behaviour stays: a previous controller root's job, worker-lease and
   lease-scope rows in `S` are data, and every later RB7 refuses `kept_scope_holds_data` (typed,
   409, nothing written, the deployment stays denied) until those rows leave the scope. The
   owners: the RB7 preparation route that designates the controller scope (D-OPS01-7) and the
   operational job owner that mounts the kernel and owns the controller's root lifecycle
   (D-FUND06-1, OPS02) must provide controller-root rotation that keeps RB7 possible: a durable,
   controller-bound record of each controller root and its retirement, or a rotation that moves
   the old root's rows out of the controller scope (for example a fresh controller scope per
   root, designated through D-OPS01-7), so a later RB7's check can exempt only provably
   terminal rows of recorded former roots. Dated notes on both rows. A test pins the refusal
   (`test_a_previous_controller_root_left_in_the_kept_scope_keeps_rb7_refused`).
3. **Every column and table the predicates read is part of readability (n4).** `LEDGER_COLUMNS`
   lists every column the predicates read besides each table's own `scope_id` (which has its own
   verdict): `worker_lease.job_id`, `effect_witness_binding.executor_job_id`, `job.job_id`,
   `job.lease_key`, `job.scope_id`, `lease_scope.current_job_id`, `lease_scope.lease_key`,
   `root_budget.ledger_id`, `root_budget.root_job_id`. `LEDGER_TABLES` lists the tables read
   through a subquery (`job`, `root_budget`). Unless the caller has `USAGE` on both schemas,
   `SELECT` on every listed column (resolved through the catalog by OID, so a missing privilege
   is a `false`, never an error, and a missing column fails the count) and sees every row of
   both tables (row security as in `_SCOPE_COLUMNS`: disabled, bypassed, or owner without
   `FORCE`), the four G4 columns are unverifiable and RB7 refuses `kept_scope_unverifiable`
   (503). `job.root_ledger_id` and `effect_witness_binding.root_ledger_id` are no longer read.
4. **G5 evidence read by exact ID is tenantless (n5).** A document ID is a global primary key,
   so the only look-alike at an exact ID is a tenant's document holding it first (a squat).
   Per read:
   - `recovery.fence_recorded`, `recovery.fence_evidence`: pinned (`tenant_id IS NULL`).
   - `recovery.fence_recorded_at`: its first step is `fence_evidence` (pinned); its second read
     takes `created_at` of the same primary-key row, which `fence_evidence` has just shown is
     tenantless; documents are immutable (`immutable_document` trigger), so the pin there is not
     needed and is not added (a removal mutant there would be equivalent).
   - `deployment.DeploymentMutation.require_held` (the deployment mutation's evidence): pinned.
     Reachable without it: after a lost commit acknowledgement of the deny (its body ran, the
     commit did not land) a tenant document written at the evidence ID with the exact
     fingerprint made `require_held` report the deny held.
   - `deployment.DeploymentMutation.deny` (evidence already at the ID): a tenant document there
     reads as no fingerprint, so the deny refuses `fingerprint_conflict`, never `already_prepared`.
   - `deployment.DeploymentMutation._commit_retirement` (a lost commit acknowledgement): pinned,
     with the record type; a tenant document at the retirement ID is no retirement, so the step
     is `retire_unknown` and the scope is not recorded as retired.
   - `workbench.operations.database` `_fence` and the RB7 plan-scope read: pinned, as defense in
     depth. Not reachable otherwise: every `control_intent` row is written by the controller's
     T1 in the same transaction as its own tenantless evidence at that ID (a squatted ID makes
     the insert fail and T1 roll back), `control_intent` is controller-only state (the trust
     `CONTROL_PLANE_COLUMNS` already rests on) and documents are immutable, so the removal
     mutants there are equivalent.
   One test plants a tenant look-alike for the fence reads; others for the deployment evidence and
   the retirement lookup (`tests/engine/current_control/test_g5_evidence_ids_pg.py`).
5. **The nested isolation refusal at every level (m3).** No code change: a new test refuses a
   protocol savepoint inside a caller's transaction at REPEATABLE READ and at SERIALIZABLE
   (`isolation_not_read_committed`) and shows the session stays usable.
6. **A blank-padded `character(n)` scope column is unverifiable (mutant H).** No code change:
   ADR-120 §7 already accepted only `text`/`varchar`; a `character(n)` column compares with a
   scope ID only after its trailing blanks are stripped, so a scope ID ending in a blank
   (`g2_contract.nonempty` allows one) is never found there. A test pins it.

## Mutants

Receipts: `docs/build/reports/OPS01-proof/repair-round-7-mutants.json` (runner
`repair-round-7-mutate.py`, source e53d5157): 31 mutants, 27 killed, 4 survived. Killed: the
inverse of §1 (every job of the controller's ledger exempt), the five §4 pins with tests, each of
the nine `LEDGER_COLUMNS` removals, each `LEDGER_TABLES` removal and the row-security clause, an
"any job of the scope" inversion, and the review's A, D1, D2, F, H, O, Q and R. The round-6
receipt set re-run is in `docs/build/runs/OPS01.md` (repair round 7).

Review A (the root-job subquery without `j.scope_id = t.scope_id`) is killed by
`test_the_root_jobs_rows_are_exempt_only_in_its_own_scope` (a binding in another scope executed by
the root job). Under ADR-120's ledger predicate it was equivalent at RB7's call sites only because
the kept scope is always the controller's budget scope; `kept_scope_data` is public and its
contract names the scope.

The four survivors, each argued equivalent:

- **`remove-ledger-column-count`** (`count(*) = N` dropped from the column check): equivalent on
  every installed schema (all listed columns exist); it guards a later migration that drops or
  renames one.
- **`remove-lease-scope-current-job-clause`** (as ADR-120 argued, now under the root-job
  predicate): a lease scope of `S` whose current job is not the root job names a job in `S`
  (`FOREIGN KEY (current_job_id, scope_id)`), which is itself data, so RB7's verdict never
  changes; only the reported column list does.
- **The two workbench pins** (`fix-4-workbench-fence-intent-reads-tenant-documents`,
  `fix-4-workbench-plan-scopes-reads-tenant-documents`; §4): equivalent as argued there.

The round-6 mutants whose text this round replaced (each ledger predicate removed and inverted,
the null guard) are ported to the root-job predicates (`ported-r6-*`, receipts
`repair-round-7-ported-mutants.json`): 9 mutants, 8 killed; `ported-r6-remove-null-guard`
survives and stays equivalent as ADR-120 argued: every root-job predicate is a conjunction of
`EXISTS` and `IS NULL` tests (an `OR` of them in the lease-scope case), none of which is ever NULL.

## Flagged test changes (intent kept)

- `test_a_caller_that_cannot_read_the_ledger_columns_cannot_prove_control_only`
  (`test_rb7_kept_scope_jobs_pg.py`) is replaced by
  `test_a_caller_that_cannot_read_a_ledger_column_cannot_prove_control_only[<column>]`, one case
  per column the predicates read. The old test revoked only `job.root_ledger_id`, which the
  root-job predicates no longer read; its intent (a caller that cannot read what the predicates
  read cannot prove control-only, so the four G4 columns are unverifiable) is kept for every
  column now read, with the same expected value. The cases (and the row-security cases per
  table) are listed in the test (`READ_COLUMNS`, `READ_TABLES`), not taken from
  `LEDGER_COLUMNS`/`LEDGER_TABLES`: first parametrized from the code's lists, a removal mutant
  made its own case vanish (pytest usage error 4, no verdict); corrected before the receipts.
- The test helper `_effect_binding` takes an optional `scope` (default the kept scope, so existing
  calls are unchanged).
- No existing assertion, fixture digest, pinned value or expected value changed.

## Consequences

The kept controller scope is control-only exactly when it holds no row but its control rows and
the controller's root job's own G4 rows; a child of that root, another ledger's job or a previous
controller root keeps the deployment offline. Cost: one more join per probe (primary and unique
keys) and one catalog query. Still at their gates: the RB7 preparation route and controller-root
rotation (D-OPS01-7, D-FUND06-1), the operational controller role's grants (D-AMEND01-2, OPS04),
the witness service (D-OPS01-4), cross-request resume (D-OPS01-8) and the staged RB7 (D-OPS01-10).
The shipped runtime connects nothing: every operations route is still a typed 503.

## Alternatives considered

- **Exempt children of the controller's root that are terminal:** rejected; a terminal child
  still carries pre-loss state, proving "never claimable" needs locks against J1 §3's order, and
  the controller registers no children, so nothing legitimate is lost by refusing.
- **Refuse child registration under the controller's ledger in the kernel:** rejected here (this
  ticket must not change the FUND06 kernel); recorded for its owner (D-FUND06-1).
- **Exempt every ledger named by a `G5.ControlMutation` of the kept scope (m2):** rejected; it
  covers only roots that prepared a mutation, does not bind a deployment or record a rotation,
  and any validated-writer session can write a tenantless document (AM-02).

## Revisit trigger

The kernel binds child registration to the root's owner, a durable controller-root record or
rotation lands (D-OPS01-7, D-FUND06-1), a migration changes `root_budget`, `job`, `lease_scope`,
`worker_lease` or `effect_witness_binding`, or the controller starts registering child jobs.
