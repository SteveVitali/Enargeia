PR-Identity: OPS02

# OPS02 (120): mount the execution kernel: jobs, root budgets, capacity, costs and work

**Status:** all 26 operations are mounted at the engineered and fixture-verified layer. 23 serve
their behaviour (8 of them only behind a producer seam that has no producer yet); pause, resume
and the circuit action are typed refusals. Operator holds and owed layers are listed below.
Spec: docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md.
Requirement stamped: REQ-JOB-0001 (engineered and fixture-verified legs only).
ADRs: ADR-125 (first run), ADR-126 (continuation; corrects ADR-125, which stays as written),
ADR-127 (repair round 1 of the independent review and audit of 1fe7117a..35306930).

## What changed

- `engine.execution`: read-only snapshots, budget adoption with the G6 decision invariant (an
  integer revision, one currency and unit, spent+reserved+next<=limit), `reserve_lookup`,
  `charge_lookup`/`ChargedLookup`, `reconcile(expected_attempt_id=, lookup=)`, `lock_jobs`,
  `decision_records` (`lock_root`, `record_decision`), `document_identity`, id listings for paging.
- `engine.scheduling` (new layer): `JobWorker`, the one scheduler (reclaim, adopted dispatch,
  heartbeat, outcome; faults reported through `on_fault`, never ending the loop).
- `engine.workbench.jobs`: the 26 ARCH-C11/C12 and C201-UI10/UI16 operations on the shared command
  protocol under purpose `operations execution`: job reads and commands, budget reads and recorded
  decisions, origin rate state and capacity, rate-policy proposals, cost readouts, work items and
  work assignment; signed list cursors with a 410 reset and 1 MiB pages.
- Frontend: the mounted `/workbench/operations` view (`src/jobs/`, `src/api/{jobs,work-items,
  origins,cost-readouts,resources}.ts`) with paging, filters, identifier entry, drafts bound to
  their base, stale and conflict states.
- Shared code of other owners (all stricter or output-identical for them; ADR-126 §15):
  `CommandRefusal(detail=)`, public `require_owner_result`, `digest_of` on floats, `useRead`,
  `CommandReview` (Send disabled with Review), `PagedTable` record view, the receipt's "No job".
- No grant, role, table, policy, catalog row, G4 transition or second kernel. The shipped runtime
  connects nothing: every route is a typed 503.

## Acceptance criteria

| AC | required | reached | status |
|---|---|---|---|
| AC1 job reads and commands | engineered, fixture | fixture-verified | met, except cancel and reconcile under an exhausted root (D-OPS02-8, held) |
| AC1 pause, resume | engineered, fixture | refusal only | missed: no approved G4 transition (D-OPS02-2, operator) |
| AC1 circuit action | engineered, fixture | refusal only | missed: contract gap (D-OPS02-14, operator) |
| AC1 budget decisions, origins, capacity, rate proposals, costs | engineered, fixture | fixture-verified behind seams | met with fixture producers; real producers owed (D-OPS02-13, D-FUND06-5); proposals in-process (D-OPS02-12) |
| AC1 work items, work assignment, budget reads | engineered, fixture | fixture-verified | met |
| AC2 | engineered, fixture | fixture-verified | met-engineered (D-OPS02-5 lookups unjournaled; D-OPS02-11 unknown reservation after a process kill) |
| AC3 | engineered, fixture | fixture-verified | met (SIGKILLed worker process, overlapping ticks, real release gate, browser) |
| AC-UI | staging-verified | fixture-verified | owed at staging (D-OPS02-6) |
| AC-LAYERS | agentic | recorded | met (D-OPS02-1, -6, -7, -10 to -16) |

## Not done, and why

- Operator holds: runtime grants (F-018, D-OPS02-1); pause, resume and a queued-deadline sweep
  (D-OPS02-2); cancel and reconcile under an exhausted root (`_require_budget_root` unchanged,
  D-OPS02-8); the circuit contract (D-OPS02-14); the GET `ETag` header (D-ADMIN01B-5); the
  presentation readings (D-OPS02-4).
- Seams without producers: decision evidence (source gate, reviews), budget owners, rate
  references, origins, the cost allocation policy, reconcilers (D-OPS02-13).
- Transport residual: no durable stable snapshot; per-process cursor key (D-OPS02-10).
- Recorded review residuals and nits: D-OPS02-15, D-OPS02-16.
- No staging, live, human or assistive-technology evidence (D-OPS02-6, D-OPS02-7, D-ADMIN01A1-2).

## Verification

- Continuation slices: slice C 1756 passed, 0 failed; slice D Chromium 128 passed, frontend unit
  214, jobs Python with the server 269; slice E 1803 passed (workbench, scheduling, execution,
  architecture), Chromium 43 affected specs, unit 214; coordinator at 8f2664df: jobs, scheduling and
  execution 582 passed, make lint 0, build-memory tree check 0. Wall-clock flakes and a Docker
  restart are disclosed in docs/build/runs/OPS02.md.
- Mutants: earlier removal runs A+C 124/124, B 52/52, D 33 (32 killed in slice D's own log, the 33rd in the copy below); this continuation's run:
  312 definitions on a copy of 8f2664df (nested agent):
  292 killed, 4 survived, 16 not run; reruns without cached bytecode on copies of edb244d0 and
  526c3e3a (coordinator) settle three survivors (a cached-bytecode false survivor and two new
  test cases) and kill the two later ones; one survivor remains, "A covered exact (re)", argued
  equivalent (ADR-126 §13a). The worker's report order was never mutated (no test observes it,
  D-OPS02-16 (j)). Slice D's own log shows 32 of 33 (its survivor died in the 8f2664df copy); the
  B and D working-tree runs left no mutant text in any commit (85 definitions,
  working-tree-mutants-not-committed.json). Receipts: docs/build/reports/OPS02-proof/.
- Reviews: two fresh reviews (M1-M4, m1-m14; N1-N5) repaired with regressions (ADR-126 §§12-13);
  then reviews 3-5 (fresh, read-only, 361f84b7..44c24c7f): no fail-open path in any; review 3's
  incomplete N2 and over-broad NUL repair fixed in edb244d0, review 4's weakened assertion and
  untested identifier check in 526c3e3a, review 5's three minor (a failed rollback now closes the
  connection before the report; a fixture ERROR counted as a mutant kill, corrected; an overstated
  rerun sentence) and four nits in the final commit (ADR-126 §13a).
- Final: 2026-12-07 on c0630eb8: Python 5100 passed, 0 failed (36:49); review checker 356; frontend
  unit 214; headless Chromium 129 passed in `make test-browser` (exit 0) after the first `make test`
  (exit 2) failed all but 7 browser tests at launch because the pinned headless shell 1248 was
  missing from the cache (reinstalled by the setup recipe's own step); `make test-pg-teardown` 0;
  `make lint` 0; build-memory validator tree 0 and `--range 1fe7117a..c0630eb8` 0. Details:
  docs/build/runs/OPS02.md.

## Repair round 1 (ADR-127)

The independent review (READY WITH MINORS) and the adversarial audit (no unsafe path) of
1fe7117a..35306930 were repaired on `ops02-fix1`, each with a regression test that fails on
47f6af78:

- A held job's `Operation` lists no result (the stopped holder's word is not success, B57).
- A reconciler finding without a usable actual use is an unanswered lookup (202 hold, charged
  once), never a charge refused at settlement; the `Lookup` contract is documented.
- A lookup charge waits out lock contention (15 s) and one still unwritten is kept stranded and
  charged by the next reconcile of the tenant (never twice, never released); a killed process
  stays D-OPS02-11.
- Budget owners are appointed per tenant (`Appointment`), and adoption and the decision command
  also need the authority's active membership in the root's tenant.
- Evidence, origin and rate-reference seam faults are typed 503s that release the command key.
- Every kernel refusal code has an explicit status (an unlisted one is 503, not 409); a cancelled
  job's effect is `absent`; a loose test assertion is pinned; ADR-126 §1.5's wording is corrected.
- Audit F4 (a hidden-scope child shows through its parent) is recorded for F-018 (D-OPS02-17).

Verified (2026-12-07, ops02-fix1): fail-before on a copy of 47f6af78 (26 failed, 2 import errors,
plus a behaviour probe for R4); execution, scheduling, workbench and architecture tests 1859
passed; the touched files again after the last test edits; jobs Chromium specs 25 passed;
`make lint` 0; build-memory tree and range 0. Mutants: 36 defined on copies of the repair
commits, 34 killed by an assertion, 1 by a hang, 1 not run (no test raises a deadlock), 0
surviving after 5978aee1. Not run: the full `make test`. Details: docs/build/runs/OPS02.md.

Deferrals: D-OPS02-10 to D-OPS02-17 opened; D-OPS02-3 and D-OPS02-9 DONE 2026-12-03 (dated pass);
D-OPS02-16 extended with (j)-(o); D-FUND06-1 PARTIAL. Run ledger: docs/build/runs/OPS02.md.

## Repair round 2 (ADR-128)

Operator decision B70 ("Cancel and reconcile") closes D-OPS02-8, and D-OPS02-16 (p)-(t) are
repaired, on `ops02-fix2`:

- The shared protocol reads an owner's per-operation declaration (`with_handler(...,
  accepts_exhausted_root=True)`): a declared operation passes a recorded but exhausted root; absent
  (422) and unknown control (503) are unchanged; every other operation and owner keeps the 429.
  Only the jobs owner declares, for cancel `arch_c11_6` and reconcile `arch_c11_8`.
- A reconcile lookup on a root with no request left is reserved and charged past the counted limits
  (one kernel path, `RootLedger.reserve_past_limit`) and recorded: the root's `past_limit()`, shown
  as "Past the limit" and an overspend line in the view. Approval expiry, wall time, the outstanding
  bound and cash still refuse; claims, dispatch, retries and decisions are unchanged. **Flag:** this
  is a recorded exception to G4's "spent+reserved<=adopted cap" (no pinned SQL forbids it).
- An overspent root is offered no budget decision (`budget_overspent`: G6 refuses it); its holds
  stop being reconcilable once its decision or wall time ends (D-OPS02-18, operator).
- Stranded charges: a first charge's kernel refusal is kept like a stranded one; permanent refusals
  are recorded and not retried; each reconcile's pass is limited to the caller's visible scopes, 8
  charges and 4 s. `tenant_required` is 503 (`deadline` stays 409, argued). The attempts table shows
  a result only when the operation lists it.

Verified (2026-12-21, ops02-fix2): fail-before on a copy of c8ab6071 (24 failed, 1 collection
error; Chromium spec failed; unit module missing); execution, scheduling, workbench and
architecture tests 1907 passed and 2 wall-clock flakes in an untouched codec-guard test (passed on
rerun); mutants 23 Python and 3 frontend on copies of 8760e7ac, all killed. Six existing tests that
encoded the old 429 changed, intent kept (ADR-128). Details: docs/build/runs/OPS02.md.

Deferrals: D-OPS02-8 DONE 2026-12-21; D-OPS02-16, -11 and -5 notes; D-OPS02-18 opened.

## Coordinator verification

- Coordinator scratch mutants (copies, `engine.__file__` inside the copy): on 7be872cc, dropping the
  latest-attempt clause of work evidence and dropping the reserved-lookup refusal in `reconcile` each
  fail a test; on 494d3f3f, matching appointments by principal only and `can_settle` without the
  overspend check each fail two.
- Independent review (READY WITH MINORS) and adversarial audit (no unsafe path) of
  1fe7117a..35306930, repaired in round 1; a fresh focused re-review of 47f6af78..494d3f3f: READY WITH
  MINORS, no double, unrun or wrong-root charge, no released reservation, no cross-tenant adoption.
  Its minor (a stranded lookup is recovered only in its own process; a multi-process mount must run
  `charge_stranded_lookups()` on a timer) is a dated note on D-OPS02-11; its nits are D-OPS02-16
  (p)-(t), to be repaired with the D-OPS02-8 round.
- CI on 03871b6e (run 47783489539): Python 5153 passed, review checker 356, Chromium 129 (24 min).
- Operator answer B70 (2026-12-21) on D-OPS02-8: cancel and reconcile accept an exhausted root; a reconcile
  lookup past the limit is charged and recorded. Applied in repair round 2 (ADR-128), merged at e87286b8.
- Repair round 2: coordinator scratch mutants on dc43d520 (the past-limit path skipping the outstanding bound;
  skipping the cash cap) each fail a test. A fresh focused re-review of c8ab6071..dc43d520: READY WITH MINORS;
  only the operator's reconcile lookup passes a counted limit, cash never, expiry, wall time and the outstanding
  bound hold, no double or released charge, unknown control 503, other operations 429. Its minors are D-OPS02-19
  (not repaired: decision route refuses an overspent root only after evidence; the kernel's past-limit path admits
  any counted dimension, only `requests` reached today); the overspend ceiling and per-lookup record questions
  are added to D-OPS02-18 for the operator.
- CI on 01fb56ba (run 50860178066): Python 5193 passed, review checker 356, Chromium 130; the history check
  failed on the coordinator's BUILD_INDEX edit (row date without `as-of`), fixed in 7a5fe023 (run 50866827027: the first attempt was cancelled at the
  35-minute job limit with 126 of 130 Chromium tests done; the rerun passed: Python 5193, review checker 356,
  Chromium 130, build-memory tree and history clean, 23 min).
- Ready for the operator. Still held for the operator: F-018/D-OPS02-1, D-OPS02-2, D-OPS02-14, D-OPS02-18.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
