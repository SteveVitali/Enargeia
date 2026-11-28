# FUND06 — Durable execution and root-budget kernel

Spec: docs/tickets/117_FUND06__durable-execution-and-root-budget-kernel.md (incl. the 2026-11-28T17:48:13Z coordinator dispatch note) and packet docs/build/planning/v09/packets/FUND06/ (contracts.json decoded losslessly and checked equal to the committed G4/J1 selectors, prose.md, recipe.json, landing-boundary.md, requirements-owner.json: no owned requirement)
Base: 212d057a (stevenvitali/enargeia-v09-fund06 local tip = ADMIN01B tip + coordinator dispatch records)
Branch: fund06-work (worktree /Users/stevenvitali/Enargeia-wt/fund06); coordinator pushes as stevenvitali/enargeia-v09-fund06; PR #pending → main
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-11-28T17:55:51Z
Closed: 2026-11-28T18:35:13Z
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md read at entry: every row's id, unblock condition and status, and in full every row
and dated note that names FUND06, budgets, jobs, OPS01/OPS02 or the J1 job tables: D-ADMIN01A1-1
(FUND06 contributes original roots; stays OPEN for OPS01/OPS02/PROOF04), D-ADMIN01B-1 (FUND06
contributes the budget-root kernel and `root_budget_state`; stays OPEN until OPS02 connects a real
`CommandProvider`), D-ADMIN01B-2 (OPS02's durable ledger; unchanged), D-AMEND01-2 (FUND06 grants
nothing and no runtime role writes an amended table; unchanged), D-FUND04-4 and D-FUND03-1
(consumers; unchanged). LEDGER F-018 (no runtime access granted to `job`/`outbox`; left to the
coordinator for OPS02) and F-045 (local Docker unresponsive).

## Requirements

Owned: none (contributor only; requirements-owner.json is empty). Deliverables: (1) the complete
G4/J1 job-state, dependency, lease/cancel/fence/effect-identity and original-root reservation
algorithms as one disabled kernel that OPS02 mounts; (2) the denied pure root-budget/job/lease/
effect kernel before OPS01, with the typed current-context contract and no positive operation
under an uninstalled or unavailable control witness.

## Acceptance criteria

- AC1 (engineered, fixture-verified): complete G4/J1 transition and atomic persistence contract,
  fixture cases for retry/child/cancel/unknown effects and cumulative budgets; release-only case
  obligations preserved for OPS04.
- AC2 (engineered, fixture-verified): production dispatch/admission disabled; tests invoke
  isolated synthetic fixtures only.
- AC3 (engineered, fixture-verified): an unavailable current-context provider rejects every
  dependent positive operation; no synthetic context on an operational path.
- AC-DISABLED (fixture-verified): only test/library/migration entry points.
- AC-LAYERS (agentic): owned layers and owed legs recorded with owner/trigger/claim.
- Universal phase-gate AC.

## Plan

1. New package `engine.execution` (layer `execution → control, codec`): pure kernel modules
   (`vocabulary`, `budget`, `dependencies`, `leases`, `effects`, `retry`, `plans`, `context`,
   `refusals`) and `transactions` (atomic writes over the installed J1/G2 rows, one lock order,
   database clock, immutable G4 documents as the attempt/cancellation journal).
2. No SQL, grant, route, worker or `__main__`; positive operations need the witness and the
   stored control scope; restrictive ones never wait for control (ADR-106).
3. Tests: pure invariants and contract-equality tests offline; isolated PostgreSQL transaction,
   race, crash/restart and expiry tests; a removal pass on an isolated copy; the 30 G4 cases
   partitioned into kernel-tested and owner-routed.

## Test matrix

| AC / case | tests |
|---|---|
| vocabulary = pinned G4 contract (states, dimensions, predicates, enums, projections, proposed limits); transition table closed | test_vocabulary_matches_contract.py |
| root ledger: cap, restart (G4-JOB-05), hidden retry/child (06), known vs unknown settle, cash (25), expiry, no increase, ids | test_root_ledger.py |
| dependencies (10), effect identity (09), staging recovery rule | test_dependencies_and_effects.py |
| fences and expiry (01), deadline (04), renewal CAS, cancellation generation, reclaim; retry outcomes, jitter, Retry-After | test_leases_and_retry.py |
| AC2/AC3/AC-DISABLED: unavailable/failing/truthy witness refused; no entry point, loop, grant or production importer | test_disabled_kernel.py |
| AC1 case partition (12 kernel, 18 routed, release-only kept) | test_contract_case_coverage.py |
| DB: admission rows/projections/documents; unavailable witness, stored control, epoch; same key (09); claim/success/outbox; root shared by retry and child (06); child bound; cancel before accept (02); accept then cancel (03); unknown + reconcile (08); reconciliation allowance (27); absent → dead letter; atomic rollback (07); dependency promotion (10); budget-root seam | test_transactions_pg.py |
| DB multi-connection: one claim winner; cancel/accept serialize; cancel first rejects TX-A; crash/restart, expiry, reclaim, remaining budget (05, 01); deadline (04) | test_races_and_recovery_pg.py |

## Progress

- 0917c444 kernel, transactions, tests, layer tables (checkpoint; pg tests unrun, Docker down).
- Fresh-context independent review (one subagent, read-only, desk-check of the SQL because Docker
  was down): 1 blocker, 8 major, 5 minor, 1 nit. All repaired in fea539be: per-test lease keys
  and committed steps in the race module (blocker, major 2); a completed effect with a failure
  class refused (3); a completed stopped attempt is `succeeded`, fence checked (4); a reconciled
  absent effect in a cancelled scope is `cancelled` (5); the epoch reading corrected in the case
  table and ADR-106 §8 (6); `require_effect_authority` requires the writer's open transaction
  (7); `root_budget_state` bound to the caller's tenant and scope (8); ADR-106, DEFERRALS rows and
  notes written (9); dependency trust boundary recorded in D-FUND06-1 (10); child tenant and
  finished-parent refusal (11); attempt/reservation ids namespaced by job and never reused (12);
  tenantless admission refused, D-FUND06-3 (13); targeted tests for each weak guard (14); the
  G4-JOB-04 refusal code pinned (15).
- 7066dca9 deferral rows D-FUND06-1..5, notes on D-ADMIN01A1-1, D-ADMIN01B-1/-2, D-AMEND01-2,
  D-FUND04-4/D-FUND03-1; AGENTS note.

## Gap table

Fresh re-read of the ticket at gap analysis (all ACs, out-of-scope, invariants, dispatch note).

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 one G4/J1 job-state, dependency, lease/cancel/fence/effect-identity and root-reservation kernel; no second scheduler/ledger/writer | engineered | engineered | met | `engine/execution/` (ADR-106); no other engine module imports it (`test_disabled_kernel.py`) |
| D2 denied pure kernel before OPS01; no positive op without control | engineered | engineered + fixture (pure) | met | `context.py`, `transactions._require_control`; `test_disabled_kernel.py` (shipped, failing, truthy witnesses); pg `test_no_unavailable_context_admits_or_claims` (unrun) |
| AC1 transition and atomic persistence contract; retry/child/cancel/unknown/cumulative cases | engineered and fixture-verified | engineered; fixture-verified for the pure layer only | met-engineered(pg unrun) | pure: `test_vocabulary_matches_contract.py`, `test_root_ledger.py`, `test_leases_and_retry.py`, `test_dependencies_and_effects.py`; database: `test_transactions_pg.py` (30), `test_races_and_recovery_pg.py` (5) written and independently desk-checked, NOT run (F-045) |
| AC1 release-only case obligations preserved for OPS04 | engineered | engineered | met | `test_contract_case_coverage.py` (12 kernel / 18 routed; 14, 17, 21, 24 named release-only/OPS04) |
| AC2 production dispatch/admission disabled; isolated fixtures only | engineered and fixture-verified | fixture-verified | met | `test_disabled_kernel.py` (no `__main__`, loop, thread, sleep, grant, production importer); witness only in `tests/support/execution.py` |
| AC3 unavailable G5 provider rejects dependent positive ops; no synthetic context operationally | engineered and fixture-verified | fixture-verified (pure); pg legs unrun | met-engineered(pg unrun) | `CurrentContext.require` accepts only `True`; both witness and stored control scope required; OPS01/OPS02 legs D-FUND06-1/-2 |
| AC-DISABLED only test/library/migration entry points | fixture-verified | fixture-verified | met | `test_disabled_kernel.py`; architecture.md support mode "library only" |
| AC-LAYERS owned layers and owed legs with owner/trigger/claim | agentic | agentic | met | DEFERRALS D-FUND06-1…5 (P row with owner/trigger/withholds), notes on routed rows; no owned requirement (requirements-owner.json empty) |
| Test obligation: pure and actual isolated DB transition/lease/root-reservation/fence, races, crash/restart, unknown-effect reconciliation; guard removal fails | engineered | pure removal 31/31 killed; DB tests unrun | partial (pg unrun) | `fund06-mutants-3.log` (scratch); DB guard removal pass owed with the pg run |
| Test obligation: no usable headless scheduler or implicit spend/admission | engineered | fixture-verified | met | `test_disabled_kernel.py`; cash rules in `test_root_ledger.py` |
| Human/gates: budgets and approvals never agent-created booleans | agentic | agentic | met | `Limits.adoption_ref` required, never created; `AUTHORITY_TO_INCREASE` false; D-FUND06-5 (P) |
| Out of scope: no source/held/paid/production act; no SEM/DATA/RES duty; no duplicate authority | — | — | met | no network, no grant; staging recovery left to the writer (D-FUND06-4) |
| Cross-cutting 2 single writers, effect/root/fence/lease/clock, no fresh-key replay | engineered | engineered | met | lock order ADR-106 §4; same-key conflict; ids never reused |
| B45 layout: responsibility names, dependency rules, `live` | engineered | engineered | met | `engine.execution`; LAYERS/ALLOWED and module-map updated; `make lint` (inventory/map/live PASS) |
| Dispatch note: ADMIN01B budget-root seam | engineered | engineered | met | `root_budget_state(conn, ledger, tenant, context)`; D-ADMIN01B-1 note |
| Dispatch note: new tables/types/policies extend the row-security verifier (F-013) | — | — | n-a | none added (ADR-106 §2) |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting | agentic | agentic | met (CI pending) | dates from `date -u`; no living-record pins (contract tests read frozen G4 bytes); protected records appended only; CI read by the coordinator at push |

## Evidence log

- Packet fidelity: `contracts.json` decoded losslessly ($pack nodes) and every one of its 15
  selections equals the committed source selector (G4 original SHA-256 40199ce9…, J1 993c4d23…);
  the packet's G4 "effective" digest 24c1459b… is a re-serialization (`changed: false`, no applied
  selector), as F-021 describes for C202.
- Docker: bounded `docker info` probes (15 s, background, killed on timeout) at 17:55, 18:01,
  18:09, 18:19, 18:27, 18:30 and 18:32Z all timed out (F-045). No local PostgreSQL exists. No
  Docker resource was touched.
- `make lint` exit 0 at 0917c444 and after the repairs (fund06-lint-1.log, fund06-lint-2.log in
  scratch): ruff, format, mypy strict (146 files), tsc/eslint/prettier, review checker
  inventory/map/live PASS.
- `make test-offline` before the repairs: 3195 passed, 556 deselected (268 s). After the repairs:
  3196 passed, 568 deselected (184 s; the deselected are the `pg` tests).
- Execution + architecture offline after the repairs: 441 passed, 35 deselected.
- Removal pass (scratch `fund06-mut-run.py`, isolated copy, import identity
  `/Users/stevenvitali/Enargeia-wt/fund06-mut/copy/engine/__init__.py`, intact 94 passed): 31/31
  single-guard removals killed (budget cap, unknown kept, cash unbounded, actual ≤ reserved,
  id reuse, expiry; fence increment, fence CAS, expiry, cancellation generation, active claim,
  reclaim expiry, deadline clamp; cycle, missing, bound, exact predicate, digest, optional;
  fingerprint conflict, accepted never rebound, revalidation; retry deadline, attempts,
  Retry-After, quarantine, jitter cap, completed-with-failure; witness `is True`, witness
  exception; transition table). Two guards survived their removal in the first pass and were
  deleted as redundant (renew deadline: the expiry is clamped to it; self-dependency: the cycle
  check refuses it). The fail-before of each new guard is its removal mutant.
- Original checkout identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset,
  `uv run --frozen python -c "import engine;print(engine.__file__)"` printed
  `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- NOT RUN: the 35 PostgreSQL tests (`test_transactions_pg.py` 30, `test_races_and_recovery_pg.py`
  5), hence `make test` with pg, and a removal pass over the transaction guards
  (`_require_control` stored checks, lock/fence checks in `finish`/`claim`, `not_due`, the G2
  attempt bound, outbox done guard, `transaction_required`, tenant binding). They are owed before
  the PR is readied; run `make test` locally once Docker responds.

## Evidence report

Kernel engineered and its pure layer fixture-verified (all pure ACs met with removal-sensitive
tests); the database layer is engineered and independently desk-checked but its fixture
verification is pending the PostgreSQL run (AC1/AC3 met-engineered until then). No operational
capability, grant or mount; owed legs D-FUND06-1…5. CI: pending (coordinator records at push).
