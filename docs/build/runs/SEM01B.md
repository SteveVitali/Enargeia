# SEM01B — Source meaning profiles and evidence-backed knowledge packages

Spec: docs/tickets/132_SEM01B__source-meaning-profiles-and-evidence-backed-knowledge-packages.md (incl. the 2026-12-24T12:46:32Z coordinator dispatch note)
Base: 12489cf5 (the coordinator's SEM01B dispatch on the SEM01A tip 47007557)
Branch: sem01b-work (worktree /Users/stevenvitali/Enargeia-wt/sem01b); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T12:53:55Z
Closed: 2026-12-24T13:35:00Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem01b.md, worker-common.md), the ticket in
full with its dispatch note, the packet companions (requirements, requirements-owner, interface-contracts,
owner-sections in full; contract.factored.json decoded in full: 115 selections, delegated edges, URI
bindings), the LEDGER head through OPEN FINDINGS and the last PHASE LOG entries, manifest row 132 and
its global sections (How to build, phase gates, cross-cutting invariants, operating rules),
architecture.md and conventions.md, and the whole DEFERRALS file (read in full by a read-only helper
whose report listed every row naming SEM01B, profiles, packages, review kinds, the evidence view,
ontology, F6, platform scope, grants and the bundle; rows below).
Rule slips: ACTIVE_WORK.md and EXECUTION_PROTOCOL §2 were not re-read; the manifest's "Spec amendments
applied", "Decomposition decisions" and "Plan extensions" sections were not read.

## Deferrals read

D-DISC01A-3 (names SEM01B: first registered semantic review kind), D-SEM01A-2 (trigger names SEM01B),
D-SEM01A-5 (`profile_ref`/`knowledge_package_refs` readings), D-SEM01A-1, -3, -4, -6..-10, D-FUND05-1, -4,
-5, -6, -7, D-ADMIN01B-1, -2, -4, D-ADMIN01A2-2 (bundle; dependants D-DISC03A-6/-7, D-DISC03B-6, D-DISC04-6,
D-DATA02A-5, D-DATA02B-7, D-DISC03C-7, D-SEM01A-6), D-DISC01A-5, D-DISC01B-11, D-OPS03-3, D-OPS03-10,
D-OPS02-1 (F-018), D-AMEND01-2, D-CODEORG01-2, D-REPAIR01B-1, D-DISC03C-2, D-DISC01A-8, D-DISC02-5, D-SEM00F-1/-2.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-SEM-0002 | MET-ENGINEERED / fixture-verified (C202 source meaning profiles keep unresolved, hypothesis and contradicted claims; evidence only from a cited, current SEM01A view; independent review through the one shared handler needs a validated view; SEM-C02 over the shared protocol); mounted-panel, staging and live legs D-SEM01B-2 |
| REQ-P2-SEM-0004 | MET-ENGINEERED / fixture-verified (C202 knowledge packages over exact, served ontology versions and exact artifact versions; retrieval in C202 precedence with contrary hits, unsearched space, no-candidate and truncation named, full bodies inspectable; SEM-C03 over the shared protocol); mounted-panel, staging and live legs D-SEM01B-2 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_profile_claims.py (unresolved and contradicted claims kept; hypothesis-as-documentation, contradiction without contrary, unsupported, resolved-but-required, authored activation and evidence outside the view refused), test_profile_review.py (approval needs a proposed head, a validated view and every claim's evidence in it; author refused; needs_evidence/reject recorded), test_intake_evidence.py (the real SEM01A views: an assembled view cannot be approved; a withdrawn use is refused) |
| AC2 | fixture-verified | test_package_versions.py (exact ontology version resolved and served, artifact digest, definition conflict, overlay scope, manifest entries in the package, immutable versions, retire), test_retrieval.py (precedence, counterexamples as contrary, `embedding_not_executed`, out-of-scope, no-candidate, truncation by entries and bytes, `instruction_authority` false, full bodies) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM01B-2 (measured need 206 gzip bytes, 6 left) | tests/engine/workbench/semantic_knowledge/ (binding of the 14 routes; typed 503 with no owner; empty complete lists; create/propose/review/history; package create/propose/retrieve/retire/history; 400/403/404/409/410/412/422 with field pointers; unknown authority 503; another tenant 404; tenantless 403 `platform_scope_required`; lost answer `outcome_unknown` with lookup `unknown`; same key same operation) |
| AC-AUTH | engineered | test_materialized_closure.py: every `$ref` of the SEM01B roots resolves to a packet selection with exactly its current body (64 definitions, 0 missing producer bodies) |
| universal | locally-green | commands below; ci pending |

## Plan

1. Library `engine.semantic_knowledge` (vocabulary, records, documents, profiles with the review target,
   packages, retrieval, intake evidence) with its tests and the closure test (daf04bfb).
2. Workbench owner `engine.workbench.semantic_knowledge`, view, routes, runtime and dispatch wiring and the
   route tests (b4faccdb, e4f61ba5).
3. Removal pass on an isolated copy; ADR-178; DEFERRALS; AGENTS note; closeout.

B45 layout preflight: the new code follows docs/engineering/architecture.md and conventions.md (named by
responsibility, nothing under `engine/semantics`; the layer is in the dependency-rules table, the module map
and the review checker in the same change; `check_review.py live` PASS).

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 393 files |
| `pytest tests/engine/workbench tests/architecture tests/engine/semantic_intake tests/engine/semantic_knowledge tests/engine/review_decisions` | 2148 passed, 0 skipped (15 min 34 s; PostgreSQL throwaway container) |
| `pytest tests/engine/semantic_knowledge tests/engine/workbench/semantic_knowledge tests/architecture/test_dependency_rules.py` (after the last test edits) | 171 passed |
| Bundle measurement (scratch build, esbuild as `npm run build`, gzip level 6) | a minimal SEM-C02/C03 `RecordPanel` configuration adds 206 bytes (149,860 -> 150,066); not shipped (D-SEM01B-2) |
| build-memory validator (pin ca89962), tree and history `--range 47007557..HEAD` | results in the PHASE LOG done entry and the hand-back |

The frontend is unchanged, so no frontend unit or Playwright run was needed.

## Mutants (isolated copy /private/tmp/claude-501/s/634250339942/scratchpad/sem01b-mut/tree, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/sem01b-mut/tree/engine/__init__.py; runner sem01b-mut/run.py, log mutants.log)

27 of 27 killed after one added test. m01 hypothesis as documentation, m02 contradiction without contrary,
m03 required-but-resolved claim, m04 unsupported claim, m05 authored activation, m06 evidence outside the
view, m07 review needs a validated view, m08 only a proposed version is reviewed, m09 ontology version not
served, m10 ontology version unresolved, m11 artifact unresolved, m12 definition conflict, m13 unscoped
overlay, m14 manifest entry outside the package, m15/m15b retired blocks transitions, retrieval and
revision, m16 retire needs a disposition, m17 embedding never executed, m18 counterexamples are contrary,
m19 truncation named, m20 intake use not current, m21 owner tenantless 403, m22 typed concept query, m23
target kind, m24 target head (stale 412), m26 decisions in the profile history. m25 (no basis on a
proposal) survived the first pass. `test_a_proposal_takes_no_basis` was added: it failed for the wrong
reason at first (an incomplete ref, 400), was fixed, and then kills m25 for the right reason (the mutant
answers 202).

## Fixes and changes outside the new packages

- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the routes, the `semantic_knowledge` runtime
  field (`None` shipped), its purpose and installed checks.
- `tests/support/semantic_knowledge.py`: `knowledge_grant`, `KnowledgeProvider`, `KnowledgeWorld.tenant`.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable profile/package store | D-SEM01B-1 |
| SEM-C02/C03 panels (206 B needed, 6 B left) and browser/staging legs | D-SEM01B-2 (with D-ADMIN01A2-2) |
| Retrieval trace read route (E201 has none) | D-SEM01B-3 |
| Production artifact source; runtime connection | D-SEM01B-4 |
| Readings to confirm | D-SEM01B-5 |
| Durable review book; other review kinds | D-DISC01A-3 PARTIAL |
| Intake citing a profile or package in an assembly | D-SEM01A-5 (unchanged; consumer edge) |
| Shared-protocol same-key replay after a denial | D-SEM01A-9 (unchanged) |

## Repair round 1 (ADR-179)

Branch: sem01b-fix1 (worktree /Users/stevenvitali/Enargeia-wt/sem01b), round diff base aa381c46 (the PR #77 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Inputs: the independent review (CHANGES REQUIRED: MAJOR-1, MINOR-1..5, NIT-1..5) and the adversarial audit
(findings 1-14; its probes reused as shipped tests where they fit). Read: the repair brief and the common brief,
the AGENTS SEM01A/SEM01B notes, ADR-178, the ticket's ACs and dispatch note, the SEM01B DEFERRALS rows, C202
`DomainKnowledgePackage`, `SemanticMappingProfile`, `EvidenceRef`, C201 `WorkloadBinding`, E201
`KnowledgeDefinition`, `RetrievalManifest`, `EvaluationRubric`, 07 §3, §4 and §4.1, the review book, the
ontology registry and the SEM01A use judgement. Rule slips: the full DEFERRALS file, SETUP.md, worker-context.md
and the manifest's global rules were not reread (selective reads for a bounded repair).

### Requirements (amended by this round)

| id | disposition |
|---|---|
| REQ-P2-SEM-0002 | unchanged: MET-ENGINEERED / fixture-verified (now also: evidence classes per basis, references resolved, approvals record the required unresolved claims, one decision per version, reads re-judge use) |
| REQ-P2-SEM-0004 | **PARTIAL** (was MET-ENGINEERED): met-engineered / fixture-verified for the owned legs (packages, contrary-first bounded retrieval naming unsearched, truncated and withheld space, profiles carrying join proposals by exact resolved ref, never approving them); the join-contract semantics legs are D-SEM01B-6; panels D-SEM01B-2 |

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-1 / audit 1 | counterexamples charged to the bounds first; `truncated_contrary`, `contrary_complete`, `contrary_incomplete`; unit "contrary incomplete: K not returned" | test_retrieval.py::test_entries_past_a_bound_are_named_truncated (corrected, flagged ADR-179 §9), test_retrieval_contrary_and_currency.py::test_a_bound_never_drops_*, ::test_contrary_hits_past_the_bound_*, ::test_a_byte_bound_*, test_read_and_owner_guards.py::test_a_retrieval_unit_names_* | R1a, R1b, R1d killed |
| audit 2 | `_declared` looks up counterexamples first; double declaration refused | ::test_a_counterexample_also_declared_elsewhere_is_contrary, test_package_member_rules.py::test_an_artifact_is_declared_in_one_member_only | R1c, R2b killed |
| audit 3 | `MEMBER_KINDS` per member | test_package_member_rules.py::test_each_member_takes_only_its_own_kind[4], ::test_every_member_kind_is_accepted | R2a killed |
| audit 4 | manifest tags: types of cited modules; a definition's own concept | ::test_a_manifest_tag_is_the_definitions_own_concept, ::test_a_manifest_tag_is_a_type_of_a_cited_module | R2c, R2d killed |
| audit 7 / review N5 | conflict over `MEANING_MEMBERS`; overlays scoped, refining, non-conflicting | ::test_two_definitions_differing_in_any_meaning_member_conflict[5], ::test_definitions_differing_only_in_name_*, ::test_an_overlay_refines_*, ::test_an_unscoped_overlay_*, ::test_overlapping_overlays_that_differ_conflict[2] | R2e, R2f, R2g, R2h killed |
| review MINOR-1 / audit 5 | `retrieve` re-resolves and asks `is_served` (409) | test_retrieval_contrary_and_currency.py::test_retrieval_after_the_module_stops_being_served_is_refused | R3 killed |
| review MINOR-2a | `SourceProfiles.current_use` on item/history reads (403), list omits (partial) | test_read_and_owner_guards.py::test_profile_reads_are_403_*, test_profile_guards.py::test_current_use_is_judged_again_at_read | R4a, R4a' killed |
| review MINOR-2b | `EntryUse` seam; `DeskEntryUse` through `engine.use_policy.evaluate_use`; withheld entries; no judge 503 | ::test_an_entry_whose_use_is_not_permitted_is_withheld_*, ::test_without_an_entry_use_judge_*, ::test_the_desk_entry_use_evaluates_* | R4b, R4b', R4b'' killed |
| review MINOR-3 / audit 6 | `BASIS_CLASSES`; `evidence_both_ways` | test_profile_guards.py::test_a_basis_needs_an_item_of_its_own_evidence_class[4], ::test_a_basis_with_its_class_is_kept[3], ::test_one_item_never_both_* (and test_profile_claims.py input changed, flagged) | R5a, R5b killed |
| review MINOR-4 / audit 8, 11 | `ProfileReferences` for the four members; rubric re-resolved at review; approvals name `claim_obligation`s; REQ-0004 PARTIAL + D-SEM01B-6/-7 | ::test_an_unresolved_reference_is_refused[4], ::test_without_a_reference_seam_*, ::test_an_approval_records_every_required_unresolved_claim, ::test_a_rubric_that_no_longer_resolves_*, ::test_reviewed_needs_its_rubric_to_resolve, test_read_and_owner_guards.py::test_an_approval_without_the_required_* | R6a-R6d killed |
| audit 9 | snapshot body must equal the decided version's | test_profile_guards.py::test_a_reviewed_snapshot_never_carries_over_to_a_rewrite | R7a killed |
| audit 10 | `single_decision` checked under the book's lock | ::test_two_concurrent_opposite_reviews_record_one (two threads, barrier) | R7b killed |
| audit 12 | lone surrogates / NUL / non-JSON seam bodies typed; bounds and priority <= 2^53-1 | test_package_member_rules.py::test_a_seam_body_that_is_not_plain_json_text_is_refused[2], ::test_a_seam_body_that_turns_bad_*, ::test_huge_manifest_integers_are_typed_refusals[4], ::test_a_lone_surrogate_in_a_library_package_body_* | R8a, R8b, R8c, R8f killed |
| audit 13 / review N1 | concepts checked against the module's types (422), deduplicated | test_retrieval_contrary_and_currency.py::test_a_concept_of_a_cited_module_that_is_not_its_type_is_refused[3], ::test_a_repeated_concept_* | R8d, R8e killed |
| review MINOR-5 | tests for M02, M06, M07, M08, M09, M12, M14 | test_read_and_owner_guards.py (checkpoint, ETag, item query, pagination bounded walk, installed), ::test_the_higher_priority_counterexample_*, ::[permits/permit/extra] | all 7 killed |
| audit 14 | not changed (shared transport): D-SEM01B-8 with measured 17,727-byte profile and 22,112-byte retrieval | — | — |
| review N2, N3, N4 | not addressed (NITs): manifest `schema_uri` unchecked; a non-author proposer may review; M11/M15 equivalent or race-only | — | — |

Fail-before on a `git archive aa381c46` copy: the corrected truncation test fails on the base (2 failed:
`[limits0-1]`, `[limits1-0]`); the four new test files cannot be collected on the base (the APIs they test do
not exist: `claim_obligation`, `DeskEntryUse`, the seams), so their assertion-level evidence is the removal
mutants. Mutants: one per fix plus the reviewer's seven, each a single replacement on an isolated `git archive`
copy of 0aca7dd6 (engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/sem01b-fix1/head/engine/__init__.py;
runner sem01b-fix1-tools/mutate.py): 39 of 39 killed. M12 first hung the unbounded pagination walk (run killed
by its PID); the walk is now bounded and M12 was re-run: killed by ::test_a_list_pages_through_every_profile_once.

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, mypy 394 files, wire check, ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 394 files |
| `pytest tests/engine/semantic_knowledge tests/engine/workbench/semantic_knowledge tests/engine/semantic_intake tests/engine/review_decisions tests/architecture` | 641 passed, 0 skipped (PostgreSQL through Docker, 26 GB free) |
| frontend | unchanged (no file under `frontend/`); bundle stays 153,594 of 153,600 |
| build-memory validator (pin ca89962), tree and `--range 47007557..HEAD` | see the PHASE LOG entry |

## Repair round 2 (ADR-180, narrow)

Branch: sem01b-fix2 (worktree /Users/stevenvitali/Enargeia-wt/sem01b), round diff base 8a701f74 (the PR #77 head
after repair round 1). Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Input: the focused re-review of round 1 (READY WITH MINORS: MINOR-1..4, NIT-1..7) and its probes. Read: the round-2
brief and the common brief, the re-review report, ADR-179, the SEM01B DEFERRALS rows, C202
`DomainKnowledgePackage`/`SemanticMappingProfile`/`SemanticEvidenceView`/`Scope`, E201 `KnowledgeDefinition`/
`RetrievalManifest`/`Ref`, F1 `UseScope`/`UseEvaluation`/`LifecycleTransition`, 07 §3, the desk's use reviews and
SEM01A's `target_head`. Rule slips: the full DEFERRALS file, SETUP.md, worker-context.md and the manifest's global
rules were not reread (selective reads for a narrow repair). Requirement dispositions are unchanged.

### Repair table (round 2)

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MINOR-1 | every declared counterexample indexed with a concept tag (`counterexample_unindexed`) covering the concept of each citing definition (`counterexample_concept_mismatch`); at retrieval `unindexed_contrary`, `contrary_complete` false | test_counterexample_and_use_scope_binding.py::test_a_declared_counterexample_the_manifest_never_lists_is_refused, ::test_a_counterexample_listed_without_a_concept_tag_is_unindexed, ::test_a_counterexample_is_tagged_with_the_concept_of_each_definition_citing_it, ::test_a_counterexample_that_stops_being_indexed_makes_the_contrary_space_incomplete, ::test_a_retagged_counterexample_is_unindexed_only_for_what_it_is_about | F1a-F1e killed |
| MINOR-2 (exact part) | `use_scope_ref(review)`: id, `USE_SCOPE_VERSION`, `body_sha256` of the recorded F1 `UseScope`; otherwise `use_scope_not_exact`. Coverage of artifact, source and act: a reading on D-SEM01B-5 | ::test_the_desk_entry_use_resolves_the_use_scope_by_id_version_and_digest (and test_retrieval_contrary_and_currency.py::test_the_desk_entry_use_evaluates_* input changed, flagged) | F2 killed |
| MINOR-3 | `target_head` calls `current_use` (403) | test_read_and_owner_guards.py::test_a_withdrawn_profiles_precondition_read_is_403_not_its_head | F3 killed |
| MINOR-4 | profile scope within the view's (`scope_beyond_view`), workload equal (`workload_binding_differs`); D-SEM01B-7 corrected by a dated note (stays OPEN: the production reference source) | test_profile_guards.py::test_a_profile_scoped_beyond_its_view_is_refused[8], ::test_a_profile_scoped_within_its_view_is_kept, ::test_a_profile_whose_workload_differs_from_its_views_is_refused | F4a-F4d killed |
| NIT-1..7 | not addressed (outside the narrow brief) | — | — |

Fail-before at 8a701f74 plus the new tests (scratchpad sem01b-fix2-failbefore.txt): the 8 scope cases, the workload
case and the precondition test fail (10 failed, 29 passed); the new library file cannot be collected on the base
(`use_scope_ref`/`USE_SCOPE_VERSION` do not exist), so its assertion-level evidence is the mutants and the
re-review probes: P1, P6 and r1 now fail at the fix (P2 still passes: its fixture definition cites no
counterexample, so the packet binds nothing; the cited case is the new mismatch test). Mutants: 11 single
replacements on isolated `git archive e76b1862` copies, run from inside the copy (engine.__file__ =
/private/var/folders/0r/…/T/rr-<id>-…/engine/__init__.py for each; runner sem01b-fix2-mut/mutate.py): 11 of 11
killed.

### Repair round 2 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 394 files |
| `pytest tests/engine/semantic_knowledge tests/engine/workbench/semantic_knowledge tests/engine/review_decisions tests/architecture tests/engine/semantic_intake` | 658 passed, 0 skipped (in process: no `pg`-marked test is selected, no container) |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (pinned agent-skills-new copy), tree and `--range 47007557..HEAD` | see the PHASE LOG entry |
