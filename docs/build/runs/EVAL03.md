# EVAL03 — All-in accounting, scenario branches and lifecycle/reuse decisions

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-29T22:39:29Z (the dispatch note; the run read no clock at its start)
Closed: 2026-12-29T23:12:00Z (provisional; the coordinator confirms after review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/148_EVAL03__all-in-accounting-scenario-branches-and-lifecycle-reuse-decisions.md,
with its 2026-12-29T22:39:29Z dispatch note, plus briefs/eval03.md and briefs/worker-common.md.
Base: aa225a6e, the coordinator's dispatch on the EVAL02A ready head c62272f9.
Branch: eval03-work, in the worktree /Users/stevenvitali/Enargeia-wt/eval03 (one run, one context
compaction). The coordinator opens the PR; while #92 is open it targets
`stevenvitali/enargeia-v09-eval02a`.
Config: implement-spec, autonomous, no push and no PR. Offline only, no production mutation. No
model, provider, paid or network call. `make setup` was not run: `uv run --frozen` built the Python
environment; the frontend was not installed (no frontend change).

## Inputs read

AGENTS.md (all notes), SETUP.md, worker-context.md, context-profiles/EVAL03.json, the contract and
its dispatch note, the complete EVAL03 packet (normative.json decoded through its
`$packet_value`/`$packet_object` roots, prose.md, requirements.json, requirements-owner.json), the
F201 economics oracle and G6 `P01_contract.json`. Code: `engine.workbench.jobs.cost_readouts`,
`engine.execution.budget`, `engine.workbench.evaluation_runs` (the owner pattern), the shared
command protocol, `resources.servable`, the dependency-rules test.

## Deferrals read

The whole file, line by line, by a read-only helper before implementation; the worker then read
D-EVAL02A-9, D-EVAL01A-5 and D-OPS02-13 directly. None is closed (no owed leg is delivered).

## Requirements (stamped per ID)

Each is delivered in part, at the engineered and fixture layers only.
- **REQ-GROWTH-0002** (expansion increment): delivered the instrument `expansion_increment` (the
  customer decision, coverage vs confidence, purchaser overlap, permitted output, added
  source/product/company work and cash, counterfactual, substitute; no-addition and stop/revisit
  kept; promote without actual evidence is `revisit`) and the cash/allocation/paid-month and
  unknown-input checks (`cash_report`). Owed: actual records and buyer decisions (D-EVAL03-4).
- **REQ-GROWTH-0003** (portability vs reuse): delivered `reuse_orders` (first/second/third by
  platform family and by semantic domain), `reuse_claim` (demonstrated only against adopted
  conditions, actual evidence and first-product non-degradation) and `reuse_delta`. Owed: staging
  second/third-source runs and actual operations/customer evidence (D-EVAL03-3, -4).
- **REQ-P2-ALE-0003** (missing cost never zero): delivered: unknown attempt cost, rate, line,
  whole and denominator stay null with a reason; unsettled exposure is kept. Owed: per-capability
  readiness records (other owners).
- **REQ-P2-ONT-0009** (same workloads, null budgets apart from measured): delivered: the six F201
  branches over the same P/G workloads as separate scenario versions, every value `assumed`, no
  total. Owed: benchmark and operating evidence (D-EVAL03-4).
- **REQ-P2-EVAL-0003** (growth under adopted caps): delivered `growth_readiness` (every burden
  measured, adopted caps of the same unit), sensitivities 1825000/18250/1825 as sensitivities,
  `measured_p95` null (EC01–EC03). Owed: adopted caps and measured burdens (D-EVAL03-4, -5).
- **REQ-P2-REFINE-0003** (shared vs specialized lifecycle cost): delivered `method_decision`
  (runtime and complete lifecycle dimensions, shared machinery apart from the policy choice, a
  claim supported only on actual figures in one unit). Owed: actual lifecycle evidence (D-EVAL03-4).

## Acceptance criteria

- AC1 (engineered): met for the three sole handlers over the shared protocol (scope, epoch,
  control, budget root, idempotency, head checks, tenant isolation, typed 503 when unconnected);
  the co-delivered UI is met-engineered(D-EVAL03-3) (F-054).
- AC2 (fixture-verified): met: F201 six branches, unit and retry counterexamples, EC01–EC05,
  sensitivities and G6 expansion example through the implemented entrypoints; 10/10 mutants killed.
- AC3 (staging-verified): met-engineered(D-EVAL03-3).
- Human/gate legs: met-engineered(D-EVAL03-4).
- Universal AC: lint and tests green as below; BUILD_INDEX row and CURRENT STATE are the
  coordinator's (see the gap table).

## Evidence log

- Python half of `make lint` (ruff, format, mypy over 581 files, wire check, review checker
  inventory/map/live): exit 0. The frontend lint was not run (no frontend change, no node_modules).
- Offline: economics + workbench/economics 56 passed; architecture + workbench + economics 2004
  passed, 426 deselected; use_policy + execution + scheduling 609 passed, 545 deselected.
- PostgreSQL: none (no pg test is added or touched).
- Fail-before on aa225a6e with the new tests: collection error (`engine.economics` absent).
- Mutants on a `git archive` copy (`engine.__file__` inside it), 10/10 killed: retries counted
  twice, alternative rates in one body, alternatives not additive, receipt not actual,
  denominator unverified, payment once, interval union, caps unadopted, actual figure
  unevidenced, actual readout re-check. Each copy was removed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-EVAL03-1 |
| Actual readouts through `e201_cost_inspect`, MetricReadouts | D-EVAL03-2 (with D-EVAL02A-9) |
| Mounted panel (F-054) and AC3 | D-EVAL03-3 |
| Actual cash, work, growth, expansion and reuse evidence | D-EVAL03-4 |
| Input producers, allocation policy | D-EVAL03-5, D-OPS02-13 |
| Operator readings | D-EVAL03-6 |
| Integration "real shared handler + storage/current-control + job/effect root" | real shared handler and current scope; no kernel job (a proposal spends nothing); storage in process |
| Runtime grant | none (F-018) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 148 | the coordinator writes it once the PR exists |
| LEDGER CURRENT STATE | not edited (task instruction); one PHASE LOG entry only |
