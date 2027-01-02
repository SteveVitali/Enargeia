PR-Identity: RES04E

# RES04E: repairs and their obligations in the workbench

The workbench owner of `res_c09_1` to `_8` and `res_c14_1` to `_5` with a view in the knowledge module, over the one repair writer of RES04B. Commit receipts, native handles and native batches now ask what an open repair withholds.

Contributor to REQ-P2-RES-0013, -0014 and -0016.

**No test, mutant or browser case has run on the host**, which has too little memory. Hosted CI ran on the first head, 900080a2: 34 Python and 7 browser cases failed, and each cause is in `docs/build/runs/RES04E.md` ("Repair round 1"). The corrected head has its first run here.

**In a real installation nobody can ask for a first repair yet**: nothing makes a repair plan before RES04C (166). Nothing is connected in the shipped runtime: each route is a typed 503. No grant and no migration.

## The question that decided the design (ADR-353)

Each step of a repair needs a job at a live fence, and an HTTP command has none. A command now gets one of its own: a child of the named budget root, registered, claimed, used and finished in the one transaction that takes the step. So "succeeded" is true when it is said, a refused step leaves nothing, and the same command after a lost answer finds its job and takes no second step.

## What each command does (ADR-355)

| command | |
|---|---|
| request | one plan under one root is one repair |
| pause | **refused**: no transition of a repair is a pause (D-OPS02-2) |
| resume | takes up what was interrupted, or only asked for, behind a barrier |
| cancel | needs that nothing is owed, or a named repair that owes all of it |
| replan | needs the planner; the old plan is said to be stale first |
| disposition | assigned, waiting, escalated, failed; completed only if the layer's own owner says so |

## What repair round 1 changed (ADR-358, ADR-359)

- A command that is sent again is told its own result, also after its root ended.
- An obligation is reachable from every list; a plan that nobody could open is refused; a repair that is too large still says its state.
- A repair that was worked on can be handed over, also from a root that is over. A refusal names what is missing.
- Each refusal has words that say what to do, and nothing is shown as available that is always refused.
- A planner that breaks its word is 503, one damaged repair hides no other, and a person cannot open more repairs than can be read.
- The commit list always goes on. A handle that names a withheld observation or batch is withheld too.
- The component of the record views is loaded on demand: the page is about 1,530 bytes under its limit.

## What repair round 2 changed (ADR-360)

- **The limits on the number of open repairs and on the size of a plan refuse people only.** A worker's repair is always recorded. Above 32 open ones everything of the tenant is withheld, as before this ticket.
- A disposition that is sent again after its due time is told its own result.
- An action that is beyond the bounds of evidence already is worked on as before.
- The places of the commit list are per caller. Several server processes would need one store for them (D-ADMIN01B-2).

## What to review

- `engine/repair_runs/acting.py`: the job of a command, and the limits for people.
- `engine/workbench/repairs/owner.py`: what a command names, and what it is refused for.
- `engine/workbench/repairs/store.py`: two transactions for a read, one for a command (ADR-354).
- `engine/workbench/held_records.py` and `commits/owner.py`: what is withheld, and how a page is filled (ADR-356).

## Points worth a second look

- **The names of records are told whole** to whoever has the purpose `repairs`, also of records that are withheld elsewhere (D-RES04E-3).
- **A commit receipt is withheld whole** when a repair names one thing that it accepted.
- **A commit list page that ends early tells that something is withheld** (ADR-358 §9).
- **After its root was used up, a command that is sent again is told 429** (D-RES04E-7).
- **Nobody is reminded of a due time** (D-RES04E-4).
- **A repair that has its receipt cannot be planned again or cancelled** (D-RES04B-5, D-RES04B-11: the operator's).
- **The receipt of control and the word of the layers are fixtures** in every test that ends a repair.
- The shared record panel shows `history` where a collection has that part, and is an asset of its own.

## Acceptance layers

AC1 engineered: met. AC2 fixture-verified: met-engineered(D-RES04E-1). AC3 staging: met-engineered(D-RES04E-1, D-RES04E-2, D-RES04E-5). AC4 staging: met-engineered(D-RES04E-1). AC5: met.

## Evidence

- Ruff passes. One frontend unit file passed (4 cases).
- Compressed: `workbench.js` 148,574 (150,104 before this ticket), `record-views.js` 6,737 of 8,192, `record-panel.js` 2,293 of 4,096.
- Each statement was read against the DDL. Mutants: 98 offline and 9 `pg`, each finds its guard; none has run.
- Tests added, estimated: 25 to 40 s offline, 15 to 25 s with a database, about 10 s in Chromium.

## Deferrals

Opened D-RES04E-1 to -7. D-RES04B-1 and D-RES04B-2 are PARTIAL. None closed.

## Hosted CI (replaces what the evidence above calls not run)

- **Hosted CI 53311593818 passed on 7da1e5e3 (repair rounds 1 and 2): 19,586 Python cases passed and 3 skipped, Chromium 228, lint, the checker and the validator.**
- Before it: 53291755049 on 900080a2, the first run ever, failed (34 Python and 7 browser tests, mypy); 53297451736 on 56f9d6c5 failed (13 Python tests and 1 browser test, one type in a double); 53302266972 on 2d44bd75 failed in nine Python cases by one fault of a double in memory; 53307202323 on a66ba517 failed in one case of DATA03A, a race of landed code that this ticket corrects (F-063).
- Not run anywhere, because the host refuses local runs for lack of memory: the 98 offline and 9 `pg` removal mutants, and the probes of the reviewer and the auditor.
- CI on the closing head is a condition of leaving draft.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
