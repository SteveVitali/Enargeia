PR-Identity: RES02A

# RES02A: candidate pairs, and a true account of what was not searched

A new library, `engine.resolution_candidates`, with its workbench owner for `res_c02_1`, `_2`, `_3` and `_5` and a view in the knowledge module. A task freezes a population, a blocking policy and an index generation. Each declared pass is searched in partitions. The answer has every pair once, with all that gave it, and a row for every partition, searched or not.

Requirements: REQ-P2-RES-0003 (its candidate part; the independent recall is the evaluation owners').

**Hosted CI ran the first head only**: 49 Python and 3 browser tests of this PR failed, for three causes. One was a fault of the library: a duplicate SQL alias, so no search had ever worked on a database. All are corrected, and the code since then had not run anywhere when this was written. None of the mutants has run.

**In a real installation it finds nothing yet, and says why.** Nobody writes an entity (RES03, 173), and nobody says that a resolution policy is active (RES02B, 171), so every task is refused. Nothing is connected in the shipped runtime: each route is a typed 503. No grant and no migration.

## What "complete" means (repair round 1, ADR-350)

An independent review and an adversarial audit found that a search could be called complete when it was not. Now it is complete only if every eligible entity was looked at by every pass that has to look at it, and nothing is unknown:

- a side without anybody is `blocked` and named;
- a value that the index does not hold leaves every partition of its pass open; a missing index row stops the search until it is repaired;
- an entity without a key in any pass is an `overflow`;
- a used-up limit of the task is `deferred_budget` if pairs were found;
- how many entities and pairs there were is told with every run;
- a run that broke off is never told as complete, and the last transaction asks all that the others ask.

## Which passes run

| family | |
|---|---|
| scoped identifier | runs |
| native cross-reference, to one same record | runs |
| normalized name, address and time, lexical or embedding, spatial | `unavailable`, each with its reason; a search under a policy with one of them is never complete |

## What to review

- `passes.py`, `accounting.py`: keys, whole keys or none, the numbers, check 3 and the words of an outcome (ADR-345, ADR-350).
- `runs.py`: what is frozen, and what a task is refused for (ADR-343, ADR-344).
- `attempts.py`: one transaction for each partition, and what stops a run (ADR-346).
- `inputs.py`: the statements, and who says whether a record may be used.
- `engine/workbench/resolution_candidates/`: what is told, and what is not (ADR-347, ADR-348).

## Points worth a second look

- **A run is withheld whole** when one input of its population may not be used any more.
- **The time limit of a task is for each attempt**, and the kernel's root counts an attempt and no pairs (D-RES02A-5).
- **One document bounds a run**: some hundred to a few thousand pairs, not the 100,000 of D202 (D-RES02A-7).
- **The numbers of pairs not searched are exact for keys**: a pair that two keys share is in both.
- **A generation that is replaced ends a task**: a new one is needed. A repaired row does not.
- **A number without a qualifier that its pass takes keeps that pass open**, also where another pass compares the entity (ADR-352).
- **Two entities with a key in different passes only are compared by none**, and the run is complete for the declared passes. Each row `no-key` tells how many had none (D-RES02A-4 (8)).
- **One entity without any key keeps a search open.** The operator is asked whether the design means that (D-RES02A-4 (8)).
- **A freeze reads the tenant's accepted assertions themselves**, because the index could lack one, and no index serves that read (D-RES01C-3). More than 5,000 are refused (D-RES02A-10).

## Acceptance layers

AC1 engineered: met. AC2 fixture-verified: met-engineered(D-RES02A-9). AC3 staging: met-engineered(D-RES02A-2, D-RES02A-9). AC4 staging: met-engineered(D-RES02A-9). AC5: met.

## Evidence

- **`make lint` has run in hosted CI only**, and stopped at one Ruff line each time; both are corrected. What the steps after it say was not known when this was written. `make lint` is now twelve targets and CI reports every one that fails (ADR-351).
- The assets were within their limits in the hosted build of the first head. No frontend source has changed since.
- Every statement was read against the DDL with its CHECKs and foreign keys.
- Mutants: 134 offline and 50 `pg`, each finds its guard; none has run.
- Validator (CI-pinned) against 65523f1c: 0 violations in tree mode and in range mode.
- **Nothing has run on the changes of repair round 2** (ADR-352): no test, lint or type check. Hosted CI is their first run.
- Tests added, estimated: about 35 s offline, 45 to 75 s with a database, 10 to 15 s in Chromium.

## Deferrals

Opened D-RES02A-1 to -11. D-RES01C-4 is routed to RES03 (173). Notes on D-RES01C-3 and -7, D-DATA03A-1 and -3, D-DATA02D-4, D-DATA06A-1 and -9, D-DATA02E-2, D-DATA03B-1, -4 and -9, D-RES04A-3, D-RES04B-1, D-DATA02A-4, D-OPS03-10 and D-ADMIN01A2-2. None closed. For the operator: D-RES02A-4 and D-RES02A-5.

## Hosted CI (replaces what the evidence above calls not run)

- **Hosted CI 53280173201 on 5a1d25cd (repair rounds 1 and 2) passed every test of this ticket and failed on one older test by chance: 19,353 passed, 3 skipped and 1 failed in Python and PostgreSQL, checker 356, Chromium 217, lint whole, validator clean in both modes; the one failure is DATA03A's index disclosure test, which searched the answer for the digits 5001 and met them in a random operation ID; it looks for the number alone now.**
- Before it: 53271244288 on 350c9684, the first run ever, failed (49 Python and 3 browser tests of this ticket, and one Ruff line); 53275687688 on be369f79 passed every test (19,346 passed and 3 skipped, Chromium 217) and failed on one Ruff line; 53279545137 on fcf364e8 gave the first whole lint report (two types and one line of format) and was replaced by the correction.
- Not run anywhere, because the host refuses local runs for lack of memory: the 134 offline and 50 `pg` removal mutants, and the probes of the reviewer and the auditor.
- CI on the closing head is a condition of leaving draft.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
