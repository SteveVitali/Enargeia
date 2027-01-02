# SEM02B — run ledger

- **Spec:** docs/tickets/138_SEM02B__closed-ir-compiler-and-complete-logical-emission-abi.md
- **Base:** 2db638b1 (coordinator dispatch on stevenvitali/enargeia-v09-sem02b; RES01A tip 53552e68)
- **Branch:** sem02b-work (worktree /Users/stevenvitali/Enargeia-wt/sem02b)
- **Config:** implement-spec full preset; autonomous; committed build memory
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** ca89962
- **Started:** 2026-12-25T16:40:34Z
- **Closed:** 2026-12-25T17:16:34Z

## Deferrals read

DEFERRALS read by section index and every row naming SEM02B (138), the compiler, the IR registry,
D-RES01A-1, D-SEM01C-2/-4, D-SEM01B-6, D-SEM02A-1..5 and D-DATA00F1-1 in full (the file is
568 KB; the full SEM02A → RES01A sections were read whole). Host hold: targeted suites only, through
the coordinator's guarded runner; no full `make test`; no browser tests (CI-verified).

## Requirements

REQ-NORM-0001, REQ-P2-ELE-0002, REQ-P2-SEM-0003 (packet requirements.json, requirements-owner.json).
Deliverables: closed IR compiler and IR registry (`SemanticProgram`, `DependencyManifest`,
`CompileRecord`), the C202 `EmissionRule` owner (the `EmissionRules` seam of SEM01C), the
`CompiledPrograms` seam of RES01A, and the SEM-C05 operations sem_c05_1/2/3/6 over the shared protocol.

## Acceptance criteria

- AC1 (fixture-verified): only interpreted_ir_v1 executes; exact pinned transitive closure; cycles,
  missing, stale and substituted refs refused.
- AC2 (fixture-verified): three-valued conditions, broad preservation, same exact program/manifest,
  deterministic iff no transitive stochastic dependency.
- AC-UI (staging-verified): direct HTTP and mounted workbench through every display state.
- AC-AUTH (engineered): omitted bodies have owned interfaces; every interpreted body in the closure.
- Universal phase-gate AC.

## Plan

See ADR-203 (written with the change).

## Test matrix

| behaviour | test | layer |
|---|---|---|
| journey `program-1`/`compile-1` reproduced from the committed manifest (fixture codec); each entry's `requires` equals its body's citations; the manifest is closed, acyclic, without later kinds | tests/engine/semantic_programs/test_journey_conformance.py | fixture |
| missing (8 kinds), substituted, requires-incomplete, closure bound (refused, never truncated) | test_journey_conformance.py, test_compile.py | fixture |
| manifest pin: server identity, repeated, later kind, not closed, cycle, schema, C201 refs by shape | test_manifests.py | fixture |
| emission rules: versions, mapping seam, schema, unresolved/stale rule, citations judged, abstain | test_emission_rules.py | fixture |
| compile: record shape and checks, no activation, identical recompiles, request/manifest/proposal/registry/compiler guards, superseded, not compilable, unpinned leaf, stale rule, extra entry, joins, determinism, unbound operator | test_compile.py | fixture |
| seam: protocol, values equal to `FixturePrograms` (D-RES01A-1), broad edge native only, three-valued conditions, exact ref only, stale/recovery/unavailable, superseded, join contract change, changed projection `program_not_current` | test_runtime_seam.py | fixture |
| SEM-C05 routes: bound once, typed 503, installed only with owner, empty, success + immutable history, stale partial + list omission, unknown, denied 403, other tenant 404, 428/412, wrong kind/path mismatch 422, superseded 412, digest 412, schema, closure 422, precondition 503/403, not compilable 409, outcome unknown + lookup unknown, idempotent replay + key conflict 409, tenantless 403 | tests/engine/workbench/semantic_programs/test_program_routes.py | direct HTTP |
| layer tables, Django-free, codec sole owner, interpreter boundary | tests/architecture/, tests/engine/interpreter/test_library_boundary.py | engineered |

## Progress

- 2026-12-25T16:40:34Z recovery reads done; design fixed against the C202 review journey.
- 2026-12-25T17:05:38Z library and route owner committed as WIP a3cf1e12; mutants, ADR-203, DEFERRALS, close.
- 2026-12-25T17:16:34Z closed.

## Gap table

| clause | status | evidence |
|---|---|---|
| AC1 only interpreted_ir_v1; exact pinned transitive closure; cycles/missing/stale/substituted refused | MET (fixture-verified) | test_journey_conformance, test_manifests, test_compile; mutants 1-8, 18 |
| AC2 three-valued conditions, broad preservation, same exact program/manifest, determinism over the closure | MET (fixture-verified) | test_runtime_seam (conditions, broad edge, identical recompiles), test_compile determinism; mutants 13-15 |
| AC-UI direct HTTP through every display state and negatives | MET-ENGINEERED(D-SEM02B-5) | test_program_routes.py (16); mounted panel +200 gzip B vs 6 left (F-054) |
| AC-AUTH closure complete; omitted bodies owned | MET (engineered) | packet interface-contracts `unresolved_interpreted_body_roots` = []; every body read through its landed owner (ADR-203 §4) |
| one validator/registry/evaluator; sole owners reused | MET | ADR-203 §1; codec guard, dependency rules pass |
| new layer in dependency rules, module map, review checker | MET | check_review live/map/inventory PASS |
| every new check fails when removed | MET | 19 removal mutants killed on an isolated copy |
| nonautomatic legs recorded | MET | D-SEM02B-1..6 |
| PR checks recorded | PENDING | coordinator records at push |

## Evidence log

Host hold recorded: every pytest ran through the coordinator's guard (`pytest_guarded.py`, one PostGIS container per call, RSS/swap/disk/wall watchdog); no full `make test`, no xdist, no Playwright (CI-verified). No TRIP.

- Own suites + neighbours: `tests/architecture tests/engine/semantic_programs tests/engine/workbench/semantic_programs tests/engine/interpreter tests/engine/semantic_rules tests/engine/semantic_proposals tests/engine/workbench/semantic_proposals tests/engine/workbench/semantic_rules` → 1 failed (the interpreter boundary assertion, then amended, ADR-203 §6), 1391 passed; boundary file then 4 passed. Final rerun of the same set: **1394 passed, 0 skipped, 0 failed** (guard exit 0, peak tree RSS 347 MiB, 80 s).
- `ruff check .`, `ruff format --check .`, `mypy --platform linux` (480 files) clean; `tools/generate_workbench_wire.py --check` clean; `check_review.py live|map|inventory` PASS.
- Fail-before (base 2db638b1 copy with the new tests, `engine.__file__` = scratch base): collection `ModuleNotFoundError: engine.semantic_programs`; the amended boundary test fails at base.
- Removal mutants (isolated copy, `engine.__file__` = scratchpad/sem02b-mut/copy/engine/__init__.py, one guarded run each): manifest_cycle, manifest_not_closed, later_artifact, entry_repeated, dependency_substituted, requires_incomplete, dependency_missing, leaf_unpinned, join_unapproved, join_not_of_proposal, proposal_superseded, not_compilable, rejudge_compare, stochastic_registry_exclusion, model_program_stochastic, emission_rule_unresolved, path_mismatch, closure_too_large: all killed (19 incl. rerun; rejudge_compare first survived, killed after adding the changed-projection test).
- Bundle: minimal programs `RecordPanel` measured 149,847 → 150,047 gzip (+200) and reverted.

## Evidence report

## Commands and results

See the evidence log. Unverified: browser/mounted legs (D-SEM02B-5), CI (coordinator records at push), `tests/engine/interpreter/test_interpreted_programs.py` against the compiled seam (D-RES01A-1 PARTIAL).

## Repair round 1 (ADR-204)

- **Branch:** sem02b-fix1 from the PR #83 head 3fb34bac; **Harness:** claude-code/claude-opus-5-5/subagent; **Closed:** 2026-12-25T18:33:27Z
- **Inputs:** review (MAJOR-1/2, MINOR-2..4, M7/M8/M10), audit (F1-F7, M1/M3/M5/M6/M9/M10/M11), coordinator survivors p1/p3/p4/e1.

| Item | Fix | Test (fails without it) |
|---|---|---|
| W1 | forbidden kept: compile 403, `ProgramState.withheld`, item/history 403, list `use_not_current`; unknown 503 | test_owner_judgments withheld tests; routes `test_a_withheld_use_is_403_at_compile_and_at_every_program_read` |
| W2 | TaskPolicy/ModelProgram/Budget through `TaskConfigurations`; `budget_profile_unread` | budget, budget-unread, pinned-only model program, cited task policy tests |
| W3 | edge-cited emissions bound/declared; reached model programs; uncited ignored | uncited emission ignored; `literal` subject `operator_not_bound`; test_compile determinism |
| W4 | C201 exact both ways; VersionRefs walked/drafted; leaf requires; role/schema_def | closure unit test; fabricated C201; role/schema_def parametrized |
| W5 | one `CurrentnessWalk` per compile (`RecordedRules(walk=)`); list pages first; `PROGRAMS_PER_TENANT` | ladder linear test under `bounded`; list `limit=1` judges one; program bound |
| W6 | request through `schema_validator()` first; 422 `/input/...` | pointer-parametrized library test; non-plain; route 422 |
| W7 | tests for p1/p3/p4/e1, M7/M8/M10, M1/M3/M5/M6/M9/M11 | test_owner_judgments W7 block |

Changed assertions (ADR-204 §§1, 3; flagged): `test_unknown_authority_is_never_available` (503 item/history), test_journey_conformance `emission_rule_refs` excepted (packet conflict, D-SEM02B-7), test_compile first test (edge-cited) and determinism case (recorded TC model program), test_runtime_seam budget/emission bindings.

Evidence (host hold; every pytest through the guard, no TRIP):
- Targeted suites (architecture, interpreter, semantic_rules, semantic_proposals, task_configuration, semantic_programs, workbench/semantic_programs): 1506 passed; new tests with `--bound`: 32 passed.
- `ruff check .`, `ruff format --check .`, `mypy --platform linux` (480 files), `check_review.py inventory|map|live`, `generate_workbench_wire.py --check` clean.
- Fail-before (base 3fb34bac engine + new tests, `engine.__file__` = scratch copy): 2 failed, 47 errors, 2 passed.
- Removal mutants (scratchpad/m-sem02b-fix1/run.py; one isolated `git archive` copy each, `engine.__file__` verified, own suites): control survived; 35/35 killed — p1, p3, p4, e1; review M7, M8, M10; audit M3, M5, M6, M9 (M1 = rM10, M10 = rM7, M11 = p1); new n1-n24 (forbidden kept, item 403/503, configuration read, model availability, policy omissions, budget unread, edge emissions, reached models, C201 both ways, VersionRefs walked, leaf requires, role, schema_def, walk in rule_body (also killed by the linear test alone) and binding, program bound, request validated, request pointer, list use_not_current, owner-judged leaves, state withheld, list pages first).
- Not run: full suite, browser (host hold); CI pending.

## Repair round 2 (ADR-206)

- **Branch:** sem02b-fix2 from the PR #83 head d3b3437c; **Harness:** claude-code/claude-opus-5-5/subagent; **Closed:** 2026-12-25T20:58:43Z
- **Input:** the focused re-review of round 1 (CHANGES REQUIRED: MAJOR 1-2, MINOR 3-4, nits a-d; probes `test_p01`, `mutant-policy-head`).

| Item | Fix | Test (fails without it) |
|---|---|---|
| X1 | `_proposal` asks the owner's `current_use` before not-exact/superseded/not-compilable: withheld record 403 on item/history, `use_not_current` in list, compile 403 | routes `test_a_withheld_record_is_403_after_its_proposal_is_superseded_or_rejected[revise,reject]` (the p01 probe); library `test_a_superseded_or_rejected_proposal_whose_record_is_withheld_is_forbidden` |
| X2 | every manifest EmissionRule declared, rooted, bound and counted; an uncited one judged by SEM01C `program_emission` (native value, narrowing, native predicate, slot roles) and refused `invalid` | journey `program-1` field for field; `test_every_declared_emission_rule_is_in_the_program`; `..._failing_the_abi_is_refused[derived_value,narrower_target,not_native,role]`; bound/determinism tests |
| X3 | (reading kept) cited task policy version judged as recorded | `test_a_cited_task_policy_version_is_judged_as_recorded_not_as_its_head` |
| X4 | PromptVersion read via SEM03A + `prompt_problems`; DomainKnowledgePackage read via its owner, unretired, citations in the manifest; E201 prompt refs outside the manifest (reading, D-SEM02B-7) | `test_a_model_programs_prompt_is_read_and_its_citations_judged`; `test_a_retrieval_packages_citations_enter_the_closure_and_are_judged` |
| a | leaves judged after the walk (`judge_leaves`), one owner from all citers; roots and shared leaves by the rule owner | `test_a_leaf_a_compiler_target_and_a_model_program_share_is_judged_by_the_rule_owner` |
| b | `Closure.holds` indexed | `test_closure_holds_is_an_index_lookup` |
| c | `misconfigured budget_profile_unread`: 503 `dependency_unavailable`, no field error | library budget-unread test; route `test_an_unread_budget_profile_is_a_server_side_503` |
| d | D-SEM01C-2 note on `current_use` cost | (record) |

Restored assertions (ADR-206 §2; the round-1 departures from the packet): test_journey_conformance compares `program-1` whole; test_compile first test expects every manifest emission rule; test_runtime_seam no longer rebinds `emission_rule_refs`; `ProgramsWorld.draft` declares every recorded rule again. Adapted (intent kept): the inactive-ontology unit test calls `judge_leaves()`; budget-unread expects `misconfigured` with no pointer. Round-1 `test_an_uncited_emission_rule_is_ignored` is replaced by the refusal test (its rule now fails the ABI).

Evidence (guarded = through `pytest_guarded.py`; normal = after the host CLEAR at 19:32Z; no TRIP):
- Guarded, at d4a9d8a7: targeted suites (semantic_programs, workbench/semantic_programs, semantic_proposals, workbench/semantic_proposals, task_configuration, workbench/task_configuration, interpreter, semantic_rules, semantic_knowledge, architecture): 1724 passed, 0 skipped.
- `make lint` clean (ruff, format, mypy 480 files, wire check, frontend lint/prettier, check_review inventory/map/live).
- Guarded fail-before (base d3b3437c engine + HEAD tests, `engine.__file__` = scratchpad/m-sem02b-fix2/failbefore/copy/engine/__init__.py): 29 failed, 110 passed (every new round-2 test fails, incl. both p01 route cases and the 503).
- Normal, at a0f96f36: own suites 139 passed (the added retired-package test).
- Removal mutants (scratchpad/m-sem02b-fix2/run.py; one isolated `git archive` copy each, `engine.__file__` verified; own suites): control survived; 30/30 killed. Guarded (27): x1 owner-first; x2a declared ABI, x2c declared all, x2d emission roots, x2e bind declared, x2f unvouched-as-broad; x3 policy head (the re-review's mutant); x4a prompt_problems, x4b prompt read, x4c package read; na1 roots judged, na2 all citers, na3 draft judges, na4 compile judges; nb holds index; nc misconfigured, nc status; round-1 p1, n1, n3, n4, n5, n6, n7, n9, n23, rM10. Normal after the CLEAR (none removes a resource bound; direct.py): x2b narrowing (first attempt's string was ambiguous), x4d package retired (first SURVIVED: masked by the model program's availability; killed after `test_a_retired_package_is_not_current_however_it_is_reached`), aM9.
- Validator: tree mode no violations (19 warnings, F-040 v0.3 files, none on files added here); `--range d3b3437c..HEAD` no violations.
- Not run: full `make test` and browser (coordinator: disk tight, no full local run this round; CI runs the full suite after the push); CI pending.
- Deferrals: notes on D-SEM02B-7 (wording corrected, readings), D-SEM02B-6, D-SEM01C-2 (cost), SEM03A rows.

## Repair round 3 (ADR-207)

- **Branch:** sem02b-fix3 from the PR #83 head c0930a44; **Harness:** claude-code/claude-opus-5-5/subagent; **Closed:** 2026-12-25T21:30:47Z
- **Input:** the narrow re-review 2 of round 2 (READY WITH MINORS: MINOR 1-3, nits a-c; probes `test_p01`, `test_p02`).

| Item | Fix | Test (fails without it) |
|---|---|---|
| V1 | `Compiler.draft_manifest` asks SEM01C `current_use` before the walk reads the proposal; withheld → `forbidden` at `/proposal_ref` | `test_a_draft_over_a_withheld_proposal_is_forbidden` (the p01 probe; asserts no proposal version is resolved) |
| V2 | `program_emission(realm, tenant_id, ref, proposal, at)` compares the rule's selectors with `unmapped_selectors` (`selector_mapped_and_unmapped`), as `_edge` does | `test_a_declared_uncited_rule_reading_an_unmapped_selector_is_refused` (the p02 probe; same code as the edge); nit a: `tests/engine/semantic_proposals/test_program_emission.py` (5 tests) |
| V3 | `misconfigured` on reads and the seam tested; nit b: `ProgramState.misconfigured`, item/history 503 `dependency_unavailable`, list omission `dependency_unavailable` (the compile's code) | `test_a_misconfigured_target_is_unjudged_on_reads_and_at_the_seam`; route `test_a_misconfigured_target_after_compile_is_a_503_on_every_read` |
| c | D-SEM01C-2 cost note sentence | (record) |

No existing assertion changed.

Evidence (host CLEAR; no full `make test` per the brief; no TRIP):
- Targeted, normal, at 9837509b: semantic_programs, workbench/semantic_programs, semantic_proposals, task_configuration, architecture: 866 passed, 0 skipped.
- `make lint` clean (ruff, format, mypy, wire check, frontend lint/prettier, check_review inventory/map/live).
- Guarded fail-before (c0930a44 engine + HEAD tests, `engine.__file__` in scratchpad/sem02b-fix3/failbefore, probe p00 passed): 9 failed, 1 passed (all 9 new tests; the 5 SEM01C ones by the old `edges` signature, the others by the missing fix).
- Removal mutants (scratchpad/sem02b-fix3/mut.sh, one `git archive` copy of 9837509b each, p00 identity probe passing; none removes a resource bound, so normal runs): 9/9 killed — m1 draft owner (1 failed), m2 unmapped check (4), m2b same on the SEM01C suite alone (3), m3 state misconfigured branch (2; the reviewer's `me`), m4 seam unjudged (1; the reviewer's `mf`), m5 item code (1), m6 list omission merged (1), m7 list omission dropped (1), m8 state as plain unknown (2).
- Validator: tree mode no violations (19 warnings, F-040 v0.3 files, none on files added here); `--range c0930a44..HEAD` no violations.
- Not run: full `make test` and browser (brief: CI is the full-suite gate); CI pending.
- Deferrals: notes on D-SEM02B-7, D-SEM01C-2 (cost sentence), D-SEM02B-1.
