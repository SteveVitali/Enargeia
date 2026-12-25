# RES01A — Pure typed operator and interpreted-program runtime

Spec: docs/tickets/137_RES01A__pure-typed-operator-and-interpreted-program-runtime.md (incl. the coordinator dispatch note at d36a8809)
Base: d36a8809 (the coordinator's RES01A dispatch commit; DATA02C tip bb69db20)
Branch: res01a-work (worktree /Users/stevenvitali/Enargeia-wt/res01a); PR: opened by the coordinator (#82 assumed)
Config: full implement-spec, autonomous, except push and PR (the coordinator's). Live stage offline-only; production mutations none. Nothing is mounted.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once during the run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin ca89962, ADR-173)
Started: 2026-12-25T10:49:19Z
Closed: 2026-12-25T11:29:32Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (res01a.md, worker-common.md), the ticket in full with
its dispatch note, the packet (companion.json decoded by its stated rule: 93 selections over 7 sources;
owning-sections.md §0, §8, §20, §10.3, §12.1, §12.2, 09 §3, §4.1, §4.2, §4.4, §4.5; requirements-owner.json (no
roots); schema.sql (empty); closure.json; budget.json; context-profiles/RES01A.json), effective-index.json, the
LEDGER head and the last PHASE LOG entries, manifest rows 137-138, architecture.md and conventions.md (the sections
changed), the landed owners (engine.semantic_rules, engine.codec, engine.schemas) and their tests and support
(tests/support/semantic_rules.py, canonical_commits.py, canonical_content.py). DEFERRALS was read in full by a
read-only helper agent; no row names RES01A/RES01/137.

## Deferrals read

Relevant rows noted (status unchanged): D-SEM02A-4, D-SEM02A-2, D-SEM01C-4, D-SEM01B-6 (PARTIAL), D-DATA00F1-1.
Opened: D-RES01A-1 (compiler seam, SEM02B), D-RES01A-2 (operator readings), D-RES01A-3 (mounted/staging AC4
legs, RES01B/DATA08), D-RES01A-4 (production pinned tables). None closed.

## Requirements

Contributor only: REQ-P2-RES-0013, REQ-P2-RES-0016 (consumer); original slice RES01. No requirement is credited by
carrying its id.

## Acceptance criteria

| AC | layer | verdict | evidence |
|---|---|---|---|
| AC-AUTH | engineered | met | closure complete: 93 selections all reached, 0 missing, 0 unresolved; sources at their registered original digests (test_materialized_closure.py); no stop |
| AC1 | engineered | met | engine/interpreter/ (19 modules); schema identities through engine.schemas (C201 F2_NativeCell, C202 IRExpression/ConditionExpression/SemanticProgram/NativeSubjectBinding/Port_D202_ValuePayload, D201 LogicalRef, D202 ValueResult) with uri/version/digest; ADR-195 |
| AC2 | fixture-verified | met | test_d202_oracles.py (12 operator cases: 11 implemented in the runtime, OP-transliteration-unregistered refused by SEM02A's closed decoder; oracle rules; schema examples 0-2 schema-only + semantic check, plus a schema-valid/semantic-invalid case); test_d202_scenarios.py (R04, R09, R28) |
| AC3 | fixture-verified | met at fixture layer | proven through the landed SEM02A registry (RecordedRules over SemanticRules); internal-disabled: no production importer, no workbench mention, shipped compiler seam unavailable (test_library_boundary.py); the mounted consumer is RES01B (D-RES01A-3) |
| AC4 | staging-verified | met-engineered | changed digest absent, stale record, unknown authority unavailable, unbound operator/contract, cancellation, step budget, deterministic rerun, program run bounds (test_binding_and_currentness.py, test_interpreted_programs.py); head/fence, lost-ack, idempotent replay, wall-clock timeout: D-RES01A-3 |
| AC5 | engineered | met | ticket reread after implementation (gap table below); synthetic fixtures only, no source, runtime, human, public or commercial claim |
| phase gate | — | met except CI (coordinator) and full make test (disk hold) | below |

## Plan

Library package by responsibility (`engine.interpreter`), consuming SEM02A for operators, transforms, condition
rules, bounds and selectors; the codec for exact numbers, parsing and encoding; the one schema validator. Bind
then evaluate. Programs through an explicit seam that is unavailable until SEM02B. Fixture pinned tables only.

## Test matrix

| behaviour | tests |
|---|---|
| closure / AC-AUTH | test_materialized_closure.py |
| D202 oracles | test_d202_oracles.py, test_d202_scenarios.py |
| Kleene, case, presence, D202 condition artifact | test_three_valued_conditions.py |
| decimals, units, literals | test_exact_values.py |
| dates/zones, text, keys, codebooks | test_dates_text_keys.py |
| geometry, joins, frame admission, subject handle | test_geometry_joins_frames.py |
| binding, currentness, budget, cancellation | test_binding_and_currentness.py |
| programs (seam, order, effects, edge conditions) | test_interpreted_programs.py |
| internal-disabled boundary, purity | test_library_boundary.py |

## Commands and results

All runs with `UV_PROJECT_ENVIRONMENT=/Users/stevenvitali/Enargeia-wt/res01a/.venv` from the worktree, one pytest
at a time; `df -g /` showed 16-17 GB free before the runs that started the PostgreSQL harness (the codec suite's
one `pg` test).

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, mypy strict 464 files, wire check, tsc, ESLint, Prettier, `check_review.py inventory`/`map`/`live` PASS) |
| `uv run --frozen mypy --platform linux` | 0 issues, 464 source files |
| `pytest tests/engine/interpreter` | 131 passed, 0 skipped |
| `pytest tests/engine/semantic_rules tests/engine/codec tests/engine/schemas tests/architecture` | 1609 passed, 0 skipped |
| `make test` | **not run: disk hold** (coordinator dispatch note and brief); CI on the pushed head is the full-suite record |
| fail-before | on the base d36a8809 the new suite cannot import `engine.interpreter` (package absent); per-check removal below |
| `check-build-memory.sh` (pin ca89962) tree and `--range bb69db20..HEAD` | run on the close commit (results in the hand-back) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | run at close (hand-back) |

## Mutants

Isolated copy `/private/tmp/claude-501/s/634250339942/scratchpad/res01a/mut` (rsync of the worktree without
.git/.venv/frontend/docs/research), run with `PYTHONPATH=<copy>` and `PYTHONDONTWRITEBYTECODE=1`; import identity
`engine.__file__` = `<copy>/engine/__init__.py`. 32 removal/mutation controls, one per new check (Kleene error
order, case abstention, control lineage, null join, cardinality, precision bound, exact-only units, date
ambiguity, unknown CRS, operator binding, transform contract binding, stale and unknown currentness, semantic
diagnostic check, float refusal, key length prefix, UTF-8 order, edge-condition skip, step budget, cancellation,
collapse, Unicode version, weak codebook relations, is_native_state, depth bound, presence matrix, subject handle
observation, unpinned zone, deterministic model node, inexact literal, source bounds, shipped seam): **32/32
killed**; the restored copy passes 131/131. A first pass left two survivors (subject handle of another alias, source
bounds masked by target bounds); both got tests before the final pass. The first pass also showed stale bytecode
after same-size restores, hence `PYTHONDONTWRITEBYTECODE=1` and a cleared cache for the recorded pass.

## Fixes and changes outside the new package

tests/architecture/test_dependency_rules.py (LAYERS, PRODUCTION_LAYERS, ALLOWED), test_django_free_imports.py,
docs/engineering/review/module-map.json (layer, allowed, test_support), architecture.md (update note, code map,
package row, dependency block, Allowed bullet), AGENTS.md dated note, tests/support/interpreter.py. No landed owner
changed.

## Gap table

| clause / AC | status |
|---|---|
| sole D202 operator/value-state/condition runtime; no second compiler/registry | met (consumes SEM02A; compiler seam D-RES01A-1) |
| exact decimals / rational conversions | met |
| date DST / unknown timezone | met with fixture zone; production tzdb D-RES01A-4 |
| Unicode / CRS / native states | met with pinned fixture tables; D-RES01A-4 |
| no hidden network/model/UDF | met (AST boundary test; model ops abstain owner C202) |
| internal library; RES01B mounts | met; D-RES01A-3 |
| AC4 staging legs | D-RES01A-3 |
| readings not fixed by D202 | ADR-195 §6, D-RES01A-2 |
| full make test | not run (disk hold); CI by coordinator |
| dates from the clock; append-only records; harness header | met |

## Evidence report

Synthetic contract-oracle fixtures only ("synthetic contract oracle design; unexecuted" in D202). No source data,
runtime deployment, human truth, cost or public claim. The runtime emits values only, never edges or assertions.

## Repair round 1 (ADR-196)

Branch: res01a-fix1 (worktree /Users/stevenvitali/Enargeia-wt/res01a), round diff base 5b522689 (the PR #82 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once).
Inputs: the independent review at 5b522689 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..6, NITs), the adversarial
audit (findings 1-14 and its probes, inverted as tests where they fit), the coordinator's surviving mutant k4, the
repair brief and the common brief, ADR-195 and the RES01A DEFERRALS section. Rule slip: DEFERRALS, SETUP.md and
worker-context.md were read selectively (a bounded repair).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-2 / audit 3 (W1) | `BoundExpression` sealed by identity to its interpreter (final, not constructible, copyable, picklable or subclassable); `expression_not_bound_here`, `bound_kind_mismatch`; registry, transforms, condition rules and citations re-judged at every evaluate/holds | test_sealed_bindings.py | W1-identity, -kind, -registry, -transforms, -conditions, -citations: pending |
| audit 1, 2 (W2) | binding charged to the run budget and cancellable; each distinct condition rule bound once (memo); `nesting_depth_exhausted` above 128 composed nodes, `citation_depth_exhausted` above 32 citations | test_bounded_binding.py (bounded child) | W2-memo, -bind-charge, -depth, -hops: pending |
| review MAJOR-1 / audit 5 (W3) | `date_out_of_range`; exponent bounded by digit count before `int()`; exact decimal error bound; `coordinate_not_representable` before expansion; adversarial and seeded-random corpus over every operator | test_typed_outcomes.py | W3-date-overflow, -zone-overflow, -exponent-digits, -error-decimal, -geometry: pending |
| audit 4 (W4) | a fold abstains at every time precision unless its offset is written | test_dates_folds_and_precision.py | W4-fold-local: pending |
| review MINOR-2 / audit 7 (W5) | one step budget per run (every bind/evaluate/holds; `Interpreter.steps`) | test_sealed_bindings.py, test_program_emission.py | W5-per-run: pending |
| review MINOR-3 / audit 11 (W6) | unit results and factors bounded at 64 digits; literals checked at bind in every branch (int, exact JsonNumber, exact float) | test_number_bounds.py | W6-unit-output, -unit-factors, -literal-digits, -float-exact: pending |
| review MINOR-5 / audit 6 (W7) | `inherited_native` literal operands refused at decode; `native_cell` only for a present native cell; `is_native_state` judges selector operands only | test_native_provenance.py | W7-literal-native, -native-cell, -native-state-literal: pending |
| review MINOR-6 (W8) | underflow rounds under an explicit mode, else `decimal_scale_exceeded` | test_typed_outcomes.py | W8-underflow: pending |
| audit 8, 9, 10, 12, 13, 14 (W9) | codebook `unmapped_code_not_native`; non-text input follows `invalid_behavior`; edge relation honoured (unmapped abstain, broad keep native only, `emits_target`); model check over the bound closure; `input_schema_ref` against the record's `schema_ref`; declared date precision emits a date; `axis_order_not_crs_order`; `join_record_repeated`, `join_subject_repeated`; codec-keyed witness dedup | test_native_provenance.py, test_program_emission.py, test_dates_folds_and_precision.py, test_geometry_and_join_edges.py | W9-* (12): pending |
| review MINOR-1, k4 (W10) | tests only: `is_native_state` over failed/conflicting operands, rounding matrix in both owners, mis-keyed pinned zone table | test_native_provenance.py, test_number_bounds.py, test_dates_folds_and_precision.py | W10-half-up-decimal, -half-even-units, -toward-zero-units, -k4-zone-key: pending |
| review MINOR-4 (W11) | `collapse` is the literal reading (no trimming) | test_geometry_and_join_edges.py, test_dates_text_keys.py | W11-collapse: pending |

Existing assertions changed, each with its intent kept (ADR-196, flagged): the budget and cancellation thresholds in
test_binding_and_currentness.py; the `0.1` literal refused at bind and a native number under `abstain` abstaining in
test_exact_values.py; the collapse expectation in test_dates_text_keys.py; condition-parameter frames admitted under
the selector's schema in test_three_valued_conditions.py; `weakref` allowed in test_library_boundary.py. Test support:
`tests/support/interpreter.py` (`frame(schema_ref=)`, the program helpers moved from test_interpreted_programs.py)
and the new `tests/support/bounded_process.py` (a hard memory and time bound for runaway-fault tests).

### Repair round 1 commands and results

| command | result |
|---|---|
| `pytest tests/engine/interpreter` (before the bounded decorator was added) | 220 passed, 0 skipped |
| `pytest tests/engine/semantic_rules tests/engine/semantic_proposals tests/engine/codec tests/architecture` | 1471 passed, 0 skipped (`df -g /` 15 GB before the run with the codec suite's `pg` test) |
| `uv run --frozen mypy --platform linux` | 0 issues, 465 source files (after the bounded decorator) |
| `ruff check` / `ruff format` over engine/interpreter, tests/engine/interpreter, tests/support, tests/harness | clean |
| fail-before on `git archive 5b522689` (tests of this round overlaid; scratch-only shims: the new vocabulary constants without behaviour, `frame()` dropping `schema_ref`), test_bounded_binding.py excluded | 68 failed, 147 passed; the new tests that pass at base are coverage tests (rounding matrix, k4, fold at `instant`, trivial collapse cases, one underflow case) |
| fail-before of test_bounded_binding.py at base, unbounded (before the in-test bound) | the fan test did not finish within 60 s; an unbounded base run grew past 5 GB and the coordinator stopped it; the two chain tests failed `DID NOT RAISE` |
| bounded fail-before of test_bounded_binding.py | **pending (host hold)** |
| removal mutants (45, script on the isolated copy; `engine.__file__` asserted in the copy) | **pending (host hold)** |
| `pytest tests/harness/test_bounded_process.py` and the interpreter suite with the bounded decorator | **pending (host hold)** |
| `make lint` | **pending (host hold)** |
| `make test` | not run (disk hold) |

## Repair round 2 (ADR-198)

Branch: res01a-fix2 (worktree /Users/stevenvitali/Enargeia-wt/res01a), round diff base e2424a4e (the PR #82 head,
including the DATA02C merge 6a3573b9). Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context
was summarized once). Inputs: the re-review at e2424a4e (READY WITH MINORS: MINOR-1..8, NIT-1..7, proposed mutants
R01-R41), the repair brief and the common brief, ADR-196 and the RES01A DEFERRALS sections. HOST HOLD: no pytest and
no make in this round; only ruff and mypy ran.

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MINOR-1 (Y1) | re-judge replays ordered `Authority` acts through one `CurrentnessWalk` per call (each record once), charged one step per record and citation (registry uncharged) | test_rejudge_order_and_cost.py | Y1-shared-walk, Y1-charge, Y1-charge-transform: pending |
| MINOR-6 (Y5) | replay in bind's order: the same refusal as a fresh bind | test_rejudge_order_and_cost.py | Y5-order: pending |
| MINOR-3a (R04) | test only: a transform gone stale alone stops its binding | test_rejudge_order_and_cost.py | Y3-transform-replay, Y3-transform-record: pending |
| MINOR-3b (R09, R10) | tests only: a memoized rule reused deeper (128 nodes) or further down (32 citations) | test_bounded_binding.py (bounded) | Y3-reuse-depth, Y3-reuse-hops: pending |
| MINOR-3c (R32) | `conditions._native_state` guard deleted (unreachable; proof in its docstring); `values.native_cell` guard kept and tested | test_native_provenance.py | Y3-native-cell: pending |
| R29 | test only: a pipeline output past 64 digits | test_typed_outcomes.py | R29-pipeline-output: pending |
| MINOR-2 (Y2, R26) | `parse_decimal` under one explicit full context; `context.abs(context.subtract(...))` | test_hostile_inputs.py | Y2-context, Y2-abs: pending |
| MINOR-8 (Y6) | `frame.require_tree` (cycle, > 128 containers) before every copy: expression, rule ref, registry ref, condition parameters, input/schema ref, cell, subject, program ref, compiled program | test_hostile_inputs.py | Y6-expression … Y6-depth (11): pending |
| NIT-6 (Y6) | zone offset read without a UTC round trip when both folds agree | test_hostile_inputs.py | Y6-zone: pending |
| MINOR-5 (Y7) | fan-out counted across key groups; a violating group follows `multiple_matches`; `join_subject_repeated` removed; repeated record routed to D-RES01A-2 | test_geometry_and_join_edges.py | Y7-cross-group, Y7-policy: pending |
| MINOR-7 | routed to D-RES01A-2 (`MAX_COMPOSED_DEPTH` 128; `local_datetime` instant) | n/a | n/a |
| MINOR-4 (Y4, R40, R41) | `bounded_process` rewritten: fail-closed `ps`, descendants and group killed, parent-death pipe and child watchdog (`bounded_child`), Linux `PR_SET_PDEATHSIG`, drained capped output, exactly one pass | tests/harness/test_bounded_process.py | Y4-fail-closed, -poll, -child-memory, -parent-death+-pdeathsig, -drain, -pass-token, -descendants: pending |
| NIT-1..5, 7 | `number_digits` (owner) the one counter; `literal_type_unsupported`; zero mantissa; `Interpreter.__setattr__`; `SubjectHandle` never emits; value-chain stack test | test_number_bounds.py, test_sealed_bindings.py, test_program_emission.py, test_bounded_binding.py | NIT1-digits, NIT2-type, NIT3-zero, NIT4-setattr, NIT5-handle: pending |

Existing assertions changed, intent kept (ADR-198, flagged): `test_a_repeated_subject_is_refused_one_to_one` became
`test_a_repeated_subject_one_to_one_follows_the_multiple_matches_policy`; the re-judge charge moves the condition
budget in `test_one_budget_spans_every_call_of_a_run` (4 → 5) and the exact budget in
`test_one_step_budget_spans_the_whole_run` (+1 per condition `holds`). Owner change: `engine.semantic_rules` gains
`number_digits` (the private `_digits`, unchanged) and `CurrentnessWalk`/`currentness_walk` (its existing walk).

### Repair round 2 commands and results

| command | result |
|---|---|
| `uv run --frozen ruff check engine tests tools` / `ruff format --check .` | clean (1049 files formatted) |
| `uv run --frozen mypy --platform linux` | 0 issues, 467 source files |
| mutant strings (each occurs exactly once in the tree; a text check) | 39 of 39 |
| fail-before: `git archive e2424a4e` into a scratch copy, overlay this round's tests and `tests/support/{interpreter,bounded_process,bounded_child}.py`, then `pytest tests/engine/interpreter tests/harness/test_bounded_process.py -p no:cacheprovider` | **pending (host hold)** |
| removal mutants: `git archive HEAD` into a scratch copy, `python /private/tmp/claude-501/s/634250339942/scratchpad/res01a-fix2/mutants.py COPY` then `… COPY Y4-parent-death+Y4-pdeathsig` | **pending (host hold)** (39; `engine.__file__` asserted in the copy) |
| `pytest tests/engine/interpreter tests/engine/semantic_rules tests/harness tests/architecture` (on macOS and Linux CI) | **pending (host hold)** |
| `make lint`, `make test` | **pending (host hold)** |

### Repair round 2 CI fix (ADR-201; branch res01a-fix2b from 686118d2)

CI 51805008085 on 686118d2: 7 failed (all `tests/harness/test_bounded_process.py`), 9923 passed. Six failed with
`failed in its child:` and no output; the talkative child with `child watchdog: peak resident set 847 MiB above
512 MiB`.

| finding | root cause | fix | test |
|---|---|---|---|
| CI-1 (6 empty failures, talkative) | the watchdog read `ru_maxrss`, which on Linux starts at the forking session's resident set (fork copies the map's accounting, `execve` keeps its high-water mark); the CI session was about 847 MiB, so each child under that stopped on its first tick | `VmHWM` of `/proc/self/status` on Linux (the child's own), `ru_maxrss` on macOS; unreadable peak is a fail-closed stop | `test_a_child_is_not_charged_this_sessions_peak_memory` (320 MiB held by the parent, 192 MiB bound) |
| CI-2 (reason lost) | the stop line went to fd 2, which pytest's `fd` capture holds during collection and tests, then `SIGKILL` | the stop line is appended to the outcome file (read by the parent after reaping) and to the stderr duplicated at plugin import; `faulthandler` writes there too | the poll/watchdog/time tests' existing reason assertions |
| CI-3 (no exit status) | a non-zero child with empty output reported nothing | every failure names `exit code N` / `killed by signal N (NAME)` and a diagnostic line (platform, outcome file, last polled resident set, this process's peak); empty tail `(no output)` | `test_every_child_failure_names_its_exit_status` |

| command | result |
|---|---|
| Linux probe (`es-app:local` container, aarch64, Python 3.14, `--network none`; `/private/tmp/claude-501/s/634250339942/scratchpad/maxrss_probe.py`): parent 400 MiB resident, child in the harness's Popen shape | child `ru_maxrss` 412 MiB, `VmHWM` 12 MiB; with the parent's memory freed first, 12 / 12; `vfork` path 414 / 12 |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean (1050 files) |
| `uv run --frozen mypy --platform linux` / `mypy` (darwin) / `--strict` on the harness test | 0 issues (467 source files) / 0 / 0 |
| fail-before of the two new tests, and the harness file on Linux | **pending (host hold)**: hosted Linux CI is the first run (CI 51805008085 is the fail-before of CI-1/CI-2 for the existing tests) |
| `make lint`, `make test` | **pending (host hold)** |

No existing assertion changed.

## Repair round 3 (ADR-202)

Branch: res01a-fix3 (worktree /Users/stevenvitali/Enargeia-wt/res01a), round diff base 53552e68 (the PR #82 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker). Inputs: the re-review of round 2 and its CI fix
at e3eaa94b (READY WITH MINORS: MINOR-A..D, NIT-1..8), the repair brief and the common brief, ADR-198, ADR-201.
HOST HOLD: no pytest and no make in this round; only ruff and mypy ran.

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MINOR-A (V1) | `require_tree` walks each container once (remembered height and copy size), refuses past `MAX_TREE_NODES` = 2^20 copied nodes | test_hostile_inputs.py: `test_a_shared_nested_structure_is_refused_without_expanding_it` (bounded, 5 entry points), `test_a_shared_structure_is_measured_as_its_copy`, `test_a_shared_container_met_again_deeper_is_bound_by_its_height` | A1-memo, A2-size, A3-height: pending |
| MINOR-B (V2) | pairs keyed by `(left, right)`: supported once, never also a candidate | test_geometry_and_join_edges.py: `test_a_pair_matched_under_two_keys_is_supported_once` (4 cardinalities × 2 policies), `test_a_pair_supported_by_one_key_group_is_never_also_a_candidate` | B1, B2: pending |
| MINOR-C (V3) | parent waits `WNOWAIT`, records descendants with start time, sweeps every descendant and the group before reaping; child stop kills its descendants then its group; Linux `DEATH_SIGNAL` = `SIGUSR2` whose handler is the stop | tests/harness: `test_a_grandchild_dies_when_the_child_passes` ×2, `test_a_grandchild_dies_with_the_childs_parent` ×2 | C1, C2, C3 (Linux), C4: pending |
| NIT-7 | `prctl` result checked; nothing imported in `preexec_fn`; `ps` bounded (`PS_SECONDS`); watchdog exception is a stop; `Guards.stop_channels` | `test_each_stop_channel_alone_carries_the_reason` ×2, `test_a_failing_watchdog_stops_the_child`, `test_an_unreadable_peak_stops_the_child` | C5, C6, C7, C8: pending |
| MINOR-D (V4) | packet read (09 §4.5 step 5): not decided; D-RES01A-2 (g) states the code's reading and the alternative | `test_dates_folds_and_precision.py::test_a_folded_wall_time_with_its_offset_is_one_instant` (unchanged) | n/a |
| NIT-3 | `CurrentnessWalk` spent after a raise (`spent`; later calls raise) | test_rejudge_order_and_cost.py: `test_a_currentness_walk_a_judgment_raised_in_is_spent` | N3: pending |
| NIT-4 | pipelines under `localcontext(exact_context(PIPELINE_PRECISION))` | test_typed_outcomes.py: `test_a_pipeline_computes_under_its_own_exact_context` (x = 1; ambient prec 5) | N4: pending |
| NIT-6 | `_Meter` final, slotted, unassignable; `_spend` only | test_sealed_bindings.py: `test_a_run_s_spent_steps_cannot_be_reset` | N6: pending |
| NIT-8 | `AdmittedRecord`/`ExecutionFrame` check in `__post_init__` (`frame_record_not_admitted`) | test_hostile_inputs.py: `test_a_hand_built_frame_is_checked_as_the_factory_checks_it` | N8: pending |
| NIT-5 | listed in ADR-202 | n/a | n/a |
| NIT-1, NIT-2 | left, reasons in ADR-202 | n/a | n/a |

No existing assertion changed.

### Repair round 3 commands and results

| command | result |
|---|---|
| `uv run --frozen ruff check .` / `ruff format --check .` | clean (1051 files formatted) |
| `uv run --frozen mypy --platform linux` / `mypy` (darwin) | 0 issues, 467 source files / 0 |
| `python /private/tmp/claude-501/s/634250339942/scratchpad/res01a-fix3/mutants.py --check` (text check only) | 22 of 22 mutant strings occur exactly once |
| stdlib-only check of the new `require_tree` algorithm (the function body with a stub refusal, no `engine` import) | the 128/129 depth cases, the exact 2^20 size bound, the shared re-visit height and the 100-level shared DAG (refused in under 1 ms) as the tests expect |
| `waitid(WNOWAIT)` and `killpg` on a zombie-only group (stdlib probe, macOS) | `waitid` reports without reaping; `killpg` answers `EPERM` (ignored by `kill_quietly`) |
| fail-before: `git archive 53552e68` into a scratch copy, overlay this round's tests and `tests/support/{bounded_process,bounded_child}.py` where the tests need the new seams, then `pytest tests/engine/interpreter tests/harness/test_bounded_process.py -p no:cacheprovider` | **pending (host hold)** |
| removal mutants: `git archive HEAD` into a scratch copy, `python /private/tmp/claude-501/s/634250339942/scratchpad/res01a-fix3/mutants.py COPY` (22, incl. the 5 round-2 mutants rewritten for this head; `engine.__file__` asserted in the copy) | **pending (host hold)** |
| `pytest tests/engine/interpreter tests/engine/semantic_rules tests/harness tests/architecture` (macOS and Linux CI) | **pending (host hold)** |
| `make lint`, `make test` | **pending (host hold)** |

