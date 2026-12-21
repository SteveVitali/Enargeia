# ADR-128: OPS02 repair round 2: cancel and reconcile under an exhausted root, recorded overspend of reconciliation lookups, bounded stranded charges

- **Status:** Accepted
- **Date:** 2026-12-21
- **Ticket:** OPS02 (120) repair round 2 (branch `ops02-fix2` from c8ab6071)
- **Requirement ids:** REQ-JOB-0001 (engineered and fixture-verified layers only; the
  staging-verified and live-executed layers stay at their gates, D-OPS02-6, D-OPS02-7)
- **Decision source:** operator decision B70 (LEDGER GATE DECISIONS, 2026-12-21T16:40:41Z,
  verbatim there): "Cancel and reconcile" ("Both are allowed. A reconcile lookup on a used-up
  budget may be charged past the limit. The overspend is recorded but not refused.").
- **Amends:** ADR-104 (the shared protocol's budget-root check, §1 below; ADMIN01B's code, changed
  with the coordinator's authorization), ADR-106 (the root ledger's `spent + reserved <=
  approved`, one recorded exception, §2), ADR-126 §12 m2 and §14 (served actions and the hold's
  failure under an exhausted root; the D-OPS02-8 hold), ADR-127 §3 (which stranded lookups a
  reconcile charges, and when a first charge is stranded, §4) and §6a (`tenant_required`, §5).
  Those ADRs stay as written.
- **Spec:** docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md;
  packet `docs/build/planning/v09/packets/OPS02/` (`contracts.json` G4 semantic invariant
  "Attempts/children/hidden retries debit one root ledger; spent+reserved<=adopted cap" and case
  G4-JOB-27 "Reconciliation allowance exhausted: owned hold; no retry loop/guessed no-effect").
- **Closes:** DEFERRALS D-OPS02-8; repairs D-OPS02-16 (p)-(t).

## Context

D-OPS02-8: the shared protocol refused every command with 429 when its original root was
exhausted, so `arch_c11_6` cancel and `arch_c11_8` reconcile were unavailable exactly when a
root's last attempt ended unknown. The operator chose (B70) to allow both, and to let a
reconciliation lookup be charged past the root's limit, the overspend recorded, never refused.
D-OPS02-16 (p)-(t) are the focused re-review's nits of repair round 1, to be repaired with it.

## Decision

### 1. An owner-declared operation accepts a recorded but exhausted root (shared protocol)

`CommandRegistry.with_handler(..., accepts_exhausted_root=False)` takes an owner declaration per
operation (a `bool`, else `ValueError`); `CommandRegistry.accepts_exhausted_root(op)` reads it
(false for an operation not installed or not declared; it survives later `with_handler` and
`with_kind` installations). `submission._require_budget_root` receives that declaration:

| root answer | undeclared operation (every other owner) | declared operation |
|---|---|---|
| `admitted` | passes | passes |
| `exhausted` | 429 `budget_exhausted` (unchanged) | passes to the owner |
| `absent` | 422 `budget_root_absent` (unchanged) | 422 (unchanged) |
| unknown / `None` (control unknown) | 503 `budget_root_unavailable` (unchanged) | 503 (unchanged) |

The protocol holds no operation list: the jobs owner declares, and only for
`EXHAUSTED_ROOT_COMMANDS = ("arch_c11_6", "arch_c11_8")` (`engine/workbench/jobs/owner.py`).
An authoring kind cannot declare (`e201_authoring_create` always passes `False`). Retry, budget
decisions, work assignment, rate proposals and every other owner's operation keep the 429.
Tests: `tests/engine/workbench/commands/test_exhausted_root_declaration.py` (the table above
through `submit`, the authoring path, the registry declaration),
`tests/engine/workbench/jobs/test_exhausted_root_recovery_pg.py` (route tests below).

### 2. A reconcile lookup past the counted limits is reserved, charged and recorded (kernel)

- **One explicit path, opt-in.** `RootLedger.reserve_past_limit(id, amount, now)` admits a
  reservation past the approved *counted* dimensions; every other admission rule of `reserve` is
  unchanged and still refuses it: approval expiry (`budget_expired`), elapsed wall time and the
  100 outstanding reservations (`budget_exhausted`), an identifier reused or out of bounds, and
  cash (unknown, unauthorized or above the cap: cash is never overspent; a paid limit stays a
  person's, D-FUND06-5). `RootLedger.admits_past_limit(amount, now)` is its read-only predicate.
  Its only caller is `transactions.reserve_lookup(..., past_limit=True)`; the default
  `past_limit=False` keeps the kernel's G4-JOB-27 owned hold (`reconciliation_exhausted`) for any
  library caller. The jobs owner's `reconcile` passes `past_limit=True` (B70). Claims, child
  charges, the kernel's own `reconcile(lookup=Usage)` path, dispatch and every other spending
  still use `reserve` and stay refused past the limit.
- **Recorded, never hidden.** The lookup's reservation is listed unknown and then charged by
  `charge_lookup` exactly as before (one lookup per command, never twice for one lookup id, a
  same-key replay returns the original receipt and charges nothing; ADR-127 §3's stranded logic
  applies unchanged). The overspend is durable in the root row: `cumulative_spent` (plus any
  outstanding reservation) above the immutable approved `G4.Limits`. `RootLedger.past_limit()` is
  exactly that excess per counted dimension (cash always 0) and `RootLedger.overspent` says
  whether it is non-zero; since every other path refuses past a limit, any excess is the
  recorded overspend of over-limit lookups. `remaining()` is clamped at zero in such a
  dimension, so nothing else is admitted there; `state()` is unchanged (the minimum next
  reservation is one attempt).
- **Why not a journal entry or a new field.** The ledger journal has no lookup documents at all
  (D-OPS02-5: `J1.ReconciliationAttempt`'s producer semantics belong to the reconciliation
  owner), and the served G4 `BudgetLedger` is closed (`additionalProperties: false`). The served
  ledger already carries `approved_limits`, `spent` and `reserved`, so the exact amount past each
  limit is a reader's subtraction; the view states it (§3). Inventing a record type or adding a
  member would diverge from the pinned contracts.
- **Pinned-contract check (brief point 3).** Nothing pinned makes recorded overspend impossible:
  `j1_contract.root_budget` only checks `jsonb_typeof` of its columns
  (`engine/database/core_contract/sql/core_base.sql:621-630`), and no SQL, fixture or digest was
  edited. The G4 semantic invariant "spent+reserved<=adopted cap" (OPS02 packet
  `contracts.json`, G4 semantic invariants) is a design statement this decision now has one
  recorded exception to: **flagged to the coordinator** as an operator amendment of a G4
  invariant (B70's own words: "This needs your explicit approval because it moves money past a
  limit"). G4-JOB-27's intent is kept: an exhausted allowance is still an owned hold that no
  worker tick retries or guesses (only an operator's reconcile command charges past the limit),
  and the kernel default still refuses.
- **G6 unchanged.** A budget decision restates the limits with the root's spent and reserved;
  G6 requires `spent + reserved + next <= limit`, so no new decision can adopt an overspent root
  (adoption by its current decision is untouched). The decision action therefore says
  `budget_overspent` (`budget_decisions.blocked`) instead of being refused after review.
  Consequence: once an overspent root's current decision expires, the root is unadopted and its
  held jobs can no longer be reconciled (409 `budget_unadopted`); recorded as D-OPS02-18 for
  the operator with the wall-time case below.

Tests: `tests/engine/execution/test_root_ledger.py` (the four `past_limit` tests),
`tests/engine/execution/test_transactions_pg.py::test_a_lookup_passes_the_roots_requests_only_when_asked`,
`tests/engine/workbench/jobs/test_exhausted_root_recovery_pg.py::test_a_job_whose_root_is_out_of_attempts_and_requests_is_reconciled_past_the_limit`
(charged once, replay charges nothing, the excess read over HTTP and by the kernel, a second
over-limit lookup adds exactly one more), `::test_a_root_past_its_wall_time_still_admits_no_lookup`,
`tests/engine/workbench/jobs/test_overspent_root_decisions.py`.

### 3. Served actions, the hold's failure and the view

- `JobsOwner.job_actions`: cancel is blocked only by the job's own state (`job_terminal`,
  `already_cancelled`); reconcile by `not_held`, `reconciler_unavailable`, `budget_unadopted` or,
  when the root admits no lookup even past its counted limits (`admits_past_limit` false:
  expiry, wall time, outstanding bound), `budget_exhausted` (safe owner: budget owner). Retry
  keeps `budget_exhausted` under an exhausted root. (Replaces ADR-126 §12 m2 for these two.)
- `projection.job_failure` for a hold: `budget_exhausted` 429 with `arch_c12_2` next only when
  no lookup is admitted at all; otherwise `outcome_unknown` 503 with `arch_c11_8` next, and when
  no request is left the detail says the lookup "is charged past its limit and recorded as
  overspend".
- Frontend: `frontend/src/jobs/budget-words.ts` (`pastLimit`, `overspendWords`); the root
  budget table (job and budget detail) has a "Past the limit" column and an "Overspent: past its
  approved limits by N requests ..." line (`data-field="overspent"`); the root list has a "Past
  the limit" column. Cost readouts are cash-only and cash is never overspent, so they are
  unchanged. Chromium: `frontend/tests/browser/exhausted-root.spec.ts` (cancel and reconcile
  through the view under an exhausted root, the overspend shown; new browser-server op
  `hold_exhausted_job`, mirrored in `ServerCommand`).

### 4. Stranded lookup charges (D-OPS02-16 (p), (q))

- **(p)** A kernel refusal (`ExecutionRefusal`) of a *first* charge in `JobsOwner._charge` is now
  kept exactly as `charge_stranded_lookups` keeps one (`_refused`): `reservation_missing` means
  the reservation is gone, so it was charged (neither stranded nor recorded; the command's
  outcome stays unknown, as before); a transient refusal (`TRANSIENT_CHARGE_REFUSALS`:
  `clock_unavailable`) is stranded; any other is permanent (below). ADR-127 §3's wording now holds
  for first charges too.
- **(q)** A refusal for a permanent reason (anything but `clock_unavailable` and
  `reservation_missing`: e.g. `budget_inconsistent`, `job_missing`, `invalid_budget`) is
  recorded once as an `UnchargeableLookup(lookup, code)` (`JobsOwner.unchargeable_lookups()`,
  process-local) and never retried; its reservation stays unknown in the root (never released;
  D-OPS02-11 owes the durable recovery). Every reconcile's recovery pass is bounded and scoped:
  `charge_stranded_lookups(tenant, scopes=<the caller's visible scopes>,
  limit=STRANDED_PER_RECONCILE (8), seconds=STRANDED_SECONDS (4.0))` starts no charge after 8
  charges or 4 s (each act's own lock waits stay bounded by the store's 2 s lock timeout); a
  lookup that fails again goes behind the others, so it cannot starve them. Limiting the pass to
  the caller's visible scopes removes the timing signal about other scopes' work; their stranded
  lookups wait for their own scope's reconcile or the mount's timer (`charge_stranded_lookups()`
  with no bound, D-OPS02-11's dated note). (Amends ADR-127 §3 "every reconcile command calls it
  for its tenant first".)

Tests: `tests/engine/workbench/jobs/test_stranded_lookup_charges.py` (offline: three first-charge
refusal kinds, the count and time bounds, rotation, a permanent refusal tried once, the
reconcile's bounded and scoped pass, the tenant and scope filters).

### 5. Contention classification and two status rows (D-OPS02-16 (r), (s))

- **(r)** `test_stranded_lookup_charges.py::test_contention_is_told_apart_from_other_database_errors`
  pins `LockNotAvailable`, `DeadlockDetected` and `SerializationFailure` → `LOCK_WAIT` and any
  other database error → `jobs_database`; the tenant filter of `charge_stranded_lookups` has its
  own test (§4).
- **(s) `tenant_required`** now answers 503 `current_authority_unknown` (ADR-127 §6a's rule: the
  owner's own tenantless plan is not the client's to resolve; it was 422). **`deadline`** stays
  409, argued: the code is the kernel's shared vocabulary for the job's deadline and, in
  `require_effect_authority` and `require_root_claim`, for approval expiry too. None of the jobs
  owner's acts (cancel, retry, reserve/charge/settle a lookup, a budget decision) raises it: only
  claims, renewals, registration and the effect/root-claim guards do, whose callers are the
  worker, effect writers and OPS01's controller (`engine/current_control`, whose own table maps
  `deadline` to 409 and has no `budget_expired` row). Splitting the code in the kernel would change
  OPS01's controller answers, which is not this round's to change; the row's reading (the job's
  deadline, a state the caller sees) is pinned by `test_refusal_statuses.py`. Recorded on
  D-OPS02-16 as the kernel's next owner change.

### 6. A held attempt's report is not a result (D-OPS02-16 (t))

The attempts table (`frontend/src/jobs/job-detail.tsx`) shows an attempt's `result_ref` under
"Result" only when the job's `Operation.result_refs` lists it (the server lists results only for
a succeeded job, ADR-127 §1); otherwise "not a result: reported <ref>, unconfirmed".
`attemptResult` in `budget-words.ts`; test `frontend/tests/unit/jobs/budget-words.test.ts`.

### Flagged existing-test changes (intent kept; each encoded the pre-B70 429)

1. `test_job_actions_pg.py::test_under_an_exhausted_root_no_command_is_offered` →
   `::test_under_an_exhausted_root_cancel_and_reconcile_are_offered`: both actions available
   (job owner), retry still 429, the failure `outcome_unknown` with reconcile next.
2. `test_job_actions_pg.py::test_a_hold_without_a_request_left_is_not_offered_a_lookup` →
   `::test_a_hold_without_a_request_left_is_offered_a_lookup_past_the_limit`.
3. `test_contract_cases_pg.py::test_g4_job_27_...`: the third lookup is an operator's command
   charged past the limit (2 lookups, 3 requests of 2); still no tick dispatches or reclaims,
   still held, still unknown; the failure says "charged past its limit" instead of "owned hold".
   The owned hold itself is pinned where it still applies: the kernel default
   (`test_transactions_pg.py::test_a_lookup_passes_the_roots_requests_only_when_asked[False]`)
   and an elapsed wall time (`test_a_root_past_its_wall_time_still_admits_no_lookup`).
4. `test_history_and_failure_pg.py::test_a_hold_presents_its_pending_reconciliation_until_the_lookups_run_out`:
   with no request left the next operation is still `arch_c11_8` (past the limit).
5. `test_reconciliation_charges_pg.py::test_no_lookup_runs_without_a_request_left` →
   `::test_a_lookup_without_a_request_left_runs_and_is_recorded_past_the_limit`.
6. `test_refusal_statuses.py`: two rows added (`tenant_required` 503, `deadline` 409).

## Consequences

- Every held job whose root is recorded but exhausted can be cancelled and reconciled over HTTP
  and in the view while the root's approval and wall time last; D-OPS02-8's exit criterion is met
  by `test_exhausted_root_recovery_pg.py`.
- A root can now hold `spent + reserved` above its approved counts, by exactly the over-limit
  lookups; readers see it (`past_limit`, the view's overspend line). No limit was raised and no
  decision was created; `authority_to_increase` stays false.
- Holds under a root whose approval or wall time has ended, or whose overspent decision has
  expired, stay owned holds that nobody can reconcile (D-OPS02-18).
- Unchanged holds: no runtime grant, role or policy (D-OPS02-1); pause and resume 422
  (D-OPS02-2); the circuit action 422 (D-OPS02-14); a killed process still strands a lookup
  (D-OPS02-11); lookups unjournaled (D-OPS02-5); nothing connected in the shipped runtime (every
  one of the 26 routes a typed 503).

## Alternatives considered

- **A hard-coded operation list in the protocol:** rejected; the brief and ADR-104 keep
  operation knowledge with owners.
- **Let `exhausted` through for every operation and let owners refuse:** rejected; every other
  owner would silently lose its 429.
- **Over-limit through a flag on `reserve`:** rejected; a dedicated method keeps every other
  spending path on the unchanged rule, and its single caller is visible.
- **Allow past-limit lookups after expiry or wall time too:** not chosen here (the coordinator's
  default keeps those bounds; an expired approval is no authority at all); D-OPS02-18 asks the
  operator.
- **Overspend cash too:** rejected; a paid limit is a person's (D-FUND06-5) and B70 speaks of a
  lookup's charge, which carries no cash.
- **Split `deadline` into `deadline`/`budget_expired` in the kernel:** deferred (§5), as it
  changes OPS01's controller answers.

## Revisit trigger

The operator's answer to D-OPS02-18; the first durable lookup journal (D-OPS02-5, D-OPS02-11);
the kernel's next owner change (the `deadline` split); the first paid reconciler.
