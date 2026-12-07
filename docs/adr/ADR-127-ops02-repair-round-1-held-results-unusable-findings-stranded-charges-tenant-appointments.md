# ADR-127: OPS02 repair round 1: held results, unusable findings, stranded lookup charges, tenant-bound budget-owner appointments, typed seam faults and refusal statuses

- **Status:** Accepted
- **Date:** 2026-12-07
- **Ticket:** OPS02 (120) repair round 1 (branch `ops02-fix1` from 47f6af78)
- **Requirement ids:** REQ-JOB-0001 (engineered and fixture-verified layers only; the
  staging-verified and live-executed layers stay at their gates, D-OPS02-6, D-OPS02-7)
- **Amends:** ADR-125 §3 (the appointed set is now tenant-bound `Appointment` values and adoption
  also needs the authority's active membership) and §5 (an `Operation` lists results only for a
  succeeded job); ADR-126 §1.5 (wording, see §6c), §4 ("Needs an appointed owner"), §12 M2 and §13
  N3 (the lookup charge and its residual), and `store._REFUSALS` (ADR-125 §4 implied a 409 default).
  ADR-125 and ADR-126 stay as written.
- **Spec:** docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md;
  packet `docs/build/planning/v09/packets/OPS02/` (`prose.md` sections 3, 4 and 17: "reconciliation_hold
  maps to outcome_unknown", the closed Problem statuses, "outcome unknown shows original effect and
  reconcile, never a reassuring failure retry"; `contracts.json` G4 semantic invariants and `/cases`)
- **Findings:** the independent review of 1fe7117a..35306930 (m1, m2, n1-n4) and the adversarial
  audit of the same range (F1-F5), both recorded in the run ledger (docs/build/runs/OPS02.md).

## Context

The review found no blocker or major; two minors (a held job's `Operation` listing the stopped
holder's result; a reconciler answer the kernel cannot settle charged on every reconcile and never
settling) and four nits. The audit found no unsafe path; two confirmed minors (ordinary lock
contention strands a lookup reservation; the unusable-finding case again), one reasoned minor
(budget-owner appointments are a flat principal set, not bound to a tenant or root), and two nits
(an open child in a hidden scope shows through its visible parent; non-timeout seam faults are
untyped). Every repair below is at the engineered and fixture-verified layer; the operator holds
stay exactly as they were (no runtime grant, role or policy, D-OPS02-1; `_require_budget_root`
unchanged, D-OPS02-8; pause/resume refused 422, D-OPS02-2; nothing connected in the shipped
runtime, every one of the 26 routes a typed 503).

## Decision

### 1. A held job lists no result (review m1)

`projection.job_operation` lists an attempt's `result_ref` only when the job is `succeeded`. A job
in `reconciliation_hold` (presented `outcome_unknown`) lists none, even when its stopped holder's
attempt document says `committed` with a result: operator decision B57 makes that word no success.
What the prose asks an unknown outcome to show is already served: the effect (`effects[0].state`
`unknown`, its finished attempt documents as `receipt_refs`), the failure `outcome_unknown` and the
reconcile action. The attempts read (`arch_c11_9`) still shows each attempt's own record, which is
history, not a result. Test: `test_held_and_cancelled_presentation_pg.py::test_a_held_job_lists_no_result_until_it_is_reconciled`
(the result appears once the effect owner finds the effect completed).

### 2. A finding the kernel cannot settle is an unanswered lookup (review m2, audit F2)

`completed` and `absent` settle a held attempt only with the effect owner's actual use: an exact
`Usage` (never a subclass) of known cash, never more than the attempt's reservation in any
dimension. New kernel checks, read-only: `RootLedger.can_settle(reservation_id, actual)` and
`settles_held(ledger, job_id, attempt_id, finding, actual)`. The reconcile command reads its root
in the same act that reserves the lookup and, after the lookup, turns any finding that
`settles_held` rejects into `Lookup("unknown", None)`, as `_looked_up`'s docstring promised. Such a
command is charged its own lookup once and answers 202 with the job still held (`outcome_unknown`);
its key settles, so a retry under a new key is a new lookup that may get a usable answer. A
`Lookup` and `Reconciler` docstring now say what a reconciler must return.

The already-charged lookup is not reused for the next command: a lookup is an external request,
each new one is charged (G4-JOB-27, "lookups are finite"; the kernel's `reconcile` docstring: "a
repeated `lookup_id` is a new lookup and is charged again (never free)"). What the repair removes is
the charge without progress: before, every retry was charged and then refused at settlement (503
`outcome_unknown`, the key wedged); now each one either settles or is an honest unanswered hold.
Test: `test_reconciliation_charges_pg.py::test_a_finding_the_kernel_cannot_settle_is_an_unanswered_lookup`
(five unusable shapes; two commands each charge one lookup and answer 202; a later usable answer
settles and the root is `known`); the kernel checks directly:
`test_root_ledger.py::test_only_a_known_use_within_the_reservation_settles_a_held_attempt`.

### 3. Lookup charges survive ordinary contention (audit F1)

`JobStore.act` now names a refusal caused by a lock not granted in time, a deadlock or a
serialization failure with the internal guard `LOCK_WAIT` (`jobs_lock_wait`; the client still sees
503 `current_authority_unknown`, D-OPS02-16(b) unchanged). The lookup's charge (`JobsOwner._charge`):

1. waits out contention: a `LOCK_WAIT` refusal is tried again every 0.1 s until
   `charge_patience` (default `CHARGE_PATIENCE_SECONDS` = 15 s: a budget decision may hold the root
   across two 2 s evidence questions and its own 2 s lock waits); any other failure to write is
   tried once more, as before;
2. a charge still not written, or whose commit acknowledgement was lost, is kept as a
   `StrandedLookup` (tenant, scope, job, lookup id, policy epoch) in the owner's process-local
   registry, and the command's outcome stays unknown (503 `outcome_unknown`), as before;
3. `charge_stranded_lookups(tenant_id=None)` charges each stranded lookup in its own act. Every
   reconcile command calls it for its tenant first (before resolving its own job, so even a refused
   reconcile recovers), and a mount may call it on a timer. A stranded lookup is dropped when its
   charge commits or when its reservation is already gone (`reservation_missing`: the lost
   acknowledgement had committed it), so it is never charged twice; it is kept on any other
   failure. Nothing ever releases a lookup reservation: a lookup that may have run is spent.

So contention can no longer exhaust a root in a living process. A process that dies between the
lookup and the charge still leaves its reservation unknown with no record of which lookup ran
(D-OPS02-11, amended with a dated note naming contention as now covered and the killed process as
still open). Tests: `test_reconciliation_charges_pg.py::test_a_charge_waits_out_ordinary_contention_on_the_root`
(the root row held for 5 s: 202 succeeded, no unknown lookup), `::test_a_stranded_charge_is_spent_by_the_next_reconciliation`,
`::test_a_stranded_lookup_already_charged_is_never_charged_twice`.

### 4. Budget-owner appointments are bound to a tenant (audit F3)

New kernel value `Appointment(tenant_id, principal_id)` and validator `appointments(values)`, which
refuses (`TypeError`) anything but exact `Appointment` values of two 1-256 character identifiers, a
bare principal set above all. `JobsOwner.budget_owners` and `JobWorker.budget_owners` are
properties that validate on construction and on every assignment. The appointments stay a human act
passed in by the mount, never inferred, and empty in the shipped runtime.

- **Adoption gate** (`budget_adoption`, so `require_adopted`, the worker's claim and every job and
  decision act): the decision's `authority_ref` must be appointed for the root's own tenant
  (`Appointment(root tenant, authority)`; else `authority_unappointed`) and must be an active
  principal with an active membership in that tenant (`j1_contract.principal`,
  `j1_contract.membership`; new kernel `is_member`; else the new reason `authority_not_member`).
- **Decision command** (`arch_c12_5`, `c201_ui16_6`): the root is the caller's tenant's (it is
  resolved under the grant's tenant), so the caller needs `Appointment(grant tenant, caller)` (403
  `budget_owner_unappointed`) and an active membership there, read in the command's snapshot (403
  `budget_owner_not_member`, the same order slot, before the evidence seam). The adoption gate asked
  again after the append in the act re-checks both under the act's transaction. The served decision
  actions carry the same two reasons.

Consequence: until durable principals and memberships have a producer (D-FUND03-2), nothing a real
appointment names can adopt a root; the shipped runtime appoints nobody, so nothing changes there.
Tests: `test_budget_owner_appointments.py` (offline: bare sets, pairs, empty or oversized parts and
numbers are refused by the validator, both constructors and both setters; nothing appointed by
default), `test_budget_adoption_invariants_pg.py::test_only_an_appointment_for_the_roots_tenant_adopts`,
`::test_a_decision_by_an_owner_who_is_no_member_adopts_nothing`,
`test_budget_decision_recording_pg.py::test_an_appointment_for_another_tenant_decides_nothing_here`,
`::test_an_appointed_owner_who_is_no_member_decides_nothing`.

### 5. Seam faults are typed (audit F5)

`DecisionEvidence` (`budget_decisions._ask`), `OriginSource` (`origins.list_origins`) and
`RateReferences` (`rate_policies._resolved`) read any exception of the seam, not only a timeout or a
lost connection, as no answer: 503 `source_gate_unavailable` / `decision_reviews_unanswered`, 503
`origin_source_unanswered` (reads: never an untyped 500), 503 `rate_references_unanswered`. Each is a
`CommandRefusal` raised before anything is written, so the shared protocol releases the command key
(the same key is admitted again) instead of marking it `outcome_unknown`. Tests:
`test_budget_decision_recording_pg.py::test_a_faulty_evidence_seam_is_a_typed_refusal_that_releases_the_key`,
`test_origin_rate_routes_pg.py::test_a_faulty_origin_source_is_a_typed_refusal`,
`::test_a_faulty_resolver_is_a_typed_refusal_that_releases_the_key`.

### 6. Nits

- **(a) Refusal statuses (review n1).** `store._REFUSALS` lists every code `engine.execution`
  raises (a test scans the kernel's source): a state the caller can see and resolve is 409, a
  contract the act cannot meet 422 (`cash_unbounded`, `cash_cap_unset`, `cash_unset`,
  `tenant_required`, `plan_rejected`, `child_mismatch`), a bounded budget 429, a missing or hidden
  row 404 (`budget_root_scope` added), a changed epoch 412, an out-of-bounds identifier 400, and a
  refusal saying the stored rows or the owner's own call are not what the kernel needs 503
  `current_authority_unknown` (`invalid_budget`, `invalid_outcome`, `lease_missing`,
  `transaction_required`, `attempt_missing`, `budget_inconsistent`, ...). An unlisted code is 503,
  never a guessed 409. Test: `test_refusal_statuses.py`.
- **(b) Effect of a cancelled job (review n2).** A cancelled job ends only with no effect (a
  committed or unknown outcome is succeeded or held, B57), so its effect is `absent`, not `failed`.
  Test: `test_held_and_cancelled_presentation_pg.py::test_a_job_cancelled_after_an_attempt_without_effect_has_no_effect`.
- **(c) A job origin whose job is missing (review n3): the code is right; ADR-126 §1.5 is
  corrected here.** `j1_contract.origin_reference.job_id` references `j1_contract.job`, and a job
  origin names no tenant of its own (its tenant is its job row's). A job row can therefore look
  missing only when it is hidden (row security on `job`, an F-018 outcome) or another scope's, and
  then its tenant cannot be shown to be the caller's: withholding the whole item as
  `work_items_restricted` is the restrictive reading ADR-126 §1 chose for every silent case. Read
  ADR-126 §1.5's "a missing owner row is `unavailable`" as holding for origins that name their own
  tenant (outbox, provider command, service notice, record); a job origin whose job row is not
  found is withheld (`work_items_restricted`). No code change.
- **(d) A loose assertion (review n4).** `test_job_routes_pg.py::test_an_unknown_outcome_holds_until_its_effect_owner_reconciles`
  pins `producer_state == "retry_wait"`: `absent` with attempts, time and budget left is a
  transient no-effect, and the kernel's bounded full-jitter retry decides `retry_wait` (never
  `ready`), the deadline being a day away.

### 7. Recorded, not changed (audit F4)

An open child work item in a hidden scope of the same tenant still blocks its visible parent's
`close_allowed` and completion (`CHILD_UNRESOLVED`): one bit about hidden-scope work, the deliberate
choice of ADR-126 §1.6 ("any scope of the tenant"). Recorded as DEFERRALS D-OPS02-17 for the F-018
isolation decision; no code change.

### Flagged existing-test changes

None weakens an assertion; each follows the appointment shape of §4 or pins a value.

1. `tests/support/jobs.py`: `build_world` passes `Appointment(tenant, BUDGET_OWNER)` to the owner
   and the worker; `JobsWorld.adopt` first makes its authority an active member of the world's
   tenant (`budget_member`, synthetic G3 rows, idempotent); new helpers `JobsWorld.member` and
   `JobsWorld.appointed`. A fixture decision without its authority's membership would now be
   `authority_not_member`.
2. Flat sets replaced by appointments of the world's tenant, assertions unchanged:
   `tests/engine/scheduling/test_worker_pg.py` (four extra workers),
   `tests/support/job_worker_process.py` (the SIGKILLed worker: `Appointment(tenant, owner)`),
   `tests/engine/scheduling/test_worker_release_gate_pg.py` (also seeds the owner's membership with
   the superuser login, since the controller role writes no G3 rows),
   `test_budget_and_capacity_routes_pg.py`, `test_tenant_separation_pg.py`,
   `test_budget_adoption_invariants_pg.py` (four calls) and `test_budget_decision_recording_pg.py`
   (`Decider.appoint` also makes each appointed principal a member); the browser test server's
   `connect_producers` (`tests/support/workbench_server.py`) appoints and seeds the signed-in
   principal the same way.
3. `test_job_routes_pg.py`: `in ("ready", "retry_wait")` becomes `== "retry_wait"` (§6d).

## Consequences

- REQ-JOB-0001's engineered and fixture-verified legs keep running on the mounted code; the staging
  and live legs stay owed (D-OPS02-6, D-OPS02-7).
- Contention on a root no longer strands a lookup in a living process; a killed process still can
  (D-OPS02-11). The stranded registry is process-local, like the command ledger (D-ADMIN01B-2).
- Budget adoption now also needs a durable active membership of the authority, so a real
  appointment needs D-FUND03-2's durable identity store before it can adopt anything.
- Every kernel refusal code that had no mapping leaves the 409 default (`budget_root_scope` →
  404; `invalid_identifier` → 400; the cash and plan codes → 422; the internal-consistency codes →
  503); each was a fail-closed answer before and is still refused before any effect.

## Alternatives considered

- **Treat an unusable finding as a refusal before the charge:** rejected; the lookup already ran,
  so it is spent whatever it answered (G4-JOB-27; ADR-126 §12 M2).
- **Reuse a charged lookup's answer for the next command:** rejected (§2): each lookup is a new
  external request.
- **Retry the charge without bound, or release a stranded reservation after a time:** rejected; an
  unbounded wait holds the request forever, and a release could free a lookup that ran.
- **Charge every unknown lookup reservation of a root found on a later reconcile:** rejected; the
  ledger cannot tell an in-flight lookup (still to be charged by its own command) from a stranded
  one, and nothing records which lookup ran (D-OPS02-5, D-OPS02-11). Only lookups this process knows
  it ran are charged.
- **Bind appointments to a root ledger instead of a tenant:** not needed for the audit's case and
  every root is created after its owner's appointment; a tenant binding plus membership closes the
  cross-tenant path and matches the decision command's grant scope.
- **Map unknown kernel codes to 409 as before:** rejected (§6a); an unanticipated refusal is not a
  conflict the client can resolve.

## Revisit trigger

D-FUND03-2 lands durable principals and memberships; the first durable lookup journal (D-OPS02-5,
D-OPS02-11); the operator's F-018 decision (also D-OPS02-17); the first real appointment of a budget
owner (H104, D-FUND06-5, D-OPS02-13).
