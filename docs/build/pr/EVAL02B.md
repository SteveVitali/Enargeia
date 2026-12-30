PR-Identity: EVAL02B

# EVAL02B — Same-frame comparison and scoped method decisions

This PR implements chain row 150. It compares the methods of one evaluation run on their one frozen
frame, names everything that stands against a claim, and lets an independent appointed reviewer record a
promotion proposal. It promotes and activates nothing. The decisions are ADR-259 and ADR-260. The PR
targets `stevenvitali/enargeia-v09-eval02c` while #94 is open.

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
  and adds `recorded_rows`. No behaviour changes.
- **Shared code:** `engine/workbench/resources.py` gains `page_window`; the evaluation run list uses it.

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

- `make lint` exit 0. Offline: 3755 passed (evaluation, economics, use policy, execution, scheduling,
  the whole workbench, architecture).
- PostgreSQL kernel bridge test: 5 passed under the guarded runner. This PR adds no PostgreSQL test.
- Fail-before: the base has neither the package nor the routes, so it shows absence only.
- Removal mutants: 112, all killed. Seven survived at first and got tests; one exposed a wrong metric
  rule, which is fixed.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-EVAL02B-1..5. Notes on D-EVAL02A-9, D-EVAL03-2, D-EVAL03-9 (the acquisition cursor finding),
D-DISC03B-8, D-EVAL01A-5, D-SEC01-3, D-OPS03-3, D-ADMIN01B-4, D-OPS03-10, D-EVAL02C-1 and D-EVAL02C-2.
None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
