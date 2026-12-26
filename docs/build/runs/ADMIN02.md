# ADMIN02 — Finite bulk and full original-origin operator work/access surfaces

Spec: docs/tickets/140_ADMIN02__finite-bulk-and-full-original-origin-operator-work-access-surfaces.md (incl. the 2026-11-17 B22 amendment, the 2026-11-26T22:43:55Z CODEORG07 routing note and the 2026-12-26T16:36:10Z dispatch note)
Base: 4fd5f30e (the DATA00J2 tip, PR #84) + the coordinator's dispatch commit b76adef4
Branch: admin02-work (worktree /Users/stevenvitali/Enargeia-wt/admin02); coordinator pushes as stevenvitali/enargeia-v09-admin02
Config: implement-spec, autonomous. Live stage offline-only; production mutations none. Three worker contexts (first run, continuation 1, continuation 2).
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962 (CI-pinned validator)
Started: after the 2026-12-26T16:36:10Z dispatch (first run; WIP commit 35b51370 at 2026-12-26T17:07:47Z)
Status: PARTIAL. The durable identity store leg (D-FUND03-2, B22) is continuation 3 (D-ADMIN02-1). There is no BUILD_INDEX row yet, and the LEDGER `nextTicket` is the coordinator's.
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md (about 595 KB) was read by section and by row. Rows read in full with their dated notes: those naming
ADMIN02 (140); D-FUND03-2 (PARTIAL; this ticket owns the durable-store leg); D-AMEND01-2 (the principal-table writer
grants); D-ADMIN01B-2; D-OPS02-1/-10 and the other D-OPS02 rows; D-OPS03-1/-10; D-DISC01A-6 (owner of the
selection-expression seam: ADMIN02); D-DISC01B-3 (owner ADMIN02, membership flow); D-CODEORG01-3 (owner ADMIN02). The
latest DATA00J2 sections were also read.

## Requirements

REQ-P2-ADMIN-0015 (bounded source-group control: freeze group membership and per-member authority and budget; bulk
pause/resume/cancel/retry preserves partial outcomes, same-effect identity and owed duties) and REQ-P2-ADMIN-0019
(inherited work integration: every H5 M01-M28 discoverable with complete fields; UI closure resolves current upstream
effect). Both are `met-engineered` (engineered and fixture layers; staging and mounted legs deferred).

Sole operation handlers: e201_bulk_1/2/3, e201_access_1…6, e201_filters_create, e201_filters_read.

## Acceptance criteria

AC1 owned typed interfaces and sole-writer behaviour, with honest disabled states; AC2 positive and adverse oracles
through the entry points, with tests that fail when a decisive guard is removed; AC3 mounted API/browser parity, real
service transactions and current-control adverse paths (staging-verified); the human and gate legs as
`met-engineered(D-id)`; the universal phase-gate AC.

## Runs

### First run (b76adef4..35b51370, WIP commit)

- `engine.security.AuthorityGrants` (`grants.py`) and `IdentityStore.membership_generation`.
- `Invocation.security`, set by `submit`; `require_budget_root`, `Guard` and `Scope` made public (ADR-213).
- `engine/workbench/bulk/` (`e201_bulk_1/2/3`), `engine/workbench/access/` (`e201_access_1…6`; `duties.py`, the 28
  pinned H5 duties) and `engine/workbench/filters/` (`e201_filters_create/read`), all through `with_handler`.
- `JobsOwner.duty_work` and `work_items.duty_heads`.
- Routes, the runtime fields (all `None`: typed 503) and the dispatch wiring; `test_django_free_imports.py` extended.
- Tests passed: 34 route tests, 17 grant-book unit tests, 2 PostgreSQL duty-work tests, 348 architecture tests and
  1358 workbench non-PostgreSQL tests. `make lint` was clean. The run stopped before the records (context).

### Continuation 1 (35b51370..b9e11350)

- 12 `membership_generation` tests (`tests/engine/security/identity/test_membership_generation.py`).
- 8 PostgreSQL operator-surface tests over the real job owner (`tests/engine/workbench/jobs/test_operator_surfaces_pg.py`):
  - bulk cancel on the original root;
  - no current control;
  - a member permission withdrawn before execution;
  - `first_detected_at` kept through retry, reassignment and repair;
  - an unresolved effect never closing;
  - a denied origin withheld;
  - every duty listed over the real work owner;
  - with active time, waiting, cash, unknown outcomes and the restricted origin covered across these.
- `RealOwnersProvider` (`tests/support/operator_surfaces.py`); a docstring path correction in `access/duties.py`.
- Results: the PostgreSQL suites passed (599), plus 1043 security, execution and architecture tests.
- 57 removal mutants were written (`/private/tmp/claude-501/s/634250339942/scratchpad/admin02-mut/mutants.py`, runner
  `run.py`). None has been run.

### Continuation 2 (this run, b9e11350..HEAD): records only, under the 2026-12-26 disk hold

- ADR-212 (the grant book, bulk semantics and digest, access owner, duty register and pins, filters, wiring), ADR-213
  (`Invocation.security` and `require_budget_root` on ADMIN01B's protocol), ADR-214 (Proposed: the durable identity
  store plan) and the regenerated ADR index.
- DEFERRALS: D-ADMIN02-1…9, with notes on D-FUND03-2, D-AMEND01-2/D-OPS02-1, D-ADMIN01B-2, D-OPS02-10, D-DISC01A-6,
  D-CODEORG01-3, D-DISC01B-3 and D-OPS03-10.
- The AGENTS note, the architecture update note, this ledger, the PR body and one PHASE LOG entry.
- No code changed. No PostgreSQL test, mutant or archive copy was run (hold).

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| Deliverable 1: all 28 M01-M28 discoverable with trigger, owner, evidence, action, effect, age, work, wait, cash, readout and failed outcomes, even with zero work | engineered | fixture-verified | met-engineered(D-ADMIN02-5) | access/duties.py, owner `_duties`; test_duty_register.py (pins), test_operator_surfaces_pg.py, test_duty_work_pg.py | mounted panel D-ADMIN02-5 |
| Deliverable 2: bulk at most 100 members, exact manifest, digest and version membership, per-member authority and recheck; no mass identity, activation or union grant | engineered | fixture-verified | met-engineered(D-ADMIN02-3, D-ADMIN02-4, D-ADMIN02-9) | bulk/owner.py; test_bulk_routes.py; PostgreSQL bulk cancel over the real job owner | select-all manifests D-ADMIN02-4; `cancelled` reading D-ADMIN02-9 |
| Deliverable 3: access panels consume the root security owner; J1 origin and current effects decide closure; customer/billing/public duties gated | engineered | fixture-verified | met-engineered(D-ADMIN02-2, -5, -6, -8) | security/grants.py, access/owner.py; test_authority_grants.py, test_access_and_filter_routes.py | durable grants, approvals source, production provider, panel |
| Deliverable 4: finite typed FilterDraft create/read, never SQL or a policy bypass | engineered | fixture-verified | met-engineered(D-ADMIN02-3) | filters/owner.py; test_access_and_filter_routes.py (first-filter journey, closed draft, other tenant, stale admission, revoked read) | durable store |
| B22 owned leg: durable identity store (D-FUND03-2) and its writer grants (D-AMEND01-2) | engineered, fixture | none | missed (continuation 3, D-ADMIN02-1) | ADR-214 plan | held by the disk hold |
| AC1 typed interfaces, sole writers, honest disabled states | engineered | fixture-verified | met-engineered(D-ADMIN02-5) | the typed-503 tests in each route suite; no second registry, ledger or validator | panel |
| AC2 oracles through the entry points; removal kills | fixture-verified | fixture-verified (oracles) | partial | the test files above, all passing | fail-before and the 57 mutants pending (hold) |
| AC3 mounted parity, real transactions, current-control adverse paths | staging-verified | fixture-verified | met-engineered(D-ADMIN02-5) | PostgreSQL tests over the real job owner, current-control witness and original roots | mounted browser leg, staging |
| Human and gate legs | engineered | engineered | met-engineered(D-ADMIN02-5, D-ADMIN02-7) | DEFERRALS rows | at their gates |
| Universal AC | agentic | see Evidence | partial | lint, offline tests, validator, ADRs, DEFERRALS | fail-before, mutants, full suite (CI), BUILD_INDEX and LEDGER at close |
| Out of scope respected | — | — | met | no source, held, grant, deploy or paid act; no panel beyond the budget | — |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context | — | — | met (CI: coordinator) | dates from `date -u`; protected records only appended; no gate answered; harness in the header and trailers; held files untouched | — |

## Evidence log

- Continuation 2, 2026-12-26: `make lint` exit 0 (ruff, format, mypy, Prettier, review checker inventory/map/live
  PASS), run on b9e11350 and again on the closeout tree.
- Continuation 2 offline subset (`-m "not pg"`): `tests/engine/workbench/operator_surfaces`,
  `tests/engine/security/test_authority_grants.py`, `tests/engine/security/identity/test_membership_generation.py`,
  `tests/engine/workbench/jobs`, `tests/architecture`: 475 passed, 326 deselected (PostgreSQL), 0 failed, 41.85 s.
- Build-memory validator (CI pin ca89962) on the closeout: tree mode exit 0 (0 violations; 19 warnings, the known
  F-040 reqindex warnings on historical ticket files, none on a file this ticket added); `--range 4fd5f30e..HEAD`
  exit 0 (0 violations, 0 warnings; 687 changed protected lines judged).
- **Pending under the disk hold (honest gap):**
  - The fail-before on a `git archive` of 4fd5f30e plus the new tests has not been run.
  - The 57 removal mutants have not been run.
  - No PostgreSQL test has run in continuation 2; the continuation 1 results above stand.
  - The coordinator runs the fail-before and the mutants after the hold (worker brief).
- No full local `make test` (briefs). CI is the full-suite gate.
