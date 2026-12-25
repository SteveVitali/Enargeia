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

## Repair round 1 (ADR-189)

Branch: sem01c-fix1 (worktree /Users/stevenvitali/Enargeia-wt/sem01c), round diff base 220e05c1 (the PR #80 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Inputs: the independent review at 220e05c1 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5, surviving M6/M12/M14),
the adversarial audit (findings 1-14 and its probes, inverted as tests where they fit), the repair brief and the
common brief, the ticket's dispatch note, ADR-188, the SEM01C DEFERRALS section and D-SEM03A-8. Rule slips: the full
DEFERRALS file, SETUP.md and worker-context.md were read selectively (a bounded repair).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-1 / audit 2, 3, 7, 13 (R1) | predicate identity by id; a broad/approximate edge never emits its target (any version, either emission op) and emits only a seam-vouched native predicate, never an ontology kind; one source never mapped and unmapped or related to one target two ways (`relation_contradicted`); unmapped selectors parsed and compared by overlap with every selector the edge reads | test_emission_identity_and_coherence.py (26) | R1-identity, R1-native, R1-coherence, R1-structural killed |
| review MAJOR-2 / audit 6 (R2) | `cited_stale` and `profile_superseded` at create, review and contract binding; `current_use` on every store; the owner judges every item, history and authored read (403 reason / 503 unknown) and omits from lists (`partial`, `use_not_current`) | test_current_use.py (8), test_read_currentness.py (5 read tests) | R2-reads, R2-stale-rule, R2-superseded killed |
| review MINOR-1 / audit 1, 8 (R3) | one contract per approval; sides are the source profiles (grain-equal, never one twice); key pairs end in the proposal's components with no foreign alias; key authority, grains and endpoint types are the owners' statements through the seam; without a temporal rule the extent mode is `unknown`; join scope within the source views; namespace evidence supports a key/namespace claim | test_joinability_and_contracts.py (20 new) | R3-key-pairs, -key-authority, -grain, -endpoints, -sides, -valid-extent, -one-contract, -scope, -claimed killed |
| review MINOR-2 / audit 4 (R4) | `judge_pair`: `key_value_differs`, `time_not_compatible` outside `TEMPORAL_COMPATIBLE`, `match_count_invalid`, `cardinality_not_admissible` (no crash) | test_pair_guard.py (15 new) | R4-key-value, -temporal, -counts, -cardinality killed |
| review MINOR-3/4 / audit 9-12 (R5) | registration under the extension's author (multi-author refused, D-SEM01C-8); ontology refs, ontology targets, dependencies and nearest refs active in the one registry; shared duplicate of a served type refused; `ProposalProfileReferences` only `proposed`/`reviewed` heads | test_ontology_extensions.py (5 new), test_emission_identity_and_coherence.py (2 ontology tests), test_profile_references.py (3) | R5-author, -revise-author, -single-author, -active-dependency, -active-in, -duplicate, -citable, -ontology-kind killed |
| review MINOR-5 / audit 14 (R6) | `sem_c12_6` with another kind: 422 `target_wrong_kind`; tests kill reviewer M6, M12, M14 | test_read_currentness.py (route 422), test_ontology_extensions.py (wrong kind, another draft, revise path, later author), test_mapping_lifecycle.py (later author) | R6-wrong-kind, rev-M6, rev-M12, rev-M14 killed |
| audit 5 (R7) | no C202 expected-head member on `MappingProposal`; shared protocol unchanged: dated note on D-SEM03A-8 naming `sem_c04_5` with the reproduction | (records only) | — |

No existing assertion changed. Test-support changes (ADR-189 §8, flagged): `signature()` type definition, the licence
profile's namespace claim, `ontology-H3-H4` rewritten to the active `permits` version, `FixtureReferences.native`
and `contract_statements`.

Fail-before: a `git archive 220e05c1` copy with the round's test files and support overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/sem01c-fix1/before, engine.__file__ inside it; two harness shims
for the base: `Resolver` built without `ontology=`, the module descriptor admitted through the base's seam):
71 failed, 153 passed (before-results.keep beside it). Every new test fails except the controls (records that
already held: a supported narrowing, distinct sources, kept unmapped selectors, a side's own alias, the three
compatible time words) and the M6/M14 guards (existing checks, mutant tests).
Mutants: 32 of 32 killed (29 fix removals and the reviewer's M6, M12, M14), each on its own full `git archive` copy
of e5f0e3c8 with engine.__file__ checked inside it, after an unmutated control copy passed 224 (runner
/private/tmp/claude-501/s/634250339942/scratchpad/sem01c-fix1/tools/mutants.py, results mutants.txt). The later
switch of `selector_key` to the codec's `unescape` (codec sole-owner guard) is behaviour-equal.

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 433 files |
| `pytest tests/engine/semantic_proposals tests/engine/workbench/semantic_proposals tests/engine/semantic_rules tests/engine/ontology tests/engine/review_decisions tests/architecture tests/engine/workbench/commands` | 1338 passed, 0 skipped |
| full `make test` | not run (the brief) |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (CI pin), tree | see the hand-back (F-040) |
| build-memory validator, `--range 4a736c1a..HEAD` | see the hand-back (run on the close commit) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | see the hand-back |

## Repair round 2 (ADR-190)

Branch: sem01c-fix2 (worktree /Users/stevenvitali/Enargeia-wt/sem01c), round diff base 104d1123 (the PR #80 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Inputs: the focused re-review at 104d1123 (CHANGES REQUIRED: MAJOR-1, MINOR-1..5, survivors R2, R3, R17, R19, R22)
and its probes, the round-2 and round-1 briefs, the common brief, ADR-189, SEM01B's profile model (ADR-178..180,
`engine.semantic_knowledge.profiles`). Rule slips: the full DEFERRALS file, SETUP.md and worker-context.md were read
selectively (a bounded repair).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MAJOR-1 (S1) | a profile version is current while its meaning is (body without identity, review snapshot, listed proposals); lineage's latest decision reviews it (`reject`: `profile_withdrawn`); `ProposalProfileReferences` cites only a servable reviewable/approved head, 503 unknown | test_profile_lineage.py (8) | S1a-head-only, S1b-reject, S1c-review-exact, S1d-listing, S1e-servable, S1f-unknown killed |
| MINOR-1 (S2) | `target_head` judges use (403/503); mapping propose, revise, join diagnostics and extension revise, decide call `current_use` | test_read_currentness.py (2 precondition tests), test_current_use.py (2 command tests) | S2a-target-head, S2b-propose, S2c-revise, S2d-diagnostics, S2e-ext-revise, S2f-ext-decide killed |
| MINOR-2 (S3) | `relation_contradicted` only where edge scopes overlap (`scopes_disjoint`, structural, fail-closed) | test_edge_scope_coherence.py (5) | S3a-scope, S3b-empty killed |
| MINOR-3 (S4) | mapping and join `current_use` run the record's full `check` (shared with review) | test_current_use.py (emission rule, ontology refs) | S4a-mapping-read, S4b-join-read killed |
| MINOR-4 (S5) | sides: grain profile, else the proposal's order; key selector exactly `/fields/<component>` | test_joinability_and_contracts.py (sides, 5 selector cases) | S5a-sides, S5b-selector killed |
| MINOR-5 (S6) | tests for R2 (code already failed closed), R3, R17, R19 (already judged), R22 | test_current_use.py (R2, R22), test_emission_identity_and_coherence.py (R3), test_profile_lineage.py (R17), test_read_currentness.py (R19) | R2, R3, R17, R19, R22 killed |

No expected value changed. Two existing tests built a "superseded" profile by a same-content revision; they now
revise its meaning (`change_profile_meaning`) with their assertions kept (ADR-190 §8, flagged). Test support adds
`revise_profile`, `change_profile_meaning`, `snapshot_profile`, `decide_profile`; `_review_profile` takes `decision`.

Fail-before: a `git archive 104d1123` copy with the round's tests and support overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/sem01c-fix2/base, engine.__file__ inside it; one shim: the base
has no `scopes_disjoint`): 18 failed, 235 passed (failbefore.txt beside it). The pins for guards that already held
(R2, R3, R19, R22) and the control cases pass on the base by design; their removal mutants are killed.
Mutants: 23 of 23 killed, each on its own copy of the working tree with engine.__file__ checked inside it, after an
unmutated control copy passed 253 (runner sem01c-fix2/mutants.py, results mutants.json/mutants.log).

### Repair round 2 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 433 files |
| `pytest tests/engine/semantic_proposals tests/engine/workbench/semantic_proposals tests/engine/semantic_knowledge tests/engine/workbench/semantic_knowledge tests/engine/semantic_rules tests/engine/ontology tests/architecture` | 1321 passed, 0 skipped |
| full `make test` | not run (the brief) |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (CI pin), tree and `--range 4a736c1a..HEAD` | see the hand-back |

## Repair round 3 (ADR-192)

Branch: sem01c-fix3 (worktree /Users/stevenvitali/Enargeia-wt/sem01c), round diff base ca436008 (the PR #80 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker, narrow round).
Inputs: the narrow re-review at ca436008 (READY WITH MINORS: MINOR-1..3, NIT-1..6; survivors Q5, Q7, Q8) and its
probes Q5/Q7, the round-3 and round-2 briefs, the common brief, ADR-190, SEM01B's `target_head` (ADR-180 §3).
Rule slips: the recovery reads were selective (a narrow repair); one 1-second in-process pytest run started while
the DATA02C worker's pytest was running (no PostgreSQL; later runs waited on a non-shell pytest process check).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MINOR-1 (T1) | a withheld head refuses only acts relying on it: revisions (mapping, extension) and extension `reject`/`request_changes` run `current_use` under `unless_withheld` (forbidden passes, unknown control 503); approval, propose, diagnostics keep the full judgement; `target_head` serves the head and ETag for `sem_c04_5`, `sem_c12_5`, `sem_c12_6` | test_current_use.py (repair by revision; extension repaired/rejected/returned/never approved; 2 amended command tests), test_read_currentness.py (mapping precondition amended; extension precondition for repair; repair or close over HTTP) | T1-mapping-revise, T1-extension-revise, T1-decide-reject-allowed, T1-decide-approve-judged, T1-unknown-control-kept, T1-precondition-repair-items, T1-precondition-judges-others |
| MINOR-2 (T2) | Q5 and Q7 pinned | test_profile_lineage.py (old approval never approves a new meaning; join review requires the profile's meaning reviewed) | Q5, Q7 |
| MINOR-3 (T3) | `JoinContracts._statements` (key authority, endpoints, grains) runs at recording and at every read | test_current_use.py (4 parametrized statements + unknown seam), test_read_currentness.py (403/503 at the contract read) | T3-contract-statements-at-read |
| NIT-4 | the other `scopes_disjoint` legs pinned | test_edge_scope_coherence.py (3 cases) | Q8 |

Left as nits (ADR-192 Consequences): NIT-1 (listing members broader than SEM01B's snapshot rule; D-SEM01C-7 since
round 2), NIT-2 (mixed grains refused; fails closed), NIT-3 (`profile_reviewed` pointer `"/"`; cosmetic), NIT-5
(list cost; in process, D-SEM01C-1), NIT-6 (round-1 NIT-1/NIT-2).

Three tests asserted the behaviour T1 replaces and now assert the new behaviour (ADR-192 §5, flagged):
`test_an_item_command_judges_use_as_a_read_does` and `test_an_extension_command_judges_use_as_a_read_does` (revision
leg: now refused by the new body's own check, `invalid`), `test_the_precondition_refuses_a_withheld_mapping_as_its_read_does`
(`sem_c04_5` 200 on a withheld head); `test_the_precondition_refuses_a_withheld_extension` is replaced by
`test_the_precondition_serves_a_withheld_extension_for_repair`.

Fail-before: a `git archive ca436008` copy with the round's tests overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/sem01c-fix3/base, engine.__file__ inside it): 12 failed, 254
passed (fail-before.log beside it). The Q5/Q7/Q8 pins pass on the base by design (the behaviour held); their
removal mutants are killed.
Mutants: see the round-3 commands table (runner sem01c-fix3/mutants.py, results mutants.json), one at a time on the
isolated copy with engine.__file__ checked inside it.

### Repair round 3 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 433 files |
| `pytest tests/engine/semantic_proposals tests/engine/workbench/semantic_proposals tests/engine/semantic_knowledge tests/architecture` | 746 passed, 0 skipped |
| removal mutants (11, isolated copy, engine.__file__ inside it; unmutated control 266 passed) | 11 of 11 killed: T1-mapping-revise, T1-extension-revise, T1-decide-reject-allowed, T1-decide-approve-judged, T1-unknown-control-kept, T1-precondition-repair-items, T1-precondition-judges-others, T3-contract-statements-at-read, Q5, Q7, Q8 |
| full `make test` | not run (the brief) |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (CI pin), tree and `--range 4a736c1a..HEAD` | see the hand-back |
