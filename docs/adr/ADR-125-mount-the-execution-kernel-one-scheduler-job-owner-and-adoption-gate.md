# ADR-125: Mount the execution kernel: the one scheduler, the job owner and the budget-adoption gate

- **Status:** Proposed
- **Date:** 2026-12-02
- **Ticket:** OPS02 (120)
- **Requirement ids:** REQ-JOB-0001 (engineered and fixture-verified layers only; the
  staging-verified and live-executed layers stay at their gates)
- **Amends:** ADR-106 §2 and ADR-110/112's flagged importer test (`engine.execution` gains three
  production importers); ADR-104 §5's presentation map (four more G4 states, §5 below);
  FUND06's `transactions._limits` becomes the public `Limits.from_json` (same behaviour)
- **Spec:** docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md
  (incl. the 2026-12-02T08:45:20Z dispatch note); packet `docs/build/planning/v09/packets/OPS02/`
  (`contracts.json`, `prose.md`, `requirements-owner.json`)

## Context

FUND06 landed the one job, lease/fence, effect-identity and original-root budget kernel
(`engine.execution`) disabled; OPS01 landed the real current-control witness
(`engine.current_control.ReleaseGate`); ADMIN01B the shared HTTP command protocol. OPS02 owns
26 operations (ARCH-C11 jobs, ARCH-C12 budgets, C201-UI10 politeness and capacity, C201-UI16
budgets, costs and work) and must mount that one kernel, never a second scheduler, budget
ledger, lease authority or effect writer. LEDGER F-018 (six J1 tenant tables without row
security, `job` and `outbox` among them) has not been raised with the operator, and the approved
G4 transition table (section 3 plus B57) has no operator pause, resume or queued-deadline
transition.

## Decision

1. **Layers.** `engine.execution` gains read-only snapshots (`inspection`: `read_job`,
   `list_jobs`, `read_attempts`, `read_journal`, `read_ledger`, `list_ledgers`,
   `read_ledger_journal`, `due_jobs`, `expired_claims`, `stored_policy_epoch`) and the budget
   adoption check (`adoption`). New package `engine.scheduling` (layer `scheduling → execution,
   control`): `JobWorker`, the one scheduler, and `JobHandler`, what a job kind's owner
   supplies. New edge `workbench → execution` for `engine.workbench.jobs` (the job owner). No
   new database object, grant, role or policy.
2. **The worker.** One tick reclaims expired claims (`reclaim`: fence + 1, reservation kept
   unknown, reconciliation hold), then dispatches due jobs of installed kinds whose root ledger
   is adopted (`claim`, then `require_adopted` under its locks, one transaction; every due
   candidate is tried, a refused or faulty one never hides a later one), runs the handler with a
   compare-and-set heartbeat, and records with `finish` or, for a cancelled job,
   `complete_cancellation`. A handler that stops without an observed outcome (a failure, or a
   heartbeat refused after a cancellation or reclaim) records an unknown effect, never a guessed
   no-effect; a cancelled job whose holder's lease ran out with no outcome is recorded the same
   way, so it is never wedged; after a reclaim the kernel refuses the stale fence and nothing is recorded. Wake-ups
   coalesce in one event and none is lost (each tick reads due jobs from the database). The
   worker binds its witness to its own connection and scope and sets its tenant as the session's
   `app.tenant_id`. No production entry point starts it and no job kind has a handler yet.
3. **Budget adoption (D-FUND06-5's code leg).** A root is adopted exactly when its latest
   `j1_contract.budget_decision` revision is a `J1.BudgetDecision` of that ledger adopting exactly
   its `G4.Limits` document, by an appointed budget owner (a principal set passed in by the mount:
   a human appointment, never inferred; empty in the shipped runtime), unexpired, and the limits'
   `adoption_ref` names one of the ledger's decisions. The worker never claims, and reconcile never
   charges, an unadopted root. Budget decision commands (`arch_c12_5`, `c201_ui16_6`) are decoded,
   resolved (404), head-checked (409), revision-checked (412) and must restate the approved limits
   exactly (422 `limit_change_unsupported`: no G4 transition revises limits, `authority_to_increase`
   is false); then an unappointed caller is 403 and an appointed one 503
   `source_gate_unavailable` (a `J1.BudgetDecision` cites a source gate and fully known cash, and
   no source-gate owner exists). Nothing is recorded by any command.
4. **The job owner.** `JobsOwner` installs `arch_c11_4..8`, `arch_c12_5` and `c201_ui16_6` through
   `CommandRegistry.with_handler` under the one purpose `operations execution` (ADR-124 §3) and
   serves 15 reads. Each act opens a fresh connection at READ COMMITTED with a 2 s lock timeout and
   the grant's tenant as transaction-local `app.tenant_id`, builds a `CurrentContext` from the
   witness bound to that connection and the scope's stored policy epoch, and calls the kernel. A
   job command runs only under its own original root (409 `budget_root_differs`), and its receipt
   view is read inside the act's transaction, so nothing after the commit can look like a refusal.
   Cancel is the kernel's `cancel` of the job's whole cancellation scope (authority: the command's
   identity). Reconcile first reserves one `requests` unit (new kernel `reserve_lookup`), then asks
   the kind's reconciler (the effect owner, never the request); `reconcile` settles that
   reservation and refuses (`attempt_changed`) a finding about another attempt
   (`expected_attempt_id`). An unanswered lookup is charged and the job stays held; a settlement
   that fails after the lookup leaves the command's outcome unknown. Retry wakes the
   scheduler for a due queued job only. Pause and resume resolve the job, then refuse 422
   `g4_transition_unapproved`. `c201_ui10_1`/`_3`/`_4` and `c201_ui16_7` (origins, rate policies,
   circuits, work assignment) are not implemented in this run and not installed (reads 503,
   commands the protocol's 503); stage capacity, cost readouts and work items answer an unknown
   frame. This is owed OPS02 work, not a design decision (D-OPS02-3). The provider seams `target_head` (job heads) and `budget_root` (the
   kernel's `root_budget_state`) are the owner's; `reconcile_absence` stays unknown.
5. **Readings.** `Operation.state` presents every G4 job state: the three E201 names plus
   `ready`/`retry_wait` → `waiting`, `dead_letter` → `failed`, `quarantined` → `blocked`
   (`producer_state` keeps the exact G4 state). A job's projected `JobSpec.state` is its current
   sidecar state (the stored document records the admitted one); the lease `holder_id` is the
   claiming attempt; journal documents are unversioned refs (no fabricated version); a job's
   `effects` is its one logical effect; the job head version is
   `<state>.f<fence>.a<attempts>.g<generation>` with the digest of that head; the effects read
   lists every job of the job's cancellation scope; the ledger read (`arch_c12_4`) is the current
   snapshot only (`ledger_snapshots_not_retained`); ledger history omits reconciliation lookups
   (`reconciliation_lookups_not_journaled`); history actors are `you` for the reader's own retained
   command, else unnamed.
6. **Mounted view.** `frontend/src/jobs/jobs-panel.tsx` on `/workbench/operations` through the one
   command client; closed predicates in `src/api/jobs.ts`; the capacity, cost and work frames are
   read only when shown.
7. **Grants (F-018).** None. The tests act as the installation owner (or OPS01's fixture controller
   role) in throwaway databases; the runtime role, minimum grants and the `require_row_security`
   extension wait for the operator's F-018 decision (D-OPS02-1).

### Flagged test change (intent kept)

`tests/engine/execution/test_disabled_kernel.py::test_nothing_in_production_mounts_or_imports_the_kernel`
now permits `engine.scheduling` and `engine.workbench.jobs` to import `engine.execution`, forbids
any importer of `engine.scheduling`, and asserts `Runtime.jobs` defaults to `None`.

## Consequences

- REQ-JOB-0001's engineered and fixture-verified legs run on the actual mounted code: the worker in
  process and as a SIGKILLed separate process, concurrent workers on one root, stale holders,
  heartbeats, cancellation while running, the real release gate, the implemented routes and the
  mounted view over a real PostgreSQL installation. Staging (actual roles, transport, environment) and live
  layers stay owed (D-OPS02-6, D-OPS02-7).
- Open: the shared protocol refuses every command under an exhausted root, so a job whose root
  is out of attempts can be neither cancelled nor reconciled over HTTP (D-OPS02-8).
- The shipped runtime connects nothing: every one of the 26 routes is a typed 503.

## Alternatives considered

- **Pause as `running → suspended` at a checkpoint:** rejected; `suspended` has no exit in the
  approved table, so a pause could never be resumed (D-OPS02-2 asks the operator).
- **Writing a `J1.BudgetDecision` from the command:** rejected; it would fabricate the source gate
  and cash fields and stand in for a human budget owner.
- **An in-memory job state for the browser server:** rejected as a second kernel; the browser
  server starts a throwaway PostgreSQL installation and mounts the real owner.
- **Granting runtime DML or EXECUTE now:** rejected until the operator decides F-018.

## Revisit trigger

The operator decides F-018 (runtime grants), amends the G4 table (pause, resume, queued deadline),
appoints a budget owner with a source gate (H104), or the first job kind's owner installs a
handler and reconciler.
