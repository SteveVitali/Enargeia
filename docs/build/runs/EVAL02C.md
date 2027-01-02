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

## Repair round 1 (eval02c-fix1, ADR-256)

Harness: claude-code/claude-opus-5-6/subagent. Started: 2026-12-30T01:19:27Z (the branch's creation in the reflog).
Closed: 2026-12-30T01:54:01Z (provisional; the coordinator confirms after re-review and CI). Base dc008925; branch
`eval02c-fix1` in /Users/stevenvitali/Enargeia-wt/eval02c; fresh worker, one context compaction.
Inputs: briefs/eval02c-fix1.md, the review report (1 MAJOR, 7 MINOR) and the audit report (1 HIGH,
4 MEDIUM, 8 LOW) with their probes and mutants (copied into tests as regressions; nothing run from
those folders). No model, provider, paid or network call; no grant.

### Findings → disposition

| finding | fix |
|---|---|
| HIGH-1, MINOR-3 | one list of frame inputs for freezer and reviewer (`frame_authors`), judged on every read; empty authorship is 503 (§1); readings in D-EVAL02C-1 |
| MAJOR-1 | roles from `MILESTONE_ROLES` (O207 with O208); a business lock is tested (§2) |
| M1 | a superseded milestone protocol is named by the evaluation, the alias and the lists (§3) |
| MINOR-1 | a newer aggregate alone is named and ends nothing; a withdrawn one ends the lock (§3) |
| M2 | every lock names `locked_without_pass` (§4) |
| M3, MINOR-4 | raising owners and stored-subject lookups are typed 503; the key works again (§5) |
| M4, MINOR-7 | typed references held to their constant `schema_uri` and `kind` (400) (§5) |
| L1, MINOR-2 | row set, unknown rows, groups, denominator, estimate presence and bounds checked; the trusted rest is listed (§6) |
| L2, L3 | a revised charter is named and ends nothing; a fallen lock is recorded as ended and can be replaced (§7) |
| L4 | lock and invalidation reasons recorded and served (§9) |
| L5 | omissions within 256 characters with each duty's identity, version and digest (§9) |
| L6, L7 | an unjudgeable row is named and the list served; acts no longer settle other runs (§8) |
| L8 | one state per answer; an act records only onto the state it judged (§10) |
| MINOR-5, -6 | tests for the permission order, kept stored subjects and another tenant's readout |

### Evidence

- `make lint` exit 0 on the final code.
- Offline, through one_pytest.py: evaluation_runs, evaluation_design, the whole workbench suite and
  architecture 2692 passed. After the last small change (`projection.py`, one test) the affected suites
  ran again: 1348 passed.
- PostgreSQL: **not run in this round.** A host-wide hold was in force when the code was final, so
  `tests/engine/evaluation_runs/test_run_jobs_pg.py` (5 tests) is owed to the coordinator or CI. The
  registry it runs over changed.
- Fail-before on dc008925 (`git archive` copy with this round's tests, `engine.__file__` inside it,
  removed): 94 failed, 395 passed. Missing names were stubbed with the old behaviour. About 15 of the 94
  fail only because `frame_authors`, `judged` or `ended` is absent, which shows absence, not a wrong
  answer. The MINOR-5 and MINOR-6 tests pass on the base, as they cover untested correct code; the
  mutants show they bite.
- Mutants on a `git archive` copy (removed): 88, all killed in the end: the reviewer's 18, ported to the
  changed text, and 70 removals over the fixes. Three survived the first pass: one check was redundant
  and was removed (its mutant replaced), and two bounds got a test.

### Deviations and incidents

- Existing assertions changed with their intent kept: the list is in ADR-256, Consequences.
- A read can now record a lock's end (ADR-256 §7).
- `submission.py` is shared by every command owner: a raising stored-subject lookup is now a typed 503.
- No pytest ran outside one_pytest.py.
- `make lint` ran beside my own mutant pytest once (lint is not pytest).

### Gap table

| gap | disposition |
|---|---|
| Guarded PostgreSQL kernel-bridge file on the final code | owed to the coordinator or CI (hold) |
| Independence, aggregate, ended-lock and charter readings | D-EVAL02C-1 (operator; PROOF03B for the aggregate) |
| Oracle and artifact-manifest authorship | D-EVAL02C-2 |
| Recomputing trusted metric numbers; durable ended locks | D-EVAL02A-1 |
| BUILD_INDEX, CURRENT STATE, push, CI | the coordinator's |

## Repair round 2 (eval02c-fix2, ADR-257)

Harness: claude-code/claude-opus-5-6/subagent. Started: 2026-12-30T02:05:31Z (the branch's creation in the reflog).
Closed: 2026-12-30T02:18:37Z (provisional; the coordinator confirms after re-review and CI). Base dc122ff0; branch
`eval02c-fix2` in /Users/stevenvitali/Enargeia-wt/eval02c; fresh worker, no compaction.
Inputs: briefs/eval02c-fix2.md and the focused re-review (READY WITH MINORS, 4 MINOR) with its probes and
20 mutants (copied into tests or ported; nothing run from that folder). No model, provider, paid or
network call; no grant.

### Findings → disposition

| finding | fix |
|---|---|
| MINOR-1 | a judgment before the lock, or before the authorship that would end it, is 503 and records nothing; a new lock is never older than what it locks or replaces (§1); the forward-clock limit is in D-EVAL02C-1 (12) |
| MINOR-2 | only declared appointment standings are answers; evidence, artifact, arm and producer answers held to their exact types (§2) |
| MINOR-3 | reads and history of a replacement lock name the ended locks' duties (§3); D-EVAL02C-1 (11) |
| MINOR-4 | `ended_at` and the end event's time pinned; an earlier author of every frame input barred by test |

### Evidence

- `make lint` exit 0 on the final code.
- Offline, through one_pytest.py: evaluation_runs, evaluation_design, their two workbench suites, workbench
  commands and architecture 1423 passed, 5 PostgreSQL tests deselected.
- PostgreSQL: **not run** (host hold). `tests/engine/evaluation_runs/test_run_jobs_pg.py` (5 tests) is owed
  to CI or the coordinator; the registry it runs over changed.
- Fail-before on dc122ff0 (this round's tests over the old `engine/` in an archive copy, `engine.__file__`
  inside it, removed): 51 failed, 333 passed. No failure is a missing name. These pass there, so they only
  pin correct behaviour: the `ended_at` and event times, the earlier author (11 cases), one authorship
  already recorded, the arm author without an instant, and 11 of the 13 evidence answers.
- Mutants on an archive copy (removed): 48 of 49 killed. The re-reviewer's 20, ported: 19 killed, its three
  non-equivalent survivors included; the survivor is the equivalent one (a former lock's command in
  `act_recorded`). Mine: 29 of 29.

### Deviations and incidents

- One existing test's hand-made adjudication record gained its `at`; no expectation changed.
- `EvaluationDesigns.appointment` is shared: an undeclared answer about a labeler, adjudicator or freezer
  is now 503, was 403.
- The mutant loop ran in the background while lint and the suites ran; every pytest went through
  one_pytest.py and the loop ended.

### Gap table

| gap | disposition |
|---|---|
| PostgreSQL kernel-bridge file on the final code | owed to CI or the coordinator (hold) |
| Readings (10) to (13) | D-EVAL02C-1 (operator) |
| Discharge of a duty | D-EVAL02C-2 (obligation owner) |
| Trusted time source | D-EVAL02A-1 |
| BUILD_INDEX, CURRENT STATE, push, CI | the coordinator's |
