# SEM03A — Task policies, model configurations and challenger versions

Spec: docs/tickets/133_SEM03A__task-policies-model-configurations-and-challenger-versions.md (incl. the 2026-12-24T14:52:41Z coordinator dispatch note)
Base: 0625eb86 (the coordinator's SEM03A dispatch on the SEM01B tip 62c8ea6f)
Branch: sem03a-work (worktree /Users/stevenvitali/Enargeia-wt/sem03a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No model is called.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T14:53:17Z
Closed: 2026-12-24T15:37:07Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem03a.md, worker-common.md), the ticket in full
with its dispatch note, the packet companions (contract.factored.json decoded in full, owner-sections,
requirements, interface-contracts), the LEDGER head and the last PHASE LOG entries, manifest row 133 and its
global rules, architecture.md and conventions.md, the SEM01B and OPS02/FUND06 library interfaces consumed, and
the DEFERRALS rows named by the dispatch note plus a full search for SEM03A, task policies, model
configurations, prompts, challengers and sem_c06 (no row names them).
Rule slips: ACTIVE_WORK.md and EXECUTION_PROTOCOL §2 were not re-read; DEFERRALS outside the named rows was
read by search and headings, not line by line.

## Deferrals read

D-FUND06-1, -5, -8, D-OPS02-1 (F-018), D-ADMIN01A2-2, D-ADMIN01B-4, D-SEM01B-2, -4, -8, D-OPS03-10.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-ADMIN-0012 | MET-ENGINEERED / fixture-verified at the library and direct-HTTP layers (finite typed task policies in the kernel's budget dimensions with current processor permission; model programs with no fixed-weights claim, a null unknown revision and challenger revisions; prompts; server-judged observations that require revalidation; SEM-C06 configuration over the shared protocol); mounted-panel and staging legs D-SEM03A-3, durable store D-SEM03A-1 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_task_policy_versions.py (17: exact current unexpired budget, kernel dimensions and zeros, paid blocked without charge bound or kernel currency, method/model and tool/tool-call agreement, program exact, schemas equal, max_output_tokens fits, processor current, read-time re-judgement, immutable versions), test_processor_authority.py (the real admission desk: `process_external` permit, other acts and inexact refs refused) |
| AC2 | fixture-verified | test_model_programs.py (11: `remote_behavior_immutable_claim` false enforced, unknown revision null, reported needs version and time, prompt and package exact and unretired, challenger and substitution), test_model_observations.py (6: changed/undeclared observable `required`, nothing comparable `unavailable`, same `not_due`, a required receipt blocks new policies until a challenger), test_prompt_versions.py, test_closed_decoders.py (closed decoders against the extended test oracle) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM03A-3 (measured need 220 gzip bytes, 6 left) | tests/engine/workbench/task_configuration/ (21: the 18 routes bound once; typed 503 with no owner; empty complete lists; prompt → program → policy create, item, list, model and history reads; challenger revision history; expected_previous 409; 422 with `/input/...` pointers; wrong kind; stale If-Match 412; other tenant 404/empty; permission 403 per exact string; unknown authority 503; processor denied and unknown; changed observable visible and blocking; partial omissions; read refusals 400/404/410 and paging; tenantless 403; lost answer `outcome_unknown` with lookup `unknown`; same key same operation; body-size and decimal measurements) |
| AC-AUTH | engineered | test_materialized_closure.py: the packet's materialized closure is exactly 50 bodies, every producer body present (0 missing); the stop condition did not trigger |
| universal | locally-green | commands below; ci pending |

## Plan

1. Library `engine.task_configuration` (vocabulary, records, documents, budget, processor, registry) with its
   tests and the closure test.
2. Workbench owner `engine.workbench.task_configuration`, view, routes, runtime and dispatch wiring and the
   direct-HTTP route tests.
3. Removal pass on an isolated copy; ADR-182; DEFERRALS; AGENTS note; architecture guide; closeout.

B45 layout preflight: named by responsibility, nothing under `engine/semantics`; the layer is in the
dependency-rules table, the module map and the review checker in the same change; `check_review.py live` PASS.

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support, wire check, tsc/ESLint/Prettier, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 406 files |
| `pytest tests/engine/workbench` | 1627 passed, 0 skipped (13 min 50 s; PostgreSQL throwaway container, 26 GB free) |
| `pytest tests/engine/task_configuration tests/engine/workbench/task_configuration tests/engine/semantic_knowledge tests/architecture` (after the last test edits) | 591 passed, 0 skipped |
| Bundle measurement (scratch build, esbuild as `npm run build`, gzip level 6) | a minimal SEM-C06 `RecordPanel` configuration adds 220 bytes (149,860 -> 150,080); not shipped (D-SEM03A-3) |
| Body sizes (F-055) | realistic policy and program commands fit 16,384 bytes; a prompt fits up to about 14,000 characters of instruction text; a 65,536-character prompt is refused 400 by the transport; temperature 0.7 is refused 400 `malformed_body` (D-SEM03A-5) |
| build-memory validator (pin ca89962), tree and history `--range 62c8ea6f..HEAD` | results in the PHASE LOG done entry and the hand-back |

The frontend is unchanged, so no frontend unit or Playwright run was needed.

## Mutants (isolated copy /private/tmp/claude-501/s/634250339942/scratchpad/sem03a/mutcopy, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/sem03a/mutcopy/engine/__init__.py; runner sem03a/mut/mutants.py, logs mutants.log and spot.log)

41 of 41 killed, each by assertion failures (no collection error): method/model budget (m01, m02), tools and
tool calls (m03, m27, m31), schema mismatch (m04), processor at policy (m05) and at recording (m35), at read
(m23), processor act and exact ref (m19, m20), revalidation blocks policies (m06) and availability (m22),
budget identity and expiry (m07, m08), revision state and version (m09, m10), observation judgement (m11,
m12, m13, m28, m30, m37, m38), prompt schemas (m14), retired package (m15), expected_previous (m16),
variable names (m17), fixed-weights claim (m18), owner tenantless 403 (m21), paid cash (m24, m34), exact
schema version (m25), cited references (m26), substitution (m29), output tokens (m32), policy expiry at write
(m33) and read (m41), item query refusal (m36), versioned refs (m39), duplicate programs (m40).
Fail-before: the new test files cannot be collected on the base 0625eb86 (`engine.task_configuration` does
not exist), so their assertion-level evidence is these removal mutants.

## Fixes and changes outside the new packages

- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the routes, the `task_configuration`
  runtime field (`None` shipped), its purpose and installed checks.
- `docs/engineering/review/module-map.json`, `tests/architecture/test_dependency_rules.py`,
  `docs/engineering/architecture.md`: the new layer.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM03A-1 |
| Production budget and reference seams; runtime connection | D-SEM03A-2 |
| SEM-C06 panels (220 B needed, 6 B left) and staging | D-SEM03A-3 (with D-ADMIN01A2-2) |
| Readings to confirm | D-SEM03A-4 |
| 16 KiB prompts; non-binary decimals at the transport | D-SEM03A-5 (with D-SEM01B-8) |
| Executor revalidation, fallback, paid dispatch | D-SEM03A-6 (SEM03B) |
| Prompt list items carry no identity | D-SEM03A-7 |
| Budget adoption | D-FUND06-5 (unchanged; the budget owner) |

## Repair round 1 (ADR-183)

Branch: sem03a-fix1 (worktree /Users/stevenvitali/Enargeia-wt/sem03a), round diff base 444743cd (the PR #78 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-round; the
obligations carried forward).
Inputs: the independent review (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5), the adversarial audit (F1-F14
and its probes), the CI failure of run 51616753631 on 444743cd and the coordinator's mutant survivor (the head
compare-and-set in `revise`). Read: the repair brief and the common brief, ADR-182, the SEM03A AGENTS note and
DEFERRALS rows, C202 `TaskPolicyVersion`/`ModelProgramVersion`/`ModelCallReceipt`/`BudgetProfile`, E201
`PromptVersion`/`ResourceState`, F1 `UseScope`, the shared command protocol (`Invocation`, `AdmissionBook`), the
admission desk and `evaluate_use`. Rule slips: the full DEFERRALS file, SETUP.md, worker-context.md and the
manifest's global rules were not reread (selective reads for a bounded repair).

### Requirements (amended by this round)

| id | disposition |
|---|---|
| REQ-P2-ADMIN-0012 | unchanged: MET-ENGINEERED / fixture-verified at the library and direct-HTTP layers; the HTTP expected-head leg of policy and program revisions is D-SEM03A-8 (the library compares a typed head inside its lock) |

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| CI 51616753631 | `budget.py` a permitted kernel importer by file; its four names pinned | test_disabled_kernel.py::test_the_task_budget_reader_takes_kernel_vocabulary_only | CI-pin killed |
| review MAJOR-1 / audit F3 (R1) | a required receipt stays with the record; a version is released only if it answers every outstanding receipt | test_revalidation_carried_to_challengers.py (5 of 8) | R1-carry killed |
| review MAJOR-2 / audit F1 (R2) | `judge` takes the program; desk review must name the provider and a declared task purpose; `evaluate_use` permit, GateFailure unavailable | test_processor_authority.py (8, the real desk) | R2-provider, R2-purpose, R2-M1, R2-M2 killed |
| audit F2 / coordinator survivor (R3) | required typed `expected` head compared inside the lock (`<kind>_head_changed`); owner half stopped (D-SEM03A-8) | test_expected_heads_and_races.py (two-thread program and policy races, wrong and missing heads) | R3-head killed |
| review MINOR-1 (R4) | cited programs' revalidation re-judged inside the lock before the append | ::test_a_receipt_recorded_during_a_policy_check_is_never_missed | R4-recheck killed |
| coordinator survivor on 7f185b87 (R4, revise path) | the revise-path in-lock recheck is now pinned by its own two-thread test | test_expected_heads_and_races.py::test_a_receipt_recorded_during_a_policy_revision_check_is_never_missed | revise-path `_recheck` → `pass` killed (isolated archive copy, engine.__file__ inside it) |
| audit F4 (R5) | `program_problems` at recording, read, policy omissions and citation; policy citations at read | test_dependency_currentness.py (3) | R5-read, R5-adopt, R5-policy killed |
| review MINOR-2 (R6) | a dropped revision or fingerprint is unknown/required | test_model_observations.py (cases changed, flagged ADR-183), ::test_a_dropped_revision_requires_revalidation | R6-dropped killed |
| review MINOR-3 / audit F11 (R7) | `ResourceState` availability unavailable/partial | test_resource_states_and_pages.py (2) | R7-state killed |
| M7, M10, F10, F9 (R8) | currency, model query, tools and tokens, policy substitution | test_dependency_currentness.py (4), ::test_a_model_read_refuses_a_query | R8-M7, R8-M10, R8-F10-tools, R8-F10-tokens, R8-F9 killed |
| audit F6, F8, F12 (R8) | own-version receipts; byte-bounded model page with item truncations; receipt order and dedup | test_resource_states_and_pages.py (2), test_revalidation_carried_to_challengers.py (2) | R8-F6, R8-F8-bytes, R8-F8-omit, R8-F12-order, R8-F12-dedup killed |
| review MINOR-5 / audit F5 (R9) | exact decimals stored and hashed; served as the equal float or 503 `exact_number_unservable` | test_exact_numbers_and_instants.py, ::test_an_exactly_binary_decimal_is_recorded_exactly, ::test_a_decimal_with_no_equal_float_is_never_served_as_another | R9-exact, R9-serve killed |
| audit F7, F13, F14 (R10) | prompt cursor names its last item; declared-not-observed revision; uncapped program ints; RFC 3339 instants | test_configuration_routes.py::test_read_refusals_and_paging (changed, flagged), test_resource_states_and_pages.py, test_exact_numbers_and_instants.py | R10-F7, R10-F13a, R10-F13b, R10-F14 killed |

Fail-before: on a `git archive 444743cd` copy with the round's test files overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/sem03a-fix1/base, engine.__file__ inside it), 47 tests fail and
128 pass (failbefore.txt beside it): every new test above, plus the changed observation cases and paging test.
Mutants: 29 of 29 killed, each on its own copy of the head archive with engine.__file__ checked inside the copy
(runner /private/tmp/claude-501/s/634250339942/scratchpad/sem03a-fix1/mutants.py, log mutants.out).
The audit's admission-race probe is not shipped: it fails until D-SEM03A-8.

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, strict mypy, wire check, tsc/ESLint/Prettier, review checker inventory/map/live) |
| `uv run mypy --platform linux` | 0 issues, 406 files |
| `pytest tests/engine/task_configuration tests/engine/workbench/task_configuration tests/engine/execution tests/engine/admission tests/architecture tests/engine/workbench/commands` | 1048 passed, 0 skipped |
| `make test` (PostgreSQL via Docker, 25 GB free at start) | exit 0: Python 8631 passed, 1 skipped (`RLIMIT_AS is enforced on Linux only`, macOS), review checker 356 passed, frontend unit 246 passed, Chromium 165 passed |
| frontend | unchanged (no file under `frontend/`) |
| build-memory validator (pin ca89962), tree and `--range 62c8ea6f..HEAD` | see the PHASE LOG entry and the hand-back |

## Repair round 2 (ADR-184)

Branch: sem03a-fix2 (worktree /Users/stevenvitali/Enargeia-wt/sem03a), round diff base 2c71b95d (the PR #78 head
after repair round 1). Harness: claude-code/claude-opus-5-5/subagent (one fresh worker, narrow round).
Inputs: the focused re-review at 2c71b95d (CHANGES REQUIRED: MAJOR-A, MINOR-B, MINOR-C) and its probes, the round-2
brief, ADR-182/183 and the SEM03A DEFERRALS rows. D-SEM03A-8 and the shared transport were not touched (brief).
Rule slips: SETUP.md, worker-context.md, the manifest's global rules and the full DEFERRALS file were not reread
(selective reads for a narrow repair).

### Round 2 repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| re-review MAJOR-A (F1) | no record-wide `answered` set; a requiring receipt blocks each version whose declared identity it contradicts until a later-observed matching receipt | test_revalidation_carried_to_challengers.py::test_answer_then_revert_keeps_the_contradicted_identity_blocked (the probe's scenario), ::test_a_challenger_answering_the_receipt_is_released (changed, flagged) | F1-answered-set, F2-no-supersession killed |
| re-review MINOR-B (F2) | every version judged after each receipt, siblings recorded before it included; late receipts re-judge in observation order | ::test_a_receipt_blocks_a_sibling_recorded_before_it, ::test_a_receipt_on_an_older_version_blocks_the_head_with_its_identity, ::test_a_late_observation_never_supersedes_a_newer_contradiction (guards the new supersession rule; passes on the base) | F2-own-version-only, F2-late-branch-off, F2-no-observation-order killed |
| coordinator survivor on 5890c0c1 (`blocking` match reset → `pass`) | the reset is pinned on the two paths that reach it: a revise after a release by later evidence, and a late observation re-judge | test_revalidation_carried_to_challengers.py::test_a_release_by_later_evidence_holds_for_a_new_version, ::test_a_late_receipt_keeps_a_release_by_the_latest_observation | reset → `pass` killed (2 failed, 142 passed; isolated archive copy, engine.__file__ inside it) |
| re-review MINOR-C (F3) | list pages withhold the record, name `exact_number_unservable:<id>` (partial), page past it; item reads stay 503 | test_resource_states_and_pages.py::test_a_record_with_an_unservable_decimal_is_withheld_from_list_pages[programs, models] (limit=1 and size-bounded paging, filter, other tenant) | F3-raise, F3-unnamed, F3-cursor-not-advanced killed |

Fail-before: base code (2c71b95d `registry.py`, `owner.py`) under this round's tests on a `git archive HEAD` copy
(engine.__file__ inside the copy): 6 failed, 167 passed (the four revalidation tests above, the changed one included, and both F3 cases).
Mutants: 8 of 8 killed, each on its own `git archive HEAD` copy with engine.__file__ checked inside it (runner
/private/tmp/claude-501/s/634250339942/scratchpad/sem03a-fix2/mutants.py, log mutants.log). The first
F3-cursor-not-advanced run survived because the withheld record sorted first; the test now places it between
shown records, and the mutant is killed.

### Round 2 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 406 files |
| `pytest tests/engine/task_configuration tests/engine/workbench/task_configuration tests/engine/execution tests/architecture` (PostgreSQL via Docker, 28 GB free) | 791 passed, 0 skipped |
| build-memory validator (CI pin), tree and `--range 62c8ea6f..HEAD` | see the PHASE LOG entry and the hand-back |
