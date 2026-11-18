# Run ledger — REPAIR01C DATA00F0 validator and adapter boundary repairs

- **Spec:** `docs/tickets/113b_REPAIR01C__data00f0-validator-and-adapter-boundary-repairs.md` (as revised by the 2026-11-18 Phase-4 review; read in full at start and again at 4.1)
- **Base:** `stevenvitali/enargeia-v09-repair01b` @ `57d9f777` plus the coordinator records commit `65c8126b` (branch head at start `65c8126b`)
- **Branch:** `stevenvitali/enargeia-v09-repair01c`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** devin-cli/claude-opus-5-5/subagent (model and effort self-reported and unverified, F-025: this worker believes it is a Claude Opus model; the effort setting is not observable from inside the session)
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-18T03:24:07Z (first clock read; the mandatory reads began a few minutes earlier)
- **Closed:** 2026-11-18T03:54:07Z
- **ci:** pass #21@99e5871 (check 44233063130) · stack: #20 pass · read at 2026-11-18T03:53:28Z via `ci-boundary.sh --pr 21 --stack` on the pushed code head 99e5871 (PR #21 → `stevenvitali/enargeia-v09-repair01b`). The closeout commit is re-read after push. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). Rows touched by this ticket:
- **D-DATA00J0-2** (V, standards-engine validation): re-verified on the repaired tree (`meta_schema_problems() == []` over 180 bodies, `ref_agreement_problems() == []` over 696 `$ref`s, 10 ECMA-262 patterns; same pins), dated note qualifying its "applies ECMA semantics" sentence (E1-02-009), flipped to **DONE 2026-11-18** (the row held only 2026-11-17).
- **D-SEM00F-2** (H): unchanged, as the contract requires (AC-LAYERS). The SEM04E/SEM05 legs stay OPEN; schema validity is never runtime rejection.
- **D-REPAIR01B-1/2/3**, **D-FUND02-2**: not unblocked (coordinator/operator, REC.2, second runtime). Not touched.
- **D-SEM00F-1**, **D-DATA00J0-1**, the FUND/AMEND runtime and human P rows, H101–H105: not unblocked.
**Opened:** none. **Closed (flipped):** D-DATA00J0-2.

## Requirements

None owned or re-bound (contract `## Requirement IDs`). Deliverables:
- Step 0: re-confirm each finding at the base; E1-02-r2-007 closed by `af8815f` (verify only).
- 1 lone surrogates (E1-02-001, r2-002); 2 cycles/over-deep (E1-02-002, r2-005); 3 single construction under a lock (E1-02-003); 4 duplicate/extra/reordered records with an order pin and no serializer (E1-02-004, r2-001); 5 decisive tests (a) meta-schema, (b) nested walker, (c) SEAM-VIEW-NEG exact location, (d) mutation pass (E1-02-005..008, r2-003, r2-006); 6 validator statements and FUND04-vs-F0 differential (E1-02-009, r2-004, r2-007); 7 records (ADR, DATA00F0 dated note, D-DATA00J0-2); 8 consumer re-check.

## Acceptance criteria

- AC1 surrogates/cycles reported, never crash/hang, via `validate` and `run_c202_adapter` (engineered + fixture-verified)
- AC2 single construction under concurrency (engineered)
- AC3 duplicate/extra/reorder forgeries reported; 83 originals pass, digests/assignments unchanged (engineered + fixture-verified)
- AC4 5(a)–(c) and mutation table (engineered)
- AC5 statements corrected; differential passes, FUND04 never more permissive (engineered)
- AC6 records; no diff under docs/design, canonical spec, packets, sem00f, engine/foundation (engineered)
- AC7 importer list recorded; full suite green non-PG and PG (fixture-verified)
- AC-DISABLED only isolated test/library entrypoints (fixture-verified)
- AC-LAYERS structural/fixture-verified only (agentic)
- universal phase-gate AC

## Plan

1. validator.py: one iterative structural walk shared by `instance_problems` and `json_instance` (surrogate code points in values and member names, cycles by on-path identity, nesting bound `cjson.MAX_NESTING_DEPTH`); `json_instance` pre-checks then converts; `f0_validator()` built under a lock (no `functools.cache`), module-private `_reset_for_tests()`.
2. registry.py: `f0_registry()` under a lock, `_reset_for_tests()`.
3. adapter.py + new `member_order.py`: duplicated record pointer, extra artifact record, member-reorder pin `C202_MEMBER_ORDER` (SHA-256 over LF-joined member pointers in document order of each case row as `cjson.parse` reads the committed bytes; no serializer).
4. tests/engine/data/data00f0/test_e1_repairs.py: items 1–6 tests; fail-before on pre-repair code.
5. Mutation pass (5(d)); records (ADR-026, DATA00F0 dated note, D-DATA00J0-2 flip, AGENTS.md sentence).

## Test matrix

All new tests in `tests/engine/data/data00f0/test_e1_repairs.py` (28 tests incl. parametrized):
| item / AC | test | kind |
|---|---|---|
| 1 / AC1 | `test_a_lone_surrogate_on_a_pattern_path_is_a_non_json_instance`, `..._on_a_non_pattern_path_...`, `..._member_name_...`, `test_the_adapter_reports_a_surrogate_forged_body` | regression (fail-before) |
| 2 / AC1 | `test_a_cyclic_instance_is_reported_and_terminates[0-2]` (5 s guard), `test_json_instance_refuses_cycles_and_over_deep_values_without_recursion_error`, `test_over_deep_and_shared_instances`, `test_the_adapter_reports_a_cyclic_forged_body` (20 s guard), `test_a_shared_container_is_rechecked_where_it_sits_deeper` | regression |
| 3 / AC2 | `test_f0_registry_and_validator_are_built_once_on_concurrent_first_access` (fresh subprocess, 8 threads, barrier, counting builders), `test_reset_for_tests_forgets_only_the_cached_objects` | regression |
| 4 / AC3 | `test_a_repeated_artifact_record_pointer_is_reported`, `test_an_unassigned_artifact_record_is_reported`, `test_a_member_reordered_body_is_reported`, `test_a_member_reordered_row_is_reported`, `test_a_nested_member_reorder_of_an_artifact_is_reported`, `test_the_order_pins_are_the_committed_document_order`, `test_member_pointers_order_and_bounds` | regression + characterization (pins) |
| 5(a) / AC4 | `test_meta_schema_problems_names_a_meta_invalid_body` | decisiveness (V01) |
| 5(b) / AC4 | `test_the_construction_walker_finds_nested_keywords[patternProperties, invalid pattern]` | decisiveness (V02–V04) |
| 5(c) / AC4 | `test_seam_view_neg_fails_at_its_exact_keyword` | characterization |
| 5(d) / AC4 | `test_an_unavailable_case_group_is_reported`, `test_passed_requires_each_expected_outcome_even_without_problems`, `test_the_inventory_oracle_names_each_unregistered_selection` | killing tests (A04, A28, A29, R06) |
| 6 / AC5 | `test_fund04_is_never_more_permissive_than_f0_validator` | differential (characterization) |
| AC7 | full `make test` | suite |

## Progress

- 2026-11-18T03:24:07Z Phase 0 reads done. Step 0 probes at base `65c8126b` (all reproduce): surrogate on a pattern path raises UnicodeEncodeError from `validate` and from `evaluate_case` (view-permit-0007); a surrogate member name is unreported; `json_instance` passes surrogates; a cyclic dict hangs `instance_problems` (3 s guard); cyclic and over-deep `json_instance` raise RecursionError. E1-02-r2-007: `af8815f` already says `schema_path` "OMITS every `$ref` step" (validator.py comment above `schema_path`): closed by that commit, verify only (no fail-before).
- Phase 2: validator/registry/adapter repairs, new `member_order.py` (83 pins generated from `cjson.parse` of the committed C202 bytes; 6695 member pointers, none with a line feed), tests.
- Fail-before run (below), mutation pass (below), self-review (below), ADR-026, AGENTS.md, DATA00F0 dated note, D-DATA00J0-2 flip.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| Step 0 | engineered | engineered | met | Progress entry; E1-02-r2-007 closed by `af8815f` |
| 1 surrogates (AC1) | engineered + fixture-verified | engineered + fixture-verified | met | `validator._structure_problems`/`_has_surrogate`; item-1 tests incl. the adapter over SEM00F's fixture |
| 2 cycles, over-deep (AC1) | engineered + fixture-verified | engineered + fixture-verified | met | on-path ids, depth bound `cjson.MAX_NESTING_DEPTH`; `json_instance` pre-check; item-2 tests with timeout guards |
| 3 lock (AC2) | engineered | engineered | met | `registry.f0_registry`/`validator.f0_validator` lock, `_reset_for_tests`; subprocess test |
| 4 records + order (AC3) | engineered + fixture-verified | engineered + fixture-verified | met | `adapter.run_c202_adapter` repeated/unassigned; `member_order.C202_MEMBER_ORDER` (separate mapping, no serializer); item-4 tests; 83 originals pass (`test_all_83_cases_reach_their_expected_outcome`, pins test) |
| 5(a)–(c) (AC4) | engineered | engineered | met | tests listed in matrix; V01–V04 killed |
| 5(d) mutation (AC4) | engineered | engineered | met | mutation table: 50/50 killed, 0 equivalents |
| 6 statements + differential (AC5) | engineered | engineered | met | AGENTS.md DATA00F0 paragraph; differential test (1266 instances; 62 FUND04-only rejections, all date-time); no FUND04-more-permissive case (stop clause not triggered) |
| 7 records (AC6) | engineered | engineered | met | ADR-026 + index; runs/DATA00F0.md dated note; D-DATA00J0-2 DONE 2026-11-18; `git diff --stat` touches none of the forbidden paths |
| 8 consumers (AC7) | fixture-verified | fixture-verified | met | importers below; `make test` 1519 passed (PG 18.6); no consumer change |
| AC-DISABLED | fixture-verified | fixture-verified | met | library functions only; no handler/CLI/route added |
| AC-LAYERS | agentic | structural/fixture only | met | ADR-026 Consequences; D-SEM00F-2 untouched |
| Out of scope | — | — | met | no FUND04/FUND02/DATA00J0/SEM00F code, canonical byte, companion, packet, registered body, `C202_ASSIGNMENTS` or row digest changed; `jsonschema` only in validator.py |
| Cross-cutting 8/9 | — | — | met | layers stated; order now pinned (inv. 9); landed interfaces used (FUND02 parser for pins, J0 lock pattern) |
| Operating clauses (clock, CI, status, tests, harness, history, deferrals, reporting) | — | — | met | dates from `date -u`; CI read below; no living-record pins; protected records appended only |

**Consumer re-check (item 8).** `grep -rlE 'engine\.data\.data00f0|from engine\.data import data00f0' engine tests` at the base: DATA00F0's own tests (`tests/engine/data/data00f0/{conftest,test_adapter,test_companion,test_consumers,test_registry,test_validator}.py`) plus REPAIR01B's `tests/engine/data/data00j0/test_e1_repairs.py`, `tests/engine/data/data00j0/test_second_audit.py` and `tests/engine/foundation/fund02/test_e1_repairs.py`. No production importer (DATA00F1, ADMIN01B not landed at this base). All pass unchanged; no consumer edited.

## Evidence log

**Fail-before** (new tests copied onto the pre-repair tree at `65c8126b` in a detached worktree, with only the inert `member_order.py` pin module added so the file imports; `PYTHONPATH=<copy>`): **17 failed, 7 passed** (the 7 are the characterization/decisiveness tests: pins, `member_pointers`, 5(a), 5(b)×2, 5(c), differential).
| test | pre-repair outcome |
|---|---|
| surrogate on a pattern path | `UnicodeEncodeError` from validator.py:89 (`_ecma_pattern`) |
| surrogate on a non-pattern path | DID NOT RAISE InstanceError |
| surrogate member name | `instance_problems` returned `[]` |
| adapter surrogate-forged body | `UnicodeEncodeError` (aborted) |
| cyclic instance [0], [1], [2] | TimeoutError (5 s guard; hang) |
| json_instance cycles/over-deep | `RecursionError` (validator.py:140) |
| over-deep and shared | DID NOT RAISE InstanceError |
| adapter cyclic-forged body | TimeoutError (20 s guard; hang) |
| concurrent first access | 8 validator builds / 8 distinct validators (expected 1) |
| reset_for_tests | AttributeError: no `_reset_for_tests` |
| repeated record pointer | `report.passed` True |
| unassigned artifact record | `report.passed` True |
| member-reordered body / row / nested artifact | `report.passed` True / no problem |
Tests added after that run: the four 5(d) killing tests (characterization of existing checks, proven by mutation) and `test_a_shared_container_is_rechecked_where_it_sits_deeper` (a self-review correction of the new walk; it guards behaviour that did not exist pre-repair, where the walk hung on cycles).

**Mutation pass (5(d))** on a detached copy of the repaired tree (`PYTHONPATH=<copy>`, data00f0 + REPAIR01B data00j0 tests, offline). One mutant per branch (problem append removed or its condition forced false):
| id | branch | killing test |
|---|---|---|
| A01–A03 | `require_fixture` realm / runtime authority / source identity | test_adapter `test_a_non_synthetic_realm_or_runtime_authority_is_refused` (A01, A02), `test_a_fixture_from_other_bytes_is_refused` |
| A04 | run: group unavailable | **survived** → `test_an_unavailable_case_group_is_reported` |
| A05 | run: group not a list | `test_a_group_that_is_not_a_list_is_reported` |
| A06, A07 | run: repeated assignment, assignment order | `test_incomplete_assignment_coverage_is_reported`, `test_reordered_assignments_are_reported` |
| A08–A10 | run: unassigned fixture case, pinned case not evaluated, not a pinned original | `test_an_unassigned_fixture_case_is_reported`, `test_a_changed_pinned_expectation_is_reported` (A09, A10) |
| A11, A12 | run: repeated record pointer, unassigned artifact record (new) | `test_a_repeated_artifact_record_pointer_is_reported`, `test_an_unassigned_artifact_record_is_reported` |
| A13 | run: SEM00F schema assignments differ | `test_incomplete_assignment_coverage_is_reported` |
| A14–A16 | evaluate: no row/instance, not in exact parse, row ≠ exact parse | `test_a_missing_case_is_reported`, `test_a_row_without_an_instance_or_absent_from_the_parse_is_reported`, `test_a_changed_expectation_in_the_fixture_is_reported` |
| A17, A18 | evaluate: row digest, member order (new) | `test_a_changed_expectation_in_the_fixture_is_reported`, `test_a_member_reordered_body_is_reported` |
| A19 | evaluate: metadata | `test_a_changed_pinned_expectation_is_reported` |
| A20–A22 | evaluate: missing record, record schema, record body | `test_a_changed_record_is_reported` |
| A23–A25 | evaluate: schema missing, non-JSON instance, outcome mismatch | `test_a_schema_missing_from_the_registry_is_reported`, `test_an_unencodable_body_is_reported_not_raised`, `test_a_changed_body_is_reported` |
| A26, A27 | `AdapterReport.passed` no-problems term, pinned-table term | `test_an_unassigned_fixture_case_is_reported`, `test_a_report_built_from_other_assignments_does_not_pass` |
| A28, A29 | `AdapterReport.passed` every-outcome term; `CaseOutcome.passed` expected-outcome term | **survived** (implied by the problem checks for reports `run_c202_adapter` builds; not for directly built ones) → `test_passed_requires_each_expected_outcome_even_without_problems` |
| A30 | order pin gated to the pinned original value (gate removed) | test_adapter `test_a_consistently_forged_fixture_body_is_reported` |
| R01–R05, R07, R08 | `inventory_problems` repeated, missing, unexpected, order, own entries, registrar, body | test_registry `test_the_inventory_oracle_rejects_missing_extra_reordered_and_changed` (R05: `test_the_inventory_oracle_rejects_extra_own_entries`) |
| R06 | `inventory_problems` not registered | **survived** → `test_the_inventory_oracle_names_each_unregistered_selection` |
| C01–C05 | `composition_problems` registrars, J0 entries, own selections, documents, closure | test_registry `test_composition_problems_detect_a_foreign_or_incomplete_registry` (C01, C03), `test_composition_requires_the_very_j0_entries`, `..._documents_other_than_the_five`, `..._an_open_closure` |
| V01–V04 | meta-schema bodies validated; walker `properties`/`anyOf`/`items` descent | `test_meta_schema_problems_names_a_meta_invalid_body`, `test_the_construction_walker_finds_nested_keywords` |
| V05–V07 | new walk: value surrogate, member-name surrogate, nesting bound | item-1/2 tests |
Totals: 42 listed problem-reporting branches (A01–A29, R01–R08, C01–C05) + 8 further checks (A30, V01–V07) = 50; first pass 4 survivors, all killed after the killing tests were added (re-run: 4/4 killed). **Equivalent mutants: none.**

**Self-review** (fallback discipline, F-027: no nested subagent in Devin CLI; every judgment argued from the diff re-read on disk). Pass 1: ruff/format/mypy clean; data00f0 suite green. Pass 2 findings fixed: (1) memoizing shared containers once let a shared container recurring deeper escape the nesting bound → walk again where deeper (≤129 walks per container) + test; (2) dead non-string-key check in `_converted` removed (the pre-check refuses them); (3) differential strengthened to prove every FUND04-only rejection is date-time. `json_instance` keeps accepting dict/list subclasses as before (behaviour preserved).

**D-DATA00J0-2 re-run** on the repaired tree: `len(registry)=180`, `meta_schema_problems()=[]`, `ref_agreement_problems()=[]`, 696 `$ref`s, 10 patterns; jsonschema 4.26.0, referencing 0.37.0, jsonschema-specifications 2025.9.1, regress 2026.9.1.

**Differential** (item 6): 1266 instances over the 6 shared F2 definitions; FUND04 accepted 396, all accepted by `f0_validator`; 62 rejected by FUND04 only (F1UseEvaluation 26, PolicyBinding 26, F1UseScope 10), every one a `format: date-time` rejection (FUND04 accepts all 62 with its date-time check patched out); named example `evaluated_at: "2030-01-01 00:00:00"`.

**Suite:** `make test` 1519 passed in 175.73s (PostgreSQL 18.6 via Docker, nothing skipped) on the working tree before the first commit.

## Evidence report

1. **PR:** https://github.com/SteveVitali/Enargeia/pull/21 (base `stevenvitali/enargeia-v09-repair01b`; code head 99e5871; closeout commit follows).
2. **Acceptance criteria:** see the Gap table — every row met at its required layer (AC1/AC3 engineered + fixture-verified, AC2/AC4/AC5/AC6 engineered, AC7/AC-DISABLED fixture-verified, AC-LAYERS structural only). No `met-engineered` row, no new deferral.
3. **Gap analysis:** the contract was re-read in full at 4.1. Gaps found after first implementation: (a) the memoized shared-container walk escaped the nesting bound where a shared container recurs deeper → re-walk where deeper + test; (b) four mutation survivors (A04, A28, A29, R06) → killing tests; (c) the differential only counted FUND04-only rejections → now proves each is a date-time rejection. Deliverable 4's pin covers the whole case row (body included); recorded in ADR-026 as a deliberate superset.
4. **Verification:** `make test` 1519 passed (PG 18.6, Docker, none skipped); `make lint` clean in a clean detached worktree at 99e5871; fail-before 17/24 on the pre-repair tree; mutation 50/50; validator tree + `--staged` history 0 violations; hosted CI pass #21@99e5871 (stack #20 pass).
5. **Deviations/deferrals:** none. No existing assertion changed; no consumer changed. Independent in-ticket review not run (Devin CLI has no nested-subagent tool, F-027): the coordinator owes it after this close.
6. **CI:** `ci: pass #21@99e5871 (check 44233063130) · stack: #20 pass`.

## Review and corrections (2026-11-18)

**Verdict:** independent review of `6abd64c8` — **PASS-WITH-FIXES**: 0 blocker, 0 major, 4 minor, 4 nit (reviewer model and effort unverified). Findings 1–7 are this ticket's and are applied in `132be00a` (ADR-027, amends ADR-026); finding 8 (the `docs/build/LEDGER.md` edit) is the coordinator's and is not touched here. Repair worker: devin-cli/claude-opus-5-5/subagent (model self-reported as a Claude Opus model, effort not observable: both unverified, F-025). Dates from `date -u`.

| # | sev | finding | disposition | tests | fail-before on `6abd64c8` |
|---|---|---|---|---|---|
| 1 | minor | `f0_registry` lock had no decisive test (L1/L2 survived: every thread called `f0_validator()` first) | fixed: the concurrency subprocess runs `validator-first`, `registry-first` and `mixed` scenarios, each asserting 1 registry build and one object | `test_f0_registry_and_validator_are_built_once_on_concurrent_first_access[validator-first, registry-first, mixed]` | pass (the lock is correct at `6abd64c8`); decisiveness shown by mutation: L1 and L2 each give 8 registry builds `registry-first` and 5 `mixed` |
| 2 | minor | a `str` subclass overriding `encode` hid a lone surrogate (`validate` raised `UnicodeEncodeError`; `json_instance` returned the subclass) | fixed: strings must be exactly `str` (refused as `<type> is not a plain JSON value`); `_has_surrogate` uses `str.encode(text, "utf-8")` | `test_a_str_subclass_is_not_a_plain_json_value` | `UnicodeEncodeError` from the ECMA `pattern` |
| 3 | minor | shared containers expanded exponentially in `json_instance` and the engine (22 levels 1.78 s; 40 never) | fixed: a container object reached twice is refused as `container already reached by another path (shared)`; the walk visits each container once. Pre-check: no production caller shares (the adapter validates SEM00F `deepcopy`s of parsed values); with the change applied, the data and foundation suites gave 1382 passed and 2 failed, the two deliberate shared-container tests listed below | `test_a_shared_container_value_is_refused_quickly` (fresh interpreter, killed after 5 s: the engine's repr runs in C where no signal fires), `test_shared_containers_are_refused_by_the_walk` | `validate`: killed at the 5 s budget (hang); `json_instance` 18/20/22 levels 0.11/0.42/1.78 s (exponential); walk returned `[]` |
| 4 | minor | mutant V6 (already-walked skip removed) survived | fixed with item 3: the skip is now the shared refusal; a 120-level shared value is refused within a 2 s guard | `test_instance_problems_walks_each_container_once` | the walk returned `[]` (accepted) |
| 5 | nit | `json_instance` re-iterated a `dict` subclass to convert (`RecursionError` when the second `items()` cycles) | fixed: containers must be exactly `dict`/`list`, in `json_instance` too; the conversion uses `dict.items(value)` | `test_dict_and_list_subclasses_are_not_plain_json_values` | `RecursionError` |
| 6 | nit | "FUND04 never more permissive" stated without its corpus | fixed: `AGENTS.md` DATA00F0 sentence (that sentence only) and ADR-027 §4 now say "on the named corpus (FUND04 World bindings/evaluations and their mutants)" | — | — |
| 7 | nit | mutation record lacked L1, L2, V6; "50/50 killed" | fixed: rows and corrected total below | — | — |
| 8 | nit | ledger edit | coordinator's; not touched | — | — |

**Fail-before** (the new test file on a detached `6abd64c8` worktree, `PYTHONPATH=<copy>`; new and changed tests only): **7 failed, 3 passed**. The 3 passes are the three concurrency scenarios (characterization of a correct lock, decided by L1/L2 below).

**Changed existing tests (flagged; ADR-027 Consequences).** Two REPAIR01C tests asserted ADR-026's shared-container acceptance on purpose (not incidental sharing), so their assertions changed and no value was deep-copied to hide sharing:
- `test_over_deep_and_shared_instances`: the shared value is now refused (two named problems; `json_instance` raises); its tree form (deep copies) still validates and converts.
- `test_a_shared_container_is_rechecked_where_it_sits_deeper` → renamed `test_a_container_reached_shallow_and_again_deep_is_refused_as_shared`: refused as shared where it recurs; its tree form is still held to the nesting bound with the same problem as before.
No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed. No consumer changed. `jsonschema` is still called only in `validator.py`.

**Mutation record, additions** (detached copy at the corrected tree, `PYTHONPATH=<copy>`, data00f0 + data00j0 tests; the one `test_catalog_pg` error in the copy is environmental — the runner's stripped env has no PG — and occurs on the unmutated copy too):
| id | mutant | outcome | killing test |
|---|---|---|---|
| L1 | `f0_registry()` lock removed | killed | `..._concurrent_first_access[registry-first]` (8 builds), `[mixed]` (5 builds) |
| L2 | `f0_registry()` inner re-check removed | killed | `..._concurrent_first_access[registry-first]` (8 builds), `[mixed]` (5 builds) |
| V6 (review numbering; not the table's V06) | the already-walked skip removed — on the corrected tree, the whole shared-refusal branch | killed | `test_instance_problems_walks_each_container_once` (TimeoutError at 2 s), `test_a_shared_container_value_is_refused_quickly` (5 s budget), and the shared-value assertion tests |
| N1 | shared problem not reported (skip kept) | killed | the shared-value assertion tests (5) |
| N2 | `type(node) is str` → `isinstance` | killed | `test_a_str_subclass_is_not_a_plain_json_value` |
| N3 | exact `dict`/`list` → `isinstance` | killed | `test_dict_and_list_subclasses_are_not_plain_json_values` |
| N4 | `str.encode(text, …)` → `text.encode(…)` | **equivalent** (survives: the exact-`str` check already excludes an override; defence in depth) | — |
| N5 | `walked.add` removed | killed | the shared-value tests (5) |
V05–V07 (value surrogate, member-name surrogate, nesting bound) re-run on the corrected walk: all killed. **Corrected total:** the first pass's "50/50 killed, 0 equivalents" covered 50 mutants and did not include L1, L2 or V6; L1/L2 would have survived that suite and V6 did (review). After the corrections: 58 mutants (the 50, plus L1, L2, V6, N1–N5), **57 killed, 1 equivalent (N4), 0 survivors**. The A/R/C rows target unchanged code and were not re-run.

**Verification** (on `132be00a`): data00f0 suite 169 tests (was 162: +2 concurrency scenarios, +5 tests); `make test` 1526 passed in 173.96s (PostgreSQL via Docker, none skipped); `make lint` clean in a clean detached worktree (ruff, format 139 files, mypy 63 files); `check-build-memory.sh .` 0 violations; `--range 57d9f777..HEAD` 0 violations (at `132be00a`; re-run after the records commit, see the PR body). CI: read by `ci-boundary.sh --pr 21 --stack` after push (PR body).

**Records:** ADR-027 (new; ADR-026 untouched) and the regenerated index; `AGENTS.md` one sentence. `LEDGER.md`, `BUILD_INDEX.md`, `DEFERRALS.md` and the contract are not edited (no deferral opened or closed). Not re-stated in `AGENTS.md`: its plain-JSON clause ("a lone surrogate …, a cycle or nesting deeper than 128 containers is refused as non-JSON, ADR-026") does not yet list the shared-container and subclass refusals; the edit scope here was the FUND04 sentence only, so the coordinator may extend it.
