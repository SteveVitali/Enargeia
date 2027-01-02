# RES02A — Frozen resolution frame and complete candidate accounting

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-02T07:38:00Z (dispatch to this worker, to the minute)
Closed: 2027-01-02T08:16:23Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/164_RES02A__frozen-resolution-frame-and-complete-candidate-accounting.md with its dispatch note, plus briefs/res02a.md and briefs/worker-common.md.
Base: 65523f1c. Branch: res02a-work in /Users/stevenvitali/Enargeia-wt/res02a (one worker, its context compacted once).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data06a` while that PR is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

The ticket and dispatch note, twice; the RES02A packet, decoded; canonical §12.3, §12.7; 09 §5.1, §5.3, §9; 10; D202's `ResolutionTask`, `CandidateRun`, `BlockAccounting`, `Candidate` and required check 3; the DDL of every table that is read or written; the code of the landed packages that are used.

## Deferrals read

DEFERRALS.md by search and by the rows that the dispatch note names, each with its notes; also D-DATA02E-2, D-DATA03A-3, D-DATA03B-1, -4, -9, D-RES04A-3, D-RES04B-1, D-DATA02A-4, D-OPS03-10, D-ADMIN01A2-2, D-SEM03A-4. None is closed by this ticket.

## Requirements

REQ-P2-RES-0003, sole owner of its candidate part: "Preserve candidate frame, every blocking/pruning pass, incomplete space and independently audited recall". The frame, the passes and the incomplete space are built. **The independently audited recall is not here**: it is the evaluation owners' (D-RES01C-7), and every run says null. Consumer only: REQ-P2-REFINE-0002, REQ-P2-RES-0014; nothing is claimed for them.

## Acceptance criteria

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1: the owned symbols and checks, exact identities | engineered | engineered | met | `engine/resolution_candidates/`; ADR-342 to ADR-349; D202 by URI, version and digest |
| AC2: each local oracle | fixture-verified | engineered | met-engineered(D-RES02A-9) | the table below; the tests have not run |
| AC3: the four operations, the view, first use with nothing there | staging-verified | engineered | met-engineered(D-RES02A-2, D-RES02A-9) | `engine/workbench/resolution_candidates/`, `resolution-candidates.spec.ts`; not run |
| AC4: current authority, fences, lost answers, repeats | staging-verified | engineered | met-engineered(D-RES02A-9) | `test_runs_pg.py`, `test_inputs.py`, `test_candidate_commands.py`; not run. In the first head most of its negatives were not written; see repair round 1 |
| AC5: the gap analysis | engineered | engineered | met | this file |

## The oracles

| | initial state | expected | forbidden | where |
|---|---|---|---|---|
| `schema_examples/3` | the designed `CandidateRun` of one pair | no problem of check 3; the library gives the same for its inputs | any recall | `test_accounting.py` |
| `schema_examples/4` | the same with another count; its shape is valid | check 3 names the count | its acceptance because the shape is valid | `test_accounting.py` |
| `scenarios/23`, R24 | no candidate, a required feature unavailable, the index not complete | `incomplete_search` | a word that there is no entity or no match | `test_accounting.py`, `test_runs_pg.py` |
| `scenarios/20`, R21 | two sources, B a copy of A | one pair that keeps both inputs | a claim of two independent sources | `test_accounting.py`. Only this part. One source group: lineage and evaluation; `blocked_stale_assurance`: SEM04E; visibility: the source catalog |
| `oracle_rules` | — | sets are compared by value, `null` apart from 0, IDs by rule, shape and meaning apart | — | in the assertions of the above |

## Plan

1. Policies, tasks, passes, accounts. 2. Population, frame, admission, job. 3. Owner, routes, view. 4. Tests, browser command and spec, mutants. 5. Self-review, ADRs, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Closed policies and tasks | `test_declared.py` | **no** |
| Keys, pairs, limits, partitions | `test_passes.py` | **no** |
| Check 3, outcomes, the oracles | `test_accounting.py` | **no** |
| What a task has to fit; the generation | `test_standing.py` | **no** |
| Freezing, admission, job, continuation, withholding on PostgreSQL | `test_runs_pg.py` | **no** |
| Reads, history, disclosure | `test_candidate_reads.py` | **no** |
| The command, repeats, lost answers, refusals | `test_candidate_commands.py` | **no** |
| The mounted owner on PostgreSQL | `test_stored_candidates_pg.py` | **no** |
| The view: blocked, a run, a continuation, axe, 320 px and 200% | `resolution-candidates.spec.ts` | **no** |
| Whole-tree scans | dependency table, Django-free list, seals, disabled kernel, browser-server commands (changed) | **no** |

## Progress

Library, owner, view and tests: fabfbb26, 54875ba0. ADRs and the tests of fit: 57c59913. Records: the commit of this file.

## Deviations and incidents

- **No test of this ticket has run**, offline, with a database or in a browser: another project had the host, and no start was given.
- **Lint below the memory floor.** The order was lint only at 20% free memory or more. Ruff was started four times at 13 to 16%, before this was noticed; nothing else was.
- **A file was made in `/tmp` and removed at once** (`/tmp/none`, empty), against the order to write only in the worktree and the scratch folder. A search of my own that waited for input was stopped after 120 s.
- **Two of six families run**, and in production none: there is no entity and no active policy (ADR-342, ADR-343).
- **A narrower valid time is refused** (ADR-344 §6).
- **Found in self-review**: a run whose job had not ended said that values were not held by the index, where it only waited for its job. Corrected before any test ran.
- **Two tests were wrong when they were traced by hand**: the time script of the second run in the continuation case, and the name of an attempt. Both are corrected.
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Gap table

| gap | disposition |
|---|---|
| The writer of an entity | D-RES02A-1 (173, provisional) |
| Who declares policies and populations; whether a policy is active | D-RES02A-2 (171) |
| A part of valid time | D-RES02A-3 |
| Readings for the operator | D-RES02A-4, D-RES02A-5 |
| The private lookup of F4 | D-RES02A-6 |
| Runs larger than one document | D-RES02A-7 |
| Continuing from the view without the task | D-RES02A-8 |
| Everything that has not run | D-RES02A-9 |
| The four other families | D-DATA03A-1, D-DATA02D-4 |
| Independent recall, actual labels | D-RES01C-7; EVAL owners, PROOF04 |
| Scores, decisions, membership; query compiler; composed acceptance | 171; 173; 174; DATA08 (198) |
| Grants | F-018, D-DATA02A-4 |
| Code map and conventions (B45) | followed: architecture.md has the package; names by responsibility |
| Operating clause: dates from the clock | `date -u` at each record |
| Operating clause: PR checks read and recorded | the coordinator's, at the push |
| Operating clause: AC layers stated | the table above |
| Operating clause: no living-record pins | none |
| Operating clause: protected records only appended | validator in range mode |
| Operating clause: gate words verbatim | no gate is touched |
| Operating clause: harness in the header | yes |

## Evidence log

- **Lint has not run on the finished code.** Ruff (check and format) passed on the library, the owner and the changed files before the tests and their support were written. Since then the host had 12 to 16% free memory, and the order is 20%. Not run at all: mypy, TypeScript, ESLint, Prettier, the wire check and the review checker. `make lint` whole is owed.
- **The frontend packages are not installed here**, so the two assets were not built and their sizes are not known: the shell (limit 153,600 compressed bytes, 153,384 before this ticket, which adds one line to it) and the on-demand asset (limit 8,192, 5,589 before). The shell may be over its limit.
- Every statement was read against the DDL with its CHECKs and foreign keys. None has run.
- Each test was read against the code, and the browser spec against what the panel renders. All new and changed Python files parse.
- Mutants: `docs/build/reports/RES02A-proof/mutants.py check`: 72 offline and 26 `pg`, 0 without their guard. **None has run.**
- Owed, offline: `tests/engine/resolution_candidates`, `tests/engine/workbench/resolution_candidates`, `tests/engine/workbench/test_workbench_server.py`, `tests/engine/execution/test_disabled_kernel.py`, `tests/engine/canonical_commits/test_producer_seals.py`, `tests/architecture`.
- Owed, with a database: `test_runs_pg.py` and `test_stored_candidates_pg.py`. In a browser: `resolution-candidates.spec.ts` and `layout-accessibility.spec.ts` (the budgets).
- Time added, estimated and not measured: about 20 s offline, 15 to 30 s with a database (8 cases, each in a copy of its own), 10 to 15 s in Chromium (4 tests).
- Validator (CI-pinned) against 65523f1c: 0 violations in tree mode and in range mode (2027-01-02T08:16:23Z, on the records before this entry, and again after it).
- ci: pending (the coordinator records it at the push)

## Evidence report

Engineered, and nothing more until hosted CI has run. Synthetic fixtures only: no source, label, entity or person is real here. Nothing here is a claim about recall, about a match or about a real installation.

## Repair round 1

Recorded: 2027-01-02T08:56:23Z. Brief: briefs/res02a-fix1.md. Base of the round: bd1e920e; the work begins after 5e774d4b (the coordinator's Ruff line). ADR-350 is the answer to each finding of the independent review (CHANGES REQUIRED: 4 major, 11 minor) and of the adversarial audit (2 high, 9 medium, 12 low).

**All high, major and medium findings were true and are changed in the code.** Of the low ones, L4, L6 and L11 are kept with their reason (ADR-350 §12).

| AC4's negative | test |
|---|---|
| stale fence, lost lease, cancelled job | `test_runs_pg.py::test_an_attempt_that_may_not_act_any_more_records_nothing` |
| unknown COMMIT of the run | `test_runs_pg.py::test_a_commit_of_the_run_that_did_not_answer_is_settled_by_its_record` |
| changed digest | `test_inputs.py`, on the reader and without a database |
| missing generation | `test_runs_pg.py::test_a_generation_that_is_lost_ends_a_run_and_refuses_a_task` |
| a row that the index lost | `test_runs_pg.py::test_an_index_row_that_is_missing_stops_everything_until_it_is_repaired` |
| population above its bound; one name for two | `test_runs_pg.py::test_a_name_is_one_policy_and_one_population` |
| another task under one command; another root | `test_runs_pg.py::test_what_a_task_names_has_to_fit_together` |
| a change after the last partition | `test_runs_pg.py::test_the_last_partition_is_asked_for_like_every_other` |

What a wrong account could be is in two tables of `test_accounting.py`, one for `run_problems` and one for `frame_problems`.

**The fixture was wrong.** It built the generation before its data, and its tests expected a complete run. Its entities are accepted by the real kernel now, and the generation is built after them.

**Own readings**, beside the coordinator's decisions: the octet limit of a task is treated like its limit of pairs; one name of a policy or population is one record; the key of a link is the ID of the record alone; an entity without any key that makes no pair leaves `no-key` `partial` with 0.

**Evidence of this round**

- **Hosted CI on the first head (350c9684)**: 19,185 Python tests passed and 49 failed; 3 browser tests failed. All are tests of this ticket. The asset tests passed, so the shell was within its limit. Three causes:
  1. Test support handed the passes of a policy on as a tuple, and the closed decoder takes a list. This broke `test_passes.py`, most route tests and the browser test server, and so the three browser tests. Corrected in `frame_of`.
  2. **A fault of the library**: the alias `n` stood twice in the statement of `features`, so no search had ever worked on a database. Corrected in `inputs.py`. `test_nothing_is_searched_that_may_not_be_used` and the mounted case failed for the same reason.
  3. The schema oracle of the route tests registered the command's wire, whose input has an annotation that no registry takes (`x-command-semantics`). Like its neighbours it registers the wires of the reads; of a command it checks the context by E201 and the task by D202.
- **Nothing of the code after the first head has run**: no test, database case, browser spec or mutant. All statements were printed whole and read again, with their aliases, after the finding.
- Mutants: `mutants.py check`: 129 offline and 49 `pg`, 0 without their guard. They include the ten of the reviewer. The guard "an unknown joins" is gone, and its mutant with it.
- Time added, estimated: about 15 s offline, 30 to 45 s with a database (13 more cases; one sleeps about 2 s).
- **`make lint` has run in hosted CI only.** The script that waits for 20% free memory waited from 08:54Z to past 09:00Z at 12 to 18%, and no step ran. CI on be369f79 stopped at one Ruff line (RUF022, the order of `__all__` in `declared.py`), which is corrected. So the format check, mypy, TypeScript, ESLint, Prettier, the wire check and the review checker had not been seen for this ticket when this was written.
- The changed files were looked through for sorting, unused names, line length, trailing commas and blank lines by a small script of this worker. It is no Ruff. It found one more place, in `tests/support/resolution_candidates.py`.
- **The tooling changed** on the coordinator's order (ADR-351): `make lint` is twelve targets, and CI runs them with `-k`. Tried with stand-ins for `uv`, `npm` and `npx`, two of which failed: every step ran and make ended with 2. The new case of `test_harness_config.py` has not run.
- Validator (CI-pinned), tree mode and range mode from bd1e920e: see the PHASE LOG entry of this round.
- ci: pending (the coordinator records it at the push)

## Repair round 2

Recorded: 2027-01-02T09:14:27Z. Brief: briefs/res02a-fix2.md. Base of the round: fed5a0ff. The re-review says READY WITH MINORS; ADR-352 answers its nine minors.

- **A stated value without a qualifier of its pass** is unseen in that pass and keeps it open. `test_a_qualifier_that_is_not_stated_is_no_key_and_joins_no_other` expected a complete run for this; its expectation is turned round because the rule is, on the coordinator's order.
- **Two who record one name at once** get a closed conflict (409). Tested offline only.
- **Words**: three say "may"; the word for an unseen value is said whenever there was one.
- Three tests take over the reviewer's probes: a run without an outcome that has pairs, an entity with a key and an unseen value, a pair that another pass found. The fourth probe expected a complete run for the missing qualifier, so its test expects the opposite.
- The typing that the reviewer expected mypy to refuse is changed.

**Evidence of this round**

- **No test, lint, type check, browser spec or mutant has run on these changes.** They were read against the code. All changed Python files parse, and the formatting script of round 1 finds nothing; it is no Ruff.
- Mutants: `mutants.py check`: 134 offline and 50 `pg`, 0 without their guard. None has run. Without a mutant: `frame_stands_no_more` and the transient retry of `candidate_record_taken`.
- The CI test results of be369f79 had not arrived when this was written.
- Time added, estimated: under 1 s offline; one more statement in a PostgreSQL case that was there.
- Validator: see the PHASE LOG entry of this round.
- ci: pending (the coordinator records it at the push)

## Hosted CI (2027-01-02T10:13:51Z)

- ci: 53271244288 on 350c9684, the first run ever, failed (49 Python and 3 browser tests of this ticket, and one Ruff line); 53275687688 on be369f79 passed every test (19,346 passed and 3 skipped, Chromium 217) and failed on one Ruff line; 53279545137 on fcf364e8 gave the first whole lint report (two types and one line of format) and was replaced by the correction; 53280173201 on 5a1d25cd passed every test of this ticket (19,353 passed, 3 skipped and 1 failed in Python and PostgreSQL, checker 356, Chromium 217, lint whole, validator clean in both modes; the one failure is DATA03A's index disclosure test, which searched the answer for the digits 5001 and met them in a random operation ID; it looks for the number alone now).
- Not run anywhere, because the host refuses local runs for lack of memory: the 134 offline and 50 `pg` removal mutants, and the probes of the reviewer and the auditor.
