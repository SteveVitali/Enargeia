PR-Identity: EVAL02B

# EVAL02B — Same-frame comparison and scoped method decisions

This PR implements chain row 150. It compares the methods of one evaluation run on their one frozen
frame, names everything that stands against a claim, and lets an independent appointed reviewer record a
promotion proposal. It promotes and activates nothing. The decisions are ADR-259 and ADR-260, amended by
ADR-261 (repair round 1), ADR-262 (repair round 2), ADR-263 (repair round 3) and
ADR-264 (repair round 4). The PR targets `stevenvitali/enargeia-v09-eval02c` while #94 is open.

## Requirements

Contributor only; no requirement ID is stamped as solely owned. It contributes to REQ-NYCPERMIT-0009,
REQ-P2-EPI-0006, REQ-P2-DISC-0014, REQ-P2-ADMIN-0013, REQ-P2-EVAL-0002, REQ-P2-EVAL-0004 and
REQ-P2-REFINE-0002, at the engineered and fixture layers.

## What changes

- `engine/method_comparison/` (new): the comparison, its claim eligibility, append-only promotion
  proposals and "continuing bounded investigation" records. It calculates no metric or cost.
- `engine/workbench/method_comparison/` (new): GET `/v1/engine/baseline-comparisons` and `/{id}`, and
  POST `/v1/engine/promotion-proposals`. Nothing is connected as shipped, so each is a typed 503.
- `engine/evaluation_runs/`: exports its reviewer, appointment, evidence and readout checks for reuse,
  and adds `recorded_rows`. Repair round 3 changes how it counts independent groups.
- **Shared code:** `engine/workbench/resources.py` gains `page_window`; the evaluation run list uses it.

## Repair round 1 (ADR-261)

The review (2 MAJOR, 9 MINOR) and the audit (2 HIGH, 6 MEDIUM, 8 LOW) found rules that failed open in the
fixture world with an adopted threshold. None was reachable as shipped. Now:

- **Groups:** a stratum is sufficient by its independent untouched groups, never by its rows.
- **Costs:** a cost needs a known amount that no other arm shares, and an approval needs a verified whole.
  No owner verifies one yet, so no approval can pass.
- **Scope:** an arm outside the promotion predicate's `max_scope` blocks the claim.
- **Next study:** `continue` accepts only a study its owner lets a run bind now.
- **Independence:** nobody who authored what is compared decides about it. They may add evidence.
- **Standing:** a proposal's reviewer, citations, locks and readouts are judged again on every read.
- **One state:** what was judged is what is recorded, else 409 `evaluation_changed`.
- **Investigations** keep their contrary findings and have a bounded effort.
- **Shared code:** `engine.evaluation_design` gains `untouched_groups`, `revision` and `still`;
  `engine.evaluation_runs` gains `evaluated_state` and `still`; `engine.economics` gains `charges_of`.
  Frozen records keep their bytes and digests.

## Repair round 2 (ADR-262)

The re-review found 2 MAJOR and 6 MINOR defects, none reachable as shipped. Now:

- **Investigations stay open:** a new version resolves only the references it adds. A lock, an invalidation or
  a revised record no longer shuts out contrary evidence. The read names held evidence that is out of date.
- **Groups:** rows are joined over the whole frame before a stratum counts them, and one exposed row spoils
  its whole group.
- **Falls are recorded:** a proposal seen to have fallen never stands again. Its reviewer can make a new one.
- **Smaller fixes:** a stated search can only be continued; a study another run binds before the write is
  refused; a lone surrogate is a typed refusal; a failure before the record burns no command.
- **Shared code:** `engine.evaluation_design` gains `dependence_groups`. A study protocol whose power `n`
  counts linked rows apart is now refused when it is authored.
- **Left to round 3 (D-EVAL02B-6):** a study readout counted split group keys, not real groups.

## Repair round 3 (ADR-263)

The second re-review found 1 MAJOR and 4 MINOR defects, none reachable as shipped. Now:

- **One count of independent groups** for strata, power plans, readouts, locks and comparisons. Rows join by split key,
  the split's grouping dimensions, sampling unit, and copy, entity, revision or correction cluster. An interval plan's
  own dimensions join rows for its count.
- **Linked rows get no exact-binomial bound.** A readout counted by the old rule is refused by the lock and the
  comparison. Readouts of frames with no links keep their bytes; a test pins that.
- **A missing or undeclared producer report** is unknown (503) and ends no proposal.
- **Investigation references** are typed before use, and a held one must match in all five members.
- **Shared code:** this changes EVAL02A's metric and EVAL02C's lock check. `engine.evaluation_design` gains
  `study_groups` and loses `dependence_groups` and `untouched_groups`.

## Repair round 4 (ADR-264)

The third re-review found 6 MINOR defects, none reachable as shipped. Now:

- **A partly silent producer** is unknown (503) for each member it told the run, and ends no approval.
- **A lock recorded on an old group count** is named by every read. Its bound and `eligible_scoped` are not served; the
  stored bytes stay.
- **Several interval plans of one estimand** are read together, so their order decides nothing.
- **A grouping that some counted row does not state** gives no bound, and authoring refuses such a plan.
- Two guards that had no failing test have one each.

## Behaviour to check in review

- Arms must prove the same frame from their own recorded evidence, else 409.
- Every read judges each arm again. A judgement dated before what it rests on is 503.
- No threshold policy is adopted, so every comparison is `inconclusive` and no approval can be recorded.
  Rejections and abstentions can, and stay visible.
- A required metric is measured by an estimand whose frozen protocol states that metric.
- Ratios are the nearest binary float, because JSON numbers cannot hold one fifth. Counts are exact.
- The readings the packet does not settle are in D-EVAL02B-2 for the operator.

## Acceptance layers

- AC1 engineered: met over direct HTTP (UI met-engineered(D-EVAL02B-4), F-054).
- AC2 fixture-verified: met on synthetic fixtures.
- AC3 staging-verified: met-engineered(D-EVAL02B-4).
- Human, source and gate legs: met-engineered(D-EVAL02B-5).

## Evidence

- Repair round 4: `make lint` exit 0; the offline suites pass after two of its own new tests were corrected (counts in the
  run ledger); PostgreSQL kernel bridge 5 passed; fail-before on 764fe17c 31 of 39 new cases failed, of which 3 show only
  a missing name. Mutants: 7 of 28 run, all killed. **21 are still to run** (a host memory pause).
- Repair round 3: `make lint` exit 0; the offline suites pass after one fix (counts per suite in the run ledger);
  PostgreSQL kernel bridge 5 passed; fail-before on 60f9759b 85 failed, of which 4 show only a missing name. Mutants:
  14 of 66 run, all killed.
- Mutants of rounds 3 and 4: 38 of 94 had run by 2026-12-30T11:13:20Z, 37 killed. J7 survived until the coordinator added its test. The
  other 56 were held by host memory; this line is updated in the PR when they finish.
- Repair round 2: `make lint` exit 0; offline 2115 passed (the same suites as round 1); PostgreSQL kernel bridge 5
  passed; fail-before on 2d422767 60 failed, of which 55 show a wrong answer; 64 mutants, all killed in the end (six
  needed a new test).
- Repair round 1: `make lint` exit 0; offline 2041 passed (evaluation, economics, their workbench suites,
  commands, architecture); PostgreSQL kernel bridge 5 passed; fail-before on b3653628 126 failed, of which
  30 show only a missing name; 68 mutants, all killed in the end.
- First run: `make lint` exit 0. Offline: 3755 passed (evaluation, economics, use policy, execution, scheduling,
  the whole workbench, architecture).
- PostgreSQL kernel bridge test: 5 passed under the guarded runner. This PR adds no PostgreSQL test.
- Fail-before: the base has neither the package nor the routes, so it shows absence only.
- Removal mutants: 112, all killed. Seven survived at first and got tests; one exposed a wrong metric
  rule, which is fixed.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-EVAL02B-1..5. Notes on D-EVAL02A-9, D-EVAL03-2, D-EVAL03-9 (the acquisition cursor finding),
D-DISC03B-8, D-EVAL01A-5, D-SEC01-3, D-OPS03-3, D-ADMIN01B-4, D-OPS03-10, D-EVAL02C-1 and D-EVAL02C-2.
None closed. Repair round 1 opened and closed none; notes on D-EVAL02B-1..4 and D-EVAL03-2.
Repair round 2 opened D-EVAL02B-6 (the readout's group count) and closed none; notes on D-EVAL02B-1, -2 and -4.
Repair round 3 closed D-EVAL02B-6 and opened none; notes on D-EVAL02B-2 and D-EVAL01B-3.
Repair round 4 opened and closed none; notes on D-EVAL02B-1 and -2.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
