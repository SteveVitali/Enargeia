# RES01B — Admitted native normalization and semantic execution

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T13:57:25Z
Closed: 2026-12-30T14:58:43Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/152_RES01B__admitted-native-normalization-and-semantic-execution.md with its dispatch note,
plus briefs/res01b.md and briefs/worker-common.md.
Base: ddfd5a15. Branch: res01b-work in /Users/stevenvitali/Enargeia-wt/res01b (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-sem04e` while #96 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant. The environment was
synced with `uv sync --locked --offline`, because `make setup` needs the network.

## Inputs read

AGENTS.md; the ticket and dispatch note; the whole RES01B packet (companion, owning sections, schema.sql,
requirements-owner); the manifest's rules, own and dependency rows; the LEDGER head and last three log entries;
architecture.md and conventions.md; the interpreter, program, proposal, rule, eligibility, native acceptance, native
handle, commit and execution libraries this kernel calls.

## Deferrals read

The whole file, line by line, by a read-only helper; the worker then read the rows it names. Opened D-RES01B-1 to -7.
Closed D-SEM01B-6. D-SEM01C-4 and D-RES01A-3 are now PARTIAL. Notes on 13 other rows.

## Requirements

REQ-P2-RES-0001 and REQ-P2-RES-0002, stamped at the engineered and fixture layers only. requirements-owner.json names
staging, source, human and gate layers for both; those stay owed (D-RES01B-6 and the gate rows of the manifest).

## Acceptance criteria

- **AC1 (engineered): met.** ADR-270 §3 lists every member of the request with its rule, or its owner.
- **AC2 (fixture-verified): met.** D202 examples 32 and 33 (execution-AB) are executed and compared whole, under
  `oracle_rules`; two texts differ and are declared in `OWN_WORDS`. Examples 8 and 9 are schema-only: they decode, agree
  with each other, and the kernel refuses to run them. The five expected rejections of `native_successor_consumer` each
  refuse.
- **AC3 (staging-verified): met-engineered(D-RES01B-6).** The ticket owns no operation. RES01E mounts the service.
- **AC4 (staging-verified): met-engineered(D-RES01B-6).** Changed digest, stale head and fence, changed policy and
  control, cancellation, timeout, unknown outcome and the idempotent shortcut each refuse or replay at the library
  layer. A lost COMMIT is the caller's: it sends the same effect again.
- **AC5 (engineered): met.** See the gap table.
- **Universal gate:** see the evidence log. CI is the full-suite gate.

## Plan and test matrix

| part | tests |
|---|---|
| The exact oracle and its rejections | `test_exact_execution.py` |
| Request, activation, job, use, head, limits, locks, outages | `test_request_and_authority.py` |
| Batch, observation, handle, binding, scope per observation | `test_native_admission.py` |
| Edges, rules, evidence, extent, joins, frames | `test_emission_and_joins.py` |
| Same effect, conflict, unknown outcome, withdrawal | `test_recorded_effects.py` |
| Installed schema, landed kernel and handles, two callers | `test_normalization_pg.py` |

## Progress

- 68c269df: the kernel, untested. 41685912: tests, layer tables, the `operator_ref` fix.
- b0c640b5: self-review of emission. A rule that two edges reach states one assertion; a selector without an alias reads
  the program's own source; an observation and the one it supersedes are not both mapped.
- 01d020d1: ADR-270, deferrals, the execution kernel's importer pins.
- Later commits: a rule owner that raises is a typed refusal; the binding read lost a redundant join; tests for guards
  that survived their removal.

## Deviations and incidents

- **LEDGER CURRENT STATE is not edited.** worker-common.md asks for it and the dispatch note forbids it. The dispatch
  note was followed.
- **No BUILD_INDEX row is added.** The row needs the PR number and may never be rewritten. The coordinator added the last
  four tickets' rows at ready.
- **Two assertions of earlier tests changed** (ADR-270 §9): `test_library_boundary.py` of the interpreter and
  `test_disabled_kernel.py`. Each names this package as a permitted importer.
- **No fresh-context design review was made by this worker.** Its own re-read is recorded above. The coordinator's
  independent review follows.

## Evidence log

On the final production and test code, commit 7774d3fa, unless a line says otherwise. Later commits change records only.

- Offline: normalization, interpreter and `tests/architecture` 930 passed (312 of them
  the own suite); semantic_eligibility, semantic_programs, semantic_proposals, native_acceptance, native_handles and execution
  1209 passed.
- **PostgreSQL: not run.** Every try at `test_normalization_pg.py` was refused with 75 (31 to 33% of memory free, 35
  needed). Its 14 tests have never run, so nothing here shows that the kernel works over the installed schema, the
  landed job, handle and batch reads, or with two callers. Hosted CI, or a guarded run, must show it.
- `make lint`: **not complete.** It stops at the frontend step, because this worktree has no `node_modules` and
  installing them needs the network. The steps before it passed (ruff, format, mypy, the wire projection), and so did
  the review checker's own steps, run by hand (ruff, format, strict mypy, `inventory`, `map`, `live`). Prettier and
  ESLint did not run; this branch changes no frontend file. The checker's tests: 356 passed.
- Removal mutants, offline, on `git archive` copies: 167 written, each removing one condition, or one operand of it.
  143 were killed at once. 24 survived: 23 showed a missing test, which was added, and all 23 are killed on 7774d3fa. One
  showed redundant code, which was removed. The 143 ran on earlier commits of this branch (b0c640b5 onward); since then
  the package changed in three places (a typed refusal for the rule owner, the redundant code, one blank line).
- Mutants of the two interpreter changes, offline: with the old `operator_ref` line restored,
  `test_interpreted_programs.py` fails (the fail-before of that defect). Without the kind check of
  `RecordedRules.rule` no test failed at first; one was added, and both mutants are now killed.
- **Mutants that need PostgreSQL: none of the 5 has run** (the two reads in `owners.py`, the two conditions of
  `read_subject_binding`, and the lock of the scopes that are only read). The last one is also killed offline.
- Validator (CI-pinned) against ddfd5a15: no violation in tree or range mode.
- ci: pending (the coordinator records it at push).

Still to run: `one_pytest.py --guarded <worktree> -q -p no:cacheprovider tests/engine/normalization/test_normalization_pg.py`,
then the 5 mutants above.

## Gap table

| gap | disposition |
|---|---|
| Durable run effects | D-RES01B-1 |
| Facts no record states | D-RES01B-2 |
| Other modes, expected heads | D-RES01B-3 |
| Known valid extents | D-RES01B-4 |
| Who authorized a run's limits | D-RES01B-5 |
| Mounted, staging and composed legs | D-RES01B-6 |
| Model nodes, aggregating joins | D-RES01B-7 |
| Join diagnostics job | D-SEM01C-3, needs an owner from the coordinator |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |

## Repair round 1 — 2026-12-30T16:16:58Z (ADR-271, branch res01b-fix1 from 47e28aac)

Harness: claude-code/claude-opus-5-6/subagent. Brief: briefs/res01b-fix1.md. Inputs: the independent review (3 major, 10
minor), the adversarial audit (1 high, 7 medium, 9 low), and hosted CI 52776032812 on 47e28aac (2 failed, 14,630 passed,
3 skipped; the review checker, browser tests and validator did not run there).

### Findings

| finding | disposition |
|---|---|
| R M1 partial batches | fixed, ADR-271 §2 |
| R M2, A H1 edge scope | fixed, §1; the real proposal and compile owners admit two disjoint edges, and a test uses such a program |
| R M3 epoch of a read scope (CI failure 1) | fixed in the kernel, §3; offline test added |
| A M1 supersession | fixed, §4 |
| A M2 two contracts of one relation | fixed, §5: one assertion, the other contract named |
| A M3, M4, L5; R 4, 5 unknown and malformed answers | fixed, §6 |
| A M5; R 3 lost traces | fixed, §5 |
| A M6 recorded results | fixed, §7; note on D-RES01B-1 |
| A M7 clocks in joins | fixed, §5 |
| A L1 pair limit | fixed, §5 |
| A L3; R 1, 2 grains | reading stated, §5; D-RES01B-9 and an operator question |
| A L4 job payload | not bound, because nobody defines such a job's payload; D-RES01B-8 |
| A L2, L6, L7, L9; R 10 | fixed, §8 |
| A L8 one-sided frames | reading stated, §2 |
| R 1 unread members | §9: a rule and a test, or D-RES01B-9 |
| R 6 lock order | wording corrected, §8; a test with the job in the second scope |
| R 7 six surviving mutants | one test each |
| R 8 PostgreSQL evidence | the stored body itself changes; the whole result is compared |
| R 9 circular oracle | stated below |
| CI failure 2, the ended job | the test gave the execution kernel an outcome it does not know (`accepted`); it now ends the job as `committed`. The assertion is kept. The `accepted` in `kernel.py` is a staging state (`EffectRecord`), another vocabulary, and is right |

Found while looking for the same faults elsewhere: a base nobody can judge was read as "not coherent"; a use without a
projection was accepted; an observation of another stream than its batch was accepted; an owner's large answer was
copied before it was bounded.

### Corrections to the sections above

- **AC1** said that ADR-270 §3 lists every member. It did not. ADR-270 §3 and ADR-271 §9 together do; what has no rule is
  in D-RES01B-8 and D-RES01B-9.
- **AC2** said that example 33 is "compared whole". It is, but part of that comparison is circular. The fixture reads
  these values out of example 33, so their agreement proves only that the kernel copies them: each proposal's output grain,
  the uncertainty reason of the unknown extent, the relation scope, the evidence locators with their digests, and the
  lineage manifest reference. The subject, predicate, native value, evidence selection, clocks, statuses, counts,
  abstentions and refusals do come from the kernel.
- **AC4** did not hold for a moved epoch of a scope that is only read. It does now, at the library layer.
- **AC5**: the gap table gains D-RES01B-8, D-RES01B-9 and the operator questions of ADR-271 §3 and §5.
- The first run's evidence said that its PostgreSQL tests had never run. Hosted CI ran them on 47e28aac: 12 of 14 passed.

### Evidence

On the final production and test code, commit 803f4338, unless a line says otherwise. Later commits change records only.

- Offline: normalization 549 passed; interpreter, semantic_eligibility, semantic_proposals, native_acceptance,
  native_handles, canonical_commits, execution and `tests/architecture` 1798 passed; the review checker's tests 356 passed.
- **PostgreSQL: not run here.** All five tries were refused with 75 (free memory or swap). The 16 tests in
  `test_normalization_pg.py`, four of them new or rewritten, have not run on this code. Hosted CI is their first run. The
  whole-result oracle was checked offline only, by the same comparison over the fixture owners.
- Fail-before: this round's tests, as of 53cacec3, on an archive of 47e28aac: 173 of 547 failed. 6 of the 173 failed on
  a missing name, 167 on wrong behaviour (no refusal, a wrong result, or an exception that escaped untyped). Three names
  were stubbed in the copy so that the modules could be imported. Two tests were added later and are not in the count.
- Removal mutants, offline, each on a `git archive` copy after a passing control: 71 on 53cacec3 or
  1ba0029f (the same code), 67 killed. The 4 survivors: one missing test, now added, and three redundant guards, now removed. 6 more on
  803f4338 for the lines that changed, 6 killed.
- **8 mutants that need PostgreSQL have not run**: the 5 owed by the first run and 3 for this round's reads.
- `make lint`: the Python half and the review checker pass (ruff, format, mypy on 623 files, wire projection, `inventory`,
  `map`, `live`). The frontend half did not run: no `node_modules` offline, and no frontend file changes.
- Incident: one fail-before run reached 8.7 GB on the old code, because a test answer was large by design. The kernel now
  measures an answer before it copies it, and the tests use small inputs under a small bound.
- Validator (CI-pinned) against 47e28aac: no violation in tree or range mode.
- ci: pending (the coordinator records it at push).

## Repair round 2 — 2026-12-30T16:47:40Z (ADR-272, branch res01b-fix2 from 3597a2ab)

Harness: claude-code/claude-opus-5-6/subagent. Brief: briefs/res01b-fix2.md. Input: the focused re-review of round 1 (1
major, 8 minor, nits).

### Findings

| finding | disposition |
|---|---|
| Major: an edge that abstains let its relation be stated | fixed, ADR-272 §1: one rule for the value and for the relation |
| Minor 1: stated before the proposal is made | fixed, §2; another contract or a collapsed pair takes over |
| Minor 2: a late refusal names one record | fixed, §3; the D-SEM01C-4 note is corrected |
| Minor 3: an edge judged by its first cell | fixed, §4, in `_behind`, `_uncovered` and `_superseded`, and in every other abstention |
| Minor 4: an empty list in an edge's scope | fixed, §5: ADR-190 §3, within the activation |
| Minor 5: results and batches over the bound | fixed, §6 |
| Minor 6: a diagnostic names corrections nobody judged | fixed, §7: no correction is named or counted (the count of the first version was removed on the coordinator's reading of canonical §8) |
| Minor 7: a corrected capture stops a good one | fixed, §8 |
| Minor 8: unreadable clock forms; R05; operator's list | decided from C201, §9; one test for R05 (a correction in the batch and one the store links); the list is in ADR-272 |
| Nits | D-RES01B-10; the docstring of `kernel.py` |

### The pattern behind both rounds

A value that is present but not judged was counted as a yes. Every `None` test and truth test in the package that decides
something was listed with a small AST script (226 expressions, counting the parts of `and`/`or`) and read one by one.

| module | what decides | result |
|---|---|---|
| admission | `clock_unreadable`, bounds in `_observation` | changed: an unreadable bound is told of; before, it refused the run |
| admission | `covers` | changed: an extraction with no jurisdiction was covered by any use |
| admission | `superseded`, `_superseded` | changed to a plain yes or no; an inexact answer still refuses |
| admission | `within` with no placement | fails closed; never reached, because `_placed` sets it first |
| admission | `gap`, `complete`, `_batch`, `_subject`, `_exact`, `unjoinable` | checked: absent, inexact and partial each have their own refusal or reason |
| emission | `_applied`, `_behind`, `_stands` | changed: this was the major finding |
| emission | `_Edge.targets`, `scope`, `reads` | changed: empty list (Minor 4), first cell (Minor 3) |
| emission | `stated`, `settled`, the result of `_relate` | changed (Minor 1, 2) |
| emission | `_assert`, `_no_value` | same behaviour; now returns its reason to one place |
| emission | `_aliases`, `_streams`, `_rules`, `words` | checked: an empty or inexact answer refuses |
| emission | `_propose`, `_evidence` | checked: an empty list means present and nothing named; `None` means a named cell is missing and refuses |
| joins | `key_text` | changed: a cell whose parse failed was a key |
| joins | `current.left`, `gone`, `_witnessed` | new (Minor 7) |
| joins | `capture`, `shared_time` | checked: every unknown is `time_unknown`, which `judge_pair` refuses |
| joins | `_judge`, conditions | checked: only the word `true` passes |
| joins | `_by_key`, `_unsupported`, `None in key` | checked: a missing part is never a key and is named |
| kernel | `_used` | checked: a missing projection refuses; a null `valid_until` means no end in F1, and the evaluation's end still bounds |
| kernel | `_placed`, `_head`, `_authorized`, `_now`, `_prior` | checked: only an exact answer passes; `None` from `Runs` means that no run is recorded |
| kernel | `_result` status | checked: `success` needs no abstention, nothing unmapped and nothing withheld. A partial batch without a relation rule still gives `success`; the same result says `complete_in_declared_frame: false` |
| documents | request and result checks | checked: `bool(result.valid)` is the validator's own answer |
| owners | `held` | checked: no job and no started claim both refuse |
| records | `known`, `document`, `texts` | changed: too large is told apart from unknown |

One case of the pattern lies outside the package: the interpreter compares a cell whose parse is `invalid` (D-RES01B-11).

### The CI failure on round 1's code

Hosted CI run 52790051955 on 3597a2ab: 1 failed, 14,870 passed, 3 skipped. The suites after the first failing one (review
checker, browser tests, validator) did not run. The other PostgreSQL tests of this package passed there.

- **Failure:** `test_a_handle_whose_stored_body_changed_is_not_read`, in its own setup. The UPDATE matched no row, so the
  kernel was never asked.
- **Cause (coordinator's reading of the policy, checked here by reading):** the test's role is a member of the validated
  writer and the world sets a tenant. The handle's `validated_record` row is tenantless. The restrictive policy
  `shared_writer_update_scope` allows an UPDATE only when the row's tenant equals the current one, so under a tenant that
  row can be read and not updated. The policy is right.
- **Fix, setup only:** the test clears `app.tenant_id` for that one UPDATE, inside its transaction, and restores it before
  the run. Its two assertions are unchanged, and so are roles, grants and policies.
- **The other direct writes of that file:** `native_batch`, `native_observation` and `control_scope` carry no row policy,
  so they cannot fall into the same trap. Each UPDATE now asserts the row it touched; before, two did not. The owed
  PostgreSQL mutants rely on those writes and on the job helper `refence`, whose new claim the tests use.
- **By reading only until PostgreSQL has run:** that this was the cause, and that the corrected setup reaches the kernel
  and gives `native_handle_not_exact`. No check of the table forbids the changed body.

### Evidence

Short of memory, the host refused most runs after the first ones. A refusal (75) is no result.

- Offline, `tests/engine/normalization`: 621 passed on f3078039. ea69adda changed one helper of `test_relation_edges.py`
  (28 passed after it) and e34d3360 only the PostgreSQL file.
- Fail-before, the tests of f3078039 on an archive of 3597a2ab: 57 of 621 failed, all on wrong behaviour (a wrong result,
  a wrong refusal, or none) and none on a missing name.
- Removal mutants, offline, one per guard, each on a `git archive` copy after a passing control: 52 written, 16 run, 16
  killed. One of them survived at first, because the edge itself abstains on the key cell in the same words as the pair;
  the tests now read the pair's own reason. **36 have not run.**
- **PostgreSQL: not run here** (two tries, 75). The changed setup and assertions of `test_normalization_pg.py` have not
  run at all; hosted CI is their first run. The 8 PostgreSQL mutants have not run.
- **Neighbour suites and `tests/architecture`: not run on this code** (75).
- `make lint`: the Python half and the review checker pass (ruff, format, mypy on 623 files, wire projection, `inventory`,
  `map`, `live`). The frontend half did not run: no `node_modules`, and no frontend file changes.
- Validator (CI-pinned) against 3597a2ab: no violation in tree or range mode.
- ci: pending (the coordinator records it at push).

## Repair round 3 — 2026-12-30T18:30:56Z (ADR-273, branch res01b-fix2 from 86f50cbf)

Harness: claude-code/claude-opus-5-6/subagent, the same worker as round 2. Input: the second re-review of 5ae4ade7
(provisionally READY WITH MINORS: 5 minor, 4 nits).

| finding | disposition |
|---|---|
| Minor 1: two relations for one witness group | fixed, ADR-273 §1 |
| Minor 2: a corrected capture without a key stops the join | fixed, §2, with a table for every rule over the whole frame |
| Minor 3: the wrong record is said to be superseded | fixed, §3 |
| Minor 4: the order of refusals confirms a guessed ID | fixed, §4; the other refusals were read for the same fault and none has it |
| Minor 5: an edge's condition over both records | behaviour kept and pinned, §5; D-RES01B-12; operator's point 9 |
| Nit: ADR-272 §1, last table row | corrected, §7 |
| Nit: an unreadable clock beside a good capture | decided: not the fault of Minor 2, §6; pinned |
| Nit: a corrected record that matches nothing | stated, §2; pinned |
| Nit: the sweep's `_streams` line | corrected below |
| Found by the worker, assigned by the coordinator: a trace named a cell of the other source | fixed, §9; three assertions changed, §8 |

### Corrections to the section above (2026-12-30T18:30:56Z)

- **Sweep, `_streams`:** it says that an empty or inexact answer refuses. An inexact one does. An empty set of streams
  passes by itself, and the run is refused (`observation_not_mapped`) only when an observation belongs to no other source.
- **Sweep, `None in k` in `_unsupported`:** marked as checked, and it missed Minor 2.
- **Evidence of round 2:** what had not run then has run now, on this round's code (below).

### Evidence

- Offline, own suite: 641 passed on 3d125bf9, and 668 on the final code, which adds §9 and its 27 tests.
- Fail-before for §9, the final tests on 51dad064: 25 of 668 failed, all on wrong behaviour: 22 of the 27 new tests and the
  three changed assertions. The other five new tests pin what was right already.
- The reviewer's probes S1 to S8 on 5ae4ade7 and on 84b2a0bb: the five faults show on the first. On the second S1, S3, S4
  and S5 are gone, S2 is unchanged by decision, and S6 to S8 are as ADR-273 describes.
- Fail-before, the tests of 84b2a0bb on 5ae4ade7: 9 of 638 failed, all on wrong behaviour. The tests that pin kept behaviour
  pass on both. Three tests were added later and are not in the count.
- Removal mutants, offline, on 51f28e9b after a passing control: 65 (52 of round 2, three of them rewritten because this
  round removed their anchor, and 13 new). 64 were killed at once.
- The reviewer's 14 mutants, three with an adapted anchor, on the same code: 12 were killed at once.
- The three survivors gave two tests: a rule's missing value is kept and told for every edge that stood, and a corrected
  observation is not also told out of scope. On 3d125bf9, after a
  passing control, all three are killed.
- Mutants for §9, offline, on 4b5fdb7c after a passing control: 23 older ones whose code §9 touches ran again, and all were
  killed. Of 25 new ones, 3 ran and were killed (66 to 68). **69 to 90 have not run:** the runner refused them because the
  host was short of memory, and then local tests were paused. Their result comes as a dated addition.
- Neighbour suites (interpreter, semantic_eligibility, semantic_proposals, native_acceptance, native_handles,
  canonical_commits, execution) and `tests/architecture`: 1798 passed on 51f28e9b. The review checker's own tests: 356 passed.
  They have not run again since §9 changed `joins.py` and `emission.py`; hosted CI runs them.
- `make lint`: the Python half and the review checker pass. The frontend half did not run: no `node_modules`, and no
  frontend file changes.
- **PostgreSQL: not run here.** `test_normalization_pg.py` waits for hosted CI, and the 8 PostgreSQL mutants have not run.
- Validator (CI-pinned) against 5ae4ade7: no violation in tree or range mode.
- ci: pending (the coordinator records it at push).

### Addition to round 3: the mutants of §9 (2026-12-30T21:35:03Z)

- On 3269ff3e, whose engine and tests are those of 4b5fdb7c: 69 to 73 ran and were killed. With 66 to 68, that is 8 of the
  25 new ones, and none survived.
- **74 to 90 (17) have not run.** The runner refused three tries for lack of host memory or swap: at 69, and twice at 74.

### Second addition to round 3: all mutants of §9 have run (2026-12-30T22:26:11Z)

- On af216282, whose engine and tests are those of 3269ff3e: 74 to 89 were killed and **90 survived**. So of the 25 new ones,
  24 were killed at once.
- 90 tells a corrected record of the first cell of its key only. The tests asked this of the permit, whose second key cell an
  edge reads too, so the edge named it. No edge reads a cell of the licence. New test, at each end:
  `test_a_corrected_record_is_told_of_its_whole_key`. No engine change.
- On 0939b1fa, which adds that test: the own suite passed as the control, and 90 is killed by the licence's case.
- Still not run: the 8 PostgreSQL mutants.

### Coordinator addition: hosted CI on the final engine code (2026-12-30T22:28:33Z)

- ci: pass 52841592152 on 3269ff3e: Python 14990 passed, 3 skipped (the PostgreSQL file included); checker 356; Chromium 165;
  validator 0 violations in tree and history mode.
- Still owed before the PR leaves draft: CI on the head with the ready records, and the 8 PostgreSQL mutants.
