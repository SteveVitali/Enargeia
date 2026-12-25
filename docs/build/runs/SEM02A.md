# SEM02A — Typed rules, transforms and pinned operator registry

Spec: docs/tickets/134_SEM02A__typed-rules-transforms-and-pinned-operator-registry.md (incl. the 2026-12-24T17:28:20Z coordinator dispatch note)
Base: 79a431a1 (the coordinator's SEM02A dispatch on the SEM03A tip 2c71b95d)
Branch: sem02a-work (worktree /Users/stevenvitali/Enargeia-wt/sem02a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No operator, rule or transform is executed.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-run; the obligations carried forward)
Skills: implement-spec, build-memory (installed agent-skills ca89962; validator pin ca89962, ADR-173)
Started: 2026-12-24T17:36:39Z
Closed: 2026-12-24T19:52:56Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem02a.md, worker-common.md), the ticket in full
with its dispatch note, the packet companions (contract.factored.json decoded in full: 145 selections;
owner-sections.md, requirements.json (empty), requirements-owner.json, interface-contracts.json), the LEDGER
head and the last PHASE LOG entries, manifest rows 134-135 and the global rules, architecture.md and
conventions.md, ACTIVE_WORK.md (the reliance and hold sections), the SEM03A library and owner it follows as a
template (engine/task_configuration, engine/workbench/task_configuration and their tests), the shared command
protocol (`Invocation`, `OwnerResult`, `with_handler`), the E201 catalog rows of the six operations and the
pinned review journey (66 artifacts: eight `SemanticRule`, two `EmissionRule`, one `OperatorRegistryVersion`).
Rule slips: EXECUTION_PROTOCOL §2 was not re-read; DEFERRALS outside the named rows was read by search and
headings, not line by line.

## Deferrals read

D-ADMIN01A2-2, D-ADMIN01A2-3, D-REPAIR01B-1, D-ADMIN01B-4, D-SEM01B-8, D-SEM03A-1..8, D-OPS03-10, D-OPS02-1
(F-018); a search for SEM02A, operator registry, rule, transform and SEM-C05 found D-ADMIN01A2-3 and
D-REPAIR01B-1 naming SEM02A.

## Requirements

The packet's `requirements.json` is empty: SEM02A owns no requirement id. The ACs below are the contract.

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_operator_registry_versions.py (27: closed 23-operator vocabulary, SQL/Python/shell/fetch/latest refused, operators once, model never deterministic, reviewed contract and implementation, pinned schemas, no resolution by ID alone or to another version, kind or schema version, tenant-pinned, own records never operator artifacts, unknown authority, refusal records nothing); test_transform_rules.py (49: each operator's own variant, the exact registered contract of the tenant, lookup/decimal/date/unit/key consistency, cited artifacts exact); test_condition_expressions.py (15: depth 32 and 1024 nodes, the handle never derived at any depth, typed slots for transforms, conditions, grammars, conversions and model refs); test_rule_bodies.py (14) |
| AC2 | fixture-verified | test_identity_and_exact_meaning.py (14: server identity, the `logical-artifact/1` digest over the whole record, exact F3 extent, `ArtifactRef`/`VersionRef` shapes, the `D202.ValueResult` ABI and emission operators, handle typing, exact decimals never `repr(float)`, NUL/surrogate refused); route tests: the served document is exactly the recorded body and re-hashes to its digest |
| AC3 | fixture-verified | test_fixture_bodies_validator.py (16: `check_contract_cases` over the pinned journey passes and its nine owned outcomes are schema-validated passes, qualification claims no eligibility; each journey rule and the registry decode exactly through `schema_validator()`; wrong, incomplete or substituted bodies refused); test_closed_transform_decoder.py (65: the closed `TransformRule` decoder agrees with the one validator over the test-only extended registry, with one deliberate stricter case pinned) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM02A-3 (measured need 179 gzip bytes, 6 left) | tests/engine/workbench/semantic_rules/ (21: the six routes bound once with their permissions; typed 503 with no owner; create and item read of each kind; the document exact; absent and wrong-kind 404; schema 422 with `/input/...` pointers; wrong-kind body 422; semantic refusal 422 recording nothing; stale If-Match 412; other tenant 404 and never cites; permission 403 per exact string; unknown authority 503; partial omissions and unknown; read refusals 400; tenantless 403; lost answer `outcome_unknown` with lookup `unknown`; same key same operation; changed body same key 409; body-size and decimal measurements) |
| AC-AUTH | engineered | test_materialized_closure.py: the packet's materialized closure is exactly 75 bodies, every producer body present (0 missing), the source SHA-256 values unchanged; the stop condition did not trigger |
| universal | locally-green | commands below; ci pending |

## Plan

1. Library `engine.semantic_rules` (vocabulary, records, documents, expressions, registry) with its tests and
   the closure test.
2. Workbench owner `engine.workbench.semantic_rules`, view, routes, runtime and dispatch wiring, the direct-HTTP
   route tests and the body-size measurements.
3. Removal pass on an isolated copy; ADR-185; DEFERRALS; AGENTS note; architecture guide; closeout.

B45 layout preflight: named by responsibility, nothing under `engine/semantics`; the layer is in the
dependency-rules table, the module map and the review checker in the same change; `check_review.py live` PASS.

## Test matrix

| behaviour | test file |
|---|---|
| AC-AUTH closure and source pins | tests/engine/semantic_rules/test_materialized_closure.py |
| AC3 journey bodies through the one validator | tests/engine/semantic_rules/test_fixture_bodies_validator.py |
| closed TransformRule decoder vs the oracle | tests/engine/semantic_rules/test_closed_transform_decoder.py |
| operator registry versions | tests/engine/semantic_rules/test_operator_registry_versions.py |
| transform rules | tests/engine/semantic_rules/test_transform_rules.py |
| condition expressions | tests/engine/semantic_rules/test_condition_expressions.py |
| rule bodies | tests/engine/semantic_rules/test_rule_bodies.py |
| identity and exact meaning (AC2) | tests/engine/semantic_rules/test_identity_and_exact_meaning.py |
| read-time currentness | tests/engine/semantic_rules/test_read_time_currentness.py |
| SEM-C05 routes (AC-UI direct HTTP) | tests/engine/workbench/semantic_rules/test_semantic_rule_routes.py |
| transport limits (F-055, F-056) | tests/engine/workbench/semantic_rules/test_request_size.py |

## Progress

- 2026-12-24T17:36:39Z — recovery reads; AC-AUTH closure computed from the packet (75 bodies, 0 missing): no stop.
- 2026-12-24 — library and owner implemented, own suites 224 passed; committed c0554f3c.
- 2026-12-24T18:13:33Z — ADR-185, DEFERRALS section (D-SEM02A-1..5 and notes) and AGENTS note appended (folded into the close commit with the ADR's Revisit trigger section, which the tree validator required; the ADR was never pushed).
- 2026-12-24T19:52:56Z — removal pass 53/53 killed; full `make test` green; closeout.

## Commands and results

All runs with `UV_PROJECT_ENVIRONMENT=/Users/stevenvitali/Enargeia-wt/sem02a/.venv`, from the worktree; `df -g /` was checked first (26 GB free before each PostgreSQL or browser run).

| command | result |
|---|---|
| `make lint` | exit 0 (ruff check, ruff format --check, mypy strict 417 files, wire check, tsc, ESLint, Prettier, `check_review.py inventory`/`map`/`live` PASS) |
| `uv run mypy --platform linux` | 0 issues, 417 source files |
| `pytest tests/engine/semantic_rules tests/engine/workbench/semantic_rules` | 225 passed, 0 skipped |
| `pytest tests/engine/semantic_rules tests/engine/workbench tests/engine/semantic_knowledge tests/engine/ontology tests/engine/schemas tests/architecture tests/engine/task_configuration` | 2992 passed, 0 skipped (29:15) |
| `make test` (once, 2026-12-24T18:30:23Z..19:52:28Z) | exit 0: pytest 8857 passed, 1 skipped (`test_sandbox_runner.py:194` RLIMIT_AS is Linux-only, pre-existing); `test_check_review.py` 356 passed; frontend unit 246 passed, 0 failed, 0 skipped; headless browser 165 passed |
| fail-before on the base copy 79a431a1 (new tests copied in) | the new suites fail at collection: `ModuleNotFoundError: No module named 'engine.semantic_rules'` (tests/support/semantic_rules.py:24); the new `test_dependency_rules.py`: 4 failed, 88 passed (the layer table and module-map rows name a package the base lacks) |
| `check-build-memory.sh` (pin ca89962) tree | no violations (19 warnings, none naming a SEM02A file; F-040); a first run found ADR-185 lacked `## Revisit trigger`, added before any commit of the ADR |
| `check-build-memory.sh --staged` and `--range 2c71b95d..HEAD` | run on the close commit (results in the hand-back) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | `/Users/stevenvitali/Enargeia/engine/__init__.py` (the original checkout's .venv untouched) |

Body sizes (F-055, 16 KiB limit, measured in test_request_size.py): registry of the journey's 5 operators plus 7 transform operators about 11 KB (fits); 23-operator registry 20,137 B (refused, HTML 400); 200-entry codebook transform 17,094 B (refused); condition at the 1024-node bound 38,964 B (refused). Decimals (F-056): 0.25 accepted; 0.7 refused 400 `invalid_request` by the shared transport. Bundle (F-054): baseline 149,860 gzip -6 bytes; a minimal SEM-C05 record panel in the meaning module 150,039 (+179; 6 left), so no panel ships.

## Mutants

Isolated copy `/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-mut` (git archive of c0554f3c plus the later decoder test; engine and the two suites compared equal to the worktree with `diff -r`), run from inside the copy: `engine.__file__` = `/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-mut/engine/__init__.py`; unmutated control 225 passed. Script `/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-mutate.py` applies one mutation (each check deleted or inverted), runs both suites with `-x`, reverts. **53/53 killed** (`{"total": 53, "killed": 53}`):

operator_unknown, operator_determinism, operator_repeated, reference_not_reviewed, reference_unresolved_seam, exact_resolution_latest_fallback, owned_kind_in_pinned_slot, pinned_in_transform_slot, config_kind_mismatch, operator_contract_unregistered, native_code_repeated, lookup_target_mismatch, grouping_separator_mismatch, separators_ambiguous, scale_exceeds_precision, format_repeated, timezone_basis_mismatch, precision_unreachable_instant, precision_unreachable, factor_zero, error_bound_mismatch, component_repeated, selector_repeated, witness_repeated, measure_rule_mismatch, extent_start_selector, extent_end_selector, extent_kind_invented, extent_endpoint_invented, condition_rule_not_condition, transform_operator_mismatch, registry_as_cited_rule, grammar_mismatch, identifier_conflict, currentness_rejudge, cited_stale_propagation, currentness_unknown, expression_depth, expression_nodes, source_handle_derived, source_handle_propagation, expression_citations, refuse_text_nul, refuse_text_surrogate, number_not_representable, closed_members, pattern_fullmatch, seal_replaces_client_artifact, exact_decimal_not_repr, owner_tenantless, owner_query_refused, projection_partial, projection_unknown. Each killing test is named in `/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-mutants.log` (scratch, not committed).

## Fixes and changes outside the new packages

- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the six routes, the `semantic_rules` runtime
  field (`None` shipped), its purpose and installed checks.
- `engine/workbench/resources.py`: `servable` (the JSON form of an exact decimal) moved here from
  `engine/workbench/task_configuration/owner.py` (its private `_servable`), now shared by both owners;
  behaviour unchanged, SEM03A's tests unchanged and passing.
- `docs/engineering/review/module-map.json`, `tests/architecture/test_dependency_rules.py`,
  `docs/engineering/architecture.md`: the new layer.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM02A-1 |
| Production `PinnedArtifacts` seam; runtime connection | D-SEM02A-2 |
| SEM-C05 panels and the expression editor (179 B needed, 6 B left) and staging | D-SEM02A-3 (with D-ADMIN01A2-2, D-ADMIN01A2-3) |
| Readings to confirm (vocabulary, determinism, bounds, date precision, slot typing) | D-SEM02A-4 |
| 16 KiB bodies (23-operator registry, 200-entry codebook, large condition); non-binary decimals | D-SEM02A-5 (with D-SEM01B-8, F-055, F-056) |
| Compilation, registry snapshot binding, activation, execution | SEM02B (not this ticket) |
| Integrated conformance | SEM05, PROOF04 (out of scope) |

## Evidence report

- AC1, AC2, AC3 fixture-verified; AC-UI met-engineered at direct HTTP only (panels D-SEM02A-3); AC-AUTH engineered (closure 75 bodies, 0 missing).
- Synthetic fixture success only: no source, runtime, human or production evidence; no operator, rule or transform executed; no grant, role, policy, schema object, pinned SQL or frontend byte added.
- Deviations: (1) the dispatch note says both "Run the full `make test` once" and "Do not run the full `make test`"; the named suites, `make lint` and `mypy --platform linux` were run, then the full `make test` once at 26 GB free with no other pytest running. (2) The ticket's "authoring kinds" wording for the three creates is read as catalog mutations through `with_handler` (each E201 row carries x-precondition `collection_admission` and no closed authoring kind), ADR-185 §9. (3) `servable` moved from SEM03A's owner to `engine.workbench.resources`, behaviour unchanged.
- Unverified: the staging leg and mounted panels (D-SEM02A-3); CI (pending at push).

## Repair round 1 (ADR-186)

Branch: sem02a-fix1 (worktree /Users/stevenvitali/Enargeia-wt/sem02a), round diff base 55842ad8 (the PR #79 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Inputs: the independent review at 55842ad8 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1, MINOR-2, NIT-1..4), the
adversarial audit (F1-F8 and its probes, reused as tests where they fit), the repair brief and the common brief,
the ticket's dispatch note, ADR-185, ADR-183 §9/ADR-184 §3, the SEM02A DEFERRALS section and D-DATA00F1-1, C202
`SemanticRule`/`TransformRule`/`IRExpression`/`NativeSubjectBinding`, E201 `ResourceState`, manifest row 138 and the
SEM02B packet owner sections. Rule slips: SETUP.md, worker-context.md, the manifest's global rules and the full
DEFERRALS file (516 KB) were not reread (selective reads for a bounded repair: the SEM02A section, the SEM03A
sections and every row named by the review or the audit), as NIT-4 noted for the first run.

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-1 / audit F1 (R1) | the operator binding is a citation: contract reviewed and a current binding registry version, judged at create (`operator_registration_stale`, `reference_*`) and at every read (`cited_stale:<registry>`); a citer of a stale record refused `cited_stale`; `Currentness.disabled`, read `unavailable` | test_operator_binding_currentness.py (11), test_binding_and_served_numbers_routes.py (2 binding tests) | R1-create-binding, R1-create-contract, R1-read-binding, R1-create-cited-stale, R1-disabled-availability killed |
| review MAJOR-2 / audit F3 (R2) | structural `parse_selector` (alias + exact handle or RFC 6901 pointer; anything else `selector_malformed`) in expression reads, key components, extent endpoints and evidence selectors | test_selector_grammar.py (109: nested, alias-nested, whitespace, escapes, key transform, extent start/end, evidence), route key-transform test | R2-textual-handle, R2-key-components, R2-extent, R2-evidence killed |
| audit F2, F8; review NIT-1 (R3) | a non-integer recorded only as its float's shortest form (`number_not_servable`); every number ≤ 64 digits of exact expansion, counted without expanding (`number_too_long`) | test_recorded_numbers.py (33: 2⁻³⁰, `1e4000`, re-hash and round-trip), test_identity_and_exact_meaning.py (3), route tests (13: 2⁻³⁰ and `1e4000` 422, served bytes re-hash, re-send round-trips) | R3-servable, R3-servable-float, R3-digit-bound, R3-integer-bound killed |
| review MINOR-1 / audit F4 (R4) | measure and uncertainty slots are `pinned` (no own kind is either); `_binds` refuses an unknown slot | test_rule_bodies.py (3), test_transform_rules.py (2), test_condition_expressions.py::test_a_case_never_takes_a_pinned_artifact_as_its_condition (M16) | R4-measure-slot, R4-uncertainty-slot, R4-M16 killed; R4-cited-slot (the `_binds` default alone) survives as equivalent: every reachable slot returns earlier |
| audit F5, F6 (R5) | lookup node's `unknown_behavior` agrees with its codebook; every date format reaches the precision | test_grammar_agreement.py (11) | R5-lookup, R5-date-every-format killed |
| audit F7 (R6) | `require_plain` before every decoder: exact types, no shared/cyclic/over-deep container, typed refusals; `_repeated` linear | test_library_input_shapes.py (20, `time_limit` bound: a 2⁶⁰-node shared chain refused at once) | R6-shared, R6-cyclic, R6-not-plain, R6-depth killed |
| review MINOR-2 (R7) | D-DATA00F1-1 dated note: SEM02A owns neither `program-1` nor `activation-1`, resolves none; the coordinator leg's trigger moves to SEM02B (138, owns `SemanticProgram` and activation); the reference-form policy stays the operator's; status unchanged | (records only) | — |
| review NIT-2 | the `Runtime.installed` SEM-C05 guard tested | test_binding_and_served_numbers_routes.py::test_the_commands_are_installed_only_with_their_owner (passes on the base: the guard existed) | NIT2-installed killed |
| review NIT-3 | kept deliberately; a comment in `resolve` says so | — | (equivalent by design) |
| review NIT-4 | process: the full DEFERRALS file was again read selectively (above) | — | — |

Existing assertions changed (ADR-186, intent kept, flagged): `binary-float-own-value` (now refused), the measure
rule of `test_a_declared_measure_with_its_rule_records` (now pinned), and the uncertainty-rule test (now refused,
renamed `test_an_uncertainty_rule_is_never_a_recorded_rule_of_this_owner`). E201 has no `disabled` availability:
"reads disabled" is `unavailable` with the reasons named (deviation from the brief's word, ADR-186 §1).

Fail-before: a `git archive 55842ad8` copy with the round's test files overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-fix1/before, engine.__file__ inside it; three
import shims for names the base lacks): 166 failed, 6 errors, 261 passed (before.log beside it); every new test
fails except the controls (records that already held) and the M16/NIT-2 guards (existing checks, mutant tests).
Mutants: 23 of 24 killed, each on its own copy of the working tree with engine.__file__ checked inside the copy
(runner /private/tmp/claude-501/s/634250339942/scratchpad/sem02a-fix1/mutants.py, results mutants*.json); the one
survivor is the equivalent R4-cited-slot.

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 417 files |
| `pytest tests/engine/semantic_rules tests/engine/workbench/semantic_rules tests/engine/workbench/task_configuration tests/architecture tests/engine/workbench/commands` | 987 passed, 0 skipped |
| `make test` (once, 2026-12-24T21:10:45Z..22:13:06Z, PostgreSQL via Docker, 26 GB free at start) | exit 0: Python 9073 passed, 1 skipped (`test_sandbox_runner.py:194` RLIMIT_AS is Linux-only, pre-existing); review checker 356 passed; frontend unit 246 passed, 0 failed, 0 skipped; headless Chromium 165 passed |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (CI pin), tree | no violations (19 warnings, none naming a file of this round; F-040) |
| build-memory validator, `--range 48cedfae..HEAD` | see the hand-back (run on the close commit) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | `/Users/stevenvitali/Enargeia/engine/__init__.py` |

## Repair round 2 (ADR-187)

Branch: sem02a-fix2 (worktree /Users/stevenvitali/Enargeia-wt/sem02a), round diff base ded97844 (the PR #79 head
after repair round 1). Harness: claude-code/claude-opus-5-5/subagent (one fresh worker). Inputs: the focused
re-review at ded97844 (READY WITH MINORS: MINOR-1, NIT-1..5), the round-2 brief and the common brief, ADR-186, the
SEM02A DEFERRALS sections and D-DATA00F1-1, manifest rows 134/138/168. A narrow round: AGENTS.md (full),
`registry.py`, `vocabulary.py`, the affected tests and records were read; SETUP.md, worker-context.md and the full
DEFERRALS file were not reread (selective reads, as rounds 0 and 1).

### Repair table (round 2)

| finding | fix | test (fails when the fix is removed) | mutant |
|---|---|---|---|
| re-review MINOR-1 (unbounded `case` chain: create 503 `outcome_unknown`, deeper read 500) | citation depth fixed at create from the cited records' stored depths (a transform counts its binding registry versions); a record deeper than `MAX_CITATION_DEPTH` = 32 refused `citation_too_deep` at the citing pointer, judged before the chain is re-judged; reads walk at most 32 records | test_citation_depth.py (6: depth per link, one past the bound refused and nothing recorded, the citing pointer, judged before re-judgement, a bounded read under a lowered recursion limit, the transform and its binding registry; `time_limit`), test_citation_depth_routes.py (1: direct HTTP 422 at `/input/body/expression/left/condition_rule_ref`, never `outcome_unknown`, nothing recorded, the tail at the bound reads 200) | R1-cap-removed, R2-off-by-one, R3-depth-never-grows, R4-transform-ignores-binding, R5-judged-after-rejudgement killed |
| re-review NIT-3 (D-DATA00F1-1 note said SEM02B owns activation) | a further dated note: SEM02B (138) owns the `SemanticProgram` IR and its compilation; activation is SEM04A (168); the trigger stays SEM02B | (records only) | — |
| re-review NIT-1 (collateral disabling through a whole binding registry version; every version judged after one is current) | unchanged (listed for the operator's D-SEM02A-4 review) | — | — |
| re-review NIT-2 (an integral codec `JsonNumber` above 2⁵³ refused in process; the `int` form records) | unchanged | — | — |
| re-review NIT-4 (`_binds` fallback unreachable; equivalent mutant) | unchanged (defence in depth, ADR-186 §4) | — | — |
| re-review NIT-5 (`require_plain` pointer omits a non-`str` member name) | unchanged | — | — |

No existing assertion changed. Fail-before: the new tests import `MAX_CITATION_DEPTH` and `citation_depth`, which
ded97844 lacks, so the removal mutant R1 (the refusal disabled, every other line of the round kept) stands for the
base: the in-process chain one past the bound records and the direct-HTTP create is 202, not 422 (route test alone:
`assert 202 == 422`). Mutants: 5 of 5 killed, each on its own `git archive HEAD` copy with engine.__file__ checked
inside the copy; control passed 7 of 7 (runner
/private/tmp/claude-501/s/634250339942/scratchpad/sem02a-fix2/mutants.py, results mutants.json beside it).

### Repair round 2 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 issues, 417 files |
| `pytest tests/engine/semantic_rules tests/engine/workbench/semantic_rules tests/architecture` | 788 passed, 0 skipped (33 s) |
| `make test` | not run (one full run per ticket already spent, per the brief) |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (CI pin), tree | no violations (19 warnings, none naming a file of this round; F-040) |
| build-memory validator, `--range 48cedfae..HEAD` | no violations (0 warnings; 20 record dates, 818 protected lines judged; on 9f157ec2) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
