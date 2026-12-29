PR-Identity: EVAL02A

# EVAL02A — Evaluation charter, run and trusted study-readout production

This PR implements chain row 147, the ticket
docs/tickets/147_EVAL02A__evaluation-charter-run-and-trusted-study-readout-production.md, including its
2026-12-29T14:48:40Z dispatch note. The decisions are ADR-246 and ADR-247. It targets
`stevenvitali/enargeia-v09-sem03b` while #91 is open.

## Requirements

Each ID is delivered in part, at the engineered and fixture layers.

- **REQ-NORM-0003.** Delivered:
  - truth comes only from the label owner (exact basis, appointed labelers, `label_cutoff`);
  - per-arm accounting keeps abstention, yield, failed and unexecuted separate;
  - unknown truth gives identification bounds, never a negative;
  - dependence groups are kept.

  Owed: staging, live and human (D-EVAL02A-5, -6) and invalidation by corrections (EVAL02C).
- **REQ-P2-ELE-0006.** Delivered: every metric names its estimand, population, basis, method, denominator
  and provenance. Owed: independent human estimates (D-EVAL02A-6).
- **REQ-P2-ONT-0007.** Delivered for evaluation runs: separate units and denominators per arm and
  estimand, with independent truth. The other evaluation families are owed to their owners.
- **REQ-P2-RES-0014.** Delivered: loss and yield bounds, a frozen oracle and frame, and a readout that is
  never locked or promoted. Owed: the lock (EVAL02C) and the source legs (D-EVAL02A-6).

## Acceptance layers

- **AC1, engineered**, at the library and over direct HTTP. No panel is mounted: there are about 6 bytes
  of bundle headroom (F-054), so the panel is D-EVAL02A-5.
- **AC2, fixture-verified**:
  - Study A gives 1/11 and Study B 10/11, with null confidence and `inconclusive`.
  - The negative cases pass.
  - The PostgreSQL kernel bridge was run through the guarded runner.
  - Removal mutants: 14/14 in the first run; 15/15 offline plus 1/1 PostgreSQL in continuation 1.
- **AC3** is met-engineered(D-EVAL02A-5). **AC4** is met-engineered(D-EVAL02A-6).

Nothing is invented or defaulted: no truth label, metric value, weight, threshold, cost, budget,
appointment or gate answer. A fixture readout is `runtime_observed` with no promotion, and it is never
presented as a study result. No runtime grant ships (F-018).

## What changes

- **`engine/evaluation_runs/`**, the library (`registry`, `documents`, `estimation`, `records`,
  `vocabulary`):
  - charters, and runs admitted under SP-RUN;
  - truth from `EvaluationDesigns.resolved_truth`;
  - complete accounting;
  - one C202 `EvaluationBinding` and one E201 `StudyReadout` per arm;
  - SP-READ at each read.
- **`engine/evaluation_runs/stepping.py`**, the kernel bridge (ADR-247):
  - A run is a `normalize` child job of its charter's budget root, with the payload `evaluation-run:`,
    composed through `PayloadHandlers`.
  - The handler renews its claim before it reads, before each arm and after the last.
  - Results are staged unserved and served only after the kernel's `finish` committed exactly that
    attempt (`settle`; every read settles first).
  - A lost lease or a cancelled root never yields a served readout.
- **Cutoffs at production:** a study protocol's `label_cutoff` and `feature_cutoff`, at production and at
  the current read.
- **`engine/workbench/evaluation_runs/`**, the sole owner of `sem_c07_1/2/3/4/8/9/10/11/12`,
  `e201_eval_4/5/6` and `c201_ui18_1/3`:
  - MP-RUN runs through `MilestonePhases.admit`;
  - reads go through `CommandRegistry.read_invocation`;
  - every route is a typed 503 in the shipped runtime.

## Evidence

- `make lint` exits 0.
- Offline tests:
  - the evaluation suites: 500 passed;
  - the neighbours (workbench, execution, scheduling, architecture): 2604 passed.
- Guarded PostgreSQL: `test_run_jobs_pg.py` 5 passed.
- Fail-before:
  - on 5de0e163: a collection error;
  - on 022219b6: the settlement tests fail to import, and six cutoff and settlement tests fail.
- CI: pending (the coordinator records it at push).

## Deferrals

- **Opened:** D-EVAL02A-1 to D-EVAL02A-8:
  - 1: the durable store;
  - 2: the G4 kind;
  - 3: the bootstrap procedure;
  - 4: the evidence cutoff and owner-recorded feature times;
  - 5: the mounted panel and AC3;
  - 6: the human and source legs;
  - 7: the operator's readings;
  - 8: the production seams and the mounted worker.
- **To PARTIAL:** D-EVAL01A-5 (the readout leg) and D-EVAL01B-4 (SP-RUN).
- **Notes:** D-EVAL01A-6, D-EVAL01B-3, D-PROOF03A-3 (part (a) met for EVAL02A), D-SEM03B-5, D-SEM03B-6,
  D-SEM03A-5, D-OPS02-1, D-OPS02-13, D-FUND06-1 and D-PROOF01A-9.
- **Closed:** none.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
