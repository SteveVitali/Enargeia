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


## Repair round 4 (ADR-205)

Branch: res01a-fix4 (worktree /Users/stevenvitali/Enargeia-wt/res01a), round diff base ffccc509 (the PR #82 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker). Inputs: re-review 3 at ffccc509 (READY WITH MINORS:
MINOR-1, NIT-1..7) and the coordinator's guarded mutant run on ffccc509 (98: 85 killed, 9 STALE, 4 SURVIVED). Every
pytest ran through the coordinator's guard (`pytest_guarded.py` terms: host lock, one throwaway PostGIS container per
call, tree RSS / swap / disk / wall-clock trip) on `git archive` copies with `PYTHONPATH=<copy>` and `engine.__file__`
asserted inside the copy (driver `/private/tmp/claude-501/s/634250339942/scratchpad/res01a-fix4/drive4.py`, results
`results.jsonl` beside it). No TRIP occurred; peak pytest-tree RSS 523 MiB. Every pytest run listed in this section
was guarded (all before the host CLEAR at 19:32Z, and the architecture/semantic-rules run after it); the only
normal (unguarded) run was the full `make test`, which the coordinator stopped (below).

### Repair table

| item | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| Z1 / MINOR-1 (a) | the child's exit sweep (`pytest_unconfigure`): stop and kill every listed descendant | `test_a_grandchild_that_left_the_group_dies_when_the_child_passes_at_once` ×2 | Z1-exit-sweep, Z1-child-sweep: killed |
| Z1 / MINOR-1 (b) | Linux `PR_SET_CHILD_SUBREAPER` in `preexec_fn` (checked) | `test_a_double_forked_grandchild_is_adopted_by_the_child_and_swept` (Linux only) | Z1-subreaper: Linux CI only |
| Z1 / MINOR-1 (c) | the parent's sweep stops the group (`SIGSTOP`), then `stop_descendants` lists until stable | `test_the_parent_sweep_stops_the_group_before_it_lists[child/grandchild]` | Z1-group-stop, Z1-fixed-point: killed |
| Z4 (Y4-descendants) | test with recording off (`Guards.record_descendants`): only the listing kills | `test_the_parent_sweep_lists_the_descendants_of_a_running_child` | Z1-listed: killed |
| recorded path | test: a child ending by `os._exit` (no exit sweep) | `test_a_recorded_grandchild_dies_when_the_child_quits_without_its_sweep` | Z1-recorded: killed |
| NIT-1 | each step of `_stop` under its own `suppress(BaseException)`; the parent reaps in a `finally` | `test_a_failing_descendant_pass_never_spares_the_group` | Z1-stop-suppress: killed |
| own `ps` | `process_table` drops its own `ps` pid | `test_a_listing_never_lists_its_own_ps` | Z1-own-ps: killed |
| Z2 (W3-zone-overflow) | reachable: a fold on 9999-12-31 (`edge_fold_tzif`) | `test_a_fold_at_the_calendar_edge_is_out_of_range_never_an_error` | Z2-zone-overflow: killed |
| Z3 (A1-memo), NIT-4 | memo checked before the members are copied; `_members` the one read (seam) | `test_each_shared_container_is_read_once` | Z3-memo, Z3-order: killed |
| NIT-5 | `deduplicate_witnesses` runs `require_tree` on each key value | `test_a_witness_value_no_copy_may_walk_is_kept_apart` | N5-witness: killed |
| NIT-2, NIT-3, NIT-6, NIT-7 | stated: `bounded_child` docstring and ADR-205 §1 (NIT-2), §1 residual (NIT-3, left), DEFERRALS note (NIT-6), ADR-205 §6 (NIT-7) | n/a | n/a |
| wording | module docstrings and ADR-205 §1 list exactly what is killed and what can be missed (ADR-202 §3 corrected) | n/a | n/a |

No existing assertion changed. One correction during the round: the steady spawner first slept 1.5 s under a 2 s
deadline, and on this loaded host the child's start-up used the margin (baseline: 2 failures, `assert spawned`); it
now spawns at once every 20 ms under a 4 s deadline (91197f5e).

### Guarded runs

| run | copy | result | peak RSS |
|---|---|---|---|
| head baseline `tests/engine/interpreter tests/harness/test_bounded_process.py` | `git archive bb21d9ec` | 289 passed, 1 skipped (Linux-only), 2 failed (the spawner timing above) in 135 s | 389 MiB |
| head harness rerun `tests/harness/test_bounded_process.py` | head2 (engine and tests equal to 91197f5e) | 29 passed, 1 skipped (Linux-only) in 100 s | 215 MiB |
| `tests/architecture tests/engine/semantic_rules` (after the CLEAR, still guarded) | head2 | 754 passed in 91 s | 523 MiB |
| round-1 bounded fail-before `test_bounded_binding.py`, `--bound` | the round-1 copy (`git archive 5b522689` + round-1 overlay and shims, reused from res01a-fix1/fb) | 3 failed (`test_deep_compositions_are_refused_typed_never_a_stack_overflow`: RecursionError; `test_the_deepest_admitted_composition_fits_the_interpreter_stack` and `test_citation_chains_beyond_the_cap_are_refused`: DID NOT RAISE), 2 deselected, no trip, 3 s | 170 MiB |
| round-2 fail-before, `--bound` | `git archive e2424a4e` + 53552e68's round-2 interpreter tests, harness test and `tests/support/{interpreter,bounded_process,bounded_child}.py`; shims: `frame.require_tree` as a no-op, `semantic_rules.number_digits` = the existing `documents._digits` | 28 failed, 232 passed in 82 s: 23 interpreter tests of round 2 (join fan-out, hostile structures, calendar edges, ambient context, digit owner, budget, re-judge order/cost, run state); 5 harness tests fail with `PermissionError` from the round-2 harness's own `killpg` on macOS (the zombie-only-group `EPERM` fixed in round 3) | 354 MiB |
| round-3 fail-before, `--bound` | `git archive 53552e68` + ffccc509's round-3 interpreter tests and harness test (base harness support); shim `frame.MAX_TREE_NODES` constant | 24 failed, 256 passed in 165 s: all 11 round-3 interpreter tests (pairs, shared structure, hand-built frame, spent walk, meter, pipeline context) and 13 harness tests (the base harness: grandchild, parent-death, channel, watchdog tests; 6 `EPERM`) | 412 MiB |
| round-4 fail-before, `--bound` | `git archive ffccc509` + this round's interpreter tests, `tests/support/interpreter.py` and harness test; shim: the `Guards.record_descendants` seam (2 lines) | 7 failed, 58 passed, 1 skipped in 163 s: visit-once, witness, `at_once[False]`, `stops_the_group[child]`, `[grandchild]`, failing descendant pass, own `ps`. Passing at base as designed: the zone-overflow test (the handler existed; it is that mutant's killer), `at_once[True]` (a poll saw it), the listing and recorded-path tests (existing code; their mutants' killers) | 426 MiB |

The fan tests deselected in the round-1 run: `test_shared_rules_are_bound_once_and_binding_is_budgeted` (the known
exponential binding, 5.3 GB this morning) and `test_binding_asks_for_cancellation_first` (the same fan, two levels).

### Mutants

The coordinator's run on ffccc509 (`/private/tmp/claude-501/s/634250339942/scratchpad/res01a-verify/table.md`), 98
mutants, no trip, peak 978 MiB:

| id | round | result | tail |
|---|---|---|---|
| W1-identity | r1 | killed | 1 failed in 0.22s |
| W1-kind | r1 | killed | 1 failed, 2 passed in 0.23s |
| W1-registry | r1 | STALE | W1-registry: occurs 0 |
| W1-transforms | r1 | STALE | W1-transforms: occurs 0 |
| W1-conditions | r1 | STALE | W1-conditions: occurs 0 |
| W1-citations | r1 | STALE | W1-citations: occurs 0 |
| W2-memo | r1 | killed | 1 failed in 2.86s |
| W2-bind-charge | r1 | killed | 1 failed in 2.76s |
| W2-depth | r1 | killed | 1 failed, 2 passed in 5.61s |
| W2-hops | r1 | killed | 1 failed, 4 passed in 7.29s |
| W3-date-overflow | r1 | killed | 1 failed in 0.05s |
| W3-zone-overflow | r1 | SURVIVED | 20 passed in 15.95s |
| W3-exponent-digits | r1 | killed | 1 failed, 4 passed in 1.01s |
| W3-error-decimal | r1 | killed | 1 failed, 18 passed in 13.43s |
| W3-geometry | r1 | killed | 1 failed, 14 passed in 9.14s |
| W4-fold-local | r1 | killed | 1 failed in 0.19s |
| W5-per-run | r1 | killed | 1 failed in 0.28s |
| W6-unit-output | r1 | STALE | W6-unit-output: occurs 0 |
| W6-unit-factors | r1 | killed | 1 failed, 27 passed in 0.26s |
| W6-literal-digits | r1 | STALE | W6-literal-digits: occurs 0 |
| W6-float-exact | r1 | killed | 1 failed, 23 passed in 0.21s |
| W7-literal-native | r1 | killed | 1 failed in 0.14s |
| W7-native-cell | r1 | killed | 1 failed, 7 passed in 0.27s |
| W7-native-state-literal | r1 | STALE | W7-native-state-literal: occurs 0 |
| W8-underflow | r1 | killed | 1 failed, 4 passed in 1.01s |
| W9-codebook-native | r1 | killed | 1 failed, 4 passed in 0.21s |
| W9-invalid-behaviour | r1 | killed | 1 failed, 26 passed in 0.24s |
| W9-unmapped-edge | r1 | killed | 1 failed, 1 passed in 0.26s |
| W9-broad-edge | r1 | killed | 1 failed, 3 passed in 0.28s |
| W9-emits-target | r1 | STALE | W9-emits-target: occurs 0 |
| W9-model-closure | r1 | killed | 1 failed, 7 passed in 0.31s |
| W9-input-schema | r1 | killed | 1 failed, 3 passed in 0.14s |
| W9-day-precision | r1 | killed | 1 failed, 3 passed in 0.23s |
| W9-axis-order | r1 | killed | 1 failed in 0.20s |
| W9-join-record | r1 | killed | 1 failed, 1 passed in 0.20s |
| W9-join-subject | r1 | STALE | W9-join-subject: occurs 0 |
| W9-dedup-order | r1 | killed | 1 failed, 13 passed in 0.21s |
| W10-k4-zone-key | r1 | killed | 1 failed, 8 passed in 0.27s |
| W10-half-up-decimal | r1 | killed | 1 failed, 17 passed in 0.31s |
| W10-half-even-units | r1 | killed | 1 failed, 25 passed in 0.30s |
| W10-toward-zero-units | r1 | killed | 1 failed, 26 passed in 0.30s |
| W11-collapse | r1 | killed | 1 failed, 16 passed in 0.30s |
| Y1-shared-walk | r2 | killed | 1 failed, 2 passed in 0.23s |
| Y1-charge | r2 | killed | 1 failed, 2 passed in 0.23s |
| Y1-charge-transform | r2 | killed | 1 failed, 2 passed in 0.24s |
| Y5-order | r2 | killed | 1 failed in 0.20s |
| Y3-transform-replay | r2 | killed | 1 failed, 1 passed in 0.21s |
| Y3-transform-record | r2 | killed | 1 failed, 1 passed in 0.21s |
| Y3-reuse-depth | r2 | killed | 1 failed, 6 passed in 9.30s |
| Y3-reuse-hops | r2 | killed | 1 failed, 7 passed in 10.24s |
| Y3-native-cell | r2 | killed | 1 failed, 7 passed in 0.25s |
| R29-pipeline-output | r2 | killed | 1 failed, 16 passed in 10.31s |
| Y2-abs | r2 | killed | 1 failed, 13 passed in 1.83s |
| Y6-expression | r2 | killed | 1 failed in 4.85s |
| Y6-registry | r2 | killed | 1 failed, 2 passed in 0.22s |
| Y6-rule-ref | r2 | killed | 1 failed, 2 passed in 0.22s |
| Y6-parameters | r2 | killed | 1 failed, 3 passed in 0.23s |
| Y6-input-ref | r2 | killed | E   IndentationError: unexpected indent |
| Y6-schema-ref | r2 | killed | 1 failed, 4 passed in 0.23s |
| Y6-cell | r2 | killed | E   IndentationError: unexpected indent |
| Y6-subject | r2 | killed | E   IndentationError: unindent does not match any outer indentation level |
| Y6-program-ref | r2 | killed | 1 failed, 5 passed in 0.24s |
| Y6-program | r2 | killed | 1 failed, 5 passed in 0.26s |
| Y6-depth | r2 | killed | 1 failed in 4.71s |
| Y6-zone | r2 | killed | 1 failed, 11 passed in 1.81s |
| Y7-cross-group | r2 | killed | 1 failed, 5 passed in 0.20s |
| Y7-policy | r2 | killed | 1 failed, 5 passed in 0.20s |
| NIT1-digits | r2 | killed | 1 failed, 4 passed in 0.24s |
| NIT2-type | r2 | killed | 1 failed, 5 passed in 0.24s |
| NIT3-zero | r2 | killed | 1 failed, 6 passed in 0.24s |
| NIT4-setattr | r2 | killed | 1 failed, 8 passed in 0.30s |
| NIT5-handle | r2 | killed | 1 failed, 9 passed in 0.44s |
| Y4-fail-closed | r2 | killed | 1 failed, 3 passed in 16.38s |
| Y4-drain | r2 | killed | 1 failed, 13 passed in 47.63s |
| Y4-pass-token | r2 | killed | 1 failed, 19 passed in 72.65s (0:01:12) |
| A1-memo | r3 | SURVIVED | 14 passed in 9.43s |
| A2-size | r3 | killed | 1 failed, 7 passed in 4.95s |
| A3-height | r3 | killed | 1 failed, 9 passed in 1.97s |
| B1-supported-once | r3 | killed | 1 failed, 8 passed in 0.21s |
| B2-not-also-candidate | r3 | killed | 1 failed, 12 passed in 0.20s |
| C1-sweep | r3 | killed | 1 failed, 8 passed in 45.95s |
| C2-recorded | r3 | killed | 1 failed, 6 passed in 36.13s |
| C3-death-signal | r3 | killed | 1 failed in 0.21s |
| C4-child-descendants | r3 | killed | 1 failed, 11 passed in 56.39s |
| C5-watchdog-fails-closed | r3 | killed | 1 failed, 14 passed in 56.30s |
| C6-outcome-channel | r3 | killed | 1 failed, 12 passed in 44.60s |
| C7-stderr-channel | r3 | killed | 1 failed, 13 passed in 46.72s |
| C8-unreadable-peak | r3 | killed | 1 failed, 15 passed in 58.13s |
| N3-spent-walk | r3 | killed | 1 failed, 5 passed in 0.28s |
| N4-pipeline-context | r3 | killed | 1 failed, 17 passed in 10.00s |
| N6-meter | r3 | killed | 1 failed, 9 passed in 0.28s |
| N8-frame-records | r3 | killed | 1 failed, 10 passed in 1.88s |
| Y2-context | r3 | killed | 1 failed, 13 passed in 1.83s |
| Y4-poll | r3 | killed | 1 failed, 1 passed in 11.78s |
| Y4-child-memory | r3 | killed | 1 failed, 2 passed in 14.36s |
| Y4-pdeathsig | r3 | SURVIVED | 21 passed in 74.25s (0:01:14) |
| Y4-descendants | r3 | SURVIVED | 21 passed in 72.95s (0:01:12) |
| Y4-parent-death+Y4-pdeathsig | r2+r3 | killed | 1 failed, 7 passed in 39.38s |

Dispositions this round:

- **SURVIVED** `W3-zone-overflow` → reachable; killed as Z2-zone-overflow. `A1-memo` → killed as Z3-memo (the
  round-3 note "A1 hangs without the fix" was wrong: the 2^20 size cap ends the walk). `Y4-descendants` → killed as
  Z1-listed (recording off). `Y4-pdeathsig` → a Linux-only redundant layer (the parent-death pipe covers it); killed
  with the pipe's removal (`Y4-parent-death+Y4-pdeathsig`); its new form is the removed `PR_SET_PDEATHSIG` check,
  Linux only.
- **STALE** `W1-registry`, `W1-transforms`, `W1-conditions`, `W1-citations` → rewritten in round 2 as ordered
  `Authority` acts through one `CurrentnessWalk`; covered by `Y1-*`, `Y5-order`, `Y3-transform-*` (killed).
  `W7-native-state-literal` → the guard was deleted in round 2 as unreachable (proof in its docstring).
  `W9-join-subject` → `join_subject_repeated` was removed in round 2 (`Y7-*` killed). `W6-unit-output`,
  `W6-literal-digits`, `W9-emits-target` → re-expressed below.

This round's mutants (head2; one guarded job each, `--bound`):

| id | removes | result |
|---|---|---|
| Z1-exit-sweep | the child's `pytest_unconfigure` sweep | killed (1 failed, 1 passed) |
| Z1-group-stop | the parent's group `SIGSTOP` before listing | killed |
| Z1-fixed-point | listing again until stable (one listing only) | killed (`[grandchild]`) |
| Z1-listed | listing under the child in the parent's sweep | killed |
| Z1-recorded | the recorded descendants in the parent's sweep | killed |
| Z1-child-sweep | the child's descendant pass (stop and exit) | killed |
| Z1-stop-suppress | the descendant pass's own `suppress` in `_stop` | killed |
| Z1-own-ps | dropping the listing's own `ps` pid | killed |
| Z1-subreaper | `PR_SET_CHILD_SUBREAPER` | not run here (Linux only; killer skipped on macOS) |
| Z2-zone-overflow | `except OverflowError` around `zone.offsets` | killed |
| Z3-memo | the memo (`known = None`) | killed |
| Z3-order | the members read before the memo | killed |
| N5-witness | `require_tree` on witness values | killed |
| W6-unit-output-r4 | the unit output digit bound | killed |
| W6-literal-digits-r4 | the literal digit bound | killed |
| W9-emits-target-r4 | `relation in EMITTING_RELATIONS` | killed |

15 run, 15 killed, no trip; one Linux-only, not run.

### Repair round 4 commands and results

| command | result |
|---|---|
| `uv run --frozen ruff check .` / `ruff format --check .` | clean (1051 files) |
| `uv run --frozen mypy` / `mypy --platform linux` | 0 issues, 467 source files |
| `mypy --strict --explicit-package-bases` on the harness files | 0 issues |
| `make lint`'s other Python parts: `generate_workbench_wire.py --check`; ruff, format, `mypy --strict` and `check_review.py inventory/map/live` on `docs/engineering/review` | clean / PASS (0 problems) |
| guarded runs and mutants | above |
| full local `make test` (normal, after the host CLEAR at 19:32Z) | full local make test stopped at 12 GiB free by the coordinator's disk watchdog; CI is the full-suite gate (not a result: neither a pass nor a fail) |
| browser tests alone, xdist | not run (brief) |
| Linux-only tests (`test_a_double_forked_grandchild_is_adopted_by_the_child_and_swept`, Z1-subreaper, the Linux `PR_SET_PDEATHSIG` path) | hosted Linux CI only |

## Repair round 5 (ADR-208)

Branch: res01a-fix5 (worktree /Users/stevenvitali/Enargeia-wt/res01a), round diff base 90cd716f (the PR #82 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker). Input: re-review 4 at 90cd716f (READY WITH MINORS:
MINOR-1..3, NIT-1..7). Tiny round, test support only (no engine code changed). Every run against old code and every
mutant ran through `pytest_guarded.py --bound` on `git archive` copies (`.venv` symlinked; `engine.__file__` and
`tests.support.bounded_process.__file__` asserted inside the copy), each with a fresh empty `TMPDIR` (driver
`/private/tmp/claude-501/s/634250339942/scratchpad/res01a-fix5/drive5.py`, results `results.jsonl` beside it). Each
recorded kill below was read in its log: every one is a survivor assertion, `DID NOT RAISE` or the child's own
failure, never a start-up or pid-file timeout. No trip; peak tree RSS 605 MiB.

### Correction to the round-4 mutant records (kept as written above)

- `Z1-listed`: round 4 recorded "killed". Its failure was a start-up timeout ("no pid written … within 1 s"; on this
  host each harness child spent about 5 s collecting under a `$TMPDIR` of ~43,000 entries). The re-reviewer's
  clean-`TMPDIR` rerun killed it for the right reason (`_gone_within`).
- `Z1-fixed-point`: round 4 recorded "killed (`[grandchild]`)". Its failure was a start-up timeout (`assert spawned`);
  on the re-reviewer's clean-`TMPDIR` reruns it was killed in 2 of 4 runs and survived 2 (one passing run left an
  orphaned `sleep 60`).
- So round 4's "15 run, 15 killed" was 13 genuine kills and 2 start-up timeouts. `Z1-subreaper` has never been run as a
  mutant on any platform: only its killer runs, at head, on hosted Linux CI (re-review 4 NIT-4).

### Repair table

| item | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| U1 / MINOR-1 | `kill_all`; `stop_descendants` kills what it stopped before any exception propagates; `_sweep` kills every pid it stopped in a `finally`; ADR-205's parent-death window corrected (2 to 33 listings) | `test_an_interrupted_listing_leaves_no_process_stopped[KeyboardInterrupt/MemoryError]`, `test_an_interrupted_sweep_leaves_no_recorded_process_stopped` | U1-listing-kill 3/3, U1-sweep-kill 2/2 killed |
| U2 / MINOR-2 | parent stops by growth in the test body (`SPAWNING_GROWING`, `SPAWNING_STEADILY`; guards `POLL_STOPS`, `POLL_STOPS_UNRECORDED`); every started process carries a random marker (`marker` fixture, `_marked_left`; teardown kills every marked process); the steady spawner starts back to back (≤ 40 alive, ≤ 600 starts) | the changed tests pass at base (they kill mutants of existing code) | Z1-listed 3/3, Z1-fixed-point 6/6 (after the back-to-back spawner; 2/4 before it) killed |
| U3 / MINOR-3, NIT-2 | the exit sweep writes a stop line when `ps` did not answer or the sweep raised (never an INTERNALERROR); the exact list adds a failed listing (silent in the parent with nothing recorded) and a process after the exit sweep's last listing | `test_a_failed_exit_sweep_listing_fails_the_test[silent/raising]` | U3-exit-answered, U3-exit-protect killed |

Existing assertions changed (intent kept; ADR-208 §4): `test_a_grandchild_dies_with_the_child[False/True]` (was
`seconds=5`, "ran longer than 5 s"), `test_the_parent_sweep_lists_the_descendants_of_a_running_child` (was `seconds=3`)
and `test_the_parent_sweep_stops_the_group_before_it_lists[child/grandchild]` (was `seconds=4`, each written pid gone):
each now asserts "parent poll: resident set" and no marked process left. No deadline was raised.

### Runs

| run | where | result |
|---|---|---|
| fail-before, guarded | `git archive 90cd716f` + this round's harness test file | 5 failed, 29 passed, 1 skipped (Linux-only) in 80 s: the three U1 tests (sleeper left stopped: `assert [pid] == []`) and the two exit-sweep tests (`DID NOT RAISE`; INTERNALERROR in the child). The changed tests pass at base, as designed |
| head, normal, default `TMPDIR` (~43,000 entries) | worktree at 96c3324f | the 12 changed and new harness tests: 12 passed in 56 s; `tests/harness/test_bounded_process.py tests/engine/interpreter`: 296 passed, 1 skipped in 209 s. No stopped or marked process afterwards |
| head, guarded, clean `TMPDIR` | copy of 96c3324f; copy of 48f2070c ×2 | 34 passed, 1 skipped in 35 s; at 48f2070c 34 passed, 1 skipped in 34 s and 33 s (peak 605 MiB) |
| head, normal, default `TMPDIR` | worktree at 48f2070c | `tests/harness/test_bounded_process.py`: 34 passed, 1 skipped in 204 s. No stopped or marked process afterwards |
| Z1-fixed-point (one listing), guarded ×4, spawner every 20 ms | copy of 96c3324f | 2 killed (`[grandchild]`: `assert [74703] == []`, `[44093]`), 2 survived: still a race |
| Z1-fixed-point, guarded ×6, back-to-back spawner | copy of 48f2070c | 6 of 6 killed (`[grandchild]`; 1 to 3 marked survivors each) |
| Z1-listed, guarded ×3 | copy of 96c3324f | 3 of 3 killed (`assert [pid] == []`) |
| U1-listing-kill ×3, U1-sweep-kill ×2 | copy of 96c3324f | 5 of 5 killed (the sleeper left stopped) |
| U3-exit-answered, U3-exit-protect | copy of 96c3324f | 2 of 2 killed (`DID NOT RAISE`; the child's INTERNALERROR) |
| `make lint` | worktree | exit 0 (ruff, format, mypy, frontend, review checker PASS) |
| full `make test` | not run (brief: CI is the full-suite gate) | n/a |
| Linux-only (`test_a_double_forked_grandchild_is_adopted_by_the_child_and_swept`) | hosted Linux CI only | n/a |
