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
