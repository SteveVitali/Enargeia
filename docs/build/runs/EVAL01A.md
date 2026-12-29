# EVAL01A — Frozen frames, independent labels and exact rubric/policy authoring

Spec: docs/tickets/142_EVAL01A__frozen-frames-independent-labels-and-exact-rubric-policy-authoring.md (incl. the 2026-12-28T22:22:37Z coordinator dispatch note)
Base: 2803da91 (the coordinator's EVAL01A dispatch on the OPS04 tip 4cb858d7)
Branch: eval01a-work (worktree /Users/stevenvitali/Enargeia-wt/eval01a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No model is called.
Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-28T22:30:53Z
Closed: 2026-12-28T23:03:44Z

## Inputs read

AGENTS.md (through the OPS04 repair round 1 note), docs/build/planning/v09/SETUP.md, worker-context.md, the
MANIFEST global rules and rows 142/143, the ticket contract and its 2026-12-28T22:22:37Z dispatch note, the
complete EVAL01A packet (normative.json decoded by its own rule, prose.md, requirements.json,
requirements-owner.json; provenance.json as metadata), the LEDGER head, OPEN FINDINGS and last PHASE LOG
entries, the precedent owners (SEM03A `engine.workbench.task_configuration`, DISC03A
`engine.workbench.native_contracts`), `engine.workbench.commands` (dispatcher, submission, service, wire),
`engine.workbench.registration.require_operation`, `engine.security.permissions` (authoring table).

## Deferrals read

DEFERRALS.md header and rules, and every row naming EVAL01A, EVAL01, evaluation, rubric or REQ-QUALITY
(grep; none names EVAL01A). D-OPS03-3 (P11 evaluation artefacts) gets a note; D-SEM03A-5 (non-binary
decimals at the transport) applies unchanged. Rule slip, recorded: the 641 KB file was read by header and
search, not line by line.

## Requirements

REQ-QUALITY-0001 (sole owner EVAL01A): met-engineered / fixture-verified at the library and direct-HTTP
layers; staging, live and human layers open (D-EVAL01A-3, D-EVAL01A-4).

## Acceptance criteria

- AC1 (engineered): MET at the library and direct HTTP. The fifteen owned operations have one owner
  (`EvaluationDesignOwner`, seven `with_handler` handlers, six `with_kind` authored kinds, eight reads), the
  typed refusals, purpose, tenant, head and current-authority checks; honest disabled state: every route is a
  typed 503 in the shipped runtime. Co-delivered UI: not mounted (F-054) → D-EVAL01A-3.
- AC2 (fixture-verified): MET. Positive and adverse oracles run through the implemented entry points
  (library and mounted HTTP); 19 removal mutants of decisive guards are all killed.
- AC3 (staging-verified): NOT MET → met-engineered(D-EVAL01A-3).
- AC4 (human/keyboard/assistive, admitted sources): open → met-engineered(D-EVAL01A-4).
- AC5 (universal gate): see the gap table.

## Plan

`engine/evaluation_design/` (vocabulary, documents, records, freezing, registry) and
`engine/workbench/evaluation_design/` (owner, projection), view, routes, runtime wiring and the architecture
tables; tests by behaviour; ADR-225.

## Commands and results

- `make setup` exit 0; `engine.__file__` = the worktree.
- `make lint` exit 0 (ruff, format, mypy 527 files, wire check, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- Offline `pytest -m "not pg"` tests/engine/evaluation_design + tests/engine/workbench/evaluation_design:
  110 passed. Neighbours tests/engine/workbench tests/engine/evaluation_design tests/architecture
  tests/harness `-m "not pg" -x`: exit 0 (1 skip: Linux-only harness check).
- No PostgreSQL test was added or run (the store is in process, D-EVAL01A-1); no guarded run was needed.
- Fail-before: the new tests on a git archive of 2803da91 fail at collection
  (`ModuleNotFoundError: engine.evaluation_design`).

## Mutants (isolated git archive copy under the session scratchpad, `.venv` symlinked, engine.__file__ inside the copy; removed after)

Killed 19/19: independent freezer, appointment required, unaccounted opportunities, dependence overlap,
undefined threshold, independent adjudicator, evidence accessible, never supersede another, authored CAS,
owner purpose, disagreement required, model proxy not independent, contamination derived, omitted in
denominator, evidence named in workload, inputs still current, frozen once, excluded opportunity (survived
first; a test was added, then killed).

## Fixes and changes outside the new packages

`engine/workbench/routes.py` (`EVALUATION_DESIGN_ROUTES`), `runtime.py` (purpose, field, `installed`),
`views/dispatch.py`; `tests/architecture/test_dependency_rules.py`, `docs/engineering/review/module-map.json`,
`docs/engineering/architecture.md` (new layer `evaluation_design -> codec`, edge `workbench ->
evaluation_design`). No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-EVAL01A-1 |
| Actual appointments (H103) and evidence access seams | D-EVAL01A-2 |
| Mounted panel (F-054) and AC3 staging | D-EVAL01A-3 (with D-ADMIN01A2-2) |
| Human, keyboard, assistive, admitted-source legs | D-EVAL01A-4 |
| Readings (workloads as frame StatusDocuments; bare frame/label reads; Problem has no guard) | ADR-225 §9, for the operator |
| Non-binary decimals at the transport (e.g. 0.95) | D-SEM03A-5 (unchanged) |
| P11 evaluation-artefact layer adapter | D-OPS03-3 (note) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 142 | added once the PR exists (BM-INDEX-01; the validator refuses a row without a real PR) |


## Repair round 1 (recorded 2026-12-29T01:36:47Z, eval01a-fix1 from b534473c; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the review's 4 MAJOR and 8 MINOR and the audit's 2 HIGH, 8 MEDIUM and 3 LOW findings (briefs/eval01a-fix1.md). ADR-226.

| Finding | Fix | Regression |
|---|---|---|
| audit H1 | freezer independent of every input, each pinned (`independent_freezer_required:<input>`), earlier versions too | `test_freeze_inputs_and_denominator.py` (independence ×11 + earlier version) |
| audit H2 / MAJOR-2 | the frozen corpus over `e201_eval_1?filter_ref=` and `e201_eval_2` (StatusDocument members) | `test_corpus_and_body_routes.py`; `test_design_routes.py` journey over HTTP alone |
| MAJOR-1 | `fullmatch`; integral numbers are integers; corpus adds `"f"*64+"\n"` and `120.0` | `test_closed_decoders.py` |
| MAJOR-3 / audit 9 | tests for every surviving mutant | mutants below |
| MAJOR-4 | REQ-QUALITY-0001 PARTIAL; D-EVAL01A-5 | PR body, DEFERRALS |
| M1 | `rules_empty`; reasons and rule pointers kept; zero included refused (`denominator_undefined`) | freeze tests |
| M2 | empty required stratum `inconclusive` | `test_a_required_stratum_with_no_opportunity_is_inconclusive` |
| M3 | `dependence_unverifiable:<dim>` | freeze tests (cluster, family, source) |
| M4 | label sets by complete typed identity; independence over every form | `test_protected_labels_and_counting.py` |
| M5 | `label_readable`; route 404; workload hides unreadable label IDs | protected-label and route tests |
| M6 | freezer reads manifest evidence; kept in the record and named per reader | freeze and corpus tests |
| M7 | promotion predicate checked at freeze | promotion tests (3) |
| LOW/MINOR | revoked/model_proxy never count; `command_reused`; readings D-EVAL01A-6; D-SEM01B-8 note; NUL/deep/oversized 400; domain→family_id (ADR-226 §8); undefined nulls named; lost freeze/adjudication answers; exact 404; `freeze_blockers` under the lock; dead supersede rubric check removed | the three new test files |

Changed assertions (intent kept; ADR-226 §11): the synthetic inclusion rule set holds one rule; the synthetic metric is `precision at_least 0.5`; a second world over one registry offsets its command IDs; the strata assertion pops `ref`; route label reads are made by the labeler; the cross-tenant freeze asserts exactly 404.

### Verification (repair round 1)

- make lint: exit 0. Offline (`-m "not pg"`, one process): tests/engine/evaluation_design + tests/engine/workbench +
  tests/architecture 1981 passed (426 PostgreSQL deselected); the two EVAL01A suites 168 passed.
- Fail-before: on a `git archive` copy of b534473c with the repaired tests (engine from the copy), 52 failed and 116 passed
  in the two suites. Every finding's regression fails. The new tests that pass there are pins of guards that already existed,
  and their evidence is the mutant that kills them: the minimum-sample floor (R03/A20), the floor boundary (R04), the
  current sub-inputs (R10), strict before/after (R11/A3), extra readouts (R05/R14), source revisions (R02/A9), contrary
  evidence (A12), unknown access (R09), the body query (A22), naive datetimes (A11), the frame author's own code, a complete
  manifest, domain by family, the 410 cursor, the oversized body, a lost freeze and distinct label sets.
- Removal mutants on a `git archive` copy of HEAD (engine from the copy; plain pytest; one at a time): the review's 18, the
  audit's 22 and this round's 36, **72/72 killed**, plus 4 equivalent:
  - R13/A14: the superseded-label progress filter is equivalent, because a superseded label is never current;
  - R08/A17: the supersede rubric check is unreachable, and it was removed (ADR-226 §10).

  Of the review's 10 survivors and the audit's 9, every non-equivalent one is now killed.
- No PostgreSQL test is added or run.
- Validator: see the PHASE LOG entry.

### Not done (repair round 1)

No PostgreSQL test is added or run (none touches the in-process registry). No full `make test` (CI is the full-suite gate). The readout, decision and reuse legs are D-EVAL01A-5; the readings are D-EVAL01A-6.


## Repair round 2 (recorded 2026-12-29T02:32:26Z, eval01a-fix2 from 8283e783; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the focused re-review's 2 MAJOR and 3 MINOR (briefs/eval01a-fix2.md; re-review mutants Q01-Q29). ADR-227.

| Finding | Fix | Regression |
|---|---|---|
| MAJOR-1 | a label is refused from a principal who adjudicated any form of the claim (`labeler_adjudicated_claim`) or read a label of it as adjudicator (`labeler_read_verdicts`; `EvaluationDesigns.read_label` records the read, and the owner's label read uses it); a labeler never adjudicates (unchanged), both orders pinned | `test_labeler_adjudicator_separation.py` (library), `test_label_separation_routes.py` (HTTP) |
| MAJOR-2 Q10 | every cross-tenant corpus read is 404; a `filter_ref` naming no frame of the caller's tenant is 404 (was an empty page) | `test_another_tenant_reads_no_corpus_member` |
| MAJOR-2 Q07 | test only | `test_the_corpus_names_only_the_labels_the_reader_may_read` |
| MAJOR-2 Q29 | test only | model-proxy, synthetic-expected and revoked tests in `test_labeler_adjudicator_separation.py` |
| MINOR-1 Q09, Q12, Q20/Q21 | tests only | `test_a_corpus_page_stops_before_its_byte_bound`, `test_evidence_of_an_excluded_opportunity_is_read_by_the_freezer_too` (×2), `test_progress_counts_only_labeled_members` |
| MINOR-2 | labels indexed by opportunity (`labels_on`, `labels_in`); note with the durable bound on D-EVAL01A-1 | the whole suite; mutants R2-6/R2-7 |
| MINOR-3 | dated status notes on D-EVAL01A-5 and -6 (append-only) | validator |

No existing assertion, fixture or digest changed.

### Verification (repair round 2)

- Offline (`-m "not pg"`, one process, `pgrep` checked first): tests/engine/evaluation_design + tests/engine/workbench + tests/architecture: 2001 passed, 426 deselected. The two EVAL01A suites: 188 passed.
- make lint: exit 0.
- Fail-before: on a `git archive` copy of 8283e783 with this round's tests (engine from the copy), 12 failed and 176 passed. Every MAJOR-1 regression (library and HTTP) and the Q10 test fail there. The 8 new tests that pass there pin guards that already existed (Q07, Q09, Q12 ×2, Q20/Q21, synthetic-expected, read-nothing, label-then-adjudicate). Their evidence is the mutants below.
- Mutants on a `git archive` copy of 39fa9744 (`.venv` symlinked, engine.__file__ inside the copy, plain pytest, one at a time; copy removed):
  - the re-reviewer's 12: Q01, Q02, Q04, Q06, Q07, Q09, Q10, Q12, Q20, Q21, Q23, Q29, **12/12 killed**;
  - one removal per fix: R2-1 (adjudicated-claim check), R2-2 (read-verdicts check), R2-3 (read not recorded), R2-5 (cross-tenant filter 404), R2-6 (labeled ignores the label index), R2-7 (workload labels truncated), **6/6 killed**;
  - total 18/18; R2-1..3 are also killed by the HTTP tests alone (3/3).
- No PostgreSQL test is added or run; no guarded run was needed.
- Validator: see the PHASE LOG entry.

### Not done (repair round 2)

No full `make test` (CI is the full-suite gate). The durable store of label reads is D-EVAL01A-1. The readings stay with the operator (D-EVAL01A-6).


## Repair round 3 (recorded 2026-12-29T03:30:28Z, eval01a-fix3 from 0c649e2f; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the second focused re-review's 2 MINOR (briefs/eval01a-fix3.md; probe H4, mutants S1-S10). ADR-228.

| Finding | Fix | Regression |
|---|---|---|
| MINOR-1 refs | the corpus names only the reader's own labels (related refs) and the workload only the reader's own labels' evidence omissions; nobody else, adjudicator included | `test_a_dictionary_over_the_served_corpus_recovers_no_verdict` (H4), `test_the_corpus_names_only_the_readers_own_labels` |
| MINOR-1 closure bit | the same corpus and workload shape before and after the set closes | `test_the_corpus_shape_does_not_reveal_that_labeling_has_closed` |
| MINOR-1 precondition | `target_head` of a label adjudication reads through `read_label` (recorded; refused → 404, no head, no ETag); owner `clock=` | `test_the_precondition_hands_a_label_head_only_through_a_recorded_read`, `test_a_refused_precondition_records_no_read` |
| MINOR-1 records | ADR-228 corrects ADR-227 §2/§3; no nonce needed (no digest reaches a non-reader); readings ADR-228 §6 (discovery), §7 (per-opportunity bar) on D-EVAL01A-6 (e) | records |
| MINOR-2 S5 | test only | `test_a_superseded_label_stays_indexed_once`; HTTP `test_the_workload_names_own_labels_on_every_opportunity_once` |
| MINOR-2 S7 | test only (reading ADR-228 §7) | `test_a_verdict_read_bars_that_claim_on_that_opportunity_only` |
| MINOR-2 S9 | test only | `test_labels_in_covers_every_opportunity_of_the_frame`; the HTTP test above |

Changed assertions (intent kept; ADR-228 §9): the route journey's adjudicator finds no label in the corpus and takes the IDs from the labelers' results; the labeler and the unappointed member are refused at the precondition (404) instead of at submission (403); the renamed corpus test names neither label to the adjudicator after closure; the labeler's 403 is asserted on its own label's adjudication.

### Verification (repair round 3)

- Offline (`-m "not pg"`, one process, `pgrep` checked first): tests/engine/evaluation_design + tests/engine/workbench + tests/architecture: 2014 passed, 426 deselected. The two EVAL01A suites: 196 passed.
- make lint: exit 0.
- Fail-before: on a `git archive` copy of 0c649e2f with this round's tests (engine from the copy), 7 failed and 189 passed. Every MINOR-1 regression fails there (H4, the closure shape, the two precondition tests, the renamed corpus test, the journey and the labeler-precondition test). The MINOR-2 tests pass there by design (the code was right); their evidence is S5, S7 and S9 below.
- Mutants on a `git archive` copy of 2f25eba4 (`.venv` symlinked, engine.__file__ inside the copy, plain pytest, one at a time; copy removed):
  - the re-reviewer's 10, S1-S10: **10/10 killed** (S5, S7, S9 by the new library tests);
  - one removal per fix: F1 (corpus refs of readable labels), F2 (workload omissions of readable labels), F3 (precondition ungated), F4 (precondition gated but unrecorded): **4/4 killed**. F2 first survived; the closure-shape test now cites another's hidden evidence (7ecfd4c8), and kills it;
  - total 14/14.
- No PostgreSQL test is added or run; no guarded run was needed.
- Validator: see the PHASE LOG entry.

### Not done (repair round 3)

No full `make test` (CI is the full-suite gate). Label-set discovery and the per-opportunity bar are readings for the operator (D-EVAL01A-6 (e)). The durable store of label reads is D-EVAL01A-1.
