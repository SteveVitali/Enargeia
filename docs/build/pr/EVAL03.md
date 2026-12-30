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

## Repair round 1 (eval03-fix1, ADR-251)

Closes the review's 5 MAJOR and 10 MINOR and the audit's 3 HIGH, 5 MEDIUM and 5 LOW:

- **Exact arithmetic:** `Fraction` throughout (no `Decimal` context, no `scaleb`); results built
  digit by digit; numbers bounded by the codec's `MAX_NUMERIC_TOKEN` (`1E-200000` refused at once);
  floats refused on library input; a non-terminating result is null with its reason; a proposal
  whose readout no JSON float equals is refused 422 before it is recorded.
- **Counting once:** a repeated `entry_id` is refused, paid cash names its one payment event, and a
  readout repeating an attempt or receipt is refused; parent cycles are refused.
- **Unknown wholes:** categories are F201 `C_all`; a missing category keeps the whole unknown; a
  known actual whole needs every line receipted.
- **Method decisions:** every runtime dimension must be measured; the compute cost joins the total;
  ties are never supported; negative figures are refused.
- **The caller's word:** every evidence, adoption and readout ref is a full E201 Ref; actual burdens
  need evidence; the seam withholds a self-reported count (503 `denominator_unverified`); reuse
  steps name distinct sources.
- **Values:** non-negative costs and denominators, `token_unit` ≥ 1, aware instants and UTC months,
  dated positive conversions chosen by date, per-basis model subtotals, unresolved attempts reserve
  their maximum, structural retry and alternative guards, bounded names.
- **503s:** a raising seam is a typed 503 and each owner 503 has its own detail.

Evidence: `make lint` 0; offline 150 (own) and 2275 (economics, workbench, execution, architecture)
passed; fail-before on d698bfca 64 failed + 1 collection error; mutants 58/58 (the reviewer's 16
and 42 removal mutants). Deferrals: opened D-EVAL03-7..9; notes on D-EVAL03-6 (readings),
D-EVAL03-2, D-SEM03A-5 and a dates correction. Existing assertions changed in shape only (listed in
ADR-251). ci: pending (coordinator records at push).

## Repair round 2 (eval03-fix2, ADR-252)

Closes the focused re-review's 2 MAJOR and 7 MINOR:

- **Unknown wholes:** the actual-readout seam withholds any claimed whole cost (503
  `whole_cost_unverified`). Before this round one was served as complete, although ADR-251 §5 said
  none was. `whole_cost` derives its exclusions from the cash entries, and only paid spend covers a
  category.
- **Volumes:** the guards know the packet's two all-attempt names and accept disjoint charges of one
  stage. What any other volume counts is the caller's declaration, and nothing checks it: a
  mislabelled volume is still multiplied.
- **References are decoded, never resolved.** Results that rest on them say so in `qualification`.
- **Accepted now:** one payment over several invoice lines; the job owner's finished attempt of
  unknown cost; cents read exactly (0.1 + 0.2 = 0.3). One receipt under two spellings counts once.
- **Instruments:** correction, deletion, backfill with its peak, storage, latency, query, coverage
  and the G6 control demand. An unknown input gives a null that names it, and no quantile is made
  up. The G6 storage total has no finite decimal; the packet's 28.00004533… is it to 28 digits.

**AC2:** met at the fixture layer, in part over HTTP and in full in the library. Deferred: the 0.02
and 0.2 branches over HTTP (D-SEM03A-5), an actual whole or per-useful readout (D-EVAL03-2), actual
inputs and resolved references (D-EVAL03-4, -5).

Evidence: `make lint` 0; offline 266 (own) and 2391 passed (economics, workbench, execution, architecture);
fail-before on 3aab6082 34 failed on behaviour (missing names stubbed); mutants 109/109 (16 + 18
reviewers', 75 of this round). Deferrals: D-EVAL03-8 done; notes on D-EVAL03-2, -4, -5, -6
(readings), -7, -9 and D-SEM03A-5. One existing expectation is reversed and two tests are replaced
(listed in ADR-252). ci: pending (coordinator records at push).

## Repair round 3 (eval03-fix3, ADR-253)

Closes the second re-review's 6 MINOR:

- **One semantic rate:** a semantic rate on the packet's all-attempt volume excludes any other semantic
  rate in that scenario (808 and 880 are refused). Token, storage and review charges stay accepted.
- **Omitted inputs:** a latency quantile needs the assigned count and is null when outcomes are missing. A
  correction with work but no steps has an unknown duration, not 0 s.
- **Exclusions:** a line of unknown cost must list its category. An actual amount without a receipt is in no
  subtotal and is disclosed. The job owner's `cost_lines_restricted` reaches the reader.
- **`expected_recovery_work`** names its unknown inputs.
- **Tests** for the three surviving mutants.

Evidence: `make lint` 0; offline 296 (own) and 2419 passed (economics, workbench, execution, architecture);
fail-before on 67473670 21 failed on behaviour (30 with the changed signatures); mutants 38/38 (18
reviewer's, 20 of this round). Deferrals: opened D-EVAL03-10 (`net_useful`, REC.1); notes on D-EVAL03-2, -4
and -6 (readings). Existing assertions changed in shape only (listed in ADR-253). ci: pending (coordinator
records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
