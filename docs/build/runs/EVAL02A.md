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
