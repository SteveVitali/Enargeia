# RES04B — Durable repair lifecycle, obligations and control-only completion

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T21:30:32Z (dispatch)
Closed: 2026-12-31T22:27:14Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/158_RES04B__durable-repair-lifecycle-obligations-and-control-only-completion.md with its dispatch note, plus briefs/res04b.md and briefs/worker-common.md.
Base: b9f52336. Branch: res04b-work in /Users/stevenvitali/Enargeia-wt/res04b (one worker, two contexts). The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res04a`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. `.venv` came from `uv sync --locked --offline`; `make setup` was not run (no npm, no Chromium: nothing here touches the frontend).

## Inputs read

AGENTS.md; the ticket and dispatch note; its packet; 09 §7.3 and §8; canonical §12 and §13; D202's contracts, fixtures and scenarios; the storage SQL; the packages it uses or extends (`execution`, `canonical_commits`,
`causal_lineage`, `provenance`, `normalization`, `reconciliation`) with their ADRs as far as they bear on it.

## Deferrals read

**Not the whole file**: the rows that the dispatch note names, with their later notes (deviation below). Opened D-RES04B-1 to -9. Closed none; D-DATA02A-7 is PARTIAL.

## Requirements

Owner of REQ-TIME-0003, REQ-P2-ELE-0005 and REQ-P2-ADMIN-0014, stamped at the engineered and fixture layers for the clauses that ADR-304 §7 names with their tests. The other clauses are D-RES04B-7.
Consumer only: REQ-P2-RES-0013, -0014, -0016.

## Acceptance criteria

- **AC1 (engineered): met.** One writer of the four tables, through the kernel's authority check, effect reservation and artifact store. No second codec, validator, scheduler, evaluator or operations owner.
- **AC2 (fixture-verified): met-engineered(D-RES04B-8).** The cases are written; **none has run on PostgreSQL**. Each case is behaviour or shape as ADR-304 §6 says. R30, R26 and examples 17, 18, 19, 30, 31, 34 passed over a
  scratch stand-in for the SQL. That is not fixture evidence of the database.
- **AC3 (staging-verified): not applicable to this ticket's own work.** It has no operation. RES04E mounts them.
- **AC4 (staging-verified): owed (D-RES04B-2, D-RES04B-8).** The lost answer, the replay, the stale revision, the lease, cancellation and another tenant have cases at the engineered layer only.
- **AC5: met.** Gap table below. Synthetic fixtures only.

## Plan

1. Table, containment record, obligations, plan. 2. SQL and writer. 3. Ports and adapters. 4. Release holds in the readers. 5. Tests, stand-in run, mutants. 6. Records.

## Test matrix

| Concern | Tests (`tests/engine/repair_runs/`) | Ran |
|---|---|---|
| All 240 pairs; words of SQL and contract | `test_transition_table.py` | yes |
| Plans, containment record, actions, bounds | `test_plans_and_actions.py` | yes |
| Steps, the runner, a lost COMMIT | `test_steps_and_runner.py` | yes |
| Readers under a hold (R18); F6 and graph adapters | `test_release_holds.py` | yes |
| Lifecycle, replay, group, replan, cancellation, R26, R30, damage (26 cases) | `test_repair_lifecycle_pg.py` | **not on PostgreSQL**; passed over the scratch stand-in |
| Two workers, constraints at COMMIT, pages, stored holds, reader control | `test_open_repairs_pg.py` | **no**; one of its cases passed over the stand-in |

## Deviations and incidents

- **No PostgreSQL test has run**, neither the new files nor the landed database cases of the three changed readers. Each guarded try was refused with 75 (20 to 32% of memory free, 35 needed).
- **The stand-in** was an in-memory double of the SQL in a scratch copy, not committed. It replaced the authority check, the group reading, the artifact store and all constraints. It proves the writer's order and
  rules, and nothing about SQL, locks, foreign keys or races.
- **DEFERRALS.md and LEDGER.md were not read in full**: too large for one context.
- **The dispatch note says that the schema has no table of allowed state pairs.** It has: `x_repair_transitions` (ADR-301). It also asks to prove row security on the repair tables. There is none (D-RES04B-3).
- **Changed landed assertions** are listed in ADR-301 §8.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**, as for RES04A: the dispatch forbids the first, and the row needs the PR number. So the PHASE LOG entry is `worker-close`, not `done`.
- **Found by running the writer over the stand-in or by its mutants, and fixed**: a control receipt could settle a change that nobody could tell from the evidence, because its plan's cause is then written as a policy one.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- Baseline on b9f52336, offline: 1516 passed.
- ruff check, ruff format --check and strict mypy (`engine`, `tests/support`, `tools`; 719 files): clean. Review checker `live`, `map`, `inventory`: 0 problems. `make lint` as a whole was not run (no npm).
- Offline, by the shared runner, on the final engine code: own suite, causal lineage, execution, provenance, reconciliation and normalization 1,815 passed, 185 deselected; canonical commits and content, current control,
  semantic acceptance and three workbench suites 801 passed, 794 deselected; architecture, egress boundary, disabled kernel and own suite 501 passed, 39 deselected. The deselected are database cases.
- Removal mutants without a database: 57 of 57 killed; two survived at first and got tests. They ran before the last change of `writer.py` (one condition), which none of them touches.
- Removal mutants of the SQL and the writer (40): over the stand-in 33 killed. **7 wait for a database**: 30, 33 and 35 to 39 of the list `pg` in `docs/build/reports/RES04B-proof/mutants.py`. None has run on PostgreSQL.
- Time added: about 1 s offline. The two database files share one installation and one copy each; not measured.
- **Validator: not run.** The host was in a quiet window at the close. Both modes wait, with the range from b9f52336.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Release paths that do not ask the holds | D-RES04B-1 |
| Connection, routes, views | D-RES04B-2 (RES04E) |
| Row security and the job index | D-RES04B-3 |
| Control and comparison receipts | D-RES04B-4 |
| A decided run whose job was cancelled | D-RES04B-5 |
| Corrective reserve, deadline, incident | D-RES04B-6 |
| Clauses of the owned requirements | D-RES04B-7 |
| PostgreSQL evidence | D-RES04B-8 |
| Acceptance of a correction, whole plan, oracle rule 3 | D-RES04B-9 (RES04C) |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, layers, protected records | dates from `date -u`; layers stated per AC; records only appended |

## Repair round 1 (2026-12-31T23:43:52Z; ADR-305)

Branch `res04b-fix1` from 7903e34f, same worker (compacted). Inputs: the independent review (2 major, 9 minor), the audit (1 high, 8 medium, 12 low; 14 of its 18 mutants survived) and the coordinator's 25 decisions. All are answered in ADR-305.

Corrections of what stands above:

- "Each guard has a test" was not so. Each was given one, and the mutant list has 176 entries (166 without a database). How many have run is stated below.
- AC2: "R30 … passed over a scratch stand-in". The stand-in is committed now (`tests/support/repair_rows.py`), smaller, and says what it does not judge.
- `test_repair_lifecycle_pg.py` is `test_repair_lifecycle.py`. New: `test_repair_completion.py`, `test_repair_handover.py`, `test_stored_holds.py`, and `support.py` with the shared helper.
- A control-only repair that holds everything can **not** be completed today either.

| Concern | Tests | Ran |
|---|---|---|
| The impact now, the run's own change, receipts, outcomes | `test_repair_completion.py` | in memory; **not on PostgreSQL** |
| Heirs, checkpoints, replays, room in the history | `test_repair_handover.py` | in memory; **not on PostgreSQL** |
| What stored runs hold, and rows that disagree | `test_stored_holds.py` | in memory; **not on PostgreSQL** |
| Two connections: one change named twice, an action opened again, the scopes of a completion; a swallowed error | `test_open_repairs_pg.py` | **no** |
| F6 answers, a proposed barrier, the nodes of attachments and kept runs | `test_release_holds.py`, `normalization/test_kept_runs.py` | yes |

Evidence:

- ruff check, ruff format --check, strict mypy (720 files) and the review checker (`live`, `map`, `inventory`): clean. `make lint` as a whole was not run (no npm).
- Offline, by the shared runner: own suite and kept runs 285 passed on the final code; every suite that the brief names 5,074 passed and 2 failed in one run; both failures were one import of an internal module, fixed (`DependencyGraph.impact_now`), and the suites it touches passed again (690 and 587).
- Removal mutants: **130 of the 166 offline ones have run and are killed.** Numbers 59 to 91 (most of the writer's own) have not run on this round's code: refused for host memory (exit 75: 18 to 21% free, 22 needed). 10 more need a database and have not run.
- **Six mutants survived at first, so "each was given one" was not true when it was written.** Tests were added: an heir that is over where nothing is held, room after a failure, the writer's own check of actions against the plan, the digest of a stored plan, more open repairs than are read, a root that nothing rests on.
  The first three were run again and are killed. The last three cases (`test_stored_holds.py`, two; `test_release_holds.py`, one line) pass, but **their mutants 141, 142 and 154 have not been run again**: memory. Beside them, one guard was redundant ("the same job" refuses a run that names itself) and is gone, and three mutants that only SQL can tell moved to the database list.
- The reports' probes: before, 88 passed, so every defect was reproduced. After, over the committed rows: 25 of 62 fail: 20 at the repaired behaviour, and 5 (two of the full history, one of an aborted transaction, two of the review) because they reach for something that the code or the stand-in no longer has, so they say nothing. The rest print, or state facts that stay.
- **Hosted CI 53049790802 on 7903e34f, the first run of this ticket on a database: 17,379 passed, 3 skipped, 8 failed.** *It showed*: the whole lifecycle file of the first run, the race of two workers over one step, the refused half-written run, the stored holds, the impact at a
  plan's base, and the landed database cases of the three changed readers. *It did not show*: the pages of a scope, the tenant settings, a reader's control and epoch, more open repairs than can be read, the three damage cases and the changes of a run.
  Those 8 stopped at their first line: the fixture handed over an idle connection, and the writer rightly refused it (`transaction_required`). It is a fault of the test setup. The fixture now opens the transaction. The run stopped at that suite,
  so the checker tests, Chromium and the validator did not run either.
- The 8 were read again as if new. One had a second fault that the first hid: it made a run ready with the change that the journey had already accepted, under a plan of a policy cause. It is now `test_a_change_that_the_journey_accepted_is_no_repairs`.
- **PostgreSQL, this round's code: not run.** One guarded try each for the committed-state file and the four files that run twice was refused (exit 75: 28% free, 35 needed). Every new statement was read against the DDL. D-RES04B-8 stays open.
- Time added offline: about 10 s (F-061). On PostgreSQL the 3 new files and the lifecycle file share one installation; not measured.
- Validator: clean in both modes (range from cc81de38).
- ci: pending (coordinator records at push)

Deviations: none from the decisions. Three things could not be done as a repair would want them, and are rows: D-RES04B-10, -11 and -12. DEFERRALS and LEDGER were read in part, as in the first run.

## Repair round 2 (2027-01-01T01:05:06Z; ADR-306)

Branch `res04b-fix2` from b91af0a4, same worker. Input: the re-review (3 major, 4 minor, nits) and the coordinator's decisions. All are answered in ADR-306.

Corrections of what stands above: "until the nine domains answer" was not the whole truth of why no repair ends (a run could take a receipt under a plan that never lets it end), and D-RES04B-11 was not the only dead end.

| Concern | Tests | Ran |
|---|---|---|
| Roots and base of a new plan and of an heir, the end after each; who requested | `test_repair_handover.py` | in memory; not on PostgreSQL |
| No receipt without an end; the group's own nodes; order of locks; withdrawn receipts; stray receipt; policy epoch | `test_repair_completion.py` | in memory; not on PostgreSQL |
| A clear node that the graph did not read | `test_release_holds.py` | yes |
| The rows of a group against the DDL and the real graph, under an unversioned root | `test_open_repairs_pg.py` | **no** |

Evidence:

- ruff check and format, strict mypy (720 files), the review checker: clean. `make lint` as a whole was not run (no npm).
- Offline: own suite, kept runs, the causal lineage with its routes, and architecture: 1,040 passed.
- Removal mutants of what changed, and number 90 of the last round: 23 of 23 killed (51, 52, 82, 90, 94, 101, 122, 161 and 166 to 180). Two more need a database.
- **PostgreSQL: not run.** One guarded try each for `test_open_repairs_pg.py` and `test_repair_completion.py`, both refused (exit 75: 25% free, 35 needed).
- Validator: clean in both modes (range from cc81de38).
- ci: pending (coordinator records at push)

Deviations: two small things beyond the letter of the list, both part of judging an older base and the accepted change: `GraphImpacts.complete` refuses a clear node that was not read at the base, and a run that named a change is planned again only with a complete impact.

## Repair round 3 (2027-01-01T01:28:18Z; ADR-307)

Branch `res04b-fix3` from 9eaa3ffe, same worker. Input: the short re-check (1 major, 3 minor, nits) and the coordinator's decisions. All are answered in ADR-307.

Correction of what stands above: ADR-306 said that a root named by mistake is repaired with the rest. Of an assertion or support that nobody ever accepted that was false, and the repair could never end.

| Concern | Tests | Ran |
|---|---|---|
| A root left out, by a new plan and by an heir, over the real graph: ten cases; a mistaken root to the end of its repair | `test_replaced_plans.py` | in memory |
| What the graph can tell of a name; a root that cannot be a node; what is let go; the base of a whole scope; the scopes of the guard | `test_replaced_plans.py` | in memory |
| The owner's answer on a root | `test_replaced_plans.py` | in memory; **not on PostgreSQL** |

Evidence:

- ruff check and format, strict mypy (720 files), the review checker: clean. `make lint` as a whole was not run (no npm).
- Offline, final code: own suite, kept runs, the causal lineage with its routes, and architecture: 1,089 passed.
- Removal mutants of what changed: 23 of 23 killed (80, 167 to 169, 171, 172, 179 and the new 181 to 196).
- **PostgreSQL: not run.** One guarded try was refused (exit 75: 20% free, 35 needed). No statement changed; `take_scopes` gets one more scope.
- Validator: clean in both modes (range from cc81de38).
- ci: pending (coordinator records at push)

Deviations: none.

## 2027-01-01T01:50:54Z — coordinator: two small points of the re-check of round 3

- The re-checker found round 3 READY WITH MINORS: one minor (R5) and one nit, both fixed by the coordinator on the ticket branch, with ADR-307 corrected before its first push.
- R5: `GraphImpacts.never_accepted` gives no answer while a consumer domain is silent or the index left a kind out, because something there may rest on the name. Test: a copy in `exports` rests on the mistaken name, by a new plan and by an heir.
- Nit: a new plan that calls nothing clear lets nothing go, so it needs no proof for a closed domain that it no longer lists.
- Each old line was put back once: 4 and 1 cases fail. The repair suite: 280 passed offline. Before these two lines, the affected offline suites on the merge of round 3 passed: 1,709, 996 and 2,048.
- Not run on PostgreSQL.

## 2027-01-01T02:09:20Z — coordinator: hosted CI of repair round 2

- Hosted CI 53067854220 on 9eaa3ffe: 17,577 passed, 3 skipped, 1 failed. `test_every_open_repair_holds_until_it_is_over` registered another job in the shared accepted state, whose root budget had passed its wall time by then (`budget_exhausted`): a fault of the test.
- That leg now runs in `test_stored_holds.py` over a fresh state, in memory and on PostgreSQL; the rest keeps its place as `test_every_open_repair_holds_from_its_request`. The limits document of a root cannot be renewed: `j1_contract.document` refuses every update.
- Every other database case of this ticket passed, those of rounds 1 and 2 among them. CI stopped before the checker, Chromium and the validator.
- Not run on PostgreSQL: round 3 and the moved leg (a guarded try was refused, exit 75), until CI on the head with these records.
