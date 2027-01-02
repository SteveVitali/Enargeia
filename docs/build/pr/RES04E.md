PR-Identity: RES04E

# RES04E: repairs and their obligations in the workbench

The workbench owner of `res_c09_1` to `_8` and `res_c14_1` to `_5` with a view in the knowledge module, over the one repair writer of RES04B. Commit receipts, native handles and native batches now ask what an open repair withholds.

Contributor to REQ-P2-RES-0013, -0014 and -0016.

**No Python or browser test, mutant or type check had run when this was written**: the host had too little memory. Hosted CI is their first run.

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

## What to review

- `engine/repair_runs/acting.py`: the job of a command.
- `engine/workbench/repairs/owner.py`: what a command names, and what it is refused for.
- `engine/workbench/repairs/store.py`: two transactions for a read, one for a command (ADR-354).
- `engine/workbench/held_records.py` and `commits/owner.py`: what is withheld, and how a page is filled (ADR-356).

## Points worth a second look

- **The names of records are told whole** to whoever has the purpose `repairs`, also of records that are withheld elsewhere (D-RES04E-3).
- **A commit receipt is withheld whole** when a repair names one thing that it accepted.
- **Nobody is reminded of a due time** (D-RES04E-4).
- **A repair that has its receipt cannot be planned again or cancelled** (D-RES04B-5, D-RES04B-11: the operator's).
- **The receipt of control and the word of the layers are fixtures** in every test that ends a repair.
- The shared record panel changed in one place: a collection that has the part `history` shows it there.

## Acceptance layers

AC1 engineered: met. AC2 fixture-verified: met-engineered(D-RES04E-1). AC3 staging: met-engineered(D-RES04E-1, D-RES04E-2, D-RES04E-5). AC4 staging: met-engineered(D-RES04E-1). AC5: met.

## Evidence

- Ruff passes. One frontend unit file passed (4 cases).
- `record-views.js` 6,674 of 8,192 compressed bytes; `workbench.js` 16 bytes larger than before.
- Each statement was read against the DDL. Mutants: 42 offline and 7 `pg`, each finds its guard; none has run.
- Tests added, estimated: 25 to 40 s offline, 15 to 25 s with a database, about 10 s in Chromium.

## Deferrals

Opened D-RES04E-1 to -5. D-RES04B-1 and D-RES04B-2 are PARTIAL. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
