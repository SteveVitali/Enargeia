PR-Identity: RES04B

# RES04B: one durable run for each repair, what it owes, and what it holds back while it is open

Adds `engine.repair_runs`, the only writer of `repair_run`, `repair_transition`, `repair_action` and `repair_outbox`:

- **The lifecycle.** The design's own table of state pairs as data. Each step is a sealed transition, written with the run in one transaction, after the kernel's authority check and a compare-and-set of the revision.
- **What is owed.** Twelve layers of actions. Only the owner of a layer settles one, and a failed erasure stays owed with its evidence.
- **The end.** One real receipt: an accepted group with every outbox done, a control receipt, or a comparison. A control-only repair has no semantic commit.
- **Another plan or another run** takes over everything that was owed and held.
- **Release holds.** Accepted questions, accepted lineage and kept normalization runs withhold whatever an open repair holds.

It is a library. There is no route, worker, grant or migration, and nothing constructs it in the shipped runtime.

**Its SQL has worked on PostgreSQL in hosted CI only**: hosted CI 53067854220 on 9eaa3ffe (repair round 2): 17,577 passed, 3 skipped and 1 failed, the 1 a time fault of a test. Every guarded local run was refused for lack of memory. Round 3 changed no statement; CI on this head runs its cases on a database for the first time.

## What to review

- `engine/repair_runs/writer.py`: the order of checks, replays, cancellation and completion.
- `engine/repair_runs/rows.py`: every statement, read against the DDL only.
- `engine/repair_runs/transitions.py`: which pairs are the design's and which are ours (`reading`).
- `engine/repair_runs/holds.py` and `engine/normalization/current_use.py`: what is withheld, and that no reader can be built without naming who answers.
- `engine/repair_runs/adapters.py`: the seams to F6 and to the dependency graph.
- ADR-301 to ADR-304, with tables of every member, and ADR-305 to ADR-307, which correct them.

## Points worth a second look

- **The repair tables and `j1_contract.job` have no row security.** The statements alone keep tenants apart (D-RES04B-3).
- **No real repair can be completed today.** No consumer domain answers for the impact, no layer has an F6 adapter, and nobody makes a control or comparison receipt (D-RES04A-3, D-OPS03-3, D-RES04B-4).
- **An open repair withholds whatever its plan does not call clear** from the three readers: everything, where the plan clears nothing.
- **The commit receipt routes and F6 `release` do not ask the holds** (D-RES04B-1).
- **A repair that has its receipt and whose job was cancelled stays held and cannot move** (D-RES04B-5, the operator decides).
- **The corrective reserve has no adopted number anywhere**, so none is enforced (D-RES04B-6, the operator decides).
- **RES04C must call `require_acceptable`** in its accepting transaction (D-RES04B-9).

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: met-engineered(D-RES04B-8). AC3: this ticket has no operation. AC4 staging: owed (D-RES04B-2, D-RES04B-8). AC5: met.
- Requirements stamped at the engineered and fixture layers, for the clauses of ADR-304 §7 only: REQ-TIME-0003, REQ-P2-ELE-0005, REQ-P2-ADMIN-0014. The rest is D-RES04B-7.

## Evidence

- ruff, format, strict mypy and the review checker: clean. `make lint` as a whole was not run here (no npm).
- Offline, by the shared runner: 1,815, 801 and 501 passed in three runs that overlap in this ticket's own suite and the disabled-kernel test.
- Removal mutants without a database: 57 of 57 killed.
- **PostgreSQL: not run.** `test_repair_lifecycle_pg.py` and `test_open_repairs_pg.py` wait, with the landed database cases of the three changed readers. The lifecycle cases passed over a scratch in-memory stand-in for the SQL, which
  proves the writer's rules and nothing about SQL, locks or constraints. Over it, 33 of the 40 mutants of the writer and the SQL were killed; the other 7 need a database.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES04B-1 to -9. Closed none. D-DATA02A-7 is PARTIAL. Notes on 18 other rows.

## Repair round 1 (ADR-305)

Answers the independent review and the audit. Where this differs from the text above, this is right.

- **A repair ends only with its impact read again at the last commits**, control-only ones too. What the plan does not hold stops it (`impact_grew`). No repair of any kind can be completed today.
- **An accepted change belongs to one run**: it cannot have been accepted before, named by another run or recorded by one.
- **An open repair withholds what its plan does not call clear.** That is every accepted record only if its impact is unproven or its containment is whole. `closed_domains` blocks nothing in a reader yet.
- **More paths do not ask the holds**: the native handle read, the native batch inspection, and the act and replay of a normalization (D-RES04B-1).
- **Rows that disagree are no answer**: the state of a run with its body, its plan with its reference, its receipt with its columns, its actions with its plan.
- **What became of an effect** is appended to `operation_effect_outcome`.
- **Work that swallowed a database error** is no longer told as done.

Worth a second look: `rows.hold_scopes` (a completion makes the acceptances of its tenant wait), `StoredHolds` (it digests each open plan in every pass), and the three new rows. D-RES04B-10: how a restored permission ends. D-RES04B-11: a decided run whose
impact grew has no way on. D-RES04B-12: F6 never settles an action without targets. **The operator is asked about D-RES04B-5**, with both readings of the guard and a recommendation.

Evidence: own suite and kept runs 285 passed; every suite that the brief names 5,074 passed and 2 failed in one run; both failures were one import of an internal module, fixed (`DependencyGraph.impact_now`), and the suites it touches passed again (690 and 587); removal mutants 130 of 166 offline ones killed, three of them only after tests were added; 33 never ran and 3 survivors got tests but were not run again (host memory), 10 wait for a database. **PostgreSQL**: hosted CI 53049790802 on the first run's head passed the lifecycle, the race and the holds, and failed 8 cases by one fault of a test fixture, now fixed. This round's code has not run on a database. Validator: clean in both modes (range from cc81de38).

## Repair round 2 (ADR-306)

Answers the re-review. Where this differs from the text above, this is right.

- **A new plan and an heir name every root** of the plan before them and have no older base. Before, a root could be left out, and what rested on it was let go without being looked at.
- **No receipt for a run that could not end.** `ready → propagating` asks of the impact what the end asks. Every plan of today says that its impact is not complete, so no repair gets a receipt today.
- **A repair's own accepted change is no growth**, read from the rows of its recorded group.
- "Another job" compares the jobs that requested the runs.
- `require_acceptable` takes the `owning_scopes` of the change first, so that it and a completion lock in one order.

Evidence: own suite, kept runs, causal lineage and architecture 1,040 passed offline; 23 of 23 removal mutants of what changed killed. **This round's code has not run on PostgreSQL**: two guarded tries were refused for host memory. Look first at `rows.group_nodes` and its case in `test_open_repairs_pg.py`.

## Repair round 3 (ADR-307)

Answers the re-check. Where this differs from the text above, this is right.

- **A root that nothing ever had the name of can be left out** by a new plan or an heir, if the impact's owner shows it over one reading of the graph in which everything was read and every consumer domain answered (none does today). Before, a mistyped root held back its tenant for ever. Any other root stays, and the refusal does not say why. A root that cannot be a node is refused at the request.
- **A new plan that holds less is also asked what is reached now.** Bases are compared by the plans, because the record of a whole scope may have none.
- **`require_acceptable`** takes the acting scope too, and refuses one text in place of a collection.

Evidence: own suite, kept runs, causal lineage and architecture 1,089 passed offline; 23 of 23 removal mutants of what changed killed. **This round's code has not run on PostgreSQL**: one guarded try was refused for host memory. Look first at `GraphImpacts.never_accepted`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
