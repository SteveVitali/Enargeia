# SEM01C — Mapping, join and ontology-extension review

Spec: docs/tickets/135_SEM01C__mapping-join-and-ontology-extension-review.md (incl. the 2026-12-24T22:17:16Z coordinator dispatch note)
Base: 64b277e1 (the coordinator's SEM01C dispatch on the SEM02A tip ded97844)
Branch: sem01c-work (worktree /Users/stevenvitali/Enargeia-wt/sem01c); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No mapping or join is executed.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized during the run, 3 compactions per the trace; the obligations carried forward)
Skills: implement-spec, build-memory (installed agent-skills ca89962; validator pin ca89962, ADR-173)
Started: 2026-12-24T22:17:54Z
Closed: 2026-12-25T06:24:33Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem01c.md, worker-common.md), the ticket in full
with its dispatch note, the packet companions (contract.factored.json: the C202 and E201 selections of the
closure; owner-sections.md, requirements.json, requirements-owner.json, interface-contracts.json), the LEDGER
head and the last PHASE LOG entries, manifest rows 135-136 and the global rules, architecture.md and
conventions.md, the landed owners this ticket consumes (engine.semantic_rules, engine.semantic_knowledge,
engine.review_decisions, engine.ontology, engine.workbench.commands and the SEM01B/SEM02A owners and tests it
follows as templates), the E201 catalog rows of the sixteen operations and the pinned review journey (its
`MappingProposal`, `JoinabilityProposal`, `ApprovedJoinContract`, `EmissionRule` and `SemanticRule` artifacts).
Rule slips: EXECUTION_PROTOCOL §2 was not re-read; DEFERRALS outside the named rows was read by search and
headings, not line by line.

## Deferrals read

D-DISC01A-3, D-DISC01A-5, D-SEM01B-6, D-SEM01B-7, D-SEM01B-8, D-ADMIN01A2-2, D-ADMIN01A2-3, D-ADMIN01B-4,
D-SEM03A-8, D-SEM02A-5, D-OPS03-10, D-FUND05-1..7; a search for SEM01C, mapping, join, joinability, ontology
extension, sem_c04, sem_c12 and e201_semantic_join found D-ADMIN01A2-3, D-ADMIN01B-4, D-SEM01B-6 and D-SEM01B-7.

## Requirements

REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (compound REQ-NORM-0001): each at the fixture layer through
AC1/AC2 below; runtime, source and human legs stay with their owners (DEFERRALS D-SEM01C-1..7).

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_mapping_edges.py (16: the six relations distinct; a broad/approximate edge never emits its narrower target and emits only a native value; unmapped relations null-target and abstain; exact relations need support; an extension draft is never a target; evidence in the view and on one side; selectors never both mapped and unmapped; scope within the view; expressions judged by the rule owner); test_mapping_lifecycle.py (9: propose of exactly the head, approval re-judges, join diagnostics guards then 503); test_ontology_extensions.py (15: local vs shared, two independent bases, signature through the ontology owner, breaking change needs migration, nearest refs exact, out of horizon never approved, local never registered, typed expected head, the target's readouts); test_closed_extension_decoder.py (4, schema-derived mutation oracle) |
| AC2 | fixture-verified | test_joinability_and_contracts.py (12: unknown cardinality/time/key authority block a proposed join, opportunity never reviewable, contract over the latest independent approval, never wider, structural key pairs, `pair_truth_not_reviewed`); test_pair_guard.py (8: null keys, ambiguity, fan-out, unknown time, key authority, endpoint type, admissible pair never truth) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM01C-5 (measured need 247 gzip bytes, 6 left) | tests/engine/workbench/semantic_proposals/ (29: the sixteen routes bound once with their permissions; typed 503 with no owner and installed only with the owner; create, list, item, history and revision of each family; empty lists complete; propose and review through the shared handler; join diagnostics typed 503; stale If-Match 412; denied permission 403; other tenant 404; tenantless 403; wrong-kind target 422; lost answer `outcome_unknown` with lookup `unknown`; unknown cursor 410; body sizes) |
| AC-AUTH | engineered | test_materialized_closure.py: the packet's materialized closure is exactly 69 bodies, every producer body present (0 missing), source SHA-256 values unchanged; `AuthoredDocument` is a delegated selected closed variant (ADMIN01, `OntologyExtensionDraft`); the stop condition did not trigger |
| universal | locally-green | commands below; ci pending |

## Plan

1. Shared helpers in the rule owner (decode, expression walk, citation judge), then the library
   `engine.semantic_proposals` (mappings, joins, contracts, pair guard, extensions) with its tests and the
   closure test.
2. Workbench owner `engine.workbench.semantic_proposals`, view, routes, runtime and dispatch wiring, direct-HTTP
   route tests and body-size measurements.
3. Removal pass on an isolated copy; ADR-188; DEFERRALS; AGENTS note; architecture guide; closeout.

B45 layout preflight: named by responsibility, nothing under `engine/semantics`; the layer is in the
dependency-rules table, the module map and the review checker in the same change; `check_review.py live` PASS.

## Test matrix

| behaviour | test file |
|---|---|
| AC-AUTH closure and source pins | tests/engine/semantic_proposals/test_materialized_closure.py |
| closed OntologyExtensionDraft decoder vs the oracle | tests/engine/semantic_proposals/test_closed_extension_decoder.py |
| mapping edges (AC1) | tests/engine/semantic_proposals/test_mapping_edges.py |
| mapping lifecycle and review | tests/engine/semantic_proposals/test_mapping_lifecycle.py |
| joinability proposals and contracts (AC2) | tests/engine/semantic_proposals/test_joinability_and_contracts.py |
| per-pair guard (AC2) | tests/engine/semantic_proposals/test_pair_guard.py |
| ontology extensions and adjudication | tests/engine/semantic_proposals/test_ontology_extensions.py |
| the rule owner's shared helpers | tests/engine/semantic_rules/test_shared_expression_helpers.py |
| SEM-C04 routes (AC-UI direct HTTP) | tests/engine/workbench/semantic_proposals/test_mapping_routes.py |
| join and SEM-C12 routes | tests/engine/workbench/semantic_proposals/test_join_and_extension_routes.py |
| owner guards (tenant, bounds, cursor, head) | tests/engine/workbench/semantic_proposals/test_owner_guards.py |
| transport limits (F-055) | tests/engine/workbench/semantic_proposals/test_request_size.py |

## Progress

- 2026-12-24T22:17:54Z — recovery reads; AC-AUTH closure computed from the packet (69 bodies, 0 missing): no stop.
- 2026-12-24 — library, owner, routes and tests implemented in WIP commits (cb283f87 onward).
- 2026-12-25T05:17:21Z — workbench suite green (1703 passed); removal pass 42/42 after four added tests;
  ADR-188, DEFERRALS section and AGENTS note.
- 2026-12-25T06:24:33Z — full `make test` once (one browser timeout under load, passes standalone); closeout.

## Commands and results

All runs with `UV_PROJECT_ENVIRONMENT=/Users/stevenvitali/Enargeia-wt/sem01c/.venv`, from the worktree, one pytest at a time; `df -g /` was checked first (18-22 GB free before each PostgreSQL or browser run).

| command | result |
|---|---|
| `make lint` | exit 0 (ruff check, ruff format --check, mypy strict, wire check, tsc, ESLint, Prettier, `check_review.py inventory`/`map`/`live` PASS) |
| `uv run --frozen mypy --platform linux` | 0 issues, 433 source files |
| `pytest tests/engine/semantic_proposals tests/engine/semantic_rules/test_shared_expression_helpers.py` | 116 passed, 0 skipped |
| `pytest tests/engine/workbench/semantic_proposals` | 29 passed, 0 skipped |
| `pytest tests/architecture tests/engine/semantic_proposals tests/engine/semantic_knowledge tests/engine/semantic_rules tests/engine/ontology tests/engine/review_decisions` | 1174 passed, 0 skipped (before the four removal-pass tests) |
| `pytest tests/engine/workbench` (PostgreSQL) | 1703 passed, 0 skipped (15:02) |
| `make test` (once, 2026-12-25T05:24:40Z..06:23:09Z) | exit 2: pytest 9218 passed, 1 skipped (`test_sandbox_runner.py` RLIMIT_AS is Linux-only, pre-existing); `test_check_review.py` 356 passed; frontend unit 246 passed, 0 failed, 0 skipped; headless browser 164 passed, **1 failed**: `source-records.spec.ts:74` timed out on a 5 s `toContainText` after 2.0 min under load (the next test in that file took 1.2 min); no frontend byte changed in this ticket |
| `npm --prefix frontend run test:browser -- tests/browser/source-records.spec.ts` (standalone rerun) | 3 passed (the failed test in 17.2 s) |
| fail-before on the base copy 64b277e1 (new tests copied in) | the new suites fail at collection: `ModuleNotFoundError: No module named 'engine.semantic_proposals'` (both conftests); `test_shared_expression_helpers.py`: `ImportError: cannot import name 'decode_c202'`; the new `test_dependency_rules.py`: 2 failed, 90 passed |
| `check-build-memory.sh` (pin ca89962) tree | no violations (19 warnings, none naming a SEM01C file; F-040) |
| `check-build-memory.sh --range ded97844..HEAD` | run on the close commit (results in the hand-back) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | run at close (result in the hand-back) |

Body sizes (F-055, 16 KiB limit, measured in test_request_size.py with the test client's encoding): one-edge mapping 4,999 B, each further edge about 2,321 B, five edges 14,283 B (fits), six 16,604 B (refused 400 before any handler); joinability proposal 4,922 B; extension draft with a three-predicate signature 3,664 B. Bundle (F-054): baseline 149,860 gzip -6 bytes; a minimal proposals `RecordPanel` in the meaning module 150,107 (+247; 6 left), so no panel ships.

## Mutants

Isolated copy `/private/tmp/claude-501/s/634250339942/scratchpad/sem01c/removal/repo` (rsync of the worktree's `engine/` and `tests/` at 6f64f13b, compared equal with `diff -rq`), run from inside the copy: `engine.__file__` = `/private/tmp/claude-501/s/634250339942/scratchpad/sem01c/removal/repo/engine/__init__.py`; unmutated control 116 + 29 passed. Script `/private/tmp/claude-501/s/634250339942/scratchpad/sem01c/mutate.py` removes or inverts one check, runs its named test with `-x`, reverts. **42/42 killed**:

narrower_target_emitted, native_value_required, target_must_be_null, emission_must_abstain, support_required, target_is_extension_draft, source expression judged, evidence_not_in_view, transition_not_declared, review re-judges, join_diagnostics_unavailable, cardinality_unknown_blocks_join, temporal_unknown_blocks_join, key_authority_missing, opportunity_not_reviewable, approving_review_unresolved, contract_differs_from_proposal, key_pairs_differ, null_key_equality, ambiguous_candidates, cardinality_exceeded, time_unknown, key_authority_differs, endpoint_type, pair truth note, independent_support_required, expected_previous_stale, expected_previous_on_create, signature_beyond_families, signature_invalid, compatibility_understated, migration_plan_required, nearest_not_registered, out_of_horizon approval, local never registered, readouts are draft evidence, closed decoder member set, closed decoder text bound, owner platform scope, owner join diagnostics 503, rule owner judge_citations, runtime typed 503. The first pass found three survivors (the target's readout check, which the book's evidence check shadows; the owner's 503 fallback after the library; the runtime's installed check, which the typed-503 test reached through an empty registry) and one pattern mismatch; each got a direct test (6f64f13b) and was then killed. Log: `/private/tmp/claude-501/s/634250339942/scratchpad/sem01c/mutants.log` (scratch, not committed).

## Fixes and changes outside the new packages

- `engine/semantic_rules/{__init__,documents,expressions,registry}.py`: public `decode_c202`, `value_citations`,
  `value_selectors`, `SemanticRules.judge_citations`; `freeze` exported. Behaviour and SEM02A's tests unchanged.
- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the sixteen routes, the `semantic_proposals`
  runtime field (`None` shipped), its purpose, installed checks and connected reads.
- `docs/engineering/review/module-map.json`, `tests/architecture/test_dependency_rules.py`,
  `docs/engineering/architecture.md`: the new layer.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM01C-1 |
| Production `ProposalReferences`/`EmissionRules` seams; runtime connection | D-SEM01C-2 |
| Join diagnostics executor | D-SEM01C-3 |
| Contract producer path; per-pair executor | D-SEM01C-4 |
| Panels and the expression editor (247 B needed, 6 B left) and staging | D-SEM01C-5 (with D-ADMIN01A2-2, D-ADMIN01A2-3) |
| 16 KiB bodies (six or more mapping edges) | D-SEM01C-6 (with D-SEM01B-8, F-055) |
| Readings to confirm | D-SEM01C-7 |
| `sem_c04_5` has no typed expected head | D-SEM03A-8 note |
| Program binding, activation, execution | SEM02B onward (not this ticket) |

## Evidence report

- AC1, AC2 fixture-verified; AC-UI met-engineered at direct HTTP only (panels D-SEM01C-5); AC-AUTH engineered (closure 69 bodies, 0 missing).
- Synthetic fixture success only: no source, runtime, human or production evidence; no mapping or join executed; no grant, role, policy, schema object, pinned SQL or frontend byte added.
- Deviations: (1) the full `make test` exited 2 on one browser timeout under load (`source-records.spec.ts:74`, 5 s expectation after a 2.0 min test); it passes standalone; not rerun in full (the brief allows one run). (2) `ApprovedJoinContract` has no HTTP producer in E201, so it is recorded by a library act only (ADR-188 §3, D-SEM01C-4). (3) The rule owner gained four public names for this owner's use (ADR-188 §1).
- Unverified: the staging leg and mounted panels (D-SEM01C-5); CI (pending at push).
