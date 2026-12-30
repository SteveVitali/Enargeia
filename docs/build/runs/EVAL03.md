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

## Repair round 1 (eval03-fix1, ADR-251)

Started: 2026-12-29T23:38:07Z (first clock read of the round). Closed: 2026-12-29T23:58:06Z (provisional; the
coordinator confirms after re-review and CI). Base d698bfca (the coordinator's merge of the first
run); branch `eval03-fix1` in /Users/stevenvitali/Enargeia-wt/eval03; fresh worker, no compaction.
Inputs: briefs/eval03-fix1.md, the review report (CHANGES REQUIRED, 5 MAJOR, 10 MINOR) and its
mutants and probe, the audit report (3 HIGH, 5 MEDIUM, 5 LOW) and its probes (copied into tests as
regressions; nothing run from those folders). No model, provider, paid or network call.

### Findings → disposition

| finding | fix |
|---|---|
| H1 exactness | `Fraction` arithmetic, digit-built `exact_decimal`, codec bound, floats refused on library input, unservable readouts refused 422 at propose (§1) |
| MAJOR-1, H3, MINOR-8 | `entry_repeated`, `payment_event_required`, one event one entry; readout `attempt_repeated`/`receipt_repeated` refused (reading); `parent_cycle` (§2) |
| MAJOR-2 | `cash_category`, `missing_categories`, `whole_known`; `whole_cost_unreceipted`, `unknown_line_valued` (§3) |
| MAJOR-3, M1 | runtime dimensions required; runtime compute cost in the total; tie never supported; `negative_figure` (§4) |
| MAJOR-4, H2, M2, MINOR-9 | `require_ref` on every evidence/adoption/readout ref; evidenced actual burdens; seam 503 `denominator_unverified`; `ReuseStep.source_id` distinct (§5) |
| M3–M8, MINOR-1, -2 | exact types, no negatives, `token_unit` ≥ 1, per-basis model subtotals, dated positive conversions by date, aware instants, UTC months, unresolved attempts reserve their maximum, structural guards (§6) |
| MAJOR-5, L5 | tests kill M06–M12 and M16; refusal-code table |
| MINOR-3, -4 | D-EVAL03-7, D-EVAL03-8 (exact selectors) |
| MINOR-5, L1, L2, L3, L4 | D-SEM03A-5 note; own 503 details; typed 503 for a raising seam; `line_id_too_long`; parent cycles; null values name their reason (§1, §7) |
| MINOR-6 | stamps corrected below; D-EVAL03-9 |
| MINOR-7 | dated correction note in DEFERRALS; round-1 records kept as written |

### Requirements (corrected stamps; supersede the round-1 stamps above, which are kept)

All at the engineered and fixture layers only.
- **REQ-P2-ALE-0003**: delivered the "missing cost never zero" leg: unknown attempt cost, rate,
  line, category, whole and denominator stay null with a reason; unresolved exposure is reserved or
  unknown. Owed: per-capability readiness outcomes and cursors (D-EVAL03-9); actual records
  (D-EVAL03-4, -5).
- **REQ-P2-EVAL-0003**: delivered `growth_readiness` over evidenced actual burdens and an adopted
  cap whose adoption is a full E201 ref, sensitivities as sensitivities, `measured_p95` null.
  Owed: adopted caps and measured burdens (D-EVAL03-4, -5); the correction, deletion, backfill and
  storage instruments (D-EVAL03-8).
- **REQ-P2-REFINE-0003**: delivered `method_decision` over every runtime and lifecycle dimension
  measured with evidence, the compute cost in the total, ties not supported. Owed: actual evidence
  (D-EVAL03-4).
- **REQ-GROWTH-0003**: delivered `reuse_orders`/`reuse_claim` over distinct sources and adopted
  conditions given as a full E201 ref, `reuse_delta`. Owed: staged runs and actual evidence
  (D-EVAL03-3, -4).
- **REQ-GROWTH-0002**: delivered `expansion_increment` and the cash instruments (one line and one
  payment once, `C_all` categories, paid months). Owed: per-view hour allocation (D-EVAL03-7),
  actual records and buyer decisions (D-EVAL03-4).
- **REQ-P2-ONT-0009**: unchanged from round 1 (six branches, never added). Owed: D-EVAL03-4; the
  HTTP leg of the 0.02/0.2 branches (F-056, D-SEM03A-5).

### Evidence

- Offline (one pytest at a time, `pgrep` checked): economics + workbench economics 150 passed;
  economics + workbench + execution + architecture 2275 passed, 519 deselected (pg). No
  PostgreSQL test is added or touched, so none was run.
- `make lint`: exit 0 (ruff, format, mypy, wire check, frontend ESLint/Prettier, review checker
  inventory/map/live). `frontend/node_modules` was missing: `npm ci --ignore-scripts --no-audit
  --no-fund --offline` installed it from the cache.
- Fail-before on a `git archive d698bfca` copy with the new tests (`engine.__file__` inside it):
  64 failed and 1 collection error (`test_exact_arithmetic.py`, 11 tests: ImportError of
  `exact_value`); the 503-detail table was replaced by a stub there, since `owner.DETAILS` does
  not exist at d698bfca. The new tests that pass there pin guards that already existed (the
  reviewer's surviving mutants). The copy was removed.
- Mutants on a `git archive` copy of a930bdab (`engine.__file__` inside it): the reviewer's 16
  (re-targeted to the new code where their text moved) 16/16 killed; 42 removal mutants, one or
  more per fix, 42/42 killed after N04 (fraction bound) gained a test in 82ad68d3. Total 58/58.
  The copy was removed.

### Changed existing assertions (shape only, intent kept; ADR-251)

`test_model_cost_counts_cached_input_once_at_its_own_price`, `test_ec04_one_payment_once_with_views_that_never_add`,
`test_currencies_add_only_through_an_explicit_dated_policy`, `test_people_are_counted_once_and_agents_apart`, and
the growth/reuse helpers of `test_growth_and_lifecycle.py`.

## Repair round 2 (eval03-fix2, ADR-252)

Harness: claude-code/claude-opus-5-6/subagent. Started: not read from the clock (first clock read of the
round 2026-12-30T00:28:14Z, after the code commits). Closed: 2026-12-30T00:38:03Z (provisional; the coordinator
confirms after re-review and CI). Base 3aab6082; branch `eval03-fix2` in
/Users/stevenvitali/Enargeia-wt/eval03; fresh worker, one context compaction. Inputs:
briefs/eval03-fix2.md, the focused re-review report (CHANGES REQUIRED, 2 MAJOR, 7 MINOR) with its
probes and mutants (copied into tests as regressions; nothing run from that folder). No model,
provider, paid or network call.

### Findings → disposition

| finding | fix |
|---|---|
| MAJOR-1 unknown whole served or computed as known | seam 503 `whole_cost_unverified`; `whole_cost_unlined`; exclusions derived from the cash entries; only paid spend covers a category (§1). ADR-251 §5's sentence corrected |
| MAJOR-2 volume guard | the packet's two names only; prices alternative per attempt or per dimension; disjoint charges accepted; everything else is stated to be the caller's declaration, with a test that it is not detected (§2) |
| MINOR-1 shape is not resolution | `qualification` on every result resting on a reference; docstrings; D-EVAL03-4, -5 (§3) |
| MINOR-2 one payment, several lines | key is line plus event; `payment_conflict` when one event's lines disagree (§4) |
| MINOR-3 the job owner's lines | receipt on an unscoped `unknown` line; `stated_decimals`; two currencies to D-EVAL03-6 (§4) |
| MINOR-4 unnamed nulls | `ReuseDelta.unknown_terms`; `ModelCost.reasons` (§4) |
| MINOR-5 surviving mutants | R01, R06, R08, R10, R12, R14, R15 each have a test and are killed |
| MINOR-6 one receipt, two spellings | key is schema, kind and id (§4) |
| Deferral owners (MINOR-6/-7 of the brief) | D-EVAL03-7 to REC.1 (no open ticket produces work entries); D-EVAL03-9 to EVAL02B |
| Deliverable 3 instruments | built (§5); D-EVAL03-8 DONE |

### Requirements (these supersede the round-1 repair's stamps where they differ)

Engineered and fixture layers only.
- **REQ-P2-ALE-0003**: the "missing cost never zero" leg now also holds for a claimed whole and for
  each instrument's inputs. Owed: readiness outcomes and cursors (D-EVAL03-9), actual records
  (D-EVAL03-4, -5).
- **REQ-P2-EVAL-0003**: the correction, deletion, backfill, storage, latency, query and coverage
  arithmetic exists. Owed: adopted caps, measured burdens and resolved references (D-EVAL03-4, -5).
- **REQ-P2-REFINE-0003**, **REQ-GROWTH-0002**, **REQ-GROWTH-0003**: as before, and each outcome says its
  references were not resolved. Owed: as before, plus the resolver (D-EVAL03-4, -5) and per-view hours
  (D-EVAL03-7).
- **REQ-P2-ONT-0009**: unchanged.

### AC2, exactly

Met at the fixture layer:
- through the mounted HTTP handlers: scenario proposal, revision, inspection and refusals; the two
  2 USD packet branches served, and the four at 0.02 and 0.2 refused 400 with nothing recorded; the
  legacy volume refusal; disjoint charges; the actual-readout seam's served and withheld answers;
- through the library entry points only: all six branches, EC01 to EC05, the sensitivities, the G6
  expansion example, the F201 `/models/4` to `/models/10` equations and the G6 control demand.

Deferred: the 0.02 and 0.2 branches over HTTP (D-SEM03A-5, F-056); an actual whole or per-useful
readout (D-EVAL03-2); actual inputs and resolved references (D-EVAL03-4, -5); `net_useful`
(D-EVAL03-4); mounted browser parity (AC3, D-EVAL03-3).

### Evidence

- Offline: economics + workbench economics 266 passed; economics + workbench + execution +
  architecture 2391 passed. No PostgreSQL test is added or touched, so none was run.
- `make lint`: exit 0.
- Fail-before on a `git archive 3aab6082` copy with this round's tests (`engine.__file__` inside it).
  As they are, 6 test modules fail at import, because the names do not exist there. With the missing
  names stubbed in the copy, 34 fail on behaviour and 154 pass (run at 67dbccc1, before the six HTTP branch tests were
  added; those pin existing behaviour and were not run there). The three instrument modules
  (`test_control_demand.py`, `test_repair_burden.py`, `test_workload.py`) stay import errors: there
  was no arithmetic to fail. New tests that pass there: the three accepted ways to state a
  category's spend, the R06/R15 exposure test (a surviving-mutant pin), the packet's names and
  unit, `attempted_task` refused, a plain first-attempt volume, same-dimension alternatives, and
  the undetected mislabelled volume.
- Mutants on `git archive` copies (`engine.__file__` inside them), retargeted where the text moved:
  the first reviewer's 16/16, the re-reviewer's 18/18, 33/33 for this round's fixes and 42/42 for the
  instruments. Total 109/109. The first pass, at 66bbf27f, killed 106; F07, F25 and I28 survived,
  gained tests in 67dbccc1 and were killed there. The engine code did not change in between.
- **Process departure:** the first mutant pass ran while an EVAL02C pytest was running on the host
  (`pgrep` showed it, and the command did not stop on it). Those were offline runs with no database.
  Every later run waited for an idle host.
- All copies were removed.

### Changed existing assertions

Listed with reasons in ADR-252. One expectation is reversed: a claimed whole on the seam was pinned as
served "available" and is now 503. Two round-1 guard tests are removed and replaced.

## Repair round 3 (eval03-fix3, ADR-253)

Harness: claude-code/claude-opus-5-6/subagent. Started: not read from the clock (first clock read of the
round 2026-12-30T01:09:49Z). Closed: 2026-12-30T01:23:16Z (provisional; the coordinator confirms after re-review and
CI). Base 67473670; branch `eval03-fix3` in /Users/stevenvitali/Enargeia-wt/eval03; fresh worker. Inputs:
briefs/eval03-fix3.md and the second focused re-review report (READY WITH MINORS, 6 MINOR) with its
probes and mutants (copied into tests as regressions; no probe run from that folder, and the mutant table
was read from it). No model, provider, paid or network call.

### Findings → disposition

| finding | fix |
|---|---|
| MINOR-1 one semantic rate | a semantic rate on `attempted_task` or `semantic_tasks_month` excludes any other semantic rate, in either order; 808 and 880 pinned; reading in D-EVAL03-6 (§1) |
| MINOR-2 omitted inputs | `latency_quantile(assigned=)`; `correction_work` without steps is unknown unless all four work counts are empty (§2) |
| MINOR-3 the seam's exclusions | unlisted category refused; an unreceipted actual amount outside the subtotals and listed; the job owner's omissions carried to `state.omissions` (§3) |
| MINOR-4 `expected_recovery_work` | a `Quantity` that names its unknown factors by position (§4) |
| MINOR-5 surviving mutants | N06, N07 and N12 each have a test and are killed (§5) |
| MINOR-6 `net_useful` | D-EVAL03-10, owner REC.1: no open ticket's packet contains the model |

### Requirements

The stamps of round 2 stand; nothing moves layer. REQ-P2-ALE-0003's "missing cost never zero" leg now also
covers an omitted assigned count, omitted repair steps and a readout's undisclosed exclusions.

### Evidence

- Offline: economics + workbench economics 296 passed. Economics + workbench + execution + architecture
  2419 passed, run before the last two test cases were added (test file only; they are in the 296).
  No PostgreSQL test is added or touched, so none was run (the coordinator's hold also applied).
- `make lint`: exit 0.
- Fail-before on a `git archive 67473670` copy with this round's tests (`engine.__file__` inside it): 30
  failed, 264 passed. With the changed signatures shimmed in the copy, 21 fail on behaviour and 273 pass. The
  tests for N06, N07 and N12 and the attempt-unit test pin behaviour that was already right; they fail only
  under their mutants.
- Mutants on one `git archive` copy: the re-reviewer's 18/18 (N01 and N14 retargeted where the text moved) and
  20/20 of this round. Total 38/38. N16 survived the first pass, because the new clause refused its test case
  first; it gained its own test and is killed. The owner's mutants were rerun on the final owner.
- Every run used the shared one-at-a-time runner. The copy was removed.
- An import of the job owner's internal module failed the dependency-rules test in the first wide run; the
  omission code is now the owner's constant, compared with the job owner's in a test.

### Changed existing assertions

Listed in ADR-253. Shapes only (the assigned count, `.value`, the unknown line's category, the seam
fixture's omissions); no expected value changed.
