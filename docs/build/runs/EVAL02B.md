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
  investigation's instant and the purpose text. All 112 were
  then run again on the final code and killed.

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

## Repair round 1 (eval02b-fix1, ADR-261)

Harness: claude-code/claude-opus-5-6/subagent. Started: 2026-12-30T03:44:41Z (the branch's creation in the reflog).
Closed: 2026-12-30T04:44:10Z (provisional; the coordinator confirms after re-review and CI). Base b3653628; branch
`eval02b-fix1` in /Users/stevenvitali/Enargeia-wt/eval02b; fresh worker, one context compaction.
Inputs: briefs/eval02b-fix1.md, the review report (2 MAJOR, 9 MINOR) and the audit report (2 HIGH, 6 MEDIUM,
8 LOW) with their probes and mutants (copied into tests or ported; nothing run from those folders). No model,
provider, paid or network call; no grant.

### Findings → disposition

| finding | fix |
|---|---|
| H1 | strata are judged by independent untouched groups (`untouched_groups`); frozen counts are rows and unchanged (§1) |
| H2, MINOR-3 | a cost needs a known amount of its own by receipt, attempt and effect; an approval needs a verified whole, which no owner gives (§2) |
| MAJOR-1 | every member of an arm's scope against `max_scope`; the positive fixture's scopes agree (§3) |
| MAJOR-2, M4 | `runnable_protocol` decides, at the act and again on the read; the helper uses a second frame (§4) |
| M1 | only someone outside the shared author list decides; an author may add evidence (§4) |
| M2, MINOR-1 | standing judged again on every read; `adopt` needs `current` (§6) |
| M3 | one `EvaluatedState`, judged twice, written with both registries held (§7) |
| M5, MINOR-2 | nothing dropped, effort bounded by the stop rule's number, recorder or owner revises; scope, limitations and acceptance added (§4) |
| M6 | superseded charter 409; pending duties block (§8) |
| MINOR-4, -5, L7 | pooled intervals say so; arm bindings checked against their run; the records state what is compared (§5) |
| MINOR-6 | a count no JSON number equals is null with its exact value in `limits` (§5) |
| MINOR-7 | a proposal's reason, impact and lost omissions are named on the read (§9) |
| MINOR-8, L4 | one name and one owner per duty (§9) |
| MINOR-9 | a test for each of the seven guards; R2, R13 and R17 were redundant and are gone |
| L1, L2, L3, L5, L6 | outage, cost refs, version and ETag, evidence owner, baseline (§2, §8, §9) |
| L8 | untyped owner failures are 503; the HTML 400 for a body over 16 KiB is shared, older and unchanged |

### Evidence

- `make lint` exit 0 on the final code.
- Offline, through one_pytest.py: method_comparison, evaluation_runs, evaluation_design and economics with their
  workbench suites, workbench commands and architecture 2041 passed, 5 PostgreSQL tests deselected. One route
  test was tightened after that; the two method comparison suites ran again: 322 passed.
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py`: 5 passed, peak RSS 110 MiB.
- Fail-before on b3653628 (an archive copy with this round's tests, `engine.__file__` inside it, removed): 126 failed,
  196 passed. In the copy only, the test support was adapted to the old call shapes. 96 failures show a wrong answer;
  30 only a missing name or member (`untouched_groups` and `scope_beyond` called directly, the write-time seam and
  the new record members). Four of the 96 were seen in a first run in which the new `next_action_blocker` was stubbed;
  without the stub they stop at the missing name.
- New tests that pass on the base and only pin correct behaviour: a known zero cost, two attempts of one effect, cost
  values that are no number and three malformed refs, exactly the minimum of groups, the metric policy, rows and units
  of the identity, a colleague's proposal in between, a revision under another comparison, a NUL identifier, and R4, R5,
  R6 and R7.
- Mutants on an archive copy (removed): 68, all killed in the end. The reviewer's 17: 14 ported and killed; R2, R13 and
  R17 no longer apply, because the redundant code is gone. The audit's survivors: all 4 killed (`frozen_stratum_differs`
  is the reviewer's R6). The other four of its eight are not listed in its report, so they were not rerun. 51 more over
  the fixes. Two survived at first: R7 (its test was not yet written) and a list that failed whole on an untyped error
  (a test that accepted a 503; tightened).

### Deviations and incidents

- Five existing tests or helpers changed; ADR-261 §10 lists each with its intent.
- A stray `cat` left one empty file, `.x`, at the shared scratchpad's top level and hung until stopped. Its birth time
  was that command's own second, so it held nobody's data; it was removed.
- Limit kept: an outside owner that changes after its second answer is seen by the next read, not by the write (§7).

## Repair round 2 (eval02b-fix2, ADR-262)

2026-12-30T06:46:20Z. Base 2d422767, in the same worktree; one context compaction, then one interruption by an account error.
Input: the focused re-review (2 MAJOR, 6 MINOR) and the coordinator's brief.

| Finding | Disposition |
|---|---|
| MAJOR-1 investigations shut out contrary evidence | only the references a version adds are resolved; the read names held ones no longer current; a decision is judged on current state (§1) |
| MAJOR-2 linked rows counted apart | groups join over the whole frame, then whole untouched groups count (§2); the power plan's count had the same fault and is fixed (§3) |
| MAJOR-2, the other counts | the study readout's group count and the lock's recount have the fault and are **not fixed**: that changes recorded bytes (D-EVAL02B-6) |
| MINOR-1 | the first observed fall is recorded and never heals; an outage is no fall (§4) |
| MINOR-2 | a stated search is only continued (§5) |
| MINOR-3 | the write refuses a next study that another run binds (§6) |
| MINOR-4 | not changed: the limit is recorded; it fails safe (§6, D-EVAL02B-1) |
| MINOR-5 | a lone surrogate is a typed refusal, and a failure before the record burns no command (§6) |
| MINOR-6 | the packet allows a minimum of zero, so authoring accepts it; the guard now has a failing test (§7) |

### Evidence

- `make lint` exit 0 on d386301f, the final code.
- Offline on d386301f, through one_pytest.py: method_comparison, evaluation_runs, evaluation_design and economics
  with their workbench suites, workbench commands and architecture: 2115 passed, 5 PostgreSQL tests deselected.
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py`: 5 passed, peak RSS 104 MiB. It ran on
  4c287c54; `engine/` is the same on d386301f.
- Fail-before on 2d422767 (an archive copy with this round's tests, `engine.__file__` inside it, removed): 60 test
  cases failed. In the copy only, the old call shapes and missing names were then adapted: 55 show a wrong
  answer, 1 stops at the new member `Comparison.at`, and 4 pass, so they only pin behaviour (three direct
  grouping cases and evidence added after the next study was run).
- Nine new tests pass on the base unadapted and only pin behaviour: a continued search, an exact power `n`, unlinked
  rows, two linked rows under a minimum of two, and five that the mutants asked for (a changed cost, an ended lock,
  a duty only a proposal names, an exposure of the next study, both registries held at the write).
- Mutants on an archive copy (removed): 64 of 64 killed in the end. The re-reviewer's 21, of which 14 had never run:
  all killed, five edits ported to the new code. 43 more over the fixes. Six survived at first (N8, N17, N18, N19,
  N21 and F3) and showed missing tests, now added. F43 and those six ran on d386301f; the rest ran on c274f5a7, whose
  only later engine change is the line F43 covers. The unmutated copy passed the same way (416).

### Deviations and incidents

- One existing helper changed, `_count` (ADR-262). The setup of `test_a_stratum_of_development_rows_holds_no_group`
  moved into a shared helper with its assertions unchanged. No expected value changed.
- The first wide run had 1 failure, and a rerun of that file failed the same case: the 1 s wall-clock limit of
  `test_a_fold_beyond_its_work_budget_fails_closed_and_fast` took 1.2 s in the first run, with the host at load 78.
  This branch does not touch that code. The file then passed (73), and so did the whole final run.
- The first mutant runner was stopped after N3 and replaced by one that forks per mutant, because each mutant waited
  for the shared lock. While it was checked, a second partial copy (`engine/` only) existed for a moment.

## Repair round 3 (eval02b-fix3, ADR-263)

2026-12-30T07:35:26Z. Base 60f9759b, in the same worktree; one context compaction. Input: the second re-review (1 MAJOR, 4 MINOR, its
ruling on D-EVAL02B-6) and the coordinator's brief. Written under a disk PAUSE;
tested after it was lifted; this section was completed 2026-12-30T08:20:58Z.

| Finding | Disposition |
|---|---|
| MAJOR-1 declared copies, entities, revisions and corrections counted apart | they join, with the sampling unit and, per interval plan, its own dimensions (§1) |
| D-EVAL02B-6 readout and lock counted split keys | one read at the frame owner for every count; old readouts are refused, never reread (§2, §4) |
| MINOR-1 a missing report ended a proposal | no report or an undeclared one is 503; only a declared non-emission invalidates (§5) |
| MINOR-2, -3 | every reference is typed first; held means all five members equal (§6) |
| MINOR-4 | a test each for R4, R5, R11 and R12 |

### Evidence

Everything ran through one_pytest.py.

- `make lint` exit 0 on 303a2cdb, the final code. Its first run found two long lines and one untyped lambda, now fixed.
- Offline: evaluation_design 463 passed; economics, workload_profiles and architecture 847; the evaluation_design,
  evaluation_runs, method_comparison, economics and commands workbench suites 400; there is no workload_profiles
  workbench suite. evaluation_runs with method_comparison first had 1 failure in 736: the comparison asked for its
  protocol before its groups, so a lost protocol had another 503 code. The code was reordered, not the test. Then
  evaluation_runs, method_comparison and its workbench suite: 785 passed. The other suites were not rerun after that
  reorder, which touches `engine/method_comparison/registry.py` only.
- Added after those runs: 300 random frames against pairwise joining. Its file passes (29).
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py`: 5 passed, peak RSS 86 MiB.
- Fail-before on 60f9759b (archive copy, `engine.__file__` inside it, removed): 85 failed, 237 passed. In the copy only,
  the new names were given the base's own counts. 81 failures show a wrong answer or an untyped error; 4 stop at the
  missing `study_groups` read.
- 20 new cases pass there and only pin correct behaviour: the three byte pins of unlinked studies; two independent rows,
  a null, one word in two members, an excluded link, a shared split key (two cases) and a lineage no plan names; a
  report of another type; four held-reference cases, three references with no version, the first recorded fall and one
  earlier authorship. The held-reference, fall and authorship cases are the tests MINOR-4 asked for.
- Round 2's fail-before on 2d422767, run once with round 2's tests unadapted: 60 failed, 172 passed, as it recorded.
- Mutants on an archive copy of the final engine (removed), each batch after a passing control (611): **14 of 66 run,
  14 killed** (the reviewer's R1 to R14; R1 to R4 ported to the moved code).
- **Not run: 52 mutants**: R15, R16, 16 on what joins, 15 on the counting places, 8 on reports, 11 on typed references.
  Free disk fell to 12.9 GiB, and the runner refuses offline runs below 14 GiB (exit 75).

### Deviations

- `sampling_unit_id` also joins rows; the brief did not list it (ADR-263 §1). No fixture shares one.
- One existing assertion is extended and some test helpers changed (ADR-263, Consequences). No expected number changed.
- D-EVAL02B-6 is closed: every part of its check holds in `test_linked_rows.py`.

## Repair round 4 (eval02b-fix4, ADR-264)

2026-12-30T08:37:46Z. Base 764fe17c, in the same worktree; one context compaction. Input: the third re-review (6 MINOR) and the
coordinator's brief. Written under a disk PAUSE; tested after it was lifted, until a second PAUSE.

| Finding | Disposition |
|---|---|
| 1 a report without its feature time ended an approval | each member the run was told is 503 when it is left out later; `useful` and `harm_stop` change nothing (§1) |
| 2 a lock on an old count served its bound | every read names it and serves neither the bound nor `eligible_scoped`; bytes stay (§2) |
| 3 the order of two interval plans decided a bound | all plans are read together, on the fewest groups (§3) |
| 4 a grouping no row states got a bound | none when any counted row leaves it out; refused when authored (§4) |
| 5 two unguarded lines | a test each (§5); the code was right, so both pass on the base and need their mutant |
| 6 incomplete records | the line below |

Round 3's 66 mutants: 31 had run by 2026-12-30T11:13:20Z; 30 were killed, and J7 survived until the coordinator added its test
(`test_an_excluded_opportunity_joins_by_its_split_group_key`), which fails under J7. The other 35, and 21 of round 4's 28,
were held by host memory; their result goes in the PR body and the next `docs/build/LEDGER.md` coordinator entry.

### Evidence

Every pytest run went through one_pytest.py.

- `make lint` exit 0 on d68141d0 (its first run found three files to reformat). After it only `test_linked_rows.py`
  changed; ruff check and format pass on that file.
- Offline: evaluation_design, evaluation_runs and method_comparison first gave 1236 passed and 2 failed. Both failures
  were wrong expectations in this round's own new tests (Deviations). evaluation_runs then gave 381 passed. The
  evaluation_design, evaluation_runs, method_comparison and economics workbench suites: 221. economics and
  architecture: 619.
- Guarded PostgreSQL, `tests/engine/evaluation_runs/test_run_jobs_pg.py`: 5 passed, peak RSS 95 MiB.
- Fail-before on 764fe17c (archive copy, `engine.__file__` inside it, `unstated_dimensions` stubbed): 31 of this round's
  39 new cases fail. 28 show a wrong answer and 3 stop at a name the base lacks. The other 8 pass there and only pin
  correct behaviour, the two guards of finding 5 among them.
- The reviewer's three probe files: 39 passed, 4 failed here; 41 passed, 2 failed on 764fe17c. The same two fail on
  both, because round 3 already refuses what they expect to be served. The other two author a plan grouped by what no
  row states, which is now refused. On the base the probes show findings 1 to 4; here none of them.
- Mutants on an archive copy after a passing control (277): **7 of 28 run, 7 killed** (F1a to F1e, F2a, F2b). **21 not
  run** (F2c to F2i, F3a to F3g, F4a to F4d, G1 to G3): a second host PAUSE refused them (exit 76). The two guards of
  finding 5 are therefore not yet confirmed by their mutants (G1 to G3).

### Deviations

- `count_by_split_keys` also applies the old rule at the lock, so a test can record such a lock. No existing assertion or
  expected value changed.
- Two new tests of this round were corrected after their first run; the engine was right.
  `test_a_lock_on_a_bound_the_rule_does_not_allow_is_named_though_its_count_is_right` expected one group and a bound of
  0.25, but its patched rule counted two events in one trial. It now records what ADR-263 served for a lineage no row
  states: two groups and 0.5. `test_a_sound_lock_keeps_its_bound_and_names_no_earlier_rule` expected `eligible_scoped`
  in a world whose promotion expiry is undefined, which already makes every such read `inconclusive`. The expectation
  stands; the world now defines the expiry, and so does the old-lock helper.
- A first few edit scripts of this round were written in the session scratchpad and then moved to this round's own
  `mktemp` folder. No file of others was changed.

## Mutants of rounds 3 and 4, complete (2026-12-30T12:59:17Z)

All 94 have run (66 of round 3, 28 of round 4). 88 were killed at once. Six survived, and each now fails a test:

| Mutant | Test |
| --- | --- |
| J7 an excluded opportunity joins by its split key | `test_an_excluded_opportunity_joins_by_its_split_group_key` |
| C8 the lock accepts a bound on linked rows | `test_a_lock_holds_a_bound_to_every_plan` (round 4; its mutant there is G1) |
| T2 an unversioned reference passes; T9 the next study and T11 the proposal are not typed | `test_what_the_next_action_rests_on_is_typed_before_it_is_looked_up` |
| F2i only a disallowed bound names an earlier count | `test_a_lock_on_an_earlier_count_is_named_though_it_never_had_a_bound` |

The coordinator wrote the last two tests. The engine was right each time, so no engine line changed: both pass on it and fail
under their mutants. CI 52738257479 on 998d6009 (before the two tests): success (Python 13741 + 3 skipped, checker 356,
Chromium 165; validator 0/0).
