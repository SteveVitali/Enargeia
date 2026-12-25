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
