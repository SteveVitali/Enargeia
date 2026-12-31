# RES04A — Complete causal lineage, impact and containment planning

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T17:09:26Z (dispatch)
Closed: 2026-12-31T18:37:26Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/157_RES04A__complete-causal-lineage-impact-and-containment-planning.md with its dispatch note, plus briefs/res04a.md
and briefs/worker-common.md.
Base: f8bb642f. Branch: res04a-work in /Users/stevenvitali/Enargeia-wt/res04a (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res01c`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. `make setup` ran in full.

## Inputs read

AGENTS.md; the ticket and dispatch note; the RES04A packet with requirements-owner.json; 09 §7 and §9; 08 §4.3 and §6; the D202 fixtures named by the ticket;
the storage SQL; the landed packages it extends (`semantic_acceptance`, `canonical_commits`, `canonical_content`, `reconciliation`, `provenance`, `current_control`) and the
reconciliation, containment and operations owners of the workbench, with their ADRs as far as they bear on it.

## Deferrals read

**Not the whole file**: the rows the dispatch note names, with their later notes (deviation below). Opened D-RES04A-1 to -6. Closed none; D-DATA02D-10 and D-OPS01-9 are PARTIAL. Notes on 12 others.

## Requirements

Sole owner of two. Each is stamped at the engineered and synthetic fixture layers only; every other leg is D-RES04A-6 unless another row is named.

| requirement, clause | test |
|---|---|
| REQ-P2-RES-0009: index full value and control dependencies | `test_dependencies.py::test_every_reference_of_a_published_body_is_a_dependency`, `::test_contrary_evidence_and_controls_are_dependencies`, `::test_an_edge_that_only_excluded_a_record_is_kept_with_its_scope` |
| exact reverse-index coverage | `test_impact.py::test_an_index_that_does_not_prove_its_coverage_is_not_believed`, `::test_an_empty_or_short_index_is_never_an_empty_answer`. No stored generation exists: D-RES04A-1 |
| fail-closed unknown influence | `test_impact.py::test_one_that_could_not_be_read_is_held_with_all_that_rests_on_it`, `::test_nothing_is_said_to_be_nothing_only_when_all_was_read`, `test_containment.py::test_a_plan_holds_what_is_reached_what_may_be_and_what_nobody_knows` |
| R18 (the plan blocks; no release path asks it yet) | `test_design_cases.py::test_r18_an_input_that_only_selected_still_blocks_the_output` |
| R21 (index growth) | not reached: not in this ticket's case list; D-RES04A-1 |
| reverse and full-scan equality | `test_impact.py::test_going_down_from_the_change_equals_a_full_scan`, `::test_a_proved_index_answers_what_a_full_scan_of_the_manifests_does`; on PostgreSQL **not run** (D-RES04A-5) |
| unrelated positive | `test_design_cases.py::test_r18…`, `test_lineage_pg.py::test_a_changed_program_reaches_what_was_made_under_it_and_an_unrelated_one_nothing` (**not run**) |
| staging | not reached |
| REQ-EVENT-0002: classify causes from evidence | `test_containment.py::test_a_cause_is_read_from_its_evidence`, `::test_what_the_evidence_does_not_say_is_not_guessed` |
| preserve same-claim ID and explicit distinct successors | the ID and version stay in every node; a successor is not reached: RES04C |
| bounded coherent corrections with expected heads | only the plan: `test_containment.py::test_a_component_is_planned_whole_or_named_as_too_large`; corrections and heads are RES04B, RES04C |
| original knowledge history | `test_design_cases.py::test_r10_history_is_reached_at_its_own_cut_and_no_clock_is_rewritten` |
| original delivery history | not reached at any layer |

## Acceptance criteria

- **AC1 (engineered): met.** One reading of dependencies with its rows in the one act, one graph, one implementation of the F6 port. No second writer, codec,
  validator, use rule or operations owner.
- **AC2 (fixture-verified): met for what is this ticket's.** R18 in the plan: it blocks the output, and no release path asks it yet. R10 to R13 and R26 for lineage, cause and containment only: the repair, the acceptance of a correction and
  the propagation of the F6 layers stay with RES04B, RES04C and DATA08. The oracle rules are asserted as the tests follow them. Schema example 7 is schema only: valid in shape, refused in meaning.
- **AC3 (staging-verified): met-engineered(D-RES04A-5, D-RES04A-6).** All six operations are mounted, checked against the E201 wires, and driven by keyboard in Chromium: empty collection,
  exact precondition, refusal, lost answer and its lookup. They have not run over PostgreSQL.
- **AC4 (staging-verified): met-engineered(D-RES04A-5).** Changed head, epoch, generation, permission and use, withdrawal after admission, lost server and lost answer, the same key again, and a new
  key only by the reader. Digest: a manifest or row that differs is refused. Cancellation and fences do not apply: no job here; the act's own are ADR-285's.
- **AC5: met.** Gap table below. Synthetic fixtures only.

## Plan

1. Shell split, alone. 2. Dependency rows in the act and every reading. 3. Graph, coverage, oracle, F6 port, causes, containment. 4. RES-C10 reads and questions. 5. `arch_c16_4` and owed layers.
6. Views and browser specs. 7. Self-review, mutants, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Dependencies, soundness, comparison; example 7 | `tests/engine/semantic_acceptance/test_dependencies.py` | yes |
| Graph, bounds, index proof, domains, oracle | `tests/engine/causal_lineage/test_impact.py` | yes |
| Causes, containment, obligations | `test_containment.py` | yes |
| R10 to R13, R18, R26, oracle rules | `test_design_cases.py` | yes |
| F6 port | `test_semantic_impact.py` | yes |
| Who may be told; withheld and not | `test_reads.py` | yes |
| The same over PostgreSQL (9) | `test_lineage_pg.py` | **no** |
| Five routes against the wires | `tests/engine/workbench/causal_lineage/` | yes |
| `arch_c16_4`, owed layers | `tests/engine/workbench/operations/test_barrier_impact.py` | yes |
| Views by keyboard | `frontend/tests/browser/{artifact-lineage,barrier-impact}.spec.ts` | yes |

## Deviations and incidents

- **No PostgreSQL test has run**, neither the new ones nor the landed ones that the changed act touches. Every guarded try was refused with 75.
- **DEFERRALS.md and LEDGER.md were not read in full**, as the task asked: they are too large for one context. The named rows with their notes and the ledger's end were read.
- **The dispatch note calls the three POST operations read-only; E201 does not** (`read_only_post: false`). They are mounted as admitted commands (ADR-296 §4).
- **`decode_graph_input` moved** from the containment owner to `engine.workbench.commands`, to avoid an import cycle.
- **The disabled-kernel test changed**: `engine.causal_lineage` may import a stated list of names from `engine.semantic_acceptance`, never the act.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**: the dispatch forbids the first, and the row needs the PR number.
- **Self-review found and fixed**: the oracle and the graph disagreed on children that were never read; an indexed answer said nothing of attachments; a question's default cut was the artifact's
  own, so an impact always named nothing; a deep fan-in cost one step for each way (2^40 for 40 layers of two); a lineage narrowed by role could be refused, or end, on records outside the role.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make setup` exit 0. Baseline on f8bb642f, offline (semantic acceptance, reconciliation and its routes, operations, architecture): 941 passed, 182 deselected.
- `make lint`: passed whole on the final code (exit 0), the review checker's inventory, map and live among it.
- Offline, final code: whole-tree scans (`tests/architecture`, the egress boundary, the disabled kernel) 389 passed; semantic acceptance, reconciliation and causal lineage 660 passed, 144
  deselected (database cases); six workbench suites, provenance, canonical commits and content 834 passed, 409 deselected.
- Chromium: the two new specs 6 passed, again on the final code (16.3 s). Before the last change of `reads.py`, with seven neighbouring specs: 48 passed. Frontend unit tests: 246 passed.
- Removal mutants without a database: 142 written, all killed. In the first run 17 survived, one was malformed and stopped the run; a test was added for each survivor, and those 18 were run again.
  The others were run before those tests were added, on the same engine code. (`docs/build/reports/RES04A-proof/mutants.py`)
- **PostgreSQL: not run.** All 7 guarded tries were refused with 75 (30 to 32% of memory free, 35 needed). Never run: the 9 cases of `test_lineage_pg.py`, one new test and three new or changed damage cases of
  `test_acceptance_pg.py`, the landed cases over the changed act, and the 9 database mutants. Reading the cases against the DDL found two that would have failed: a damage that a CHECK refuses, and a landed
  deletion that the new foreign key refuses. Both are corrected. That proves no behaviour.
- Time added: about 6 s of offline tests, 16 s in Chromium; the database cases share one installation and one copy of it, not measured.
- Validator (CI-pinned) against f8bb642f: 0 violations in tree mode (19 warnings, none about this ticket) and in range mode.
- Shell bundle: 153,335 bytes before, 153,295 after, of 153,600 compressed.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| A stored index generation | D-RES04A-1 |
| Members of the wire; other kinds of artifacts | D-RES04A-2 |
| Consumer domains; labels, features, calibration | D-RES04A-3 |
| Readings for the operator | D-RES04A-4 |
| PostgreSQL evidence | D-RES04A-5 |
| Connection, staging, real evidence, delivery | D-RES04A-6 |
| `RepairRun`, transitions, completion of obligations | RES04B (158) |
| Restaging and acceptance of a correction | RES04C (166) |
| Composed stateful acceptance | DATA08 (198) |
| Barrier installation time | D-OPS01-9, OPS04 |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |

## Repair round 1 (2026-12-31, branch `res04a-fix1` from f885c03c, ADR-298)

Input: the independent review (CHANGES REQUIRED: 5 major, 9 minor), the audit (3 high, 12 medium, 11 low), the coordinator's 20 decisions, and hosted CI 53018911967 (4 failed, 17,045 passed, 3 skipped).

**What CI found.** A right receipt was refused as a cut (`reads.py` took the receipt's ID for the group's): a defect that the in-memory records hid, because they named receipts another way. They now name them as the kernel does.
One database expectation was wrong. Two offline cases of `tests/engine/workbench/test_workbench_server.py` failed because Prettier had broken a member of the browser protocol over several lines. **These two were missed**: they need no
database, and the first run did not run that file. It belongs to every change of the browser protocol.

| finding | result |
|---|---|
| R-M1; CI | five kinds without a version |
| R-M2, A-M5, A-M6, A-L11: the manifest | refused where it is wrong, incomplete or contradicts a body or an accepted record (ADR-298 §1) |
| R-M3, A-H1, A-M6: attachments, groups, the base | groups are listed as groups; an attachment has everything it rests on (§2) |
| A-H2; R-m1, A-M1 | an unread root and a parent that nobody read are not complete (§3, §4) |
| R-M4, A-H3, A-L7: causes | all shown causes first, then one row or `Unclassified` (§5) |
| A-M2; R-m2, A-L5, A-L6 | malformed roots refused; damaged closures and domain edges unread or uncovered (§6) |
| A-M7; A-M8; A-M9, R-m6, A-M10 | §7; §8; §9 |
| A-M11, A-M3, A-L3; A-L1, A-L4 | limits and roots of a question (§10) |
| R-M5 | behaviour kept, claim corrected, cost in D-RES04A-4 (2) |
| A-M4, A-L2 | receipts judged for all they name; what the protocol prints is D-RES04A-7 |
| A-L8, A-L9, A-L10, R-m7 | grouped once; the database adds the octets up; a row too long is a typed refusal |
| A-M12, R-m3, R-m4, R-m5, R-m8, R-m9; survivors; doubles | tests, words and records; the records of `LineageWorld` follow the SQL |

**Decided differently from the brief: nothing.** One reading beyond it: an edge under another selector than the body's is kept whatever its role (§1).

**Slip:** once this round `pytest --collect-only` was run on one file directly and not through the shared runner. No test and no database ran.
The formatter was once run over all of `docs/build/reports/` and changed other tickets' files. They were restored from the commit before anything was committed.

### Evidence of repair round 1

- `make lint`: passed whole (exit 0).
- Offline, by the shared runner: causal lineage, semantic acceptance and reconciliation 821 passed; provenance, five workbench suites and the browser protocol 646; canonical commits, content, normalization and their routes 1,139;
  the whole-tree scans (architecture, egress boundary, disabled kernel, review checker) 745. In the first run of the scans one failed: the list of names that the lineage may take from the acceptance package was out of date. It was corrected, and that file passed.
- Chromium: `artifact-lineage` and `barrier-impact`, 6 passed.
- Removal mutants without a database: 213 of 213 killed. In the first run 9 survived; each has a test now and was run again. One more could change nothing and was removed from the list.
- The probes of both reports: 67 of 69 failed on f885c03c, 60 of 69 pass now. The other 9 are explained below.
- **PostgreSQL: not run here.** Two guarded tries were refused with 75 (28% and 25% of memory free, 35 needed). Hosted CI ran the first run's cases (24 of 26 passed). This round's code, its 5 new cases and the 13 mutants of the SQL wait.
- Validator (CI-pinned) against origin/stevenvitali/enargeia-v09-res01c: no violations in tree mode (its warnings are about older tickets) and none in range mode (0 warnings).
- ci: pending (coordinator records at push)

**The 9 probes that still fail**, and why each may:

| probe | why |
|---|---|
| a root without a version, or with a space after it | refused with a code; the probe asks for an answer |
| a root `01` | another record (ADR-298 §6) |
| a later record as the parent of an earlier one | its double has not the columns that the new query reads; `test_claims.py` has the case |
| a withheld link between two answers | the decision on R-M5: the behaviour stays |
| the versionless kinds | asserts the old wrong expectation |
| a replay and the status route name what is withheld | D-RES04A-7 |
| a lineage deeper than its limit | 422 now, by the decision on A-M11; the probe asks for an answer |
| a withdrawn selection blocks the output | no release path asks a plan yet (D-RES04A-6) |

## Repair round 2 (2026-12-31T21:43:13Z, branch `res04a-fix2` from 599be132, ADR-299)

Input: the re-review of 599be132, READY WITH MINORS (2 minor, 3 nits), and the coordinator's five decisions. Before the push of round 1 the coordinator had found and corrected a query that PostgreSQL refuses (e1889769): no offline test could see it.

| finding | result |
|---|---|
| 1: one edge stated by anybody made a record count as read | corrected in the graph; `impact` and the oracle judge it separately (ADR-299 §1) |
| 2: later parents of earlier support, cycles through stored rows | not judged, and now said so in `claims.py`, AGENTS, ADR-299 §2 and D-RES04A-1. A refusal would also refuse a true restatement |
| 3: the F3 name of a handle evaded the role check | one name for role, kind and scope (§3) |
| 4: an absence whose comparison nobody made | words (§5). Nothing is held too little: the evidence is about a record that was not seen |
| 5: a model that a closure lists | words, in `nodes.py` and §4 |

**Correction, 2026-12-31T21:43:13Z:** the table of the 9 probes above says that "the versionless kinds" fails because it asserts the old wrong expectation. It fails earlier, with `dependency_digest_differs`, because the digests of its fixture disagree with the body. The expectation that it goes on to assert is wrong as well.

### Evidence of repair round 2

- `make lint`: passed whole (exit 0).
- Offline, by the shared runner: causal lineage, semantic acceptance, reconciliation, provenance and the disabled kernel 1,039 passed; all workbench suites 2,048; `tests/architecture` 363.
- Removal mutants without a database: the 14 that are new or whose code changed were run, all killed. The other 207 were not run again.
- The re-review's own probes: the two for findings 1 and 3 failed on 599be132 and pass now, as does its case with a later change. Seven others still fail: one about the path identifier, five for what ADR-299 §2 leaves as it is, and one for §4.
- **PostgreSQL: not run here.** The one guarded try was refused with 75 (24% of memory free, 35 needed). The one new query and the two extended database cases were only read against the DDL. 69 cases of the three files and 14 mutants of the SQL wait.
- No browser test ran: neither a view nor the wire changed.
- Validator (CI-pinned) against origin/stevenvitali/enargeia-v09-res01c: no violations in tree mode and in range mode.
- ci: pending (coordinator records at push)

## 2026-12-31T21:47:29Z — coordinator check of repair round 2, and the database evidence of round 1

- Hosted CI 53033088486 on 599be132 (repair round 1) passed in 64 minutes: Python 17229 passed, 3 skipped, with every database case of this ticket; checker 356; Chromium 185; validator clean in both modes.
- The focused re-review of round 1 was READY WITH MINORS on condition of that run, so there is no third review. The coordinator read the engine code of 599be132..d465b164 in full and ran causal lineage, semantic
  acceptance, reconciliation, provenance, the workbench, the disabled kernel and the architecture tests offline: 3450 passed.
- Not run: the 14 removal mutants that need PostgreSQL; round 2's one new query and its two extended cases on a database, until CI on this head.
