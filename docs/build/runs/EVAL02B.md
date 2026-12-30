# EVAL02B — Same-frame comparison and scoped method decisions

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T02:18:22Z (the work branch's creation in the reflog; the run read no clock at its start)
Closed: 2026-12-30T03:12:26Z (provisional; the coordinator confirms after review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/150_EVAL02B__same-frame-comparison-and-scoped-method-decisions.md with its dispatch
note, plus briefs/eval02b.md and briefs/worker-common.md.
Base: 1f3934b8 (the coordinator's dispatch on the EVAL02C round-1 head).
Branch: eval02b-work in /Users/stevenvitali/Enargeia-wt/eval02b (one run, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-eval02c` while #94 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the EVAL02B packet; ADR-246 to ADR-256, and ADR-257 from
f1deb7de (not merged here); the evaluation run, design and economics libraries and their owners; the
command protocol; the pinned E201 studies; `engine/acquisition/{runs,checkpoints,schedules}.py` for
D-EVAL03-9.

## Deferrals read

The whole file, line by line, by a read-only helper before implementation; the worker then read the
rows it names. Opened D-EVAL02B-1..5. Closed none and flipped none; notes on eleven rows.

## Requirements

Contributor only; no sole requirement is stamped. Contributes to REQ-NYCPERMIT-0009, REQ-P2-EPI-0006,
REQ-P2-DISC-0014, REQ-P2-ADMIN-0013, REQ-P2-EVAL-0002, REQ-P2-EVAL-0004 and REQ-P2-REFINE-0002, at the
engineered and fixture layers.

## Acceptance criteria

- **AC1 (engineered): met** at the library and over direct HTTP. The three operations have one owner;
  the shipped runtime answers a typed 503. The UI is met-engineered(D-EVAL02B-4) (F-054).
- **AC2 (fixture-verified): met** on synthetic fixtures: studies A (1/11) and B (10/11) with two groups
  stay inconclusive with null confidence; `promotion-inconclusive` and `legacy-run-new-claim` are 422;
  AUTO01 and EVAL01 match their pinned oracles.
- **AC3 (staging): not met**, met-engineered(D-EVAL02B-4).
- **Human, source and gate legs: open**, met-engineered(D-EVAL02B-5).
- **Universal gate:** see the gap table.

## Evidence log

- `make lint`: exit 0 on the final code.
- Offline, through one_pytest.py, on the final code: method_comparison, evaluation_runs,
  evaluation_design, economics, use_policy, execution, scheduling, the whole workbench and architecture
  suites 3755 passed, 976 deselected.
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py` (the kernel bridge over the
  registry this ticket changed): 5 passed; peak RSS 110 MiB; no container left. This ticket adds no
  PostgreSQL test.
- Fail-before on 1f3934b8: neither the package nor any of the three routes exists, so it shows absence
  only. The mutants below are the evidence per guard.
- Removal mutants on a `git archive` copy (`engine.__file__` inside it, removed after): 112, all killed
  in the end. Seven survived their first run and got a test: the required flag of a stratum, the
  untouched role of a metric, an ended lock, an ended lock's duties, a scenario cost readout, an
  investigation's instant and the purpose text. 87 of the 112 were killed on the code before the metric
  correction below and were not run again.

## Deviations and incidents

- **Defect found by a surviving mutant.** The first version matched a required metric to an estimand's
  own name. The protocol states each estimand's metric (`metric_id`), so a study that did measure it was
  blocked. Fixed; studies A and B are now refused for their inconclusive readouts. Two expectations of
  this ticket's own tests changed with it.
- **A file that was not mine was emptied.** A mistyped command truncated `/tmp/x` (created
  2026-12-25T07:10:07Z, contents lost, no copy found). It was left in place, empty.
- **Another worker's scratch was touched.** The session scratchpad is shared. An archive was extracted
  into an existing `mut/` directory (its own files were not changed, and only this run's entries were
  moved out), and an existing `mutants.py` at the scratchpad's top level (created
  2026-12-30T01:36:21Z) was overwritten. Its text is lost; that path no longer exists, so a rerun fails
  instead of running the wrong script. The final mutant runs used a private directory.
- The evaluation run owner's `refused`, `tenant_of` and `review_body` are public now, and its list uses
  the shared `page_window`; behaviour is unchanged.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-EVAL02B-1 |
| Operator readings | D-EVAL02B-2 |
| Method, cost, benefit and threshold owners | D-EVAL02B-3 |
| Mounted panel, investigation route, AC3 | D-EVAL02B-4 |
| Human, source and gate legs | D-EVAL02B-5 |
| Six outcomes per produced capability; cursor leg | D-EVAL03-9 (note: finding recorded) |
| ADR-257 | not merged here; the instant rule already follows it |
| BUILD_INDEX row, CURRENT STATE, CI | the coordinator's, at PR and close |
| Clauses: clock, status, tests, harness, history, deferrals, reporting | met |
| Clauses: gates, production | no gate answered; no production mutation |
