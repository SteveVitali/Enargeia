# EVAL02A — Evaluation charter, run and trusted study-readout production

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-29T14:48:40Z (the dispatch note; the first run read no clock at its start)
Closed: 2026-12-29T16:05:40Z (continuation 1; provisional, the coordinator confirms after review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/147_EVAL02A__evaluation-charter-run-and-trusted-study-readout-production.md, with
its 2026-12-29T14:48:40Z dispatch note, plus briefs/eval02a.md and briefs/eval02a-cont1.md.
Base: 5de0e163, the coordinator's dispatch on the SEM03B tip 1a57b42e.
Branch: eval02a-work, in the worktree /Users/stevenvitali/Enargeia-wt/eval02a. The first run ended at
022219b6, and continuation 1 continues from there. The coordinator opens the PR; while #91 is open it
targets `stevenvitali/enargeia-v09-sem03b`.
Config: implement-spec, autonomous, with no push and no PR. Offline only, no production mutation. No
model, provider, paid or network call is made.

## Inputs read

AGENTS.md, SETUP.md, worker-context.md, the MANIFEST rules and row 147, and the contract with its
dispatch note. The complete EVAL02A packet (first run). ADR-246. The SEM03B re-review (MAJOR-A). The
kernel (`engine.execution`), the scheduler (`engine.scheduling`, `PayloadHandlers`) and the SEM03B
bridge. The milestone guard (`MilestonePhases`) and its test support.

## Deferrals read

Continuation 1 read the whole DEFERRALS file through a read-only subagent:
- lines 1–70 and 1705–1904 line by line;
- lines 71–1704 by searching for the IDs and terms of every owned or consumed row.

That is a rule slip, and it is recorded here. The first run read it by search.

## Requirements (stamped per ID)

- **REQ-NORM-0003** (separated quality and review evidence), delivered at the engineered and fixture
  layers:
  - versioned truth from the label owner only: current labels of the exact basis, labelers still
    appointed, and `label_cutoff`;
  - separate per-arm accounting: abstention, yield, failed and unexecuted are kept apart;
  - unknown and undecidable truth stay explicit (identification bounds);
  - dependence groups.

  Owed: staging, live and human (D-EVAL02A-5, -6) and corrections invalidating labels (EVAL02C).
- **REQ-P2-ELE-0006** (each measure names its estimand, population, basis, method, denominator and
  provenance), delivered at the engineered and fixture layers: `StudyReadout` metrics carry them. Owed:
  independent human estimates (D-EVAL02A-6).
- **REQ-P2-ONT-0007** (separate units and denominators, independent truth): delivered for evaluation runs
  (per arm and per estimand). The other evaluation families are owed to their owners.
- **REQ-P2-RES-0014** (separate units, loss and yield bounds, frozen oracle and readout, no promotion),
  delivered at the engineered and fixture layers:
  - released and useful-yield bounds;
  - a frozen oracle and frame;
  - a readout that is never locked or promoted.

  Owed: the lock (EVAL02C) and the actual source legs (D-EVAL02A-6).

## Acceptance criteria

- **AC1 (engineered): MET at the library and over direct HTTP.**
  - One sole writer, `EvaluationRuns`, with exact refs, CAS heads and the root budget.
  - Runs are kernel child jobs, and readouts are served only after the kernel commits them.
  - Failure codes are typed, and the shipped runtime answers a typed 503.
  - No panel is mounted (F-054): D-EVAL02A-5.
- **AC2 (fixture-verified): MET.**
  - Study A and B give 1/11 and 10/11, with null confidence and `inconclusive`.
  - The negative cases pass: legacy, omission, self-review, a stale readout and conservation.
  - The guarded PostgreSQL kernel bridge passes.
  - Removal mutants: 14/14 in the first run; 15/15 offline plus 1 PostgreSQL in continuation 1.
- **AC3 (staging): NOT MET**, so met-engineered(D-EVAL02A-5).
- **AC4 (human, keyboard, assistive, admitted source): open**, so met-engineered(D-EVAL02A-6).
- **AC5 (universal gate):** see the gap table.

## Progress

- **First run** (to 022219b6): the `engine.evaluation_runs` library, the workbench owner and its routes,
  ADR-246, 43 tests.
- **Continuation 1:**
  - The kernel bridge `engine/evaluation_runs/stepping.py` (`KernelRuns`, `EvaluationRunHandler`). Runs
    are `normalize` jobs with the `evaluation-run:` prefix, and the readouts are served only after the
    kernel commits.
  - `produce` is replaced by `stage`, `discard` and `settle`, and every read settles first.
  - Label and feature cutoffs.
  - Route tests: the stale `If-Match`, the replay, MP-RUN through the BR-PROOF guard, the read through
    `read_invocation`, and read settlement.
  - ADR-247; DEFERRALS; this ledger, the PR body, the AGENTS note and the PHASE LOG.

## Evidence log

- `make lint`: exit 0. That includes ruff, mypy strict, the frontend lint and the `check_review` inventory,
  map and live checks.
- Offline tests:
  - evaluation_runs, workbench/evaluation_runs and evaluation_design: 500 passed (5 pg deselected);
  - neighbours, the same set plus workbench, execution, scheduling and architecture: 2604 passed, 548
    deselected.
- Guarded PostgreSQL tests, `tests/engine/evaluation_runs/test_run_jobs_pg.py`: 5 passed, twice. The
  peak RSS was 109 MiB, with 25 GiB free.
- Fail-before:
  - On 5de0e163: a collection error (`engine.evaluation_runs` is absent).
  - On 022219b6 with the new tests: the settlement tests fail to import (`WITHHELD`). Six tests fail: 5
    cutoff tests and the read-settlement route test.
  - The new 412, replay and milestone route tests pass on 022219b6. They are coverage of behaviour the
    first run delivered.
- Mutants, on a `git archive` copy (`engine.__file__` inside it):
  - 15/15 offline killed: the attempt, result_ref, effect and state checks of `settle`; the non-final
    hold; the per-arm, first and last heartbeats; job binding; read settlement; the label cutoff; late
    and unreported features; the current read's cutoffs; payload versus transient. M4 survived at first
    and was killed by an added case.
  - 1/1 PostgreSQL killed (the handler without heartbeats: the lease and cancel tests fail). The copy was
    removed afterwards.
- Validator: see the evidence report.

## Fixes and changes outside the new modules

- `engine.evaluation_design.resolved_truth` gains `label_cutoff` (ADR-247 §5).
- `Observation.features_at`.
- `RunJobs.outcome`.
- The vocabulary `JOB_KIND` is `normalize` (ADR-246 §10 now points to ADR-247).
- Dependency-rules table and module map: `evaluation_runs -> + execution, control`.
- `test_disabled_kernel.py` names the bridge, and asserts `Runtime.evaluation_runs` is `None`.
- Test worlds: `run_world` retimes the library protocol to the world clock, `FixtureJobs.commit`, and
  `RunWorld.stage`/`produce`. No existing assertion changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-EVAL02A-1 |
| G4 evaluation kind | D-EVAL02A-2 (`normalize` + prefix, as D-SEM03B-5) |
| Grouped bootstrap procedure | D-EVAL02A-3 |
| Evidence cutoff; owner-recorded feature times | D-EVAL02A-4 |
| Mounted panel (F-054) and AC3 | D-EVAL02A-5 |
| Human, admitted-source and study-result legs | D-EVAL02A-6 |
| Operator readings of ADR-246/247 choices | D-EVAL02A-7 |
| Production seams, mounted worker, settlement trigger | D-EVAL02A-8 |
| Lock, invalidation, comparison | EVAL02C, EVAL02B (not this ticket) |
| `milestone_readout` | PROOF03B (omission `milestone_readout_unavailable`) |
| Integration "real shared handler + storage/current-control + job/effect root" | real handler and kernel job/root (guarded PG); storage in process (D-EVAL02A-1) |
| Runtime grant | none (F-018, D-OPS02-1 note) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 147 | the coordinator writes it once the PR exists |
| LEDGER CURRENT STATE | not edited (task instruction); one PHASE LOG entry only |

## Evidence report

See Evidence log. Validator results are recorded in the hand-back and the PR body.

## Repair round 1 (2026-12-29T17:08:00Z; branch `eval02a-fix1` from 4ebe8117; ADR-248)

Inputs: the review (CHANGES REQUIRED: MAJOR-1..3, MINOR-1..5) and the audit (HIGH-1, MEDIUM-2..5,
LOW-6..10) of PR #92. Their probes were copied into tests as regressions; nothing was run from their
folders. DEFERRALS was read for the EVAL02A section and the touched rows by search, not in full.

- **Fixed:** HIGH-1 (outcome exposure recorded by the design owner's one writer; any later untouched look
  refused; a pending run blocks another look; D-EVAL01B-4 note). MAJOR-1/M5 (usefulness only from
  supported truth on an independent basis; the producer flag never read). MAJOR-2 (every binding
  `inconclusive` until a threshold policy is adopted; the baseline names
  `candidate_only_no_empirical_pass`). MAJOR-3/M3 (the exact binomial's n is distinct dependence groups;
  rows sharing a group give no bound). M2 (`e201_eval_4/5`, `sem_c07_1`, `c201_ui18_1` and protocol-less
  `sem_c07_2` re-judge current reliance). M4 (adjudications within the cutoff by an appointed
  adjudicator). LOW-6 (labeler, adjudicator and arm-author independence; `ArmBinding.author_ids`). LOW-7
  (every admitted run settled; withheld releases). LOW-8 (a raising kernel seam is 503
  `kernel_unavailable`). LOW-9/MINOR-1 (equal Hajek weights read as unweighted). LOW-10 (deep-copy reads;
  accounting routed to D-EVAL02A-9). MINOR-2 (inconclusive names a reason). MINOR-3 (M2, M11, M16
  killed). MINOR-4 (dated DEFERRALS correction). MINOR-5 (below).
- **AC2 correction (MINOR-5):** the Study A and B results (1/11, 10/11, null confidence, inconclusive)
  hold at the library layer. Over HTTP `sem_c07_2` serves them as the fail-safe 503
  `exact_number_unservable` (pi 0.1, alpha 0.05; D-SEM03A-5 / F-056); the route tests use the
  binary-safe `http_protocol`.
- **Verify:** `make lint` exit 0. Offline: the evaluation suites 543 passed; with workbench, execution,
  scheduling and architecture 2649 passed, 548 deselected. Guarded PostgreSQL
  `test_run_jobs_pg.py`: 5 passed (peak tree RSS 108 MiB, no trip, 34 GiB free). Fail-before on a 4ebe8117 archive copy with the new
  tests: 32 failed, 11 passed (the 11 are controls and mutant killers of behaviour 4ebe8117 already had).
  Mutants on a HEAD archive copy (`engine.__file__` inside it, removed after): the reviewer's 18, 16
  killed, M8 and M18 surviving as the reviewer's equivalents (authoring refuses them); 23/23 removal
  mutants of this round killed. 39/41 in all.
- **Records:** ADR-248 and the index; DEFERRALS (D-EVAL02A-9 opened; notes on D-EVAL01B-4, D-EVAL01A-5,
  D-EVAL02A-7 and the earlier section's read line); the AGENTS note; the PR body; one PHASE LOG
  `repair` entry. No existing assertion changed.

## Repair round 2 (2026-12-29T17:33:35Z; branch `eval02a-fix2` from 2c3a0f56; ADR-249)

Input: the focused re-review of PR #92 at 2c3a0f56 (READY WITH MINORS: MINOR-1..4, no MAJOR). Its
probes q1 and q2a were rewritten as regressions; nothing was run from its folders. No model,
provider, paid or network call.

- **MINOR-1 (evaluator's own truth):** `resolved_truth(..., excluded_actors=)`; the run passes its
  evaluator at `stage` and in `current_reliance`, with or without a protocol. Such a row is
  `unknown_truth` (`truth_by_evaluator`) and stays in the denominator; another labeler's label
  still counts; the evaluator's adjudication never decides.
- **MINOR-2 (PROOF03A lock path):** `milestone_inputs(..., exposed_before=)` and
  `MilestonePhases.admit(..., stored_run_admitted_at=)` (descriptive lock only). Pinned at the
  library layer per role and through the guard with `FixtureRoleChain`. Dated note on D-PROOF03A-3.
- **MINOR-3 (usefulness):** no code change; dated operator-ratification note on D-EVAL02A-7 and
  ADR-249 §3 (packet facts verified: 11 §3 line "human utility remain separate readouts"; F201
  oracle EVAL01 `useful` 7, `supported` 8).
- **MINOR-4 (D-OPS03-3):** dated note: EVAL02A registers no P11 `LayerAdapter`.
- **DEFERRALS sweep:** searched the whole file (case-insensitive) for `EVAL02`, `EVAL02A`,
  "evaluation run", "study readout", `StudyReadout`, `EvaluationBinding`. Rows found: D-OPS03-3,
  D-EVAL01A-5, D-EVAL01A-6, D-EVAL01B-3, D-EVAL01B-4, D-PROOF01A-9, D-PROOF03A-3, D-EVAL02A-1..9.
  All but D-OPS03-3 already had an EVAL02A note; no other owed note is missing.
- **Verify:** `make lint` exit 0. Offline (`-m "not pg"`): evaluation_runs, evaluation_design,
  workbench evaluation_runs and evaluation_design, architecture: 981 passed, 5 deselected. Guarded
  PostgreSQL `test_run_jobs_pg.py`: 5 passed (exit 0, no trip, peak tree RSS 101 MiB, 34 GiB free).
- **Fail-before** (2c3a0f56 `git archive` copy, `engine.__file__` inside it, removed after): the
  three test files give 12 failed / 37 passed; the 12 are all new tests (the two
  "another run's earlier exposure still blocks" cases fail there only because the keyword is new:
  they are controls).
- **Mutants** (HEAD-plus-diff archive copy, removed after): 7/7 removal mutants killed: exclusion
  dropped at `stage`, at `current_reliance`, for labels, for adjudications; `exposed_before` not
  forwarded by `milestone_inputs`; the guard not forwarding it; the guard forwarding it on `run`.
- **Records:** ADR-249 and the index; DEFERRALS notes (D-EVAL02A-7, D-PROOF03A-3, D-OPS03-3); the
  AGENTS note; the PR body; one PHASE LOG `repair` entry. No existing assertion changed.
