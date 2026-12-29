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

## Repair round 1 (ADR-248)

Fixes the review's MAJOR-1..3 and MINOR-1..5 and the audit's HIGH-1, MEDIUM-2..5 and LOW-6..10:

- A served run records the outcome exposure of the frozen opportunities it observed through the
  evaluation design owner's one writer (`record_outcome_exposure`); any later protocol with one of
  them as an untouched row is refused 409 `protocol_blocked:untouched_exposed`, and a pending run
  over the frame blocks another look.
- Usefulness comes only from supported truth on an independent basis; the producer's flag is never
  read. A `useful_is_one` estimand without truth is `inconclusive` (`unknown_truth`).
- Correction to "no threshold" above: the first run's binding applied a zero-error pass/fail rule.
  Every binding is now `inconclusive` until a threshold policy is adopted (Study A matches the
  packet's fixture); the baseline names `candidate_only_no_empirical_pass`.
- The exact binomial counts distinct dependence groups; equal Hajek weights are read as unweighted.
- Adjudications decide truth only within the label cutoff and by an adjudicator still appointed.
- A labeler, adjudicator or arm author never evaluates (`ArmBinding.author_ids`).
- Every evaluation read re-judges current reliance (the alias and list reads too, and protocol-less
  runs); unstaged ended jobs are withheld and release their protocol; a kernel outage is a typed 503;
  reads return copies; an inconclusive metric names its reason.
- AC2 correction: Study A/B's 1/11 and 10/11 hold at the library layer; over HTTP `sem_c07_2` serves
  them as the fail-safe 503 (D-SEM03A-5 / F-056).
- Evidence: `make lint` 0; offline 543 and 2649 passed; guarded PostgreSQL 5 passed; fail-before on
  4ebe8117 32 failed / 11 passed (controls); mutants 39/41 (the reviewer's M8 and M18 equivalents
  survive).
- Deferrals: opened D-EVAL02A-9 (accounting as MetricReadouts); notes D-EVAL01B-4 (exposure half
  delivered), D-EVAL01A-5 (correction; the frame's `undefined` list is not consumed), D-EVAL02A-7
  (readings) and a correction of the first section's read line.

## Repair round 2 (ADR-249)

Fixes the focused re-review's MINOR-1..4:

- A label or adjudication by the run's evaluator never counts as its run's truth, at production and
  on every current read, with or without a protocol (`resolved_truth(excluded_actors=)`; the row is
  `unknown_truth`, `truth_by_evaluator`, and stays in the denominator).
- A role study's own served run no longer blocks its descriptive lock: `milestone_inputs` takes
  `exposed_before` and the guard forwards `stored_run_admitted_at` on `descriptive_lock` only; an
  earlier exposure by another run still blocks (D-PROOF03A-3 note).
- "Confirmed useful" = supported on an independent basis is recorded as an operator ratification
  item, with the packet facts against it and the K = 0 alternative (D-EVAL02A-7, ADR-249 §3).
- D-OPS03-3: EVAL02A registers no P11 `LayerAdapter` (dated note); a DEFERRALS sweep found no other
  missing note.
- Evidence: `make lint` 0; offline 981 passed; guarded PostgreSQL 5 passed; fail-before on 2c3a0f56
  12 failed / 37 passed; removal mutants 7/7 killed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
