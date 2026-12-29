PR-Identity: EVAL03

# EVAL03 — All-in accounting, scenario branches and lifecycle/reuse decisions

This PR implements chain row 148, the ticket
docs/tickets/148_EVAL03__all-in-accounting-scenario-branches-and-lifecycle-reuse-decisions.md, including
its 2026-12-29T22:39:29Z dispatch note. The decision is ADR-250. It targets
`stevenvitali/enargeia-v09-eval02a` while #92 is open.

## Requirements

Each ID is delivered in part, at the engineered and fixture layers (details in runs/EVAL03.md).

- **REQ-GROWTH-0002.** Delivered: the expansion-increment instrument and the cash, allocation,
  paid-month and unknown-input checks. Owed: actual records and buyer decisions (D-EVAL03-4).
- **REQ-GROWTH-0003.** Delivered: first/second/third results by platform family and by domain;
  demonstrated reuse only under adopted conditions with actual evidence. Owed: D-EVAL03-3, -4.
- **REQ-P2-ALE-0003.** Delivered: missing cost, rates, wholes and denominators stay null, never zero.
- **REQ-P2-ONT-0009.** Delivered: the six F201 branches over the same workloads, all assumed, no total.
  Owed: benchmark and operating evidence (D-EVAL03-4).
- **REQ-P2-EVAL-0003.** Delivered: growth readiness only under adopted caps with every burden
  measured; sensitivities stay sensitivities; no p95. Owed: caps and measurements (D-EVAL03-4, -5).
- **REQ-P2-REFINE-0003.** Delivered: shared-versus-specialized decisions over runtime and complete
  lifecycle cost, supported only on actual figures. Owed: actual evidence (D-EVAL03-4).

## Acceptance layers

- AC1 engineered: met (UI met-engineered(D-EVAL03-3), F-054).
- AC2 fixture-verified: met.
- AC3 staging-verified: met-engineered(D-EVAL03-3).
- Human and gate legs: met-engineered(D-EVAL03-4).

## What changes

- New library `engine.economics` (layer `economics -> codec`): closed E201 `EconomicScenario` and
  `CostReadout` decoders and owner rules, `ScenarioBook`, scenario readouts and branch tables,
  actual accounting (attempts/effects/payments, allocation views, paid months, dated conversions,
  person hours, founder valuation apart, per-useful nulls), growth and lifecycle instruments.
- New owner `engine.workbench.economics` (purpose `cost accounting`): `e201_economicscenario_propose`
  through `with_handler`, `e201_economicscenario_inspect`, `e201_cost_inspect` (scenario readouts;
  actual readouts only through a re-checked seam). `Runtime.economics` is `None` in the shipped
  runtime (typed 503). No panel, no grant, no kernel write.
- Routes, runtime, dispatch, the dependency-rules table, the module map and architecture.md.

## Evidence

- Python half of `make lint`: exit 0. Offline: 56 (own), 2004 (architecture + workbench + own),
  609 (use_policy, execution, scheduling) passed. No PostgreSQL test added.
- Fail-before on aa225a6e: collection error. Mutants 10/10 killed on a removed `git archive` copy.
- ci: pending (coordinator records at push).

## Deferrals

Opened D-EVAL03-1..6. Notes on D-EVAL02A-9, D-EVAL01A-5, D-OPS02-13. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
