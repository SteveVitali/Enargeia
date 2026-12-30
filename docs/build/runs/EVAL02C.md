# EVAL02C — Independent readout lock, invalidation and current study eligibility

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T00:06:29Z (the dispatch entry; the run read no clock at its start)
Closed: 2026-12-30T00:55:36Z (provisional; the coordinator confirms after review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/149_EVAL02C__independent-readout-lock-invalidation-and-current-study-eligibility.md
with its 2026-12-30T00:06:29Z dispatch note, plus briefs/eval02c.md and briefs/worker-common.md.
Base: 79154bd1 (the coordinator's dispatch on the EVAL03 round-1 head 3aab6082).
Branch: eval02c-work in /Users/stevenvitali/Enargeia-wt/eval02c (one run, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-eval03` while #93 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant.

## Inputs read

AGENTS.md; worker-context.md; the ticket and dispatch note; the complete EVAL02C packet
(normative.json decoded through its roots, prose, requirements, landing-boundary); ADR-246 to
ADR-249; the evaluation run and design libraries, their owners, the milestone guard, the command
protocol and the E201 study fixtures; the manifest's invariants and operating rules.

## Deferrals read

The whole file, line by line, by a read-only helper before implementation; the worker then read the
rows it names. Opened D-EVAL02C-1..4. Closed none.

## Requirements

Contributor only; no sole requirement is stamped. Contributes to REQ-QUALITY-0001 (D-EVAL01A-5).

## Acceptance criteria

- **AC1 (engineered): met** at the library and over direct HTTP: `sem_c07_6` and `sem_c07_7` are the
  sole writers of locks and invalidations; the shipped runtime answers a typed 503. The UI is
  met-engineered(D-EVAL02C-3) (F-054).
- **AC2 (fixture-verified): met** on synthetic fixtures: studies A and B lock to the pinned oracle's
  shape, `legacy-lock-protocol-run` and `changed-lock-protocol` are 409, and the ticket's named
  adverse cases are refused. The milestone branch runs with a stand-in role chain only.
- **AC3 (staging): not met**, met-engineered(D-EVAL02C-3).
- **Human and gate legs: open**, met-engineered(D-EVAL02C-4).
- **Universal gate:** see the gap table.

## Evidence log

- `make lint`: exit 0.
- Offline: evaluation_runs and workbench/evaluation_runs 186 passed; with evaluation_design,
  use_policy, execution, scheduling, workbench and architecture 3169 passed, 976 deselected.
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py` (the existing kernel bridge
  over the changed registry): 5 passed, twice; peak RSS 106 MiB. This ticket adds no PostgreSQL test.
- Fail-before on 79154bd1: the new tests and their support stop at import (`LockRequest` is absent), so
  that run shows absence only. The mutants below are the evidence per guard.
- Removal mutants on a `git archive` copy (`engine.__file__` inside it, copy removed): 92 distinct
  mutants, all killed in the end. Four of the first 67 survived (the two milestone request guards, the
  branch check before the milestone guard, the run's stored admission instant); tests were added and
  the four were rerun and killed. The branch check needed a second test.

## Deviations and incidents

- One offline run (184 tests, about 6 s) overlapped another worker's pytest: the check and the run
  were chained, so the check did not gate. Every later run went through a gate that waits.
- The shared command protocol changed (ADR-255): without it every lock was 403.
- `test_every_route_is_a_typed_503_without_an_owner` counts 6 commands, was 4 (two new routes).
- docs/engineering/conventions.md and SETUP.md were read only after the code was written; nothing had
  to change.

## Gap table

| gap | disposition |
|---|---|
| Operator readings | D-EVAL02C-1 |
| Impact, obligation, basis, milestone-readout and appointment owners | D-EVAL02C-2 |
| Mounted panel and AC3 | D-EVAL02C-3 |
| Human legs | D-EVAL02C-4 |
| Durable store | D-EVAL02A-1 (note) |
| Real role chain on the lock | D-PROOF03A-3 (b), PROOF03D |
| BUILD_INDEX row, CURRENT STATE, CI | the coordinator's, at PR and close |
| Clauses: clock, status, tests, harness, history, deferrals, reporting | met |
| Clauses: gates, production | no gate answered; no production mutation |
