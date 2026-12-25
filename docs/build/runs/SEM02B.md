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
