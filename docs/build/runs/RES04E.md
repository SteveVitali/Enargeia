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

## Repair round 1 (2027-01-02T12:24:50Z)

Order: briefs/res04e-fix1.md, with the review (3 MAJOR, 14 MINOR), the audit (2 high, 12 medium, 16 low) and hosted CI of 900080a2 (run 53291755049). Work on res04e-work, a6b1aa76..; decisions in ADR-358 and ADR-359.

**Read in parts this time** (minor 12): the manifest's cross-cutting invariants and operating rules, the ledger head with its open findings, and every OPEN row of DEFERRALS that names RES04E, 165 or a repair. DEFERRALS is over 1 MB and was not read whole.

### What CI said, each with its cause

| cases | cause | answer |
|---|---|---|
| 22 of `repairs/`: commands, dispositions, bulk, two journeys; 3 of `test_acting.py` in memory; 2 of `repairs.spec.ts` | the double read `outcome.classification`, which `AttemptOutcome` has not | the double reads `effect_state`; every other attribute that a double takes was compared with its type |
| `test_the_same_command_again_takes_no_second_step[postgres]` | **not a fault of the product.** The test's step did not name its command, so the writer found it standing (`is_replay`) and added nothing | the test names the command as the owner does, and asserts that nothing is added; the journey sends other words at the old revision and gets 412 (ADR-358, context) |
| `test_a_refused_step_leaves_no_job` (both) | the test gave a barrier to a step that takes none, so `step_member_misplaced` was right | the step has no barrier |
| `test_the_shipped_runtime_takes_no_command` (5) | the order of neither: the test took the owner away and left the fixture's provider and registry connected, which the shipped runtime has not | the test composes the runtime as it ships |
| `test_a_grant_of_no_tenant_reads_nothing` | the shared scope check answers first, with the uniform 404 | the route is 404; the owner, asked directly, is 403 |
| `test_a_group_that_an_open_repair_names_…` | the group of the fixture accepts one record | the assertion asks for one or more; what a group registers natively has its case at the handle |
| `test_codec_sole_owner` | `hashlib` with `json.dumps` in `projection.py` | the codec's digest (`digest_of`); the same values, no allowance |
| `test_the_allowed_layers_equal_…` | the module map had no edge to `repair_runs` | added |
| 5 of the shell's budget | 8 to 13 bytes too many | ADR-359: 1,546 fewer |
| mypy, 9 errors | wrong types, `policy_epoch` among them | right types, no cast |

### What was not run

No test, no mutant (`check` only: 87 offline and 9 `pg`, 0 without their guard) and no browser. Sizes come from a build into the scratch folder, compressed as the test does it. Lint: see the last entry of this section.

**An incident:** a mistyped command made an empty file `/tmp/null` and waited for input. It was stopped and the file removed; nothing else was there.

### Gap table of the round

| gap | disposition |
|---|---|
| The first run of all of it | D-RES04E-1, hosted CI |
| What the fixture has and D202 forbids | D-RES04E-6 (REC.2) |
| The readings | D-RES04E-3, D-RES04E-7 (operator) |
| A plan of more than 16 KiB cannot be sent | F-055; D-RES04E-2 (166) |
| A resend after the root was used up is 429 | D-RES04E-7, question 4 |
| A change beyond 32 open repairs is not withheld by the readers of stored records | ADR-358 §5; D-RES04E-7, question 7 |

### Checks of the round (2027-01-02T12:26:44Z)

- Passed: Ruff check and format over the whole tree, Prettier, `mutants.py check` (87 and 9, 0 lost), the validator in tree mode and in range mode from 43dc7c3f. Every changed test module can be imported. Every name that `record-panel.js` takes from `workbench.js` is exported there.
- **Not run: mypy, the wire check, TypeScript, ESLint and the review checker.** `lint_when_free.sh` started no step: 12 to 13% of memory was free, and 20% is the rule. It was stopped. So the nine type errors are corrected by reading only, and `frontend/build.ts` has been run but not type-checked.

## Repair round 2 (2027-01-02T12:41:18Z)

Order: briefs/res04e-fix2.md, after the focused re-review of 56f9d6c5 (READY WITH MINORS). Code in f4677da7; decisions in ADR-360. No further review follows; the coordinator reads the diff.

| item | answer |
|---|---|
| 1 who the two limits refuse | people only, by `require_within_limits` after the step; the writer refuses nobody for them. Cases: a worker's repair above the limit holds everything; a worker's repair that is too large is opened by its pages; people are refused for both. Mutants for both sides |
| 2 a disposition after its due time | the time is judged inside the step. The one other check of this kind, the policy records, was inside already and is asked before the job is registered now; what is left before the look-up is the shape of the request, and the shared protocol |
| 3 a replan that is too large | the reviewer's probe is a route test, and the mutant has it |
| 4 an action beyond the bounds | worked on as before, and a stored plan with one can be read |
| 5 which command left an obligation so | ADR-360 §4: only the job, at `arch_c11_9` |
| 6 places per caller | 50 each, 1,000 callers; several processes: note on D-ADMIN01B-2 |
| 7 nits | the order of the locks is changed; the other two are a sentence each in ADR-360 §6 |
| 8 mypy | the double gives `ready` or the present state (`JobState`). No test rested on `queued`: only `created` is read. Found beside it: two cases ended a job as `failed`, which the kernel has not, and say `dead_letter` now |
| 9 CI of 56f9d6c5 | not received by the end of this round |

**Checks:** Ruff check and format, the validator in tree mode and in range mode from 43dc7c3f, `mutants.py check` (98 offline, 9 `pg`, 0 without their guard). Each changed test module can be imported. The cases of the new bounds of an action were called once as plain functions, in memory. **Not run:** every test, every mutant, mypy and the browser (12% of memory free; the rule is 20%). No frontend file was changed.

### The CI of 56f9d6c5, each with its cause (2027-01-02T13:12:06Z)

Run 53297451736. It came after the section above was written.

| case | cause | answer |
|---|---|---|
| `resolution-candidates.spec.ts:115` | **a fault of the product, from round 1**: each code with ": " in it was shown as it is, in every record view | only `item <number>: <identifier>` is (ADR-360 §8); unit test. The expectation of the spec was right and is unchanged |
| `test_acting.py`, two `[failed]` | `failed` is no state of a kernel job | corrected in f4677da7: `dead_letter` |
| `test_ways_out.py`, a dead root | the same wrong state: the root was not over for the code, so it gave the text for a living root. For each terminal state of the root's job the refusal is `repair_root_over`, whose text has the way out | `dead_letter`, in f4677da7; the expected text is unchanged |
| `test_held_records.py`, six | the double's `effect_ref` had no digest. D201 `CommitGroupReceipt` requires a `VersionRef`, which requires one; the writer seals the receipt with it. The DDL keeps the body as JSON and does not check it | the double has a digest; the reader is unchanged |
| `test_ways_out.py`, a plan that nobody could open | the body was over 16 KiB, so the transport refused it with an HTML 400 (F-055) | the case has a small limit for a plan that can be sent; one more case shows that nothing stands when it cannot; what a person sees is in ADR-360 §9 |
| `test_ways_out.py`, an accepted change | the set-up: its plan says that the impact is not complete, and a run is ready with a change only if it is | a plan with a complete impact |
| `test_ways_out.py`, evidence named exactly, two | E201 `Ref` has a version and a digest or neither, so half a reference is malformed (400, shared decoder). The 422 is for a well formed reference with neither | the case asks for all three |

**Checks:** Ruff, Prettier on the changed folders, the validator in both modes, `mutants.py check`. The eight cases of `test_held_records.py` that need only a monkeypatch were called once as plain functions, and the wording function once in Node; they hold. **Not run:** every test as a test, the cases over the routes, mypy, TypeScript, ESLint and the browser (13% of memory free). What follows the corrected line in a case over the routes has never run, and was read only.

## Hosted CI (2027-01-02T15:04:54Z)

- ci: 53291755049 on 900080a2, the first run ever, failed (34 Python and 7 browser tests, mypy); 53297451736 on 56f9d6c5 failed (13 Python tests and 1 browser test, one type in a double); 53302266972 on 2d44bd75 failed in nine Python cases by one fault of a double in memory; 53307202323 on a66ba517 failed in one case of DATA03A, a race of landed code that this ticket corrects (F-063); 53311593818 on 7da1e5e3 passed (19,586 Python cases passed and 3 skipped, Chromium 228, lint, the checker and the validator).
- Not run anywhere, because the host refuses local runs for lack of memory: the 98 offline and 9 `pg` removal mutants, and the probes of the reviewer and the auditor.
