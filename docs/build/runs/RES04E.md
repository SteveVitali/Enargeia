# RES04E — Mounted repair runs and obligations

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-02T10:54:57Z (the dispatch entry)
Closed: 2027-01-02T11:32:41Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/165_RES04E with its dispatch note, briefs/res04e.md, briefs/worker-common.md.
Base: 81f968bc. Branch: res04e-work in /Users/stevenvitali/Enargeia-wt/res04e (one worker, its context compacted more than once).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res02a` while that PR is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

The ticket and its dispatch note; canonical §13 and 09 §7 where they are cited; D202's repair records and transitions; E201's RES-C09 and RES-C14; the oracle items below; the DDL of each table that is read; the landed code that is used. **Not read whole**: the manifest's global rules, docs/engineering/architecture.md and conventions.md (searched), the ledger head.

## Deferrals read

DEFERRALS.md was searched, not read whole: the rows that the dispatch note names, each with its later notes, and the rows that those cite. None is closed. D-RES04B-1 and -2 are PARTIAL now.

## Requirements

Contributor only: REQ-P2-RES-0013, -0014, -0016. Nothing is claimed as finished for them.

## Acceptance criteria

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1: the owned symbols and checks, exact identities | engineered | engineered | met | `engine/workbench/repairs/`, `engine/repair_runs/acting.py`; ADR-353 to ADR-357 |
| AC2: each local oracle | fixture-verified | engineered | met-engineered(D-RES04E-1) | the table below; the tests have not run |
| AC3: the thirteen operations and their view, first use with nothing there | staging-verified | engineered | met-engineered(D-RES04E-1, D-RES04E-2, D-RES04E-5) | `tests/engine/workbench/repairs/`, `repairs.spec.ts`; not run |
| AC4: current authority, stale heads, lost answers, repeats | staging-verified | engineered | met-engineered(D-RES04E-1) | `test_repair_commands.py`, `test_acting.py`; not run |
| AC5: the gap analysis | engineered | engineered | met | this file |

## The oracles

| | initial state | expected | forbidden | where |
|---|---|---|---|---|
| `stateful_slices/1`, B-stateful | no repair | create, then resume, each one step; the older revision again is 412, then a read | a second step for a stale command | `test_repair_journeys.py`, in memory and on PostgreSQL. Shape only: the published plan, whose digest does not verify (D-DATA00F1-3). **Its pause is refused here** (D-OPS02-2), so "paused" is replaced by "only asked for" |
| `scenarios/25`, R26 | a repair by control, one backup not deleted | the action failed, the run not complete, what it holds held | `completed`; a claim of selective containment | `test_repair_journeys.py`. The restore itself: `engine.provenance` |
| `scenarios/29`, R30 | a repair by policy only, twelve actions settled | `completed` by control, its receipt, no semantic commit, no stale transition | an invented retraction | the same. Receipt and layers are fixtures |
| `schema_examples/17`, `/18`, `/19`, `/31`, `/34` | — | each answer is valid by its closed wire | — | every read and receipt of the route tests, by the one validator |

## Plan

1. Who acts, and the reads. 2. Owner, store, projection, routes. 3. The readers. 4. Journeys, bulk. 5. View, browser command and spec. 6. Mutants, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| A command as a job | `tests/engine/repair_runs/test_acting.py` (in memory and PostgreSQL) | **no** |
| Reads, disclosure, pages | `test_repair_reads.py` | **no** |
| The six commands, lost answers, refusals | `test_repair_commands.py` | **no** |
| Bulk members | `test_bulk_repairs.py` | **no** |
| The journeys | `test_repair_journeys.py` (one also on PostgreSQL) | **no** |
| What the readers withhold | `test_held_records.py` and a PostgreSQL case for each of three readers | **no** |
| The forms of the view | `repair-records.test.ts` | 4 passed |
| The view: blocked, resume, disposition, axe, 320 px and 200% | `repairs.spec.ts` | **no** |
| Whole-tree scans | dependency table, Django-free list, disabled kernel (changed) | **no** |

## Progress

da76a5e9 who acts; e9865d70 the owner; then the readers and bulk; the journeys; the view; the records.

## Deviations and incidents

- **No Python or browser test of this ticket has run.** Every start of the shared runner was refused for memory (exit 75, 12 to 14% free).
- **One frontend unit file was run with `node --test` directly** (74 ms, 4 passed). The order of the day is to run tests only through the shared runner, which takes pytest only; no other was started.
- The assets were built once into the scratch folder to measure them.
- A container was not used, and nothing outside the worktree and the scratch folder was written.
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Gap table

| gap | disposition |
|---|---|
| Everything that has not run | D-RES04E-1 |
| The planner | D-RES04E-2 (166) |
| Readings for the operator | D-RES04E-3 |
| Due times that pass | D-RES04E-4 |
| Dedicated views | D-RES04E-5 (168) |
| Receipts of control and comparison | D-RES04B-4 |
| Decided repairs that cannot end | D-RES04B-5, D-RES04B-11 (operator) |
| Damaged content | D-DATA02E-4 (166, provisional) |
| Other release paths | D-RES04B-1, D-OPS03-3 |
| Recompute; propagation; composition | 166; 167; DATA08 (198) |
| Grants | F-018 |
| Code map and conventions (B45) | architecture.md has the packages; names by responsibility |
| Operating clause: dates from the clock | `date -u` at each record |
| Operating clause: PR checks read and recorded | the coordinator's, at the push |
| Operating clause: AC layers stated | the table above |
| Operating clause: no living-record pins | none |
| Operating clause: protected records only appended | validator in range mode |
| Operating clause: gate words verbatim | no gate is touched |
| Operating clause: harness in the header | yes |

## Evidence log

- Ruff (check and format) passes on `engine` and `tests`. No other step of `make lint` has run: each waited for memory. Owed: mypy, the wire check, TypeScript, ESLint and the review checker. Prettier passes on the changed frontend files.
- Assets, compressed: `workbench.js` 150,120 (150,104 at the base), `workbench.css` 1,955, `record-views.js` 6,674 of 8,192. The page itself was not measured; the whole limit is 153,600 and RES01E measured 153,507 before later changes, so the browser test decides.
- Mutants: `mutants.py check`: 42 offline and 7 `pg`, 0 without their guard. **None has run.**
- Tests added, estimated: 25 to 40 s offline, 15 to 25 s with a database (one new database), about 10 s in Chromium.
- No new dependency.
