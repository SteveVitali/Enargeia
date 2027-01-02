# SEM04E — Shared current semantic eligibility validator

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T04:16:02Z (the work branch's creation in the reflog)
Closed: 2026-12-30T07:02:09Z (verification run on `sem04e-verify`; the first run paused at 2026-12-30T05:27:07Z for free disk)

## Spec / Base / Branch / Config

Spec: docs/tickets/151_SEM04E__shared-current-semantic-eligibility-validator.md with its dispatch note,
plus briefs/sem04e.md and briefs/worker-common.md.
Base: bec7f4cd (the coordinator's dispatch on the EVAL02B head).
Branch: sem04e-work in /Users/stevenvitali/Enargeia-wt/sem04e (one run, one context compaction). The
coordinator opens the PR, which targets `stevenvitali/enargeia-v09-eval02b` while #95 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the SEM04E packet; the C202 contract and its populated journey;
the program, proposal, review, rule, task-configuration, evaluation, canonical-content and
canonical-commit libraries; ADR-138, ADR-179, ADR-259 and ADR-261; architecture.md and conventions.md.

## Deferrals read

The whole file, line by line, by a read-only helper before implementation; the worker then read the rows
it names. Opened D-SEM04E-1..5. Closed none and flipped none; notes on nine rows.

## Requirements

Contributor only; no sole requirement is stamped.

## Acceptance criteria

Fixture and engineered layers only. The PostgreSQL parts rest on the run named in the evidence log.

- **AC1 (fixture-verified): met** over the pinned journey and over the landed program, review, join,
  policy and evaluation registries. Activation, promotion, replay and authority owners do not exist yet,
  so their answers are fixture ports (D-SEM04E-1). In-process owners are judged again before the first
  write, not isolated (D-SEM04E-2).
- **AC2 (fixture-verified): met for this ticket's part.** Every call judges the whole chain again and
  nothing is stored. The kernel serves a completed effect's receipt without asking the handler, so the
  completed and recovered paths need DATA02D's own call (D-SEM04E-3). Body, reference and sidecar
  equality stays DATA02D's.
- **AC3 (fixture-verified): met.** The exact fixture is eligible only in the synthetic realm. All ten
  mutation guards refuse before any write. Unexecuted, descriptive or synthetic evidence never authorizes
  production. Staging, source, human and gate legs: met-engineered(D-SEM04E-5).
- **AC-AUTH (engineered): met.** ADR-265 §7 with ADR-266 §6 lists every member of every interpreted body with
  its rule or its owner.
- **Universal gate:** see the gap table.

## Evidence log

All on the final production and test code, commit 1ddbe284, unless a line says otherwise. Later commits
change records only.

- Own suite and `tests/architecture`, offline: 696 passed (341 of them the own suite).
- Neighbours, offline, one suite at a time in this worktree: semantic_proposals 231, semantic_programs 120,
  evaluation_runs 317, evaluation_design 432, method_comparison 276, task_configuration 144,
  canonical_content 119, canonical_commits 91, use_policy 428, execution 177, scheduling 4, workbench 1719;
  all passed. They ran while this package was being edited. Nothing in them imports it.
- **Guarded PostgreSQL on the final code: not run.** The host had 12.8 GiB free and the runner needs 16. The
  last pass, 11 of 11 in `test_eligibility_pg.py`, was on the package of 54312393. Since then `check.py`
  lost one redundant scope rule and `owners.py` split one condition. Hosted CI must cover it.
- `make lint`: exit 0.
- Fail-before: the final tests against the package of f4ac4b00, with only the renamed answer members added so
  that the tests could be built: 48 failed and 293 passed.
- Mutants on a `git archive` copy: 303, all run again on the final code. 302 killed. One survived and is
  equivalent: the `or "/"` in `assertions.py` line 163 is for a pointer the decoder always gives, and stays
  for its type. The unchanged code passed before each of the 4 batches.
- Validator against 2d422767, the EVAL02B commit this branch contains: no violation in tree or range mode.
  EVAL02B's round 2 (ADR-262, 60f9759b) reached its branch during this run and is not merged here, so the
  range check against that branch's tip reports its new records as missing. Read only: round 2 changes no
  function this package calls. The own suite has not run on it.
- Hosted CI passed on f4ac4b00 (the coordinator's report); it does not cover the commits of this run.

## Verification run (branch `sem04e-verify`, one fresh worker, one compaction and one interruption)

- **The merge.** What this check calls in the evaluation owners is unchanged by ADR-261. Its new readings
  exposed gaps: a blocked promotion, a pending lock duty and a descriptive readout were not considered.
- **Self-review.** Answers accepted unread and untyped failures were found and closed (ADR-266 §1, §2, §4,
  §5). Two bodies are added to ADR-265 §7's table.
- **Mutants discarded.** Two earlier passes were thrown away: one exited before any test had judged the
  mutant, and one had a new test that failed on unchanged code. The harness now stops when the unchanged
  code fails. The pass above carries nothing over from them.

## Repair round 1 (branch `sem04e-fix1` from 08b62a04, one fresh worker, one compaction; written 2026-12-30T08:21:40Z)

Closes the independent review (1 major, 9 minor) and the audit (2 high, 6 medium, 8 low). ADR-267 holds the
decisions. The code, tests and first records were written while the host's test pause was in force, and run
after it was lifted. The first run found no fault in the package: it corrected three test fixtures (a control case
that opened no transaction, an effect that C202 does not declare, an untyped helper).

| finding | change | tests |
|---|---|---|
| Audit H1, scope never reached an assertion | ADR-267 §1 | `test_assertion_scope_and_origin.py` |
| Audit H2, any promoter accepted | §2 | `test_standing_order_and_environment.py`, `test_port_arguments.py` |
| Review M1, audit M4: lock order could deadlock | §3; D-SEM04E-3 corrected | `test_control_and_confirmation.py`; two-caller tests in `test_eligibility_pg.py` |
| Order in time, with the lock's instant | §4 | `test_standing_order_and_environment.py`, `test_chain_links.py`, `test_landed_owners.py` |
| Unknown authorship read as independence | §2 | `test_chain_links.py` |
| Environment, missing heads, identity | §5 | `test_standing_order_and_environment.py` |
| Replacement of something else | §7 | `test_assertion_scope_and_origin.py` |
| Origin and other rows of ADR-265 §7 | §8; D-SEM04E-6 | `test_assertion_scope_and_origin.py` |
| Retryable errors hidden from the kernel | §6 | `test_standing_order_and_environment.py` |
| Untested port arguments (12 mutants) | none in the package | `test_port_arguments.py`, `test_assertion_scope_and_origin.py` |
| Records: R1-rule, readings, owned rows | notes on D-SEM00F-2, D-SEM04E-5; D-SEM04E-6 | not applicable |

Evidence, on the final production and test code:

- `make lint`: exit 0.
- Offline: semantic_eligibility with `tests/architecture` 845 passed (490 of them the own suite);
  canonical_content 119, canonical_commits 91, semantic_proposals 231, semantic_programs 120,
  evaluation_runs 317.
- Guarded PostgreSQL, `test_eligibility_pg.py`: 17 passed. Two callers that check and then accept both finish,
  under READ COMMITTED and under SERIALIZABLE. On the package of 08b62a04 the same test ends in a deadlock under both.
- Fail-before, offline, on an archive copy of 08b62a04 with only new names and call shapes added so that the
  tests could be built: 134 failed, 356 passed. 125 of the failures are wrong answers; 9 only show that a name
  or a question is new. 22 new cases pass there too and only pin correct behaviour: the accepted halves of the
  scope, replacement, origin and extent tests, the use of a relation, a contrary clock, the reviewer role, a
  candidate that is never looked up, and the epoch of two owned scopes.
- **Mutants: not complete.** The list has 76: the review's 15 (three written again for the new code) and 61 that
  each remove or weaken one fix. 13 ran and all 13 were killed (m01 to m13), with the unchanged code passing
  before each of the two batches. The other 63 were refused by the runner, because the host fell below 14 GiB
  free. They have no result.

EVAL02B's round 2 (ADR-262, 60f9759b) is an ancestor of this branch. The statements above that it is not
merged described the earlier head.

## Repair round 2 (branch `sem04e-fix2` from 5a21c3d6, one fresh worker; written 2026-12-30T08:47:11Z)

Closes the re-review of 5a21c3d6 (1 major, 5 minor). ADR-268 holds the decisions. Code, tests and records were
written while the host's test pause was in force and first run after it was lifted. The first runs changed only line
length and format. **The evidence is not complete** (last updated 2026-12-30T09:21:21Z): a guarded run was stopped by its memory
guard, and nothing ran after that stop was seen.

| finding | change | tests |
|---|---|---|
| MAJOR-1, the check and an admission wait for each other | ADR-268 §1 | `test_kernel_outside_the_lock.py`, `test_kernel_and_scope_rows_pg.py` |
| Found here: an attempt's heartbeat, the same circle | §1 | the same two files |
| Found here: a policy write holds the registry's lock behind its scope row | §1 | `test_write_lock_wait_pg.py` |
| MINOR-1, a point | §2 | `test_assertion_scope_and_origin.py` |
| MINOR-2, the predecessor's time | §2 | `test_standing_order_and_environment.py` |
| MINOR-3, the journey's own evidence | §3; notes on D-SEM04E-4, -5 | `test_scope_of_the_journeys_own_evidence.py` |
| MINOR-4, the lock text | §4 | `test_control_and_confirmation.py`, `test_port_arguments.py`, `test_eligibility_pg.py` |
| MINOR-5, two consequences and the routing | §5; D-SEM04E-5, -6, D-EVAL02A-10 | not applicable |

The search for the same shape is in ADR-268 §1. What the check does not reach is D-SEM04E-7. Assertions of earlier
tests that changed are listed in ADR-268 §6.

Evidence so far:

- `make lint`: exit 0.
- Offline: evaluation_runs with semantic_eligibility 882 passed; `tests/engine/workbench/evaluation_runs` 67;
  method_comparison 383; canonical_commits 91; use_policy 428; `tests/architecture` 355.
- Guarded PostgreSQL: `test_eligibility_pg.py`, `test_kernel_and_scope_rows_pg.py` and `test_run_jobs_pg.py`, 27 passed.
- **`tests/engine/use_policy/durable`: no result.** The guard killed the run after 400 s because the host's swap rose by
  1.54 GiB (limit 1.5). The run's own processes peaked at 84 MiB. The 115 tests before that point had passed.
  `test_write_lock_wait_pg.py` is the last file and did not run, so the bound on a policy write is untested.
- Fail-before, evaluation_runs offline, on an archive copy of 5a21c3d6 with this round's tests: 17 failed, 357 passed.
  13 failures are wrong behaviour, the four two-thread cases among them; four only show that a name is new. This run
  started in the seconds between the guard's stop and the driver being stopped by hand.

Still to run:

1. Guarded PostgreSQL: `tests/engine/use_policy/durable`, `test_write_lock_wait_pg.py` first.
2. Fail-before on 5a21c3d6: semantic_eligibility offline, and guarded `test_eligibility_pg.py`,
   `test_kernel_and_scope_rows_pg.py` and `test_write_lock_wait_pg.py`.
3. Mutants: none of the 29 has run. Each applies once to this code. Four put a kernel call back under the lock,
   three remove or weaken the policy store's bound, and 22 each undo one other rule of this round.

- **Mutants of round 1:** the coordinator runs the 63 that had no result. Result: not known to this worker.

## Repair round 3 (branch `sem04e-fix3` from 7a5eee68, the round 2 worker; written 2026-12-30T10:38:44Z)

Closes the second re-review (0 major, 4 minor), of 7a5eee68. ADR-269 holds the decisions.

| finding | change | tests |
|---|---|---|
| MINOR-1, a repeated admission on an ended job | ADR-269 §1; notes on D-EVAL02A-1, -8 | `test_kernel_outside_the_lock.py`, `test_run_jobs_pg.py` |
| MINOR-2, what the policy bound covers | §2, text only; note on D-SEM04E-7 | not applicable |
| MINOR-3, a refusal named wrongly | §3 | already pinned by round 2's test |
| MINOR-4, two misleading texts | §3; `tasks.py` docstring; PR body | not applicable |

Evidence so far (last updated 2026-12-30T10:45:31Z), on the round's final code:

- `make lint`: exit 0.
- Offline, all passed: evaluation_runs 404, semantic_eligibility 508, workbench evaluation_runs 68, semantic_tasks 222, use_policy 428, architecture 355.
- An earlier try at two files was refused with 76 (host paused) and is no result.
- 2026-12-30T10:46:46Z: every run listed below was tried and refused with 75 (host swap 8.5 GiB, limit 8). None has a result.

Still to run:

1. What is left of round 2's fail-before on 5a21c3d6: semantic_eligibility offline, then the guarded files. The guarded
   part has no equivalent in CI.
2. Guarded: `test_write_lock_wait_pg.py`, the rest of `tests/engine/use_policy/durable`, `test_run_jobs_pg.py` and
   `test_kernel_and_scope_rows_pg.py`. CI runs all of these once the branch is pushed.
3. Mutants: 31, none run: round 2's 29 and two for this round (the registry's memory and the kernel's state).

Coordinator, after hosted CI 52734242354 on 4372178a: item 2 passed there (14298 passed, 3 skipped), except the new test
`test_the_kernel_never_gives_an_ended_job_to_a_new_admission`. It expected `dead_letter`; a payload that names no run is
`quarantined` (G4 section 3), which `KernelRuns.register` refuses as well. The expectation is corrected and the engine is
unchanged. The results of items 1 and 3 go in the PR body and the next `docs/build/LEDGER.md` coordinator entry.

## Deviations and incidents

- **Gap found by a surviving mutant.** A native link may target a source resource version. The handler
  skipped that target without reading it. It is now refused `resource_target_unresolved` until an owner
  resolves it (D-SEM04E-4).
- Four guards that no input could reach were dropped instead of tested: the schema or the exact identity
  comparison already refuses the same input.
- The ticket's proposed paths (`engine/semantics/sem04e/`) are superseded by its dispatch note.

## Gap table

| gap | disposition |
|---|---|
| Owners behind activation, promotion, replay, authority and generation | D-SEM04E-1 |
| In-process owners between check and commit | D-SEM04E-2 |
| Completed, retried and recovered paths of the writer | D-SEM04E-3 (DATA02D) |
| Handler adapters and installation | D-SEM04E-4 |
| Operator readings; staging, source, human and gate legs | D-SEM04E-5 |
| Workbench panel or operation | none: the ticket adds no operation |
| Layout, naming and dependency rules (B45) | met; the layer row, module map and guide changed together |
| BUILD_INDEX row, CURRENT STATE, CI | the coordinator's, at PR and close |
| Clauses: clock, status, harness, history, deferrals, reporting | met |
| Clause: tests | met offline; PostgreSQL on the final code is left to hosted CI |
| Clauses: gates, production | no gate answered; no production mutation |

## Owed runs, complete (2026-12-30T13:00:24Z, coordinator)

- Mutants: all 107 have run and all were killed: 76 of round 1 and 31 of rounds 2 and 3.
- Fail-before of rounds 2 and 3 on 5a21c3d6: semantic_eligibility 15 failed, 493 passed;
  `test_eligibility_pg.py` with `test_kernel_and_scope_rows_pg.py` 3 failed, 19 passed; `test_write_lock_wait_pg.py` 1
  failed, 3 passed. The four PostgreSQL failures are two callers that wait for each other.
- Guarded PostgreSQL on the final code: the policy store's files and the evaluation kernel's, all passed.
- CI 52740306031 on 5d33a558: success (Python 14299 + 3 skipped, checker 356, Chromium 165; validator 0/0).
- EVAL02B's last two tests (no engine change) are merged here.
