# ADR-120: RB7's kept scope exempts only the controller's own ledger, and its rechecks run at READ COMMITTED

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** OPS01 (118), repair round 6 after the review and audit of ADR-119
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-119 §2 (which G4 rows of the kept scope are control-plane state), §3 (the
  headroom claim), §7 (what makes a scope-keyed column unverifiable) and ADR-118 §1's last
  sentence ("the scope's G4 rows ... continue by design"). ADR-110 to ADR-119 stay as written;
  this record states the corrections.
- **Spec:** G5 §3 (`request_context.loss_or_expiry`: "RB7 reset/readmission or offline applies";
  the RB7 row "do not restore old data for service ... with explicit history/replay loss"),
  G5-OPS-02 (oracle "fresh admitted scope only"), J1 §3 (lock order; `job`, `lease_scope`,
  `root_budget`, `effect_witness_binding`), G2 `worker_lease`, AM-02 (ADR-014: the validated
  writer's tenantless path).

## Context

The independent review and audit of round 5 (c6d3ee4f..4a2c8126) found:

- **MAJOR 1.** `CONTROL_PLANE_COLUMNS` excluded *every* row of `j1_contract.job`,
  `j1_contract.lease_scope`, `g2_contract.worker_lease` and `j1_contract.effect_witness_binding`
  for the kept scope, although ADR-119 §2 meant only the controller's own root budget. A tenant's
  G4 job (of any other root ledger, tenant t1 or t2) registered in the controller's scope before
  the loss passed the control-only check, RB7 completed, and `claim(job, context(ops, new epoch))`
  succeeded: pre-loss work replayed after RB7 (G5: explicit history/replay loss; fresh admitted
  scope only).
- **MAJOR 2.** The in-lock rechecks (the kept T1, the finalize) are race-free only at READ
  COMMITTED, and nothing pinned it. On a connection whose default is REPEATABLE READ a
  `commit_point` for the kept scope committed while the finalize waited on its `FOR UPDATE` was
  invisible to the finalize's snapshot, and RB7 completed and released.
- **MINOR (mutants).** Surviving mutants: M04 (an unset/empty tenant context accepts any tenant's
  decision), M02/M02b (a G3 document recorded exactly at the fence), M14/M14b (fence time taken
  from the earliest fence of any deployment), M05 (schema `USAGE` dropped), M06/M07
  (`platform_contract.publication` or `engine_p2.artifact_version` treated as control-plane),
  M08 (kept T1 without `FOR UPDATE`), M10 (finalize checks before its locks), M17 (schemas
  starting with `p` skipped).
- **MINOR 4.** Tenantless F1 decisions can be written by any validated-writer session whatever its
  tenant (AM-02), and the citation rule's tenant clause follows the controller connection's
  `app.tenant_id`, not the operator grant's tenant.
- **MINOR 5.** Under the BYPASSRLS controller role, `retired_sql`, `fenced_sql`,
  `lost_context_fence` and `readmission_record` read `j1_contract.document` without pinning
  `tenant_id IS NULL`.
- **NIT 6.** ADR-119 §3's "no RB7 can leave an epoch that wedges every later one" is false at the
  limit.
- **NIT 7.** An `integer` `scope_id` column anywhere made every RB7 refuse with the misleading
  `prepare_not_committed`.

## Decision

1. **Only the controller's own root ledger's G4 rows are control-plane (MAJOR 1).**
   `CONTROL_PLANE_COLUMNS` now holds only the columns all of whose rows are the controller's:
   `g2_contract.control_scope`, `j1_contract.control_intent`, `j1_contract.control_mirror` and
   `j1_contract.recovery_floor` (controller-owned ceilings per scope and incarnation, D-OPS01-6).
   The four G4 columns move to `LEDGER_ROWS`, where a row is control-plane only when it belongs to
   the controller's own root budget ledger `L`; `kept_scope_data` / `require_control_only` take
   `ledger_id=L`, and every other row of those tables for the kept scope `S` counts as data.
   *How `L` is identified.* `L` is the RB7 request's `budget_ledger_id` (every scope context and
   the deployment mutation must carry the same one, `DeploymentRequest.problems`). Every RB7 step,
   in the same transaction as each control-only check, runs `require_root_claim(conn, L,
   controller.budget_scope_id, claim)`, which proves `L`'s root job is in the controller's budget
   scope and is the controller's own current claim (so a request naming another ledger is refused
   before the check). The deny and finalize pass `DeploymentMutation._ledger` (the deployment
   mutation's `budget_ledger_id`); the kept T1 passes its scope mutation's.
   *The exact predicates* (row `t` of the kept scope, `t.scope_id = S`; each predicate is wrapped
   `NOT coalesce((...), false)`, so a NULL never exempts a row):
   - `j1_contract.job`: `t.root_ledger_id = L` (the job's root budget, a foreign key to `root_budget`);
   - `g2_contract.worker_lease`: `EXISTS (job j: j.root_ledger_id = L AND j.scope_id = t.scope_id
     AND j.job_id = t.job_id)`;
   - `j1_contract.lease_scope`: `EXISTS (job j: j.root_ledger_id = L AND j.scope_id = t.scope_id
     AND j.lease_key = t.lease_key) AND (t.current_job_id IS NULL OR EXISTS (job j:
     j.root_ledger_id = L AND j.scope_id = t.scope_id AND j.job_id = t.current_job_id))`;
   - `j1_contract.effect_witness_binding`: `t.root_ledger_id = L` (its
     `FOREIGN KEY (executor_job_id, root_ledger_id)` to `job` makes the executor one of `L`'s jobs).
   A caller that may not read every column these predicates read (`job.job_id`,
   `job.root_ledger_id`, `job.lease_key`, `worker_lease.job_id`, `lease_scope.lease_key`,
   `lease_scope.current_job_id`, `effect_witness_binding.root_ledger_id`, and `USAGE` on
   `g2_contract`/`j1_contract`) gets all four columns as unverifiable (fail closed); row security
   on `job` is already part of `job.scope_id`'s own verdict. A pre-loss job of any other ledger in
   `S` therefore refuses RB7 (`kept_scope_holds_data`, 409) before anything is written: the
   deployment stays denied and the job cannot be claimed (the real gate denies). ADR-118 §1's
   sentence "The scope's G4 rows (root ledger, job, lease) are not 'data for service'; they
   continue by design" is corrected to: the controller's own root ledger's rows continue by
   design; any other ledger's rows in the scope are pre-loss work and keep the deployment offline.
2. **Every protocol transaction runs at READ COMMITTED (MAJOR 2).** `ControlSession.transaction`
   issues `SET TRANSACTION ISOLATION LEVEL READ COMMITTED` as the first statement of each new
   transaction (after psycopg's `BEGIN`, before any snapshot), whatever the connection's default
   (`default_transaction_isolation` or psycopg's `isolation_level`). Inside a caller's open
   transaction (a savepoint, whose level is already fixed) it refuses unless that transaction is
   READ COMMITTED (`isolation_not_read_committed`). *Why set, not only refuse:* the controller owns
   its pinned connection; forcing the level makes the result independent of how the connection was
   configured, and the refusal covers the one case it cannot change. *Why READ COMMITTED:* every
   protocol transaction locks rows and then checks what the locks serialize. At READ COMMITTED
   each statement after a lock wait takes a new snapshot and sees what the blocking writer
   committed; at REPEATABLE READ or SERIALIZABLE the snapshot is the first statement's (in T1,
   `_authenticate` runs before the row lock), and a writer holding only KEY SHARE (any foreign-key
   insert into `control_scope`) does not make the later `FOR UPDATE` fail, so the committed row
   stays invisible to the check.
   *Audit.* Every transaction of RB7 and of the per-scope protocol goes through
   `ControlSession.transaction` (`global_deny`, `fence_abandoned`, the deny, retirements, every
   admission/rebaseline T1, T2, the ready-write recheck, T3, the deployment finalize, the
   `_recheck` reads and the recovery reads in `recovery.py`), so all are pinned; no other
   transaction in `engine/current_control` waits for a lock and then checks. The release gate runs
   in its caller's transaction and never waits (`pg_try_advisory_xact_lock_shared`); it is not an
   RB7 transaction and is unchanged. The workbench reads `lost_context_fence` in a short
   transaction on the session connection before the session opens; it holds no row lock.
3. **No tenant context accepts only tenantless citations (mutant M04).** Unchanged code: with
   `app.tenant_id` unset or empty, `nullif(current_setting('app.tenant_id', true), '')` is NULL, so
   only tenantless records, documents and memberships are "this deployment's". The production
   controller sets no tenant context, so it cites tenantless decisions only; a test pins it.
4. **Tenantless citations and the operator grant's tenant (MINOR 4; recorded, AM-02 unchanged).**
   AM-02's writer path (`shared_writer_insert`, ADR-014) lets the validated writer insert a row
   with `tenant_id IS NULL` from a session of any tenant context, so a tenantless F1/F6 decision
   cited by RB7 may have been authored by a session acting for any tenant; the explicit tenant
   clause (ADR-119 §8) compares a tenant-carrying citation with the *controller connection's*
   `app.tenant_id`, which nothing binds to the tenant of the operator grant that authorized the RB7.
   Neither is a round-5 regression. The owner that must bind each citation to the operator grant's
   tenant (and to its authoring identity) is the RB7 preparation route (D-OPS01-7), with the
   writer's operational grants (D-AMEND01-2) and the staged human decisions (D-OPS01-10); dated
   notes record it.
5. **G5 evidence is tenantless (MINOR 5).** `retired_sql`, `fenced_sql`, `lost_context_fence` and
   every document read of `readmission_record` (the readmission head, its control mutation, the
   retirement and readmitted/rebaselined-scope lists) pin `tenant_id IS NULL`; the controller
   records all G5 evidence tenantless (`record_document`). Defense in depth: a tenant-carrying
   look-alike document is ignored even by a BYPASSRLS caller.
6. **Epoch headroom, stated exactly (NIT 6; claim corrected, code unchanged).** ADR-119 §3's
   sentence "no RB7 can leave an epoch that wedges every later one" is false at the limit and is
   replaced by: a definition's epoch is at most `POLICY_EPOCH_LIMIT = 2**62` and a kept baseline
   advances at most `POLICY_EPOCH_STEP = 2**32`, so from epoch 0 more than `2**30` RB7s each taking
   the maximal step are needed to reach the limit, and an RB7 that reaches it is accepted. Once a
   kept scope's epoch is at the limit (or was seeded at or above it), every later RB7 refuses
   typed (`policy_epoch_not_advanced` or `policy_epoch_no_headroom`, 409) before anything is
   written, and the deployment stays offline until an operator lowers the epoch out of band; the
   `bigint` column is never overflowed and no refusal is untyped. Making the original claim true is
   impossible with any static cap (ADR-119's own alternatives section), so the claim is corrected
   rather than the code changed.
7. **A column the catalog cannot compare is unverifiable (NIT 7).** A scope-keyed column whose type
   is not `text` or `varchar` (resolved through any chain of domains) is reported unverifiable, so
   RB7 refuses `kept_scope_unverifiable` (503) instead of failing the comparison untyped. Schema
   `USAGE` remains part of readability (mutant M05 now killed).
   *The rule's limits (recorded).* The check finds scope-keyed storage only as a column of an
   ordinary or partitioned table named `scope_id` or carrying a foreign key to
   `g2_contract.control_scope`. It does not find a materialized view, a scope ID embedded in JSONB
   or an array, or a differently named column without such a foreign key. No installed migration
   creates any of these (the review's catalog probe). Future migrations that add scope-keyed
   storage must use a `scope_id` column or a foreign key to `control_scope`, or extend this check
   (D-OPS01-7 dated note).

## Equivalent mutants (argued)

Receipts: `docs/build/reports/OPS01-proof/repair-round-6-mutants.json` (runner
`repair-round-6-mutate.py`): every review survivor listed in the context (M02, M04, M05, M06, M07,
M08, M10, M14, M17) is killed by a new test; the fixes' reverts, each new check's removal and each
ledger predicate's inversion are killed; two mutants survive and are argued equivalent:

- **`remove-lease-scope-current-job-clause`** (exempt a lease scope whose lease key one of the
  controller's jobs holds, whatever its current job). The clause matters only for a lease scope
  of `S` whose `current_job_id` names a job of another ledger; the foreign key
  `(current_job_id, scope_id)` to `job(job_id, scope_id)` puts that job in `S` too, and the job
  row is itself data (`t.root_ledger_id <> L`). So the mutant can change which columns
  `kept_scope_data` names but never whether RB7 refuses; the clause is kept so the report names
  the lease too.
- **`remove-null-guard`** (`NOT (pred)` instead of `NOT coalesce((pred), false)`). Every
  predicate is a conjunction of `EXISTS`, `IS NULL` and equalities over `NOT NULL` columns
  (`job.root_ledger_id`, `effect_witness_binding.root_ledger_id`) against a non-NULL parameter
  (`ledger_id` is checked text), so none is ever NULL; the guard keeps a later nullable column from
  silently exempting a row.

M12 (missing control row reads as control-only) and M16 (partitioned parents not scanned) stay
argued as in the review: T1 refuses `scope_absent` and the deny reads the epoch first; no
installed table is partitioned, and a partition's rows are scanned in the partition itself.

## Flagged test changes (intent kept)

- `kept_scope_data` takes `ledger_id`: every existing call (`test_rb7_kept_scope_baseline_pg.py`,
  `test_cross_scope_operations_pg.py::test_rb7_over_http_refuses_while_the_kept_scope_holds_data`)
  passes the world's own ledger (`w.ledger` / `w.control.ledger`); expected values unchanged.
- `test_every_installed_scope_keyed_column_is_checked`: its catalog assertion now covers
  `CONTROL_PLANE_COLUMNS | set(LEDGER_ROWS)` (the G4 columns moved, not removed); docstring
  updated.
- `test_rb7_refuses_while_the_kept_scope_holds_data`: two kinds added
  (`platform_publication`, `artifact_version`); the existing nine unchanged.
- `test_rb7_cites_only_decisions_recorded_after_its_fence`: one case added
  (`principal_at_the_fence`, refused); the existing cases unchanged. Its helper `_use` accepts a
  tenantless record (`tenant=None`).
- New support helpers `mirror_controller_scope` and `refusal_code`
  (`tests/support/current_control.py`) for the new test files; the existing files keep their own
  private copies.
- `test_rb7_never_retires_the_controllers_own_budget_scope` moved, unchanged in its assertions,
  from `test_rb7_resumption_pg.py` (one database per module) to `test_rb7_controller_scope_pg.py`
  (one database per test). In the shared database the earlier tests' `ControlWorld`s had each
  registered a root job in the controller scope under their own ledgers; with §1 those are
  another ledger's pre-loss work, so its RB7 was correctly refused `kept_scope_holds_data`. Its
  intent (the controller scope is kept, not retired, and recorded as kept) needs a controller
  scope that is control-only, i.e. one deployment's world per database, as in the other
  kept-scope modules.
- No fixture digest, pinned value or expected value changed.

## Consequences

A kept controller scope is control-only exactly when it holds no row but its control rows and the
G4 rows of the controller's own root ledger; any other job, lease or effect binding there keeps
the deployment offline, as G5 sanctions. RB7's rechecks no longer depend on how the controller's
connection was configured. G5 evidence reads ignore tenant-carrying look-alikes. Cost: three more
correlated `EXISTS` probes per check (on primary or unique keys) and one privilege query. Still at
their gates: the RB7 preparation route that designates a control-only controller scope and binds
citations to the operator grant's tenant (D-OPS01-7), the operational controller role's grants
(D-AMEND01-2, OPS04), the witness service (D-OPS01-4), cross-request resume (D-OPS01-8) and the
staged RB7 with the recovery owner's decisions (D-OPS01-10). The shipped runtime connects nothing:
every operations route is still a typed 503.

## Alternatives considered

- **Refuse a non-READ COMMITTED connection instead of setting the level:** rejected; the
  controller owns its pinned connection, and refusing would turn a configuration detail into a
  recovery outage. Kept for the nested (savepoint) case, where the level cannot change.
- **Retire or reassign another ledger's jobs in the kept scope during RB7:** rejected (writes the
  G4 kernel's state, which this ticket does not own; G5 sanctions offline).
- **Exempt the G4 rows by tenant (`tenant_id IS NULL`):** rejected; the controller's own root job
  carries a tenant in the fixtures and nothing in J1 marks controller jobs by tenant. The root
  ledger is what `require_root_claim` already binds to the controller's claim.
- **Make ADR-119 §3's claim true with a moving bound:** rejected; any static cap wedges once
  reached, and an unbounded epoch overflows the `bigint` column.

## Revisit trigger

The G4 kernel adds a job owner other than the root ledger, a migration adds scope-keyed storage
outside the catalog rule (§7), the operational controller role gets its grants, or D-OPS01-7's
preparation route binds citations to the operator grant.
