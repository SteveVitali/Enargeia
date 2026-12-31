# RES01C — Predicate reconciliation and dependency-aware support

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T12:34:48Z (dispatch)
Closed: 2026-12-31T13:54:14Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/156_RES01C__predicate-reconciliation-and-dependency-aware-support.md with its dispatch note, plus
briefs/res01c.md and briefs/worker-common.md.
Base: d4e5de2e. Branch: res01c-work in /Users/stevenvitali/Enargeia-wt/res01c (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data02d` while #100 is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. `make setup` ran in full.

## Inputs read

AGENTS.md; the ticket and dispatch note; the RES01C packet with requirements-owner.json; 09 §3 and §4.3; the storage SQL; the
landed packages it extends (`semantic_acceptance`, `canonical_content`, `canonical_commits`, `native_handles`, `native_acceptance`,
`normalization`, `interpreter`) with their ADRs as far as they bear on it; the normalization owner, its view and browser server.

## Deferrals read

The rows the dispatch note names, in full with their notes. Opened D-RES01C-1 to -8. Closed none. Notes on 16 others.

## Requirements

Sole owner of three. Each is stamped at the engineered and synthetic fixture layers only; its other legs are D-RES01C-7.

| requirement, clause | test |
|---|---|
| REQ-P2-EPI-0002: source record identity is its own question | `test_support_pg.py` `other-epoch` (not run here); `test_attachments.py::test_each_owner_can_refuse` |
| content revision | `test_reads.py::test_evidence_that_was_corrected_supports_no_answer` |
| duplicate evidence | `test_attachments.py::test_an_observation_supports_an_assertion_once`, `test_dependence.py::test_one_capture_read_twice_is_one_origin` |
| domain entity identity | `test_values.py::test_two_entity_anchors_that_differ_may_be_one_entity`, `test_judgement.py::test_an_unregistered_multiplicity_and_an_identity_predicate_are_not_decided_here` |
| event association | not decided anywhere here; no member of an answer can hold one (`test_the_design_scenario_r17…`) |
| separate reversible decisions and metrics | decisions: nothing is merged or stored, so nothing needs undoing; metrics: D-RES01C-7 |
| REQ-P2-RES-0007: predicate semantics apply without identity | `test_judgement.py` on multiplicity, polarity and extent; an identity predicate is refused a decision |
| join and composition semantics | landed: RES01B, RES01E (joins); RES01D (160) for composition. Nothing added here |
| actual supported J01 association; actual source and independent evidence | not reached: D-RES01C-7 |
| REQ-P2-RES-0012: predicate-specific authority | `test_a_scoped_authority_answers_and_the_dissent_stays_in_view`, `test_an_authority_for_another_field_domain_or_period_has_no_say` |
| dependence | `test_dependence.py` |
| conflict without majority copy or latest arrival | `test_the_design_scenario_r17_keeps_both_values_and_elects_no_majority`, `test_neither_count_nor_order_nor_arrival_changes_the_answer` |
| independently labelled native scope | not reached, and no quality is claimed: D-RES01C-7 |

## Acceptance criteria

- **AC1 (engineered): met.** One judgement, one attachment handler with its rows in the one act, one reader. No second writer, codec,
  validator, comparison or use rule.
- **AC2 (fixture-verified): met for what is this ticket's.** R17 whole. R01: this ticket adds the groups and the attachment; the
  occurrences are the native owner's. R13: the kernel refuses the mismatch; this ticket adds that a corrected reading stands beside the
  first. Schema examples 12 and 14 are schema only here. 20 and 21 are requests of the normalization kernel: not run here, and
  the schema registry does not hold their definition.
- **AC3 (staging-verified): met-engineered(D-RES01C-6, D-RES01C-8).** The four reads are mounted, checked against the E201 wires, and driven by keyboard
  in Chromium: blocked, first conflict, history, withheld side, filter, empty. They have no command, so no precondition or
  effect recovery applies. Over PostgreSQL they have not run.
- **AC4 (staging-verified): met-engineered(D-RES01C-6).** For the reads: a changed epoch, barrier, use or grant, a lost server and a
  retried release. For an attachment the act's own fence, head, root and replay checks hold (ADR-285); its cases are written and have not run.
- **AC5: met.** Gap table below. Synthetic fixtures only.

## Plan

1. One use rule for readers. 2. The judgement. 3. Attachments. 4. The reader. 5. Routes and view. 6. Registration, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Judgement, values, dependence, policy; R17, R01, R13 | `tests/engine/reconciliation/test_{judgement,values,dependence,policy,design_cases}.py` | yes |
| Attachment handler, references, stored rows | `test_attachments.py` | yes |
| Reader: cut, withheld, release, bounds | `test_reads.py` | yes |
| Each later change of the database tests, judged first | `test_later_changes.py` | yes |
| Attachments and questions on PostgreSQL (15 and 7) | `test_support_pg.py`, `test_questions_pg.py` | **no** |
| Four routes against the wires | `tests/engine/workbench/reconciliation/` | yes |
| View by keyboard, with axe | `frontend/tests/browser/reconciliation.spec.ts` | yes |

## Deviations and incidents

- **The PostgreSQL files have never run.** Every guarded try was refused with 75.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**, as for DATA02D: the dispatch forbids the first, and the row
  needs the PR number.
- **The disabled-kernel test changed.** It said that nobody imports `engine.semantic_acceptance`. Now it allows
  `engine.reconciliation` exactly seven names, and never the act.
- **So did the interpreter's boundary test**: its list of production importers has one more, `engine/reconciliation/values.py`.
- **Self-review found and fixed**: attachments were to be told by the assertion's use, but they are accepted under the uses of
  their own change; and a list looked each question up again by scanning the table.
- The shell's own size grew by two buttons in the shared record panel: 153,335 of 153,600 compressed bytes.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint`: passed whole (exit 0).
- Offline, this ticket's tests (`tests/engine/reconciliation`, `tests/engine/workbench/reconciliation`): 215 passed.
- Offline, neighbours: normalization, canonical commits and content, semantic eligibility, native handles, native acceptance, semantic
  acceptance, workbench normalization: 2008 passed. Shared workbench tests, inventory and commits: 566. Two further runs over other
  suites: 3762 and 1781.
- Offline, whole-tree scans: architecture, harness, egress boundary, disabled kernel and the review checker's tests: 832 passed, 1
  skipped (Linux only). Architecture and the three boundary tests again on the final code: 387 passed.
- Chromium: `reconciliation.spec.ts` 4 passed. Normalization, layout, common inspection, refresh and native acceptance: 39 passed.
  Frontend unit tests: 246 passed.
- Removal mutants without a database: 111 written, all killed. In the first round 7 survived; tests were added for them.
  Those 7 and the 29 other mutants of the reader and the stored rows were then run on the final code, the other 75 on 2af8d49d.
  (`docs/build/reports/RES01C-proof/mutants.py`)
- **PostgreSQL: not run.** All 7 guarded tries were refused with 75 (27 to 31% of memory free, 35 needed). The 22 cases and the 8
  mutants that need a database have never run. The SQL was read against the DDL and each later change was judged offline. That proves
  no behaviour.
- Validator (CI-pinned) against d4e5de2e: 0 violations in tree mode and in range mode.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Members of the wire for a judgement | D-RES01C-1 |
| Who states dependence, authority, restatement | D-RES01C-2 |
| No index by subject; whole-table queries | D-RES01C-3 |
| Attachments to an entity's assertion | D-RES01C-4, RES02A (164) |
| Readings for the operator | D-RES01C-5, D-RES01E-3 |
| PostgreSQL evidence, staging legs | D-RES01C-6 |
| Real, labelled and independent evidence | D-RES01C-7 |
| Installation in a runtime | D-RES01C-8, DATA08 (198) |
| Aggregates over a join | D-RES01B-7: no contract in the packet |
| Overlap of valid extents | D-RES01B-4 |
| `repair_run` | RES04B (158) |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |

## Repair round 1 (2026-12-31T14:41:45Z)

Branch `res01c-fix1` from 4e236079. Brief: briefs/res01c-fix1.md; findings: the independent review (1 major, 11 minor) and the adversarial audit
(1 high, 6 medium, 7 low) of 4e236079. Decisions: ADR-291. Each finding was confirmed on 4e236079 before it was fixed, with the reports' own
probes; none was found wrong.

| finding | disposition |
|---|---|
| Audit H1: an unread source told as dissent | fixed: it is a missing side at every bound (ADR-291 §5) |
| Review M1; audit L2, L3: withheld records that change nothing are told of | fixed: nothing varies; two constant words on every answer; `base_vector` counts told commits only; the ETag covers the rest (§1, §2) |
| Audit M1: a cut that leaves a scope out | fixed: missing (§3) |
| Audit M2: a year as one moment | fixed, by the interpreter's own reading; the tests use real D201 extents (§4) |
| Audit M3: one capture counted twice | fixed: `capture_of` for both (§7) |
| Audit M4: a moved or missing attachment row | fixed: read from the accepted artifact (§7) |
| Audit M5: an assignment recorded in another scope | fixed: `dependence_not_assessed` (§3) |
| Audit M6; review 4: guards without a test | a test and a mutant for each survivor (§9) |
| Review 1; audit L1: silent dissent | fixed: everything others say (§5) |
| Review 2: codes | fixed: different only when both are documented (§6) |
| Review 3; audit L6: what an attachment cites | counts for dependence, never for the state; corrected ones told apart (§7) |
| Review 5: the import scan | fixed: the shared helper, with a seeded control |
| Audit L4, L5, L7; review 10 | fixed: uses before facts; a replay reads the content; ID with version; typed refusals (§1, §5, §7, §8) |
| Review 6 to 9, 11 | records: D-RES01C-1, -5, -7 restated, D-RES01B-7 noted, and the corrections below |

### The first hosted run (CI 52977010618 on 4e236079)

21 failed, 16606 passed, 3 skipped. 3 of this ticket's 22 database cases passed: those that only read what the first change left. Two causes:

1. **19 cases stopped at the kernel: `inconsistent_knowledge_vector`.** The coordinator's reading is right. The first change is one atomic group over A and B, so A:2
   requires B:2. `later_change` stated A alone. The kernel was right and is unchanged. The helper now states A and B:2, in the input vector and the base snapshot,
   and reads B. One test also read at the torn cut `{"A": 2}`; it now reads at the whole one and expects the refusal of the torn ones.
   **Why the offline judging did not see it:** `test_later_changes.py` decoded each change, assembled its content and asked the content's handler. It never asked the
   kernel's own checks, whose vector rule needs the frontiers the first change stored. It even asserted the wrong vector.
   **The gap is closed:** `tests/support/first_change.py` holds those frontiers, computed by the kernel's own `member_frontier`, and runs its `_accept` up to the first write: vector,
   prefixes, references, heads, allocation, the whole content validator with the real handlers, and the fingerprint. Every expected refusal of the database file is judged there.
   With the old helper 16 of the 19 offline cases fail, with the same refusal. The act's own checks, and what `SupportRows` inserts by the columns of
   the pinned SQL, are judged too.
   **Still unproven on a database:** the locks, jobs and leases with this change; every row that is written; the SQL of `support_at`; and each read of a later change.
2. **Two landed normalization cases** patch `_LOCK_TIMEOUT`, which this ticket had moved to `engine/workbench/released_reads.py`. They patch it there and prove what they did.
   Every name that the ticket removed from a changed module was then looked for in all tests, and all 122 files with database tests were type-checked: no other one is used.

### Corrections to the first run's records above

- **"R17 whole"** leaves out what the test supplies: a known year with both ends, a one-valued predicate and evidence of the copy. The scenario
  states none of the three. Without the time the same assertions are `unknown`. No landed producer emits a known extent
  today, so no assertion of the landed kernel can reach a conflict yet (D-RES01B-4).
- **REQ-P2-RES-0007** is stamped at the engineered and synthetic layers for predicate semantics only. Its composition clause is **not reached, not even
  synthetically**; its join clause rests on the landed RES01B and RES01E (D-RES01C-7).
- **Schema examples:** 12 and 14 are schema only. **20 and 21 were not run.** The PR body said that all four are schema only; it is corrected.
- "111 written, all killed" was true of the list, and the list was not every guard: the two reports found survivors (ADR-291 §9).

### Evidence of the round

- Fail-before: the new tests against 4e236079 (a copy, with the new names added): 74 failed, 396 passed. About 10 of the 74 fail only because
  `assigned` has another signature.
- Offline, this ticket's two suites and the act's: 315 passed, 23 deselected (the database cases).
- Offline, neighbours: semantic acceptance, canonical content and commits, interpreter: 671 passed; normalization with both workbench suites and this ticket's: 1220 passed;
  `tests/architecture`, the harness, execution (disabled kernel) and the egress boundary: 1031 passed, 1 skipped (Linux only).
- Removal mutants without a database: 176 of 176 killed on this round's code. The full run left two survivors, both about attached support (whether dependence is asked about it, and its own bound); each got a test and was killed in a second run.
- Chromium: `reconciliation.spec.ts` 4 passed, now with the constant word. Frontend unit tests: 246 passed. The bundle's sources did not change.
- `make lint`: passed whole (exit 0).
- **PostgreSQL: not run here.** Both guarded tries were refused with 75 (the second with 27% of memory free, 35 needed). The 23 cases and 9 mutants wait for hosted CI and a guarded run. Both SQL
  statements changed after 4e236079, so its three passing cases are no evidence for them.
- Validator (CI-pinned) against d4e5de2e: tree and range clean.
- ci: pending (coordinator records at push)

## Repair round 2, the minors only (2026-12-31T16:06:55Z)

Branch `res01c-fix2` from d9e15eaf. Brief: briefs/res01c-fix2.md; findings: the focused re-review (ready with 4 minor points, 4 nits). Decisions: ADR-292. All
were confirmed; none was wrong.

| finding | disposition |
|---|---|
| Minor 1: a withheld closed assertion changed the answer | fixed: the owners are asked for the stated cut or the latest state (ADR-292 §1). The three probes are tests |
| Minor 2: `corrected` and `coherent` without a test | `test_stored_questions.py` over stubs; one new database case, not run |
| Minor 3: seven guards without a test | one test each; the code is unchanged |
| Minor 4: records stronger than the evidence | the two corrections below; ADR-292 §2, §4 |
| Nit: the bound | recorded (ADR-292 §2, D-RES01C-3) |
| Nit: the list and a closed assertion nobody can judge | fixed as `read` has it, with a test (ADR-292 §3) |
| Nits: a stated cut and another tenant; `base_vector` | recorded (D-RES01C-1, ADR-292 §4) |

### Corrections to round 1's records above (note of 2026-12-31T16:06:55Z)

- "runs its `_accept` up to the first write" leaves out what does not run: the locks, the participants (jobs, leases, fences, own bindings), the budget root, the group check,
  the effect lookup and the phase guard. The head row is a fixed answer, so the head check shows nothing.
- "Every expected refusal of the database file is judged there" was false: `meaning_not_restated` was not. It is now.
- "What is withheld and cannot change an answer leaves no trace" was false without a stated cut once an owner is connected, and holds only below the bound.

### Evidence of the round

- Fail-before: the new tests against the code of d9e15eaf: 10 failed, 303 passed. The tests for minors 2 and 3 pass there, as the code was right; their proof is the mutants.
- The reviewer's 15 probes, in a copy: 15 passed (three failed on d9e15eaf).
- Offline, this ticket's two suites and semantic acceptance: 510 passed, 132 deselected (database cases). `tests/architecture`: 363 passed.
- Removal mutants without a database: 191 of 191 killed, 15 of them new, the re-review's nine among those. The full run left one survivor, since this round had changed the test that caught it; the test was corrected and that mutant killed in a second run.
- `make lint`: passed whole (exit 0). No browser test ran: neither the view nor the wire changed.
- **PostgreSQL: not run here.** The one guarded try was refused with 75 (27% of memory free, 35 needed). 24 cases and 9 mutants wait.
- Validator (CI-pinned) against origin/stevenvitali/enargeia-v09-data02d: tree and range clean.
- ci: pending (coordinator records at push)

## 2026-12-31T17:08:46Z — coordinator check of repair round 2, and the first database evidence

- Hosted CI 52992986362 on d9e15eaf (repair round 1) passed: Python 16719 passed, 3 skipped; checker 356; Chromium 179; validator clean in both modes. All 23
  database cases of this ticket are among them (7 in `test_questions_pg.py`, 16 in `test_support_pg.py`).
- The coordinator read the engine code of d9e15eaf..973cc371 in full and ran the ticket's suites, semantic acceptance and the dependency rules offline: 602 passed. The
  re-review was READY WITH MINORS on condition of that CI run, so there is no third review.
- Not run: the 9 removal mutants that need PostgreSQL; round 2's code and its new case on a database, until CI on this head.
